---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 25
max_subagents: 6
max_parallel: 3
---
# Context
Reviewing my Cursor chats in this workspace to see where I had to correct the agent or clarify my prompts.

# Question
From the chats that were opened, find places I had to correct the agent or clarify a prompt. A correction is a pushback: the agent did something, and I rejected it or restated the task. Quote the correction and what it was answering.
1. Which of these chats had the most corrections or rework?
2. What was missing from my initial prompt in those chats?
3. Rewrite my 5 vaguest prompts the way they should have been written to avoid follow-up corrections.

# Output
Provide a concise markdown report with:
- How many of the opened chats contained a correction
- Top 5 rework episodes with quotes and `chat_id#msg_num` citations
- Before/after rewrites of my 5 vaguest prompts
- 3 concrete prompting habits to reduce rework
