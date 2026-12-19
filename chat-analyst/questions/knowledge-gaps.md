---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 25
max_subagents: 6
max_parallel: 3
---
# Context
Reviewing my Cursor chats in this workspace to identify recurring topics, knowledge gaps, and repeated multi-step workflows.

# Question
1. Which technologies, files, APIs, or concepts do I keep asking about across multiple chats?
2. What share of my requests are "explain this" / learning vs. building or fixing?
3. Which repeated multi-step requests could be turned into a single script or command?

# Output
Provide a concise markdown report with:
- Recurring topics / knowledge gaps (each with `chat_id#msg_num` citations and a suggested doc or cheat sheet to write once)
- Learning vs. building breakdown (supported by examples)
- Top 5 automation candidates (what I repeat -> proposed command/script)
