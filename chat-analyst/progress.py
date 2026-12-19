"""Which chats a question has already read, so the next run opens different ones."""
import json
import os
import re

from runlog import utc_now


def workspace_key(transcripts_dir):
    parent = os.path.basename(os.path.dirname(os.path.abspath(transcripts_dir)))
    return re.sub(r'[^A-Za-z0-9_.-]+', '-', parent)[:120] or 'workspace'


def progress_path(progress_dir, question_name, transcripts_dir):
    safe_q = re.sub(r'[^A-Za-z0-9_-]+', '-', question_name).strip('-') or 'question'
    return os.path.join(progress_dir, f'{workspace_key(transcripts_dir)}--{safe_q}.json')


def load_read_ids(path):
    if not path or not os.path.isfile(path):
        return set()
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return set()
    return {str(c) for c in (data.get('read_chat_ids') or [])}


def save_read_ids(path, read_ids, question_name, transcripts_dir):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        'question': question_name,
        'workspace': workspace_key(transcripts_dir),
        'updated': utc_now(),
        'read_chat_ids': sorted(read_ids),
    }
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(payload, fh, indent=2)
        fh.write('\n')
