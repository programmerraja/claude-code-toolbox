---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 30
max_subagents: 8
max_parallel: 3
---
# Context
Reviewing my own Cursor chats in this workspace to find the ways I work with the agent that waste time or produce rework. Only my messages are the subject. Agent replies are for context.

# Question
Find recurring ineffective patterns in how I prompt and steer the agent. Examples to look for (not an exhaustive list):
- Vague first prompts that needed follow-up clarification
- Restating the same instruction across chats (a preference the agent should already know)
- Corrections after the agent did something I did not ask for ("I didn't say", "why did you", "revert")
- Stopping and restarting a chat instead of steering it
- Scope creep: one chat that drifts into several unrelated tasks
- Asking for a fix without the error or evidence the agent needs
- Repeating a failed request with the same wording

For each pattern you find in the opened chats:
1. Count how many of those chats show it. A pattern that appears once is not a habit.
2. Give 2 to 3 example quotes with `chat_id#msg_num` citations.
3. Say what I could have written instead, in one sentence.

If a pattern appears only once, say so and do not present it as a habit.

# Output
Provide a concise markdown report with:
- Top 5 ineffective patterns ranked by how often they appear, with counts (from the tools) and examples
- For each: the habit, the cost (extra rounds or rework), and the one-sentence fix
- Patterns you considered and rejected, with the reason
