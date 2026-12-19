#!/usr/bin/env python3
"""CLI entry point for chat-analyst: run an LLM analysis over one Cursor workspace's chats.

Usage:
  export OPENAI_BASE_URL="https://..."
  export OPENAI_API_KEY="..."
  python3 chat-analyst/analyst.py
  python3 chat-analyst/analyst.py chat-analyst/questions/memory.md
"""
import argparse
import datetime as dt
import glob
import os
import re
import sys

from openai import OpenAI

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
QUESTIONS_DIR = os.path.join(SCRIPT_DIR, 'questions')
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from agent import format_reader_results, plan_batches, run_agent, run_readers
from progress import load_read_ids, progress_path, save_read_ids
from runlog import RunLogger
from store import WorkspaceStore, list_workspaces
from tools import Evidence


def pick_workspace(default_workspace=None):
    """Interactive numbered picker for Cursor workspaces."""
    workspaces = list_workspaces()
    if not workspaces:
        return default_workspace
    print('\nAvailable Cursor workspaces (newest first):', file=sys.stderr)
    for i, w in enumerate(workspaces[:25], 1):
        print(f"  {i:2d}. {w['slug']}  ({w['chat_count']} chats, last {w['last_date']})", file=sys.stderr)
    if len(workspaces) > 25:
        print(f"  ... and {len(workspaces) - 25} more (type a filter or path)", file=sys.stderr)

    hint = f' [Enter for default: {default_workspace}]' if default_workspace else ''
    while True:
        try:
            choice = input(f'Select workspace number or path{hint}: ').strip()
        except EOFError:
            return default_workspace
        if not choice and default_workspace:
            return default_workspace
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(workspaces):
                return workspaces[idx]['transcripts_dir']
        if os.path.exists(os.path.expanduser(choice)):
            return choice
        # Substring filter match
        matches = [w for w in workspaces if choice.lower() in w['slug'].lower()]
        if len(matches) == 1:
            return matches[0]['transcripts_dir']
        if matches:
            print('Multiple matches:', file=sys.stderr)
            for i, w in enumerate(matches[:15], 1):
                print(f"  {i:2d}. {w['slug']} ({w['chat_count']} chats)", file=sys.stderr)
            workspaces = matches
            continue
        print('Invalid selection, try a number, substring, or path.', file=sys.stderr)


def _question_blurb(path):
    """First line of the Question section, shortened for the picker."""
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            text = fh.read()
    except OSError:
        return ''
    m = re.match(r'^---\s*\n.*?\n---\s*\n?', text, re.S)
    body = text[m.end():] if m else text
    found = re.search(r'^# Question\s*\n+(.+)', body, re.M)
    line = re.sub(r'^\d+\.\s*', '', (found.group(1) if found else '').strip())
    if len(line) > 88:
        line = line[:85].rsplit(' ', 1)[0].rstrip('.,;:') + '...'
    return line


def list_questions():
    paths = sorted(glob.glob(os.path.join(QUESTIONS_DIR, '*.md')))
    return [
        {
            'path': path,
            'name': os.path.splitext(os.path.basename(path))[0],
            'blurb': _question_blurb(path),
        }
        for path in paths
    ]


def pick_question():
    """Interactive numbered picker for question files in questions/."""
    questions = list_questions()
    if not questions:
        return None
    print('\nQuestions:', file=sys.stderr)
    for i, q in enumerate(questions, 1):
        suffix = f"  — {q['blurb']}" if q['blurb'] else ''
        print(f"  {i:2d}. {q['name']}{suffix}", file=sys.stderr)
    while True:
        try:
            choice = input('Select question number or name: ').strip()
        except EOFError:
            return None
        if not choice:
            print('Pick a number or a name.', file=sys.stderr)
            continue
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(questions):
                return questions[idx]['path']
        expanded = os.path.expanduser(choice)
        if os.path.isfile(expanded):
            return expanded
        matches = [q for q in questions if choice.lower() in q['name'].lower()]
        if len(matches) == 1:
            return matches[0]['path']
        if matches:
            print('Multiple matches:', file=sys.stderr)
            for i, q in enumerate(matches, 1):
                print(f"  {i:2d}. {q['name']}", file=sys.stderr)
            questions = matches
            continue
        print('Invalid selection, try a number, a name, or a path.', file=sys.stderr)


def parse_prompt_file(path):
    """Parse a markdown file with optional --- key: value --- frontmatter."""
    with open(path, 'r', encoding='utf-8') as fh:
        raw = fh.read()
    meta = {}
    body = raw
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n?(.*)$', raw, re.S)
    if m:
        header, body = m.group(1), m.group(2)
        for line in header.splitlines():
            line = line.strip()
            if not line or line.startswith('#') or ':' not in line:
                continue
            k, v = line.split(':', 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, body.strip(), raw


def read_text(path):
    with open(path, 'r', encoding='utf-8') as fh:
        return fh.read().strip()


def make_run_dir(runs_root, prompt_path):
    stem = re.sub(r'[^A-Za-z0-9_-]+', '-', os.path.splitext(os.path.basename(prompt_path))[0]).strip('-') or 'run'
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    run_dir = os.path.join(runs_root, f'{stamp}-{stem}')
    os.makedirs(run_dir, exist_ok=True)
    return run_dir


def main():
    ap = argparse.ArgumentParser(description='Analyze Cursor chats for one workspace using an OpenAI-compatible LLM.')
    ap.add_argument('prompt_file', nargs='?', help='Path to a question file. If omitted in a terminal, you pick one.')
    ap.add_argument('--workspace', help='Override workspace path from prompt frontmatter')
    ap.add_argument('--model', help='Override model name from prompt frontmatter')
    ap.add_argument('--base-url', default=os.environ.get('OPENAI_BASE_URL', ''), help='OpenAI-compatible base URL')
    ap.add_argument('--runs-dir', default=os.path.join(SCRIPT_DIR, 'runs'), help='Directory to store run logs & output')
    args = ap.parse_args()

    prompt_file = args.prompt_file
    if not prompt_file and sys.stdin.isatty():
        prompt_file = pick_question()
    if not prompt_file:
        ap.error('a question is required (pass a path, or run in a terminal to pick one)')
    print(f'Question: {os.path.basename(prompt_file)}', file=sys.stderr)

    meta, body, raw = parse_prompt_file(prompt_file)
    workspace = args.workspace
    if not workspace:
        if sys.stdin.isatty():
            workspace = pick_workspace(meta.get('workspace'))
        else:
            workspace = meta.get('workspace')
    model = args.model or meta.get('model') or "google/gemma-4-31B-it"
    if not workspace:
        ap.error('workspace is required (in prompt frontmatter or --workspace)')
    if not model:
        ap.error('model is required (in prompt frontmatter, --model, or OPENAI_MODEL)')

    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        print('Error: OPENAI_API_KEY environment variable is not set.', file=sys.stderr)
        sys.exit(1)

    since = meta.get('since') or None
    until = meta.get('until') or None
    max_steps = int(meta.get('max_steps', 25))
    max_subagents = int(meta.get('max_subagents', 8))
    max_parallel = int(meta.get('max_parallel', 3))
    subagent_max_steps = int(meta.get('subagent_max_steps', 12))

    store = WorkspaceStore(workspace)
    run_dir = make_run_dir(args.runs_dir, prompt_file)
    logger = RunLogger(run_dir)
    logger.save_prompt_copy(raw)

    system_prompt = read_text(os.path.join(SCRIPT_DIR, 'prompts', 'system.md'))
    subagent_prompt = read_text(os.path.join(SCRIPT_DIR, 'prompts', 'subagent.md'))

    client_kwargs = {'api_key': api_key}
    if args.base_url:
        client_kwargs['base_url'] = args.base_url
    client = OpenAI(**client_kwargs)

    config = {
        'workspace': workspace,
        'transcripts_dir': store.transcripts_dir,
        'model': model,
        'base_url': args.base_url or 'default',
        'since': since,
        'until': until,
        'max_steps': max_steps,
        'max_subagents': max_subagents,
        'max_parallel': max_parallel,
        'subagent_max_steps': subagent_max_steps,
    }

    print(f'Run dir: {run_dir}', file=sys.stderr)
    print(f'Workspace transcripts: {store.transcripts_dir}', file=sys.stderr)

    question_name = os.path.splitext(os.path.basename(prompt_file))[0]
    prog_path = progress_path(os.path.join(SCRIPT_DIR, 'progress'), question_name, store.transcripts_dir)
    window_ids = store.chat_ids(since, until)
    read_ids = load_read_ids(prog_path)
    unread = [cid for cid in window_ids if cid not in read_ids]
    if window_ids and not unread:
        print('Every chat in this window was already read. Starting a new pass.', file=sys.stderr)
        read_ids = set()
        unread = list(window_ids)

    batches = plan_batches(unread, max_subagents)
    planned = sum(len(b) for b in batches)
    print(
        f'Read wave: {planned} chats across {len(batches)} readers '
        f'({max(0, len(unread) - planned)} would remain unread).',
        file=sys.stderr,
    )

    evidence = Evidence()
    reader_results = run_readers(
        client=client,
        model=model,
        store=store,
        logger=logger,
        chat_ids=unread,
        question=body,
        subagent_prompt=subagent_prompt,
        max_subagents=max_subagents,
        max_parallel=max_parallel,
        subagent_max_steps=subagent_max_steps,
        evidence=evidence,
        default_since=since,
        default_until=until,
    )
    newly = []
    for reader in reader_results:
        if reader.get('status') == 'completed':
            newly.extend(reader.get('chat_ids') or [])
    read_ids.update(newly)
    save_read_ids(prog_path, read_ids, question_name, store.transcripts_dir)
    still_unread = sum(1 for cid in window_ids if cid not in read_ids)
    print(f'Readers finished. Marked {len(set(newly))} chats read. {still_unread} not yet read.', file=sys.stderr)

    findings = format_reader_results(reader_results) or 'No chats were opened.'
    synth_prompt = (
        f'{body}\n\n'
        f'## Coverage\n'
        f'This run opened {len(set(newly))} chats. {still_unread} chats in the window are still unread. '
        f'Write about this slice. Do not treat it as the whole workspace.\n\n'
        f'## Reader findings\n{findings}\n'
    )

    res = run_agent(
        client=client,
        model=model,
        system_prompt=system_prompt,
        user_prompt=synth_prompt,
        store=store,
        logger=logger,
        agent_id='main',
        parent_id=None,
        mode='synthesizer',
        max_steps=min(max_steps, 12),
        default_since=since,
        default_until=until,
        evidence=evidence,
    )

    cov = store.coverage(since, until)
    if since or until:
        window_txt = f"window {since or 'start'} to {until or 'now'}"
    else:
        window_txt = 'all chats (no date filter)'
    scope_line = (f"> **Scope:** {window_txt}. "
                  f"{cov['chats_in_window']} of {cov['chats_total']} chats, "
                  f"{cov['user_messages_in_window']} of {cov['user_messages_total']} of your messages. "
                  f"This run read {len(set(newly))} chats; {still_unread} are still unread.\n\n")

    output_md = res['result'] if isinstance(res['result'], str) else str(res['result'] or '')
    out_path = logger.save_output(scope_line + output_md)
    summary = logger.save_summary(config, res['status'], {
        'main_steps': res['steps'],
        'coverage': cov,
        'chats_read_this_run': len(set(newly)),
        'chats_still_unread': still_unread,
    })

    print(f"Done ({res['status']}). Output: {out_path}", file=sys.stderr)
    print(f"LLM calls: {summary['llm_calls']} | Tokens: {summary['total_tokens']} | Subagents: {summary['subagents_spawned']}", file=sys.stderr)


if __name__ == '__main__':
    main()
