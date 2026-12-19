"""Tool schemas and handlers for readers and the synthesizer."""
import json
import re
import threading

CITE_RE = re.compile(
    r'([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})#(\d+)'
)


def cites_in(value):
    blob = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return {f'{chat_id}#{num}' for chat_id, num in CITE_RE.findall(blob)}


class Evidence:
    """Citations some tool result actually returned during this run."""

    def __init__(self):
        self._lock = threading.Lock()
        self.cites = set()

    def add(self, cites):
        with self._lock:
            self.cites.update(cites)

    def known(self):
        with self._lock:
            return set(self.cites)


def _fn(name, description, properties, required=None):
    return {
        'type': 'function',
        'function': {
            'name': name,
            'description': description,
            'parameters': {
                'type': 'object',
                'properties': properties,
                'required': required or [],
            },
        },
    }


COMMON_TOOLS = [
    _fn(
        'list_chats',
        'List chats in the workspace (metadata only: chat_id, date, message counts, first prompt snippet).',
        {
            'since': {'type': 'string', 'description': 'Optional ISO date filter (YYYY-MM-DD)'},
            'until': {'type': 'string', 'description': 'Optional ISO date filter (YYYY-MM-DD)'},
            'limit': {'type': 'integer', 'description': 'Max chats to return (default 50, max 200)'},
            'offset': {'type': 'integer', 'description': 'Skip this many chats (use next_offset from the previous call to page through all chats)'},
        },
    ),
    _fn(
        'search_chats',
        'Case-insensitive keyword or regex search across chats. Caps matches per chat so results span many chats.',
        {
            'query': {'type': 'string', 'description': 'Keyword or regex pattern to search for'},
            'role': {'type': 'string', 'enum': ['user', 'assistant', 'both'], 'description': 'Which roles to search (default both)'},
            'since': {'type': 'string', 'description': 'Optional ISO date filter'},
            'until': {'type': 'string', 'description': 'Optional ISO date filter'},
            'limit': {'type': 'integer', 'description': 'Max total matches to return (default 30, max 100)'},
            'max_per_chat': {'type': 'integer', 'description': 'Max matches from any single chat (default 2)'},
            'offset': {'type': 'integer', 'description': 'Skip this many matches (use next_offset from the previous call to page)'},
        },
        required=['query'],
    ),
    _fn(
        'chat_outline',
        'Cheap overview of one chat: first 2 user messages, last 2 user messages, and final assistant reply (problem + resolution).',
        {
            'chat_id': {'type': 'string', 'description': 'Chat ID to outline'},
        },
        required=['chat_id'],
    ),
    _fn(
        'read_chat',
        'Read paginated messages from a single chat. Always prefer small ranges.',
        {
            'chat_id': {'type': 'string', 'description': 'Chat ID to read'},
            'role': {'type': 'string', 'enum': ['user', 'assistant', 'both'], 'description': 'Filter by role (default both)'},
            'start': {'type': 'integer', 'description': '1-based message number to start from (default 1)'},
            'end': {'type': 'integer', 'description': '1-based message number to end at (default 30)'},
            'max_chars': {'type': 'integer', 'description': 'Max characters to return (default 12000)'},
        },
        required=['chat_id'],
    ),
    _fn(
        'chat_stats',
        'Compute exact counts (total chats, messages per chat, chats per week, and phrase frequencies in user messages).',
        {
            'since': {'type': 'string', 'description': 'Optional ISO date filter'},
            'until': {'type': 'string', 'description': 'Optional ISO date filter'},
            'phrases': {
                'type': 'array',
                'items': {'type': 'string'},
                'description': 'Optional list of phrases to count across user messages',
            },
        },
    ),
    _fn(
        'gap_stats',
        'Timing of the user\'s prompts, computed in code: how long between consecutive prompts in each chat, prompts per chat, and the longest gaps (chat_id#msg_num). Use for bottleneck and pacing questions.',
        {
            'since': {'type': 'string', 'description': 'Optional ISO date filter'},
            'until': {'type': 'string', 'description': 'Optional ISO date filter'},
        },
    ),
    _fn(
        'save_note',
        'Save a short note to your scratchpad so you do not lose findings across steps.',
        {
            'key': {'type': 'string', 'description': 'Short identifier for the note'},
            'content': {'type': 'string', 'description': 'Note text'},
        },
        required=['key', 'content'],
    ),
    _fn(
        'read_notes',
        'Read all notes saved in your scratchpad.',
        {},
    ),
]

MAIN_ONLY_TOOLS = [
    _fn(
        'spawn_subagents',
        'Run a batch of focused subagent tasks in parallel (respecting max_parallel). Each subagent gets its own clean context and returns structured findings only.',
        {
            'tasks': {
                'type': 'array',
                'description': 'List of subagent tasks to execute in parallel',
                'items': {
                    'type': 'object',
                    'properties': {
                        'task': {'type': 'string', 'description': 'Clear, specific analysis assignment for this subagent'},
                        'chat_ids': {
                            'type': 'array',
                            'items': {'type': 'string'},
                            'description': 'Chat IDs this subagent should inspect',
                        },
                    },
                    'required': ['task', 'chat_ids'],
                },
            },
        },
        required=['tasks'],
    ),
    _fn(
        'final_answer',
        'Write the final markdown report and end the run.',
        {
            'markdown': {'type': 'string', 'description': 'Complete final answer in markdown with chat_id#msg_num citations'},
        },
        required=['markdown'],
    ),
]

SUBAGENT_ONLY_TOOLS = [
    _fn(
        'submit_findings',
        'Submit structured findings and end this subagent run.',
        {
            'summary': {'type': 'string', 'description': 'Short overall summary of what you found'},
            'findings': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'claim': {'type': 'string', 'description': 'The finding or pattern'},
                        'evidence': {
                            'type': 'array',
                            'items': {'type': 'string'},
                            'description': 'Short quotes with chat_id#msg_num citations',
                        },
                        'confidence': {'type': 'string', 'enum': ['high', 'medium', 'low']},
                    },
                    'required': ['claim', 'evidence', 'confidence'],
                },
            },
        },
        required=['summary', 'findings'],
    ),
]


READER_TOOL_NAMES = {'chat_outline', 'read_chat'}
SYNTH_TOOL_NAMES = {'chat_outline', 'read_chat', 'chat_stats', 'gap_stats', 'save_note', 'read_notes'}


def get_tool_schemas(mode='synthesizer'):
    if mode == 'reader':
        names = READER_TOOL_NAMES
        extra = SUBAGENT_ONLY_TOOLS
    else:
        names = SYNTH_TOOL_NAMES
        extra = [t for t in MAIN_ONLY_TOOLS if t['function']['name'] == 'final_answer']
    return [t for t in COMMON_TOOLS if t['function']['name'] in names] + extra


class ToolRuntime:
    """Executes tool calls against a WorkspaceStore, local notes, and optional subagent runner."""

    def __init__(self, store, default_since=None, default_until=None, subagent_runner=None,
                 assigned_chat_ids=None, evidence=None):
        self.store = store
        self.default_since = default_since
        self.default_until = default_until
        self.subagent_runner = subagent_runner
        self.notes = {}
        self.assigned = {str(c) for c in (assigned_chat_ids or [])}
        self.outlined = set()
        self.seen_cites = set()
        self.evidence = evidence

    def observe(self, name, result):
        if not isinstance(result, dict) or result.get('error'):
            return
        found = cites_in(result)
        self.seen_cites.update(found)
        if self.evidence is not None:
            self.evidence.add(found)
        if name == 'chat_outline' and result.get('chat_id'):
            self.outlined.add(str(result['chat_id']))

    def reject_submit(self, args):
        if self.assigned:
            missing = sorted(self.assigned - self.outlined)
            if missing:
                return {
                    'accepted': False,
                    'error': 'Call chat_outline on every assigned chat, then submit again.',
                    'missing_chat_ids': missing,
                }
        unknown = sorted(cites_in(args) - self.seen_cites)
        if unknown:
            return {
                'accepted': False,
                'error': 'These citations were not in a chat_outline or read_chat result you received. Quote only those, or read_chat them first.',
                'unknown_cites': unknown[:20],
            }
        return None

    def reject_final(self, markdown):
        known = self.evidence.known() if self.evidence is not None else self.seen_cites
        unknown = sorted(cites_in(markdown) - known)
        if unknown:
            return {
                'accepted': False,
                'error': 'These citations were never returned by a reader or by your own read. Drop them or read_chat them first.',
                'unknown_cites': unknown[:20],
            }
        return None

    def execute(self, name, args):
        result = self._dispatch(name, args)
        self.observe(name, result)
        return result

    def _dispatch(self, name, args):
        args = args if isinstance(args, dict) else {}
        if name == 'list_chats':
            return self.store.list_chats(
                since=args.get('since', self.default_since),
                until=args.get('until', self.default_until),
                limit=args.get('limit', 50),
                offset=args.get('offset', 0),
            )
        if name == 'search_chats':
            return self.store.search_chats(
                query=args.get('query', ''),
                role=args.get('role', 'both'),
                since=args.get('since', self.default_since),
                until=args.get('until', self.default_until),
                limit=args.get('limit', 30),
                max_per_chat=args.get('max_per_chat', 2),
                offset=args.get('offset', 0),
            )
        if name == 'chat_outline':
            return self.store.chat_outline(chat_id=args.get('chat_id', ''))
        if name == 'read_chat':
            return self.store.read_chat(
                chat_id=args.get('chat_id', ''),
                role=args.get('role', 'both'),
                start=args.get('start', 1),
                end=args.get('end', 30),
                max_chars=args.get('max_chars', 12000),
            )
        if name == 'chat_stats':
            return self.store.chat_stats(
                since=args.get('since', self.default_since),
                until=args.get('until', self.default_until),
                phrases=args.get('phrases'),
            )
        if name == 'gap_stats':
            return self.store.gap_stats(
                since=args.get('since', self.default_since),
                until=args.get('until', self.default_until),
            )
        if name == 'save_note':
            key = str(args.get('key') or 'note')
            self.notes[key] = str(args.get('content') or '')
            return {'saved': key, 'total_notes': len(self.notes)}
        if name == 'read_notes':
            return {'notes': self.notes}
        if name == 'spawn_subagents':
            if not self.subagent_runner:
                return {'error': 'subagents are not enabled for this agent'}
            return self.subagent_runner(args.get('tasks') or [])
        if name in ('final_answer', 'submit_findings'):
            return {'accepted': True}
        return {'error': f'unknown tool: {name}'}
