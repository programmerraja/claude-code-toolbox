---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 30
max_subagents: 8
max_parallel: 3
---
# Context
Reviewing my Cursor chats in this workspace to find genuinely non-obvious engineering problems I investigated or solved that could become high-value engineering blog posts.

# Question
Readers have already opened a slice of chats. Judge only that slice. The coverage line says how many chats remain for a later run.

Score each opened chat from 1 to 5 on engineering blog depth.
Immediately reject (score 1–2): prompt copy-paste typos, missing null/empty-string checks, routine CRUD/config edits, simple refactors, or anything already on the ignore list below (including renamed versions of the same bug).

For a chat scored 4–5, read both the investigation and the resolution with `read_chat`. Read the end of the chat, where the root cause and the fix usually are.

Only include a problem if it meets all of these:
  1. Non-obvious root cause (or the first hypothesis was wrong)
  2. Concrete debugging evidence in the chat (not guessed)
  3. The lesson generalizes beyond this codebase and would genuinely teach another engineer something new
- **Quality over count:** Return 0 to 3 strong posts. If nothing truly clears the bar, say "No strong blog candidates found" and briefly explain why — do NOT dress up trivial bugs with clickbait titles.

## Already suggested / covered — IGNORE these (and any renamed version of them)
1. The "Silent Failure" Loop / "Blind Retry" Trap: LLM Validation vs. Observability
2. The "State-Blind" Judge: Evaluating Voice Transcripts
3. Simulating Infrastructure via Text: The ASR Proxy
4. From Happy Paths to Decision Trees: Robust LLM Testing
5. The "Infinite Loop" of LLM Validation Failures
6. The "JSON-in-JSON" Parsing Nightmare
7. Stale Failures & The Fallback Trap
8. Hardcoded `result: FAIL` copy-paste prompt typo
9. Empty-string / optional-field validation error in `normalizeCallData`

# Output
For each qualifying candidate (0–3 max), provide:
- Working title & 1-sentence hook (plain, technical — no clickbait)
- Problem, wrong turns, root cause, and fix (with `chat_id#msg_num` citations from both start and resolution)
- Why another engineer would care
- 2–3 questions for me to answer before drafting (e.g., metrics, trade-offs)
- Anything company-specific that should be generalized before publishing
- At the end, include a short "Coverage" note: how many chats this run opened, how many were rejected, and how many remain unread.
