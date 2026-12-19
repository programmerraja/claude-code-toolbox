---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 25
max_subagents: 6
max_parallel: 3
---
# Context
Reviewing my Cursor chats in this workspace to understand my working rhythm, session length, and energy patterns using message timestamps.

# Question
1. Looking at timestamps and chat lengths, when am I most active and how long do my chats typically run?
2. Do my prompts get shorter, vaguer, or more frustrated late in long sessions or at certain times of day?
3. When are my prompts clearest, and when do corrections spike?

# Output
Provide a concise markdown report with:
- Activity & chat length overview (use `chat_stats` for exact counts)
- Patterns by time of day and session length (with `chat_id#msg_num` citations)
- Practical suggestions for when to start a fresh chat or take a break
