# Chat-analyst: future ideas

Status: parked. Nothing here is implemented except where marked **done**.

Source: multi-agent patterns reviewed on 2026-12-12, plus what the 48-chat memory run showed.

## Patterns reviewed

| # | Pattern | Verdict | Where it fits here |
|---|---------|---------|--------------------|
| 1 | Separate builder and verifier | **Adopt** (partly done) | Synthesizer citations are checked against what readers returned. A deterministic quote check is still missing (see Next step). |
| 2 | Parallel lanes | Conditional | Good for read-only work like the readers. For code, split only with separate git worktrees and an agreed interface first. |
| 3 | Best of N with automated evals | Conditional | Only when there is a deterministic check (tests). Without one, N times the cost and choosing by feel. |
| 4 | Council of models | Skip for daily work | Voting picks the most fluent answer, not the best one. A second model as a critic on a design doc is fine. Sources not verified. |
| 5 | Team of specialist reviewers | Conditional | Works with narrow checklists (security, injection, secrets in logs). Vague "UX reviewer" produces filler. Existing security-review and bugbot reviewers cover this. |
| 6 | Pass instructions verbatim | **Adopt** (done in the harness) | Readers receive the full question text. Also applies to delegated tasks: pass the user's constraint list verbatim. |
| 7 | Super team agent loop | Later, if ever | Stages compound latency, cost, and failure modes. Start with 1 and 6, add 5 after a real miss, add 3 only for tasks with tests. |

## What the 48-chat memory run showed

- Six memory rules came out, each with quotes and citations. Examples: ask before assuming, keep explanations short, change only the smallest surface.
- The citation check rejected the first `final_answer` four times for citing text no reader returned, then accepted the second attempt. The gate works.
- Readers mostly called `read_chat` with `start=1`, so they saw only the first ~30 messages. Corrections that happen later in a chat can be missed.
- One reader returned no findings from six chats. That is a valid result, but it means the slice was thin.
- 83 of 131 chats remain unread. The report says so.
- Quotes were not checked against the transcript text. A paraphrase could still pass the citation check because the citation itself is real.

## Next step (recommended)

**Deterministic quote check (pattern 1, no extra LLM call).** After the report is written, for each quoted string next to a `chat_id#msg_num`:

1. Load that message.
2. Check that the quoted text appears in it, after normalizing whitespace and case.
3. If not, reject the report with the failing quotes listed, and let the synthesizer fix or drop them.

This directly targets the most likely silent failure (misquotes), costs no extra model calls, and fits the existing rejection loop in `tools.py`.

Second choice: have readers read later message ranges, not just `start=1`, so late corrections are seen.

## Not planned now

- Council of models for routine analysis.
- Best of N for analysis questions. There is no test oracle for "good memory rules."
- A full super loop.
