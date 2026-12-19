---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 30
max_subagents: 8
max_parallel: 3
---
# Context
Reviewing my own Cursor chats in this workspace to build a standing memory of how I want work done. The memory is for a future agent that has not seen these chats. It should read like rules a senior engineer would keep for themselves: specific enough to change the next diff, and still true on an unrelated task.

Only my messages are evidence. Agent replies matter only as the behavior I was reacting to.

# What counts as a memory
A memory is a preference, constraint, or judgment that would change how the next unrelated task is done.

Keep it only if at least one of these is true:
- I corrected the agent for violating it, and the correction is not limited to that one file or bug.
- I stated it in two or more chats.
- I stated it once as a standing rule ("always", "never", "from now on", "I don't want").

Drop it if it is any of these:
- A fact about one task (a file path, a bug, a deadline, a library used once).
- A vague virtue ("clean code", "be careful", "senior quality") with no behavior attached.
- Something only the agent said, or something I agreed to once and never repeated or enforced.
- Politeness, thanks, or small talk.

# Quality bar
Write each memory as an instruction the agent can follow. Name the behavior to do and the behavior to avoid.

Bad: "User likes simple code."
Good: "Keep functions flat. Do not nest helper functions inside other functions. If a helper is needed, put it at module level."

Bad: "User is picky about style."
Good: "Do not add abstractions, wrappers, or extra files I did not ask for. Change the smallest surface that solves the task."

If two chats disagree, do not average them. Write the condition ("when the task is a throwaway script, skip tests; when I ask for a fix in an existing suite, update the tests").

# Question
Readers have already opened a slice of chats. Build memories only from those findings, and from messages you verify with `read_chat`. A pushback is stronger than a casual mention: look at what the agent had just done when I corrected it. If this slice is too small to call something a habit, say it appeared in this slice only.

Cover these areas. Skip an area if the chats do not support it.
1. **Code shape.** Structure, nesting, abstraction, file size, naming, comments, error handling.
2. **Scope.** What I refuse when the agent adds it (extra features, refactors, files, dependencies, tests, docs).
3. **Workflow.** Planning, verification, commits, when to ask versus when to proceed.
4. **Communication.** How long replies should be, what to lead with, what not to explain.
5. **Judgment.** Tradeoffs I keep making the same way (for example: readability over cleverness, stdlib over a new dependency, a direct fix over a framework).

For each candidate, the evidence should show what the agent did before I pushed back. Do not add a memory for a chat this run did not open.

# Output
Provide a concise markdown report with two lists.

## Memories
One block per memory, strongest first. At most 12. For each:

- **Rule:** one or two sentences an agent can follow on the next task.
- **Avoid:** the specific behavior I have rejected.
- **Evidence:** 1 to 3 short quotes with `chat_id#msg_num`. Say whether it was a correction, a repeat across chats, or a single standing statement.
- **Scope:** when it applies, and when it does not, if the chats show a boundary.

## Seen but not promoted
Short list of candidates you considered and rejected, each with one line on why (one-off, too vague, or contradicted). Do not pad this list.
