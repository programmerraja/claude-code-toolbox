"""Core agent loop for both the main analyst and parallel subagents."""
import concurrent.futures as cf
import json
import sys
import threading
import time

from openai import BadRequestError

from tools import ToolRuntime, get_tool_schemas

_PRINT_LOCK = threading.Lock()


def _log(agent_id, msg):
    with _PRINT_LOCK:
        print(f'[{agent_id}] {msg}', file=sys.stderr, flush=True)


def _est_tokens(messages):
    return sum(len(json.dumps(m, ensure_ascii=False, default=str)) for m in messages) // 3


def _trim_messages(messages, max_input_tokens, aggressive=False):
    """Shrink old tool results (and if needed, oldest turns) so messages fit within max_input_tokens."""
    if not aggressive and _est_tokens(messages) <= max_input_tokens:
        return messages, False

    trimmed = [dict(m) for m in messages]
    changed = False
    keep_recent = 2 if aggressive else 4
    cutoff = max(2, len(trimmed) - keep_recent)
    max_tool_chars = 300 if aggressive else 1200

    # Pass 1: compact old tool results
    for i in range(2, cutoff):
        m = trimmed[i]
        if m.get('role') == 'tool' and isinstance(m.get('content'), str) and len(m['content']) > max_tool_chars:
            m['content'] = m['content'][:max_tool_chars] + '\n... [earlier tool output compacted to fit context window]'
            changed = True

    if _est_tokens(trimmed) <= max_input_tokens:
        return trimmed, changed

    # Pass 2: drop oldest non-system/initial-user turn groups until under budget
    while len(trimmed) > 4 and _est_tokens(trimmed) > max_input_tokens:
        # Remove index 2 and any immediately following tool responses belonging to it
        trimmed.pop(2)
        while len(trimmed) > 3 and trimmed[2].get('role') == 'tool':
            trimmed.pop(2)
        changed = True

    return trimmed, changed
from dotenv import load_dotenv

load_dotenv()


def _response_to_dict(resp):
    if hasattr(resp, 'model_dump'):
        return resp.model_dump()
    return json.loads(resp.json()) if hasattr(resp, 'json') else {'raw': str(resp)}


def _message_to_dict(msg):
    d = {'role': msg.role}
    if msg.content is not None:
        d['content'] = msg.content
    if getattr(msg, 'tool_calls', None):
        d['tool_calls'] = [
            {
                'id': tc.id,
                'type': tc.type,
                'function': {
                    'name': tc.function.name,
                    'arguments': tc.function.arguments,
                },
            }
            for tc in msg.tool_calls
        ]
    return d


def run_agent(
    *,
    client,
    model,
    system_prompt,
    user_prompt,
    store,
    logger,
    agent_id='main',
    parent_id=None,
    is_subagent=False,
    mode=None,
    max_steps=25,
    default_since=None,
    default_until=None,
    max_context_tokens=32768,
    evidence=None,
    assigned_chat_ids=None,
):
    """Run the tool-calling loop until final_answer / submit_findings or step budget exhaustion."""
    if mode is None:
        mode = 'reader' if is_subagent else 'synthesizer'
    finish_tool = 'submit_findings' if mode == 'reader' else 'final_answer'
    tool_schemas = get_tool_schemas(mode=mode)

    runtime = ToolRuntime(
        store=store,
        default_since=default_since,
        default_until=default_until,
        assigned_chat_ids=assigned_chat_ids,
        evidence=evidence,
    )

    messages = [
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': user_prompt},
    ]

    final_result = None
    status = 'max_steps'
    step = 0

    for step in range(1, max_steps + 2):
        forced_final = step > max_steps
        if forced_final:
            messages.append({
                'role': 'user',
                'content': f'Step budget reached. Call `{finish_tool}` now with your best answer based on what you have.',
            })

        max_input_tokens = max(4096, int(max_context_tokens) - 4096)
        messages, trimmed = _trim_messages(messages, max_input_tokens)
        if trimmed:
            _log(agent_id, f'step {step}: compacted old tool outputs to stay within {max_context_tokens} tok context')

        req_kwargs = {
            'model': model,
            'messages': messages,
            'tools': tool_schemas,
            'tool_choice': {'type': 'function', 'function': {'name': finish_tool}} if forced_final else 'auto',
        }
        logger.log_event('llm_request', agent_id, parent_id, step, {
            'model': model,
            'forced_final': forced_final,
            'messages': messages,
        })

        _log(agent_id, f'step {step}/{max_steps}: calling {model} ({len(messages)} msgs){" [forced final]" if forced_final else ""}...')
        t0 = time.monotonic()
        try:
            resp = client.chat.completions.create(**req_kwargs)
        except BadRequestError as exc:
            if 'context length' not in str(exc).lower() and 'input_tokens' not in str(exc).lower():
                raise
            _log(agent_id, f'step {step}: context limit hit, aggressively compacting and retrying...')
            messages, _ = _trim_messages(messages, max_input_tokens // 2, aggressive=True)
            req_kwargs['messages'] = messages
            resp = client.chat.completions.create(**req_kwargs)
        latency_ms = int((time.monotonic() - t0) * 1000)

        usage = getattr(resp, 'usage', None)
        tok_str = ''
        if usage:
            pt = getattr(usage, 'prompt_tokens', 0) or 0
            ct = getattr(usage, 'completion_tokens', 0) or 0
            logger.record_usage(pt, ct)
            tok_str = f' · {pt} in / {ct} out tok'

        logger.log_event('llm_response', agent_id, parent_id, step, {
            'latency_ms': latency_ms,
            'response': _response_to_dict(resp),
        })

        msg = resp.choices[0].message
        messages.append(_message_to_dict(msg))

        tool_calls = getattr(msg, 'tool_calls', None) or []
        _log(agent_id, f'step {step}: {latency_ms}ms{tok_str} · {len(tool_calls)} tool call(s)')
        if not tool_calls:
            if msg.content:
                final_result = {'summary': msg.content, 'findings': []} if is_subagent else msg.content
                status = 'completed_text'
                break
            if forced_final:
                break
            continue

        done = False
        for tc in tool_calls:
            fn_name = tc.function.name
            raw_args = tc.function.arguments or '{}'
            try:
                args = json.loads(raw_args)
            except ValueError:
                args = {'_raw_arguments': raw_args}

            preview = json.dumps(args, ensure_ascii=False, default=str)
            if len(preview) > 100:
                preview = preview[:100] + '...'
            _log(agent_id, f'  -> {fn_name}({preview})')

            logger.log_event('tool_call', agent_id, parent_id, step, {
                'tool_call_id': tc.id,
                'name': fn_name,
                'arguments': args,
            })

            if fn_name == finish_tool:
                rejection = runtime.reject_submit(args) if mode == 'reader' else runtime.reject_final(str(args.get('markdown') or ''))
                if rejection:
                    result_obj = rejection
                    _log(agent_id, f'  rejected {fn_name}: {rejection["error"]}')
                else:
                    final_result = args if mode == 'reader' else str(args.get('markdown') or '')
                    result_obj = {'accepted': True}
                    done = True
                    status = 'completed'
            else:
                result_obj = runtime.execute(fn_name, args)

            logger.log_event('tool_result', agent_id, parent_id, step, {
                'tool_call_id': tc.id,
                'name': fn_name,
                'result': result_obj,
            })

            messages.append({
                'role': 'tool',
                'tool_call_id': tc.id,
                'content': json.dumps(result_obj, ensure_ascii=False, default=str),
            })

        if done:
            break

        # Budget reminder when running low
        steps_left = max_steps - step
        if steps_left in (5, 2):
            messages.append({
                'role': 'user',
                'content': f'[Budget notice: {steps_left} steps remaining before forced `{finish_tool}`.]',
            })

    logger.save_agent_history(agent_id, messages)
    return {'status': status, 'steps': step, 'result': final_result}


CHATS_PER_READER = 6

READER_ASSIGNMENT = """## How to read
These chat ids are the whole assignment. The harness chose them. Do not try to search, and do not ask for different chats.
Examples in the question are examples of the judgment to make. They are not a word list to look up.
1. Call chat_outline on every assigned chat id before you submit. A submit that skips one is rejected.
2. Call read_chat when an outline shows a pushback, a constraint, or anything that answers the question. Read the messages around that moment, not only the start of the chat.
3. Every citation must be a chat_id#msg_num that appeared in a tool result you received. Anything else is rejected.
4. If a chat does not answer the question, leave it out. An empty findings list is a valid result.
"""


def spread_ids(ids, n):
    """Take n chats spread across the list so one wave is not only the newest."""
    ids = list(ids)
    if len(ids) <= n:
        return ids
    picked = []
    seen = set()
    for i in range(n):
        idx = min(len(ids) - 1, int(i * len(ids) / n))
        while idx in seen and idx + 1 < len(ids):
            idx += 1
        if idx in seen:
            continue
        seen.add(idx)
        picked.append(ids[idx])
    return picked


def plan_batches(chat_ids, max_subagents, per_reader=CHATS_PER_READER):
    ids = list(chat_ids)
    if not ids:
        return []
    cap = max(1, int(max_subagents)) * per_reader
    wave = spread_ids(ids, min(len(ids), cap))
    n = min(int(max_subagents), len(wave), max(1, (len(wave) + per_reader - 1) // per_reader))
    groups = [[] for _ in range(n)]
    for i, cid in enumerate(wave):
        groups[i % n].append(cid)
    return [g for g in groups if g]


def format_reader_results(results):
    blocks = []
    for r in results:
        head = f"### {r.get('subagent_id')} ({r.get('status')}, {len(r.get('chat_ids') or [])} chats)"
        if r.get('status') == 'completed':
            body = json.dumps(r.get('result'), ensure_ascii=False, indent=2, default=str)
        else:
            body = str(r.get('error') or r.get('result') or 'no findings')
        blocks.append(head + '\n' + body)
    return '\n\n'.join(blocks)


def run_readers(
    *,
    client,
    model,
    store,
    logger,
    chat_ids,
    question,
    subagent_prompt,
    max_subagents,
    max_parallel,
    subagent_max_steps,
    evidence,
    default_since=None,
    default_until=None,
    max_context_tokens=32768,
):
    """Open a spread of chats with readers. The model does not choose the chats or the task."""
    batches = plan_batches(chat_ids, max_subagents)
    if not batches:
        return []

    def _one(batch):
        sub_id = logger.next_subagent_id()
        ids = [str(c) for c in batch]
        _log(sub_id, f'start ({len(ids)} chats): read assignment')
        logger.log_event('subagent_start', sub_id, 'main', 0, {
            'task': 'read assignment',
            'chat_ids': ids,
        })
        sub_user = f"{question}\n\n{READER_ASSIGNMENT}\n## Assigned Chat IDs\n{json.dumps(ids)}\n"
        steps = max(int(subagent_max_steps), len(ids) + 8)
        try:
            res = run_agent(
                client=client,
                model=model,
                system_prompt=subagent_prompt,
                user_prompt=sub_user,
                store=store,
                logger=logger,
                agent_id=sub_id,
                parent_id='main',
                mode='reader',
                max_steps=steps,
                default_since=default_since,
                default_until=default_until,
                max_context_tokens=max_context_tokens,
                evidence=evidence,
                assigned_chat_ids=ids,
            )
            _log(sub_id, f"done ({res['status']} in {res['steps']} steps)")
            logger.log_event('subagent_end', sub_id, 'main', res['steps'], {'status': res['status']})
            return {
                'subagent_id': sub_id,
                'status': res['status'],
                'result': res['result'],
                'chat_ids': ids,
            }
        except Exception as exc:
            _log(sub_id, f'ERROR: {exc}')
            logger.log_event('error', sub_id, 'main', 0, {'error': str(exc)})
            return {'subagent_id': sub_id, 'status': 'error', 'error': str(exc), 'chat_ids': ids}

    workers = max(1, min(int(max_parallel), len(batches)))
    results = []
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_one, batch) for batch in batches]
        for fut in futs:
            results.append(fut.result())
    return results
