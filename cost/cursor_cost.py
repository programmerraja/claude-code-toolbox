#!/usr/bin/env python3
# Copyright 2026 Astroware Inc. Licensed under the Apache License 2.0.
"""cursortask: what your Cursor agent tasks would cost at API list price, read from Cursor's own local state.

  * Read-only. It opens Cursor's state database in read-only mode. With --image it writes one new SVG
    receipt in the folder you run it from. It never overwrites a file.
  * Offline. It imports nothing that talks to the network.
  * Totals only. It prints counts, tokens and dollars. It never prints prompts, file paths or commands.
    The optional --sample mode prints redacted shapes: common command words only, the rest as placeholders.

Cursor does not keep billed token counts on disk (usage fields are empty and tokenCount is 0), so tokens are
estimated from text length at about 4 characters per token. The dollars are a list-price estimate, not a bill.

Usage
  python3 cursor_cost.py                            # last 61 days, JSON totals
  python3 cursor_cost.py --since 2026-10-09 --until 2026-12-09
  python3 cursor_cost.py --sample 20                # plus 20 redacted repeats to check by hand
  python3 cursor_cost.py --image                    # plus a receipt SVG in the current folder
  python3 cursor_cost.py --auto-price 3,15          # USD per million input,output for models Cursor does not name
  python3 cursor_cost.py --db PATH                  # use a state.vscdb somewhere else

What it counts
  The repeat rules from cost.py, applied to Cursor tool calls in the same chat: a read-only call with the same
  tool, input and result as one of the previous 20 calls, with no edit or possibly-changing command in between.
  Pure waits are reported apart.

Cost
  Each model call is priced from PRICES in cost.py. New text (prompts, replies, tool inputs and results) is billed
  at the input price. Earlier context is billed at the cache-read price, as if the prompt cache held it. Models
  Cursor does not name (auto-smart, default, unknown) use --auto-price, with cache reads at 10% of input.
"""
import argparse
import collections
import datetime as dt
import html
import json
import os
import random
import sqlite3
import sys
import urllib.parse

from cost import PRICES, WINDOW, action_kind, classify, h, key_in, price_for, shape, ts_of

PROJECT_NAME = 'cursortask'
CACHE_READ_SHARE = 0.10  # cache reads as a share of the input price, for models Cursor does not name

# Cursor's tool names, mapped onto the Claude Code names that cost.py already classifies.
CURSOR_TOOL_NAMES = {
    'run_terminal_command_v2': 'Bash',
    'run_terminal_command': 'Bash',
    'read_file_v2': 'Read',
    'read_file': 'Read',
    'ripgrep_raw_search': 'Grep',
    'glob_file_search': 'Glob',
    'edit_file_v2': 'Edit',
    'edit_file': 'Edit',
    'search_replace': 'StrReplace',
    'delete_file': 'Delete',
    'web_fetch': 'WebFetch',
    'web_search': 'WebSearch',
    'await': 'sleep',
    'ask_question': 'AskUserQuestion',
    'get_mcp_tools': 'ToolSearch',
    'todo_write': 'TodoWrite',
}


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def as_dict(v):
    if isinstance(v, dict):
        return v
    if isinstance(v, (str, bytes)):
        try:
            d = json.loads(v)
        except ValueError:
            return None
        return d if isinstance(d, dict) else None
    return None


def default_db():
    if sys.platform == 'darwin':
        base = os.path.expanduser('~/Library/Application Support/Cursor')
    elif sys.platform.startswith('win'):
        base = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'Cursor')
    else:
        base = os.path.expanduser('~/.config/Cursor')
    return os.path.join(base, 'User', 'globalStorage', 'state.vscdb')


def open_ro(path):
    return sqlite3.connect('file:' + urllib.parse.quote(path) + '?mode=ro', uri=True)


def bubble_ts(d):
    ts = ts_of(d['createdAt']) if isinstance(d.get('createdAt'), str) else None
    if ts is None:
        ms = num(d.get('startedAtMs') or d.get('completedAtMs'))
        ts = ms / 1000 if ms else 0.0
    return ts


def load_composers(conn, since_ms, until_ms):
    """Chats whose lifetime overlaps the window. Yields (chat id, chat record)."""
    rows = conn.execute("SELECT key, value FROM cursorDiskKV "
                        "WHERE key >= 'composerData:' AND key < 'composerData;'")
    for key, value in rows:
        data = as_dict(value)
        if not data:
            continue
        created = num(data.get('createdAt')) or 0.0
        last = num(data.get('lastUpdatedAt')) or created
        if last >= since_ms and created < until_ms:
            yield key.split(':', 1)[1], data


def load_bubbles(conn, cid):
    rows = conn.execute("SELECT key, value FROM cursorDiskKV WHERE key >= ? AND key < ?",
                        (f'bubbleId:{cid}:', f'bubbleId:{cid};')).fetchall()
    found = []
    for key, value in rows:
        d = as_dict(value)
        if d is not None:
            found.append((bubble_ts(d), key, d))
    found.sort(key=lambda x: (x[0], x[1]))
    return [(ts, d) for ts, _, d in found]


def prompt_overhead(data):
    """Tokens Cursor spends on the system prompt, tools, rules and skills before the chat itself."""
    bd = as_dict(data.get('promptTokenBreakdown')) or {}
    total = 0.0
    for c in bd.get('categories') or []:
        if isinstance(c, dict) and c.get('id') not in ('conversation', 'summarized_conversation'):
            total += num(c.get('estimatedTokens')) or 0.0
    return total


def rates(model, auto):
    """(input, output, cache read) in USD per million tokens."""
    k = price_for(model or '')
    if k:
        p = PRICES[k]
        return p[0], p[1], p[4]
    return auto[0], auto[1], auto[0] * CACHE_READ_SHARE


def tool_info(tfd):
    raw = tfd.get('name') or tfd.get('tool')
    if not isinstance(raw, str) or not raw:
        return None
    name = CURSOR_TOOL_NAMES.get(raw, raw)
    params = tfd.get('params')
    inp = as_dict(params) or as_dict(tfd.get('rawArgs')) or {}
    cat, chg = classify(name, inp)
    res = tfd.get('result')
    if res is None:
        res_text = None
    elif isinstance(res, str):
        res_text = res
    else:
        res_text = json.dumps(res, sort_keys=True, default=str)
    return {
        'cat': cat,
        'chg': chg,
        'kin': key_in(name, inp),
        'res': h(res_text) if res_text is not None else None,
        'err': bool(tfd.get('error')) or tfd.get('status') == 'error',
        'shape': shape(name, cat, inp) if cat else action_kind(name),
        'params_len': len(params) if isinstance(params, str) else len(json.dumps(inp)),
        'result_len': len(res_text or ''),
    }


def composer_calls(cid, data, bubbles, auto):
    """One record per model call, in time order. Each assistant bubble is one call."""
    calls = []
    overhead = prompt_overhead(data)
    model = (as_dict(data.get('modelConfig')) or {}).get('modelName') or 'auto-smart'
    ctx_chars = 0.0
    last_in = 0.0
    prompt_no = -1
    for ts, b in bubbles:
        if b.get('type') == 1:
            ctx_chars += len(b.get('text') or '')
            prompt_no += 1
            mi = as_dict(b.get('modelInfo')) or {}
            if mi.get('modelName'):
                model = mi['modelName']
            continue
        if b.get('type') != 2:
            continue
        text = b.get('text') or ''
        tfd = as_dict(b.get('toolFormerData'))
        tool = tool_info(tfd) if tfd else None
        if not text.strip() and tool is None:
            continue  # thinking-only or empty bubble
        in_tok = overhead + ctx_chars / 4
        out_tok = (len(text) + (tool['params_len'] if tool else 0)) / 4
        ctx_chars += len(text) + ((tool['params_len'] + tool['result_len']) if tool else 0)
        new_tok = max(in_tok - last_in, 0.0)  # added since the previous call: billed as input
        cached_tok = in_tok - new_tok          # the earlier context: billed as a cache read
        last_in = in_tok
        r_in, r_out, r_cr = rates(model, auto)
        c_in, c_cr, c_out = new_tok * r_in / 1e6, cached_tok * r_cr / 1e6, out_tok * r_out / 1e6
        calls.append({'ts': ts, 'cid': cid, 'prompt': prompt_no, 'model': model, 'tool': tool,
                      'new': new_tok, 'cached': cached_tok, 'out': out_tok,
                      'cost': c_in + c_cr + c_out, 'cost_in': c_in, 'cost_cr': c_cr, 'cost_out': c_out})
    return calls


def item(c, cat, dist):
    return {'cost': c['cost'], 'tokens': c['new'] + c['cached'] + c['out'], 'cat': cat,
            'err': c['tool']['err'], 'shape': c['tool']['shape'], 'dist': dist, 'ts': c['ts']}


def scan_repeats(calls, since, until):
    """cost.py's repeat rules, applied to one chat's tool calls in time order."""
    found = {'strict': [], 'loose': [], 'waits': [], 'any': []}
    missing = 0
    window = collections.deque(maxlen=WINDOW)  # entries: [key, changed_since]
    any_window = collections.deque(maxlen=WINDOW)
    for c in calls:
        t = c['tool']
        if t is None:
            continue
        inw = since <= c['ts'] < until
        cat, chg, kin = t['cat'], t['chg'], t['kin']
        if cat is not None or chg:  # any call except bookkeeping
            if inw and kin in any_window:
                found['any'].append(item(c, cat or 'other action', None))
            any_window.append(kin)
        if cat is None or t['res'] is None:
            if cat is not None:
                missing += int(inw)
            if chg:
                for e in window:
                    e[1] = True
            window.append([None, True])
            continue
        k = (kin, t['res'])
        hit_loose = hit_strict = None
        dist = 0
        for dist, e in enumerate(reversed(window), 1):
            if e[0] == k:
                hit_loose = dist
                if not e[1]:
                    hit_strict = dist
                break
        if inw and hit_loose:
            it = item(c, cat, hit_strict or hit_loose)
            if cat == 'waiting':
                if hit_strict:
                    found['waits'].append(it)
            else:
                if hit_strict:
                    found['strict'].append(it)
                found['loose'].append(it)
        if chg:
            for e in window:
                e[1] = True
        window.append([k, False])
    return found, missing


def summarize(items, total):
    bycat = collections.defaultdict(lambda: [0, 0.0])
    for i in items:
        bycat[i['cat']][0] += 1
        bycat[i['cat']][1] += i['cost']
    cost = sum(i['cost'] for i in items)
    return {'calls': len(items), 'tokens': int(sum(i['tokens'] for i in items)), 'cost_usd': round(cost, 2),
            'share_of_cost': round(cost / total, 4) if total else None,
            'failed_calls': sum(1 for i in items if i['err']),
            'by_category': {c: {'calls': v[0], 'cost_usd': round(v[1], 2)}
                            for c, v in sorted(bycat.items(), key=lambda x: -x[1][1])}}


def task_stats(calls):
    """A task is one prompt in a chat plus every model call after it until the next prompt."""
    per = collections.defaultdict(lambda: {'cost': 0.0, 'n': 0, 'lo': None, 'hi': None})
    for c in calls:
        p = per[(c['cid'], c['prompt'])]
        p['cost'] += c['cost']
        p['n'] += 1
        p['lo'] = c['ts'] if p['lo'] is None else min(p['lo'], c['ts'])
        p['hi'] = c['ts'] if p['hi'] is None else max(p['hi'], c['ts'])
    if not per:
        return {'count': 0}
    ranked = sorted(per.values(), key=lambda p: -p['cost'])
    asc = sorted(p['cost'] for p in per.values())
    total = sum(asc)
    half, acc, n_half = total / 2, 0.0, 0
    for p in ranked:
        acc += p['cost']
        n_half += 1
        if acc >= half:
            break

    def pct(q):
        return round(asc[min(len(asc) - 1, int(q * len(asc)))], 2)

    return {'count': len(asc), 'median_usd': pct(0.5), 'p90_usd': pct(0.9), 'max_usd': round(asc[-1], 2),
            'tasks_over_10_usd': sum(1 for x in asc if x >= 10),
            'tasks_over_100_usd': sum(1 for x in asc if x >= 100),
            'tasks_making_half_the_spend': n_half,
            'priciest': [{'usd': round(p['cost'], 2), 'model_calls': p['n'],
                          'hours': round((p['hi'] - p['lo']) / 3600, 1)} for p in ranked[:5]],
            'rule': 'a task is one prompt in a chat plus every model call after it until the next prompt'}


def pick_sample(items, n):
    if not n:
        return []
    rnd = random.Random(7)
    top = sorted(items, key=lambda i: -i['cost'])[:n // 2]
    top_ids = {id(i) for i in top}
    rest = [i for i in items if id(i) not in top_ids]
    pick = top + rnd.sample(rest, min(len(rest), n - len(top)))
    return [{'category': i['cat'], 'shape': i['shape'], 'calls_ago': i['dist'],
             'cost_usd': round(i['cost'], 4), 'tokens': int(i['tokens']), 'error': i['err']} for i in pick]


def analyze(db_path, since, until, auto, sample_n=0):
    calls_win, found_all = [], collections.defaultdict(list)
    missing = chats = 0
    conn = open_ro(db_path)
    try:
        for cid, data in load_composers(conn, since * 1000, until * 1000):
            calls = composer_calls(cid, data, load_bubbles(conn, cid), auto)
            if not calls:
                continue
            found, miss = scan_repeats(calls, since, until)
            for k, v in found.items():
                found_all[k].extend(v)
            missing += miss
            win = [c for c in calls if since <= c['ts'] < until]
            if win:
                chats += 1
                calls_win.extend(win)
    finally:
        conn.close()

    total = sum(c['cost'] for c in calls_win)
    by_model = collections.defaultdict(lambda: {'model_calls': 0, 'cost_usd': 0.0})
    per_day = collections.defaultdict(float)
    tool_calls = collections.Counter()
    for c in calls_win:
        m = by_model[c['model']]
        m['model_calls'] += 1
        m['cost_usd'] += c['cost']
        per_day[dt.datetime.fromtimestamp(c['ts'], dt.timezone.utc).date().isoformat()] += c['cost']
        t = c['tool']
        if t and (t['cat'] is not None or t['chg']):
            tool_calls[t['cat'] or 'other action'] += 1

    strict = found_all['strict']
    out = {
        'window_utc': [dt.datetime.fromtimestamp(since, dt.timezone.utc).isoformat(),
                       dt.datetime.fromtimestamp(until, dt.timezone.utc).isoformat()],
        'rule': f'same tool, same input, same result within the previous {WINDOW} tool calls of the same chat; '
                'no edit or possibly-changing command in between; look-type calls only',
        'estimation_note': ('Cursor keeps no billed token counts on this machine (usage is empty, tokenCount is 0). '
                            'Tokens are estimated from text length at about 4 characters per token, and '
                            'earlier context is priced as a cache read. This is a list-price estimate, not a bill.'),
        'chats_in_window': chats,
        'api_turns_est': len(calls_win),
        'tokens_est': {'input_new': int(sum(c['new'] for c in calls_win)),
                       'input_cache_read': int(sum(c['cached'] for c in calls_win)),
                       'output': int(sum(c['out'] for c in calls_win))},
        'cost_usd_est': round(total, 2),
        'cost_split_usd': {'input_new': round(sum(c['cost_in'] for c in calls_win), 2),
                           'cache_read': round(sum(c['cost_cr'] for c in calls_win), 2),
                           'output': round(sum(c['cost_out'] for c in calls_win), 2)},
        'auto_price_usd_per_million': {'input': auto[0], 'output': auto[1]},
        'by_model': {m: {'model_calls': v['model_calls'], 'cost_usd': round(v['cost_usd'], 2),
                         'priced_from_list': price_for(m or '') is not None}
                     for m, v in sorted(by_model.items(), key=lambda x: -x[1]['cost_usd'])},
        'tool_calls': dict(sorted(tool_calls.items())),
        'tool_results_missing': missing,
        'repeats_headline': summarize(strict, total),
        'upper_bound_any_identical_in_window': summarize(found_all['loose'], total),
        'waiting_repeats_not_in_headline': summarize(found_all['waits'], total),
        'any_type_repeats_within_20_calls': summarize(found_all['any'], total),
        'per_day_usd': {d: round(v, 2) for d, v in sorted(per_day.items())},
        'tasks': task_stats(calls_win),
    }
    out['sample'] = pick_sample(strict, sample_n)
    return out


def receipt_svg(out):
    d0, d1 = (dt.datetime.fromisoformat(x) for x in out['window_utc'])
    ink, muted, rule = '#16161A', '#5E5E66', '#C9C6BD'
    items, y = [], 60

    def text(s, size=22, anchor='start', x=40, bold=False, color=ink):
        nonlocal y
        weight = 'bold' if bold else 'normal'
        items.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
                     f'font-weight="{weight}" fill="{color}">{html.escape(s)}</text>')
        y += size + 14

    def hr():
        nonlocal y
        y += 10
        items.append(f'<line x1="40" y1="{y}" x2="600" y2="{y}" stroke="{rule}" />')
        y += 30

    def row(label, value):
        nonlocal y
        items.append(f'<text x="40" y="{y}" font-size="22" fill="{ink}">{html.escape(label)}</text>')
        items.append(f'<text x="600" y="{y}" font-size="22" text-anchor="end" fill="{ink}">{html.escape(value)}</text>')
        y += 36

    usd = lambda x: f'${x:,.2f}'
    text('R E C E I P T', 40, 'middle', 320, True)
    text(f"My Cursor agent tasks · {d0.day} {d0:%b} to {d1.day} {d1:%b %Y}", 20, 'middle', 320, color=muted)
    text(f"{out['api_turns_est']:,} model calls · {out['tasks'].get('count', 0):,} tasks", 20, 'middle', 320,
         color=muted)
    hr()
    text(usd(out['cost_usd_est']), 64, 'middle', 320, True)
    text('estimated at API list price', 20, 'middle', 320, color=muted)
    hr()
    text('W H E R E   I T   W E N T', 20, bold=True, color=muted)
    split = out['cost_split_usd']
    row('New input (prompts, tool results)', usd(split['input_new']))
    row('Re-reading context from cache', usd(split['cache_read']))
    row('Output (replies, tool calls)', usd(split['output']))
    hr()
    rep = out['repeats_headline']
    row('Repeated read-only checks, same result', usd(rep['cost_usd']))
    if out['tasks'].get('priciest'):
        top = out['tasks']['priciest'][0]
        row('Priciest single task', f"{usd(top['usd'])} · {top['model_calls']:,} calls")
    hr()
    text(f'made with {PROJECT_NAME}', 18, 'middle', 320, color=muted)
    height = y + 30
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="{height}" viewBox="0 0 640 {height}">'
            f'<rect width="640" height="{height}" fill="#FBFAF6" />'
            f'<g font-family="Menlo, Consolas, monospace">{"".join(items)}</g></svg>')


def save_receipt_image(out):
    """Writes one new SVG in the current folder. Never overwrites; prints only the file name."""
    if not out['api_turns_est']:
        print('No Cursor model calls in the window, so no image.', file=sys.stderr)
        return
    base = f"{PROJECT_NAME}-receipt-{dt.date.today().isoformat()}"
    for n in range(1, 100):
        path = base + ('' if n == 1 else f'-{n}') + '.svg'
        if os.path.exists(path):
            continue
        try:
            with open(path, 'x', encoding='utf-8') as fh:  # 'x' fails if the file appeared meanwhile
                fh.write(receipt_svg(out))
        except FileExistsError:
            continue
        print(f'Saved your receipt in this folder: {path}', file=sys.stderr)
        return


def parse_t(s):
    d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).timestamp()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    now = dt.datetime.now(dt.timezone.utc)
    ap.add_argument('--since', default=(now - dt.timedelta(days=61)).isoformat(),
                    help='start of the window, ISO date or time; UTC unless you add an offset like +04:00')
    ap.add_argument('--until', default=now.isoformat(), help='end of the window, same format as --since')
    ap.add_argument('--db', default='', help="path to Cursor's state.vscdb (default: this machine's Cursor install)")
    ap.add_argument('--auto-price', default='3,15',
                    help='USD per million input,output for models Cursor does not name (auto-smart, default)')
    ap.add_argument('--sample', type=int, default=0, help='print N flagged repeats as redacted shapes')
    ap.add_argument('--image', action='store_true',
                    help='also save a receipt SVG of your own totals in the current folder')
    a = ap.parse_args()

    since, until = parse_t(a.since), parse_t(a.until)
    auto = tuple(float(x) for x in a.auto_price.split(','))
    if len(auto) != 2:
        ap.error('--auto-price needs two numbers: input,output')
    db = a.db or default_db()
    if not os.path.exists(db):
        print(f'Cursor state database not found: {db}', file=sys.stderr)
        sys.exit(1)

    out = analyze(db, since, until, auto, a.sample)
    json.dump(out, sys.stdout, indent=1)
    print()
    if a.image:
        save_receipt_image(out)


if __name__ == '__main__':
    main()
