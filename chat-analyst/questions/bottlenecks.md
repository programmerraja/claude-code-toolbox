---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 30
max_subagents: 8
max_parallel: 3
---
# Context
Reviewing my own Cursor chats in this workspace to find where my work slows down. I can only see my prompts and their timestamps, plus the agent's replies. I cannot see pull request reviews or anything outside chat.

# Question
1. Call `gap_stats`. What do the gap buckets say about how I pace my work? Where is most of the time spent between prompts?
2. Which of the longest gaps happened in a chat the readers opened, just after a large change? Read that chat before you explain the gap. Say what the chat shows I was doing, if it shows anything.
3. From the opened chats, where do I stall: repeating a request, waiting on a fix, or restating the same bug?
4. Is there a pattern in chat length (`prompts_per_chat`) that suggests a bottleneck, such as very long chats where I keep re-steering?

Be explicit about what is measured and what is inferred. A long gap does not prove I was reviewing. It may have been a meeting.

# Output
Provide a concise markdown report with:
- The gap picture: bucket shares and median gap, with the numbers quoted from `gap_stats`
- The 3 most likely bottlenecks, each with evidence (`chat_id#msg_num`) and a label of "measured" or "inferred"
- What the data cannot tell us, in 2 to 3 bullets
- One change to try for the top bottleneck
