---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 30
max_subagents: 8
max_parallel: 3
---
# Context
Reviewing my own Cursor chats in this workspace to see how my way of working with the agent has changed over time. This is for my own reflection, not a performance review.

# Question
Judge how I work with the agent using a fixed rubric, and show how that changed over time.

Rubric (score each chat 1 to 3 on each line, and quote the evidence):
- **Specificity:** the first prompt names files, a goal, and a constraint or acceptance criterion (1 = vague, 3 = specific)
- **Context:** I give the agent the error, the output, or the reason (1 = none, 3 = full)
- **Planning:** I ask for a plan or design before code on bigger tasks (1 = never, 3 = routinely)
- **Steering:** when the agent goes wrong, I correct it in one clear message (1 = many rounds, 3 = one clear message)

Steps:
1. Use `chat_stats` to get the chats per week, so the trend has a denominator.
2. Score the chats the readers opened. The slice is spread across the window, not only the newest chats.
3. For each scored chat, record the scores and the citations.
4. Compare the earlier chats in the slice with the later ones.

# Output
Provide a concise markdown report with:
- The rubric averages for the first and second half of the window, with the number of chats in each
- The strongest and weakest line, each with 2 quotes (`chat_id#msg_num`)
- One habit that improved and one that did not
- One concrete practice to work on next month
- A note on how many chats you scored, and which ones you skipped and why
