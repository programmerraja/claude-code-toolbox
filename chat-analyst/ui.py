#!/usr/bin/env python3
"""Simple web UI to inspect chat-analyst runs (output.md, summary.json, prompt.md, events.jsonl).

Usage:
  python3 chat-analyst/ui.py                  # http://127.0.0.1:8787
  python3 chat-analyst/ui.py --port 9000
"""
import argparse
import http.server
import json
import os
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RUNS_DIR = os.path.join(SCRIPT_DIR, 'runs')

HTML = r"""<!doctype html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>chat-analyst runs</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css" />
  <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
  <style>
    body { padding: 1rem 1.5rem; }
    .layout { display: grid; grid-template-columns: 280px 1fr; gap: 1.5rem; align-items: start; }
    .run-item { display: block; width: 100%; text-align: left; margin-bottom: .4rem; padding: .5rem .7rem; font-size: .85rem; }
    .run-item.active { outline: 2px solid var(--pico-primary); }
    pre { max-height: 420px; overflow: auto; font-size: .8rem; padding: .75rem; }
    .tabs { display: flex; gap: .5rem; margin-bottom: 1rem; flex-wrap: wrap; }
    .filters { display: flex; gap: .5rem; margin-bottom: .75rem; flex-wrap: wrap; }
    .filters select { width: auto; margin-bottom: 0; padding: .35rem .6rem; font-size: .85rem; }
    .badge { display: inline-block; padding: .1rem .45rem; border-radius: 4px; font-size: .75rem; background: var(--pico-muted-border-color); margin-right: .4rem; }
    details { margin-bottom: .45rem; border: 1px solid var(--pico-muted-border-color); border-radius: 6px; padding: .4rem .7rem; }
    details summary { font-size: .88rem; cursor: pointer; }
    .meta-grid { display: flex; gap: 1.5rem; flex-wrap: wrap; margin-bottom: 1rem; font-size: .9rem; }
  </style>
</head>
<body>
  <header style="display:flex;justify-content:space-between;align-items:center;margin-bottom:1rem;">
    <h3 style="margin:0;">chat-analyst</h3>
    <button class="outline secondary" style="width:auto;margin:0;padding:.35rem .8rem;" onclick="loadRuns()">Refresh</button>
  </header>

  <div class="layout">
    <aside>
      <strong>Runs</strong>
      <div id="runsList" style="margin-top:.5rem;">Loading...</div>
    </aside>

    <main id="detail">
      <p>Select a run on the left.</p>
    </main>
  </div>

<script>
let currentRun = null;
let currentData = null;
let activeTab = 'output';

async function loadRuns() {
  const res = await fetch('/api/runs');
  const runs = await res.json();
  const el = document.getElementById('runsList');
  if (!runs.length) { el.innerHTML = '<small>No runs yet.</small>'; return; }
  el.innerHTML = runs.map(r => `
    <button class="outline secondary run-item ${currentRun === r.name ? 'active' : ''}" onclick="selectRun('${r.name}')">
      <div><strong>${r.name}</strong></div>
      <small>${r.status || 'running'} · ${r.events} events${r.total_tokens ? ' · ' + r.total_tokens + ' tok' : ''}</small>
    </button>
  `).join('');
  if (!currentRun && runs.length) selectRun(runs[0].name);
}

async function selectRun(name) {
  currentRun = name;
  document.querySelectorAll('.run-item').forEach(b => b.classList.toggle('active', b.textContent.includes(name)));
  const res = await fetch('/api/runs/' + encodeURIComponent(name));
  currentData = await res.json();
  renderDetail();
}

function setTab(tab) { activeTab = tab; renderDetail(); }

function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function renderDetail() {
  if (!currentData) return;
  const s = currentData.summary || {};
  const agents = [...new Set((currentData.events || []).map(e => e.agent_id))];
  const types = [...new Set((currentData.events || []).map(e => e.event))];

  let body = '';
  if (activeTab === 'output') {
    body = currentData.output
      ? `<article>${window.marked ? marked.parse(currentData.output) : '<pre>' + esc(currentData.output) + '</pre>'}</article>`
      : '<p><em>No output.md yet (run may still be in progress or failed).</em></p>';
  } else if (activeTab === 'events') {
    body = `
      <div class="filters">
        <select id="fAgent" onchange="renderEvents()">
          <option value="">All agents (${agents.length})</option>
          ${agents.map(a => `<option value="${esc(a)}">${esc(a)}</option>`).join('')}
        </select>
        <select id="fType" onchange="renderEvents()">
          <option value="">All events (${currentData.events.length})</option>
          ${types.map(t => `<option value="${esc(t)}">${esc(t)}</option>`).join('')}
        </select>
      </div>
      <div id="eventsBox"></div>
    `;
  } else if (activeTab === 'prompt') {
    body = `<pre>${esc(currentData.prompt || '')}</pre>`;
  } else if (activeTab === 'summary') {
    body = `<pre>${esc(JSON.stringify(s, null, 2))}</pre>`;
  }

  document.getElementById('detail').innerHTML = `
    <h4 style="margin-bottom:.4rem;">${esc(currentData.name)}</h4>
    <div class="meta-grid">
      <span><strong>Status:</strong> ${esc(s.status || 'in progress')}</span>
      <span><strong>Model:</strong> ${esc((s.config || {}).model || '-')}</span>
      <span><strong>LLM calls:</strong> ${s.llm_calls ?? '-'}</span>
      <span><strong>Tokens:</strong> ${s.total_tokens ?? '-'}</span>
      <span><strong>Subagents:</strong> ${s.subagents_spawned ?? '-'}</span>
    </div>
    <div class="tabs">
      ${['output','events','prompt','summary'].map(t =>
        `<button class="${activeTab===t ? '' : 'outline secondary'}" style="width:auto;padding:.35rem .8rem;" onclick="setTab('${t}')">${t}</button>`
      ).join('')}
    </div>
    ${body}
  `;
  if (activeTab === 'events') renderEvents();
}

function eventPreview(e) {
  const d = e.data || {};
  if (e.event === 'tool_call') return `${d.name}(${JSON.stringify(d.arguments || {}).slice(0, 100)})`;
  if (e.event === 'tool_result') return `${d.name} -> ${JSON.stringify(d.result || {}).slice(0, 100)}`;
  if (e.event === 'llm_request') return `${d.model} · ${(d.messages || []).length} msgs${d.forced_final ? ' (forced final)' : ''}`;
  if (e.event === 'llm_response') return `${d.latency_ms}ms`;
  if (e.event === 'subagent_start') return `${(d.chat_ids || []).length} chats · ${(d.task || '').slice(0, 90)}`;
  if (e.event === 'error') return d.error || '';
  return '';
}

function renderEvents() {
  const fa = document.getElementById('fAgent')?.value || '';
  const ft = document.getElementById('fType')?.value || '';
  const list = (currentData.events || []).filter(e => (!fa || e.agent_id === fa) && (!ft || e.event === ft));
  document.getElementById('eventsBox').innerHTML = list.map((e, i) => `
    <details>
      <summary>
        <span class="badge">${esc(e.agent_id)}</span>
        <span class="badge">step ${e.step}</span>
        <strong>${esc(e.event)}</strong>
        <small style="margin-left:.4rem;color:var(--pico-muted-color);">${esc(eventPreview(e))}</small>
      </summary>
      <pre>${esc(JSON.stringify(e, null, 2))}</pre>
    </details>
  `).join('') || '<p>No matching events.</p>';
}

loadRuns();
</script>
</body>
</html>
"""


def read_file(path):
    if not os.path.isfile(path):
        return None
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        return fh.read()


def read_json(path):
    txt = read_file(path)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except ValueError:
        return None


def read_jsonl(path):
    txt = read_file(path)
    if not txt:
        return []
    out = []
    for line in txt.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def make_handler(runs_dir):
    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, code, content_type, body):
            data = body.encode('utf-8') if isinstance(body, str) else body
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt, *args):
            pass  # keep terminal clean

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path == '/' or path == '/index.html':
                return self._send(200, 'text/html; charset=utf-8', HTML)

            if path == '/api/runs':
                runs = []
                if os.path.isdir(runs_dir):
                    for name in sorted(os.listdir(runs_dir), reverse=True):
                        rdir = os.path.join(runs_dir, name)
                        if not os.path.isdir(rdir):
                            continue
                        summary = read_json(os.path.join(rdir, 'summary.json')) or {}
                        ev_path = os.path.join(rdir, 'events.jsonl')
                        ev_count = sum(1 for _ in open(ev_path, 'r', encoding='utf-8', errors='replace')) if os.path.isfile(ev_path) else 0
                        runs.append({
                            'name': name,
                            'status': summary.get('status'),
                            'total_tokens': summary.get('total_tokens'),
                            'events': ev_count,
                        })
                return self._send(200, 'application/json', json.dumps(runs))

            if path.startswith('/api/runs/'):
                name = urllib.parse.unquote(path[len('/api/runs/'):]).strip('/')
                if '/' in name or '..' in name:
                    return self._send(400, 'application/json', '{"error":"invalid run name"}')
                rdir = os.path.join(runs_dir, name)
                if not os.path.isdir(rdir):
                    return self._send(404, 'application/json', '{"error":"not found"}')
                payload = {
                    'name': name,
                    'summary': read_json(os.path.join(rdir, 'summary.json')),
                    'prompt': read_file(os.path.join(rdir, 'prompt.md')),
                    'output': read_file(os.path.join(rdir, 'output.md')),
                    'events': read_jsonl(os.path.join(rdir, 'events.jsonl')),
                }
                return self._send(200, 'application/json', json.dumps(payload, ensure_ascii=False))

            return self._send(404, 'text/plain', 'Not found')

    return Handler


def main():
    ap = argparse.ArgumentParser(description='Simple web UI for chat-analyst runs.')
    ap.add_argument('--runs-dir', default=DEFAULT_RUNS_DIR, help='Path to runs directory')
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=8787)
    args = ap.parse_args()

    srv = http.server.ThreadingHTTPServer((args.host, args.port), make_handler(args.runs_dir))
    print(f'chat-analyst UI: http://{args.host}:{args.port} (reading {args.runs_dir})')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')


if __name__ == '__main__':
    main()
