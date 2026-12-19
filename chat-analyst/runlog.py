"""Thread-safe JSON logging for agent runs, LLM calls, tool calls, and subagents."""
import datetime as dt
import json
import os
import threading


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


class RunLogger:
    """Writes events.jsonl as events occur, plus per-agent message histories and summary.json."""

    def __init__(self, run_dir):
        self.run_dir = run_dir
        self.agents_dir = os.path.join(run_dir, 'agents')
        os.makedirs(self.agents_dir, exist_ok=True)
        self.events_path = os.path.join(run_dir, 'events.jsonl')
        self._lock = threading.Lock()
        self._sub_counter = 0
        self._llm_calls = 0
        self._prompt_tokens = 0
        self._completion_tokens = 0
        self._started_at = utc_now()

    def next_subagent_id(self):
        with self._lock:
            self._sub_counter += 1
            return f'sub-{self._sub_counter}'

    def log_event(self, event_type, agent_id, parent_id, step, payload):
        record = {
            'ts': utc_now(),
            'event': event_type,
            'agent_id': agent_id,
            'parent_id': parent_id,
            'step': step,
            'data': payload,
        }
        line = json.dumps(record, ensure_ascii=False, default=str)
        with self._lock:
            with open(self.events_path, 'a', encoding='utf-8') as fh:
                fh.write(line + '\n')

    def record_usage(self, prompt_tokens, completion_tokens):
        with self._lock:
            self._llm_calls += 1
            self._prompt_tokens += int(prompt_tokens or 0)
            self._completion_tokens += int(completion_tokens or 0)

    def save_agent_history(self, agent_id, messages):
        path = os.path.join(self.agents_dir, f'{agent_id}.json')
        with self._lock:
            with open(path, 'w', encoding='utf-8') as fh:
                json.dump(messages, fh, indent=2, ensure_ascii=False, default=str)

    def save_prompt_copy(self, raw_prompt_text):
        path = os.path.join(self.run_dir, 'prompt.md')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(raw_prompt_text)

    def save_output(self, markdown):
        path = os.path.join(self.run_dir, 'output.md')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(markdown)
        return path

    def save_summary(self, config, status, extra=None):
        summary = {
            'started_at': self._started_at,
            'ended_at': utc_now(),
            'status': status,
            'config': config,
            'llm_calls': self._llm_calls,
            'prompt_tokens': self._prompt_tokens,
            'completion_tokens': self._completion_tokens,
            'total_tokens': self._prompt_tokens + self._completion_tokens,
            'subagents_spawned': self._sub_counter,
        }
        if extra:
            summary.update(extra)
        path = os.path.join(self.run_dir, 'summary.json')
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(summary, fh, indent=2, ensure_ascii=False, default=str)
        return summary
