"""Read, clean, search, paginate, and summarize Cursor agent transcripts for one workspace."""
import collections
import datetime as dt
import glob
import json
import os
import re

USER_QUERY_RE = re.compile(r'<user_query>\s*(.*?)\s*</user_query>', re.S)
TIMESTAMP_RE = re.compile(r'<timestamp>\s*(.*?)\s*</timestamp>', re.S)
STRIP_TAGS_RE = re.compile(
    r'<(?:system_reminder|system-reminder|attached_files|open_and_recently_viewed_files|'
    r'user_info|agent_transcripts|rules|available_subagent_types|available_subagent_models|'
    r'agent_skills|dynamic_tool_catalog|message_address|system_notification)>.*?</'
    r'(?:system_reminder|system-reminder|attached_files|open_and_recently_viewed_files|'
    r'user_info|agent_transcripts|rules|available_subagent_types|available_subagent_models|'
    r'agent_skills|dynamic_tool_catalog|message_address|system_notification)>',
    re.S,
)


def workspace_slug(workspace_path):
    """Convert a workspace path to Cursor's project folder slug."""
    norm = os.path.abspath(os.path.expanduser(workspace_path)).strip('/')
    return re.sub(r'[^A-Za-z0-9_-]', '-', norm)


def _main_transcripts(tdir):
    """Main chat files only: <dir>/<id>/<id>.jsonl (subagent transcripts are skipped)."""
    return [
        p for p in glob.glob(os.path.join(tdir, '*', '*.jsonl'))
        if os.path.basename(os.path.dirname(p)) == os.path.splitext(os.path.basename(p))[0]
    ]


def list_workspaces(projects_root=None):
    """List Cursor project folders that have agent-transcripts, newest first."""
    root = os.path.expanduser(projects_root or '~/.cursor/projects')
    if not os.path.isdir(root):
        return []
    found = []
    for entry in os.listdir(root):
        tdir = os.path.join(root, entry, 'agent-transcripts')
        if not os.path.isdir(tdir):
            continue
        paths = _main_transcripts(tdir)
        if not paths:
            continue
        latest = max(os.path.getmtime(p) for p in paths)
        found.append({
            'slug': entry,
            'transcripts_dir': tdir,
            'chat_count': len(paths),
            'latest_mtime': latest,
            'last_date': dt.datetime.fromtimestamp(latest, dt.timezone.utc).date().isoformat(),
        })
    found.sort(key=lambda x: -x['latest_mtime'])
    return found


def resolve_transcripts_dir(workspace_path, projects_root=None):
    """Find ~/.cursor/projects/<slug>/agent-transcripts for the given workspace."""
    root = os.path.expanduser(projects_root or '~/.cursor/projects')
    if not os.path.isdir(root):
        raise FileNotFoundError(f'Cursor projects directory not found: {root}')

    # If the user already passed a direct transcripts path
    if os.path.isdir(workspace_path) and os.path.basename(workspace_path) == 'agent-transcripts':
        return workspace_path

    slug = workspace_slug(workspace_path)
    exact = os.path.join(root, slug, 'agent-transcripts')
    if os.path.isdir(exact):
        return exact

    # Fallback: match by normalized slug (handles spaces/dots) or by folder name suffix
    target_norm = re.sub(r'[^a-z0-9]', '', slug.lower())
    candidates = []
    for entry in os.listdir(root):
        tdir = os.path.join(root, entry, 'agent-transcripts')
        if not os.path.isdir(tdir):
            continue
        if re.sub(r'[^a-z0-9]', '', entry.lower()) == target_norm:
            return tdir
        if entry.lower().endswith(os.path.basename(workspace_path.rstrip('/')).lower()):
            candidates.append(tdir)

    if len(candidates) == 1:
        return candidates[0]
    if candidates:
        raise ValueError(f'Multiple Cursor project folders matched {workspace_path}: {candidates}')
    raise FileNotFoundError(f'No Cursor agent-transcripts found for workspace: {workspace_path} (tried slug: {slug})')


def _extract_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get('type') == 'text':
                parts.append(str(block.get('text') or ''))
        return '\n'.join(parts)
    return ''


def parse_timestamp(raw_ts):
    """Parse Cursor's <timestamp> text, e.g. 'Thursday, Nov 12, 2026, 10:29 AM (UTC+5:30)'.

    Returns an aware datetime (keeps the stated UTC offset), or None if it can't be parsed.
    """
    if not raw_ts:
        return None
    m = re.search(r'([A-Za-z]{3,9}) (\d{1,2}), (\d{4}), (\d{1,2}:\d{2}) ([AP]M)', raw_ts)
    if not m:
        return None
    naive = None
    for fmt in ('%b %d %Y %I:%M %p', '%B %d %Y %I:%M %p'):
        try:
            naive = dt.datetime.strptime(' '.join(m.groups()), fmt)
            break
        except ValueError:
            continue
    if naive is None:
        return None
    tz = dt.timezone.utc
    z = re.search(r'\(UTC([+-])(\d{1,2})(?::?(\d{2}))?\)', raw_ts)
    if z:
        sign = 1 if z.group(1) == '+' else -1
        tz = dt.timezone(sign * dt.timedelta(hours=int(z.group(2)), minutes=int(z.group(3) or 0)))
    return naive.replace(tzinfo=tz)


def clean_message(role, raw_text):
    """Extract clean text and the parsed timestamp (aware datetime or None) from a transcript message."""
    ts = None
    m_ts = TIMESTAMP_RE.search(raw_text)
    if m_ts:
        ts = parse_timestamp(m_ts.group(1))

    if role == 'user':
        m_q = USER_QUERY_RE.search(raw_text)
        if m_q:
            text = m_q.group(1).strip()
        else:
            text = TIMESTAMP_RE.sub('', STRIP_TAGS_RE.sub('', raw_text)).strip()
    else:
        text = STRIP_TAGS_RE.sub('', raw_text).strip()
    return text, ts


def parse_date_bound(s):
    if not s:
        return None
    d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.timestamp()


class WorkspaceStore:
    """Read-only index over one workspace's Cursor agent transcripts.

    A chat's date is when it started (the earliest parsed <timestamp> in the chat). If no timestamp
    can be read, the file's last-modified time is used instead.
    """

    def __init__(self, workspace_path, projects_root=None):
        self.workspace_path = workspace_path
        self.transcripts_dir = resolve_transcripts_dir(workspace_path, projects_root)
        self._chats = {}   # chat_id -> metadata dict
        self._cache = {}   # chat_id -> list of cleaned message dicts
        self._index_chats()

    def _index_chats(self):
        for path in _main_transcripts(self.transcripts_dir):
            stem = os.path.splitext(os.path.basename(path))[0]
            try:
                stat = os.stat(path)
            except OSError:
                continue
            self._chats[stem] = {
                'chat_id': stem,
                'path': path,
                'mtime': stat.st_mtime,
                'start': None,        # epoch seconds, filled lazily from the transcript
                'start_source': None,  # 'transcript' or 'file_mtime'
                'date': None,
                'size_bytes': stat.st_size,
            }

    def load_chat(self, chat_id):
        if chat_id in self._cache:
            return self._cache[chat_id]
        meta = self._chats.get(chat_id)
        if not meta:
            return None
        messages = []
        idx = 0
        with open(meta['path'], 'r', encoding='utf-8', errors='replace') as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                except ValueError:
                    continue
                role = raw.get('role') or raw.get('type') or 'unknown'
                if role not in ('user', 'assistant'):
                    continue
                msg_obj = raw.get('message') if isinstance(raw.get('message'), dict) else {}
                raw_text = _extract_text(msg_obj.get('content', raw.get('content', '')))
                text, ts = clean_message(role, raw_text)
                if not text:
                    continue
                idx += 1
                messages.append({
                    'msg_num': idx,
                    'role': role,
                    'timestamp': ts.isoformat() if ts else None,
                    'epoch': ts.timestamp() if ts else None,
                    'text': text,
                })
        self._cache[chat_id] = messages
        self._ensure_start(chat_id, messages)
        return messages

    def _ensure_start(self, chat_id, messages=None):
        meta = self._chats[chat_id]
        if meta['start'] is not None:
            return
        if messages is None:
            messages = self.load_chat(chat_id) or []
        epochs = [m['epoch'] for m in messages if m.get('epoch') is not None]
        if epochs:
            meta['start'], meta['start_source'] = min(epochs), 'transcript'
        else:
            meta['start'], meta['start_source'] = meta['mtime'], 'file_mtime'
        meta['date'] = dt.datetime.fromtimestamp(meta['start'], dt.timezone.utc).date().isoformat()

    def _all_ids_sorted(self):
        for cid in self._chats:
            if self._chats[cid]['start'] is None:
                self._ensure_start(cid)
        return sorted(self._chats, key=lambda c: -self._chats[c]['start'])

    def _filtered_ids(self, since=None, until=None):
        lo = parse_date_bound(since)
        hi = parse_date_bound(until)
        out = []
        for cid in self._all_ids_sorted():
            start = self._chats[cid]['start']
            if lo is not None and start < lo:
                continue
            if hi is not None and start >= hi:
                continue
            out.append(cid)
        return out

    def coverage(self, since=None, until=None):
        """How much of the workspace the window covers, in chats and in your own messages."""
        all_ids = self._all_ids_sorted()
        win_ids = set(self._filtered_ids(since, until))
        user_total = user_win = 0
        for cid in all_ids:
            n = sum(1 for m in (self.load_chat(cid) or []) if m['role'] == 'user')
            user_total += n
            if cid in win_ids:
                user_win += n
        return {
            'chats_total': len(all_ids),
            'chats_in_window': len(win_ids),
            'user_messages_total': user_total,
            'user_messages_in_window': user_win,
            'since': since or None,
            'until': until or None,
        }

    def chat_ids(self, since=None, until=None):
        """Chat ids in the window, newest first."""
        return self._filtered_ids(since, until)

    def list_chats(self, since=None, until=None, limit=50, offset=0):
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        ids = self._filtered_ids(since, until)
        page = ids[offset:offset + limit]
        items = []
        for cid in page:
            msgs = self.load_chat(cid) or []
            user_msgs = [m for m in msgs if m['role'] == 'user']
            first_prompt = user_msgs[0]['text'][:80].replace('\n', ' ') if user_msgs else ''
            items.append({
                'id': cid,
                'date': self._chats[cid]['date'],
                'msgs': f'{len(user_msgs)}u/{len(msgs)}t',
                'first': first_prompt,
            })
        next_offset = offset + limit if offset + limit < len(ids) else None
        return {
            'total': len(ids),
            'offset': offset,
            'returned': len(items),
            'next_offset': next_offset,
            'chats': items,
        }

    def search_chats(self, query, role='both', since=None, until=None, limit=30, max_per_chat=2, offset=0):
        limit = max(1, min(int(limit), 100))
        max_per_chat = max(1, min(int(max_per_chat), 20))
        offset = max(0, int(offset))
        if not query:
            return {'error': 'query must not be empty'}
        try:
            pat = re.compile(query, re.I)
        except re.error:
            pat = re.compile(re.escape(query), re.I)

        # Collect matches until we have enough to fill this page plus know whether a next page exists.
        needed = offset + limit + 1
        matches = []
        for cid in self._filtered_ids(since, until):
            meta = self._chats[cid]
            per_chat = 0
            for m in self.load_chat(cid) or []:
                if role != 'both' and m['role'] != role:
                    continue
                hit = pat.search(m['text'])
                if not hit:
                    continue
                start = max(0, hit.start() - 60)
                end = min(len(m['text']), hit.end() + 100)
                snippet = m['text'][start:end].replace('\n', ' ')
                matches.append({
                    'cite': f"{cid}#{m['msg_num']}",
                    'role': m['role'],
                    'date': meta['date'],
                    'snippet': snippet,
                })
                per_chat += 1
                if len(matches) >= needed:
                    break
                if per_chat >= max_per_chat:
                    break
            if len(matches) >= needed:
                break

        page = matches[offset:offset + limit]
        has_more = len(matches) > offset + limit
        return {
            'offset': offset,
            'returned': len(page),
            'next_offset': offset + limit if has_more else None,
            'matches': page,
        }

    def chat_outline(self, chat_id, max_msg_chars=600):
        """First 2 user msgs, last 2 user msgs, and final assistant reply: the problem and the resolution."""
        msgs = self.load_chat(chat_id)
        if msgs is None:
            return {'error': f'chat_id not found: {chat_id}'}
        user_msgs = [m for m in msgs if m['role'] == 'user']
        asst_msgs = [m for m in msgs if m['role'] == 'assistant']

        picked = []
        seen = set()
        for m in user_msgs[:2] + user_msgs[-2:]:
            if m['msg_num'] not in seen:
                seen.add(m['msg_num'])
                picked.append(m)
        if asst_msgs and asst_msgs[-1]['msg_num'] not in seen:
            picked.append(asst_msgs[-1])
        picked.sort(key=lambda m: m['msg_num'])

        lines = []
        for m in picked:
            text = m['text']
            if len(text) > max_msg_chars:
                text = text[:max_msg_chars] + '... [truncated]'
            lines.append(f"[{chat_id}#{m['msg_num']} | {m['role']}]\n{text}")
        return {
            'chat_id': chat_id,
            'date': self._chats[chat_id]['date'],
            'total_msgs': len(msgs),
            'user_msgs': len(user_msgs),
            'outline': '\n\n'.join(lines),
        }

    def read_chat(self, chat_id, role='both', start=1, end=30, max_chars=12000, max_msg_chars=1500):
        msgs = self.load_chat(chat_id)
        if msgs is None:
            return {'error': f'chat_id not found: {chat_id}'}
        filtered = [m for m in msgs if role == 'both' or m['role'] == role]
        start = max(1, int(start))
        end = max(start, int(end))
        max_chars = max(1000, min(int(max_chars), 40000))

        selected = [m for m in filtered if start <= m['msg_num'] <= end]
        lines = []
        chars = 0
        truncated = False
        last_returned = 0
        for m in selected:
            text = m['text']
            if len(text) > max_msg_chars:
                text = text[:max_msg_chars] + '... [msg truncated]'
            ts_part = f" | {m['timestamp']}" if m['timestamp'] else ''
            block = f"[{chat_id}#{m['msg_num']} | {m['role']}{ts_part}]\n{text}"
            if chars + len(block) > max_chars and lines:
                truncated = True
                break
            chars += len(block)
            lines.append(block)
            last_returned = m['msg_num']

        last_msg_num = filtered[-1]['msg_num'] if filtered else 0
        more = truncated or (last_returned < last_msg_num)
        res = {
            'chat_id': chat_id,
            'date': self._chats[chat_id]['date'],
            'returned': len(lines),
            'total': len(msgs),
            'more': more,
            'transcript': '\n\n'.join(lines),
        }
        if more:
            res['next_start'] = last_returned + 1
        return res

    def gap_stats(self, since=None, until=None):
        """Timing of your prompts, computed in code: gaps between consecutive prompts in each chat."""
        ids = self._filtered_ids(since, until)
        edges = [(120, '<2 min'), (600, '2-10 min'), (1800, '10-30 min'), (7200, '30 min-2 h'), (28800, '2-8 h')]
        order = [label for _, label in edges] + ['8 h+']

        def bucket(g):
            for limit, label in edges:
                if g < limit:
                    return label
            return '8 h+'

        def median(xs):
            if not xs:
                return 0
            s = sorted(xs)
            n = len(s)
            return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2

        counts = collections.Counter()
        secs = collections.Counter()
        gaps_all = []
        prompts_per_chat = []
        longest = []
        for cid in ids:
            msgs = self.load_chat(cid) or []
            prompts_per_chat.append(sum(1 for m in msgs if m['role'] == 'user'))
            stamped = sorted((m['epoch'], m['msg_num']) for m in msgs if m['role'] == 'user' and m['epoch'] is not None)
            for (t0, _), (t1, n1) in zip(stamped, stamped[1:]):
                g = t1 - t0
                if g < 0:
                    continue
                b = bucket(g)
                counts[b] += 1
                secs[b] += g
                gaps_all.append(g)
                longest.append((g, f'{cid}#{n1}'))

        longest.sort(reverse=True)
        total_secs = sum(gaps_all) or 1
        return {
            'chats': len(ids),
            'prompt_gaps_measured': len(gaps_all),
            'gap_buckets': {
                b: {'gaps': counts[b], 'share_of_gap_time': round(secs[b] / total_secs, 3)} for b in order
            },
            'median_gap_min': round(median(gaps_all) / 60, 1),
            'prompts_per_chat': {
                'median': median(prompts_per_chat),
                'single_prompt_chats': sum(1 for p in prompts_per_chat if p <= 1),
                'max': max(prompts_per_chat) if prompts_per_chat else 0,
            },
            'longest_gaps': [{'cite': c, 'gap_hours': round(g / 3600, 1)} for g, c in longest[:8]],
            'note': ('A gap is the time between two consecutive prompts you sent in the same chat. It includes '
                     'the agent working, your review, and your idle time, so it cannot separate those.'),
        }

    def chat_stats(self, since=None, until=None, phrases=None):
        ids = self._filtered_ids(since, until)
        per_week = collections.Counter()
        msg_counts = []
        user_counts = []
        phrase_hits = collections.Counter()
        phrase_chats = collections.defaultdict(set)
        phrases = [p for p in (phrases or []) if isinstance(p, str) and p.strip()]
        pats = [(p, re.compile(re.escape(p), re.I)) for p in phrases]

        for cid in ids:
            d = dt.datetime.fromtimestamp(self._chats[cid]['start'], dt.timezone.utc)
            iso_year, iso_week, _ = d.isocalendar()
            per_week[f'{iso_year}-W{iso_week:02d}'] += 1
            msgs = self.load_chat(cid) or []
            um = [m for m in msgs if m['role'] == 'user']
            msg_counts.append(len(msgs))
            user_counts.append(len(um))
            for m in um:
                for p, pat in pats:
                    n = len(pat.findall(m['text']))
                    if n:
                        phrase_hits[p] += n
                        phrase_chats[p].add(cid)

        out = {
            'total_chats': len(ids),
            'total_messages': sum(msg_counts),
            'total_user_messages': sum(user_counts),
            'avg_user_msgs_per_chat': round(sum(user_counts) / len(ids), 2) if ids else 0,
            'chats_per_week': dict(sorted(per_week.items())),
        }
        if phrases:
            out['phrase_frequency'] = {
                p: {'occurrences': phrase_hits[p], 'chats': len(phrase_chats[p])}
                for p in phrases
            }
        return out
