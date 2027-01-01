---
workspace: /Users/k.boopathi/Documents/code/claude-code-toolbox
model: gpt-4o-mini
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 25
max_subagents: 6
max_parallel: 3
---
# Context
This is my personal `claude-code-toolbox` workspace where I build scripts and agent tooling.

# Question
1. Which instructions, preferences, or corrections do I repeat across multiple chats?
2. Which problems or workflows keep coming up that I could turn into a rule or script?

# Output
Provide a concise markdown report with:
- Top repeated instructions/preferences (each with quotes and `chat_id#msg_num` citations, plus a suggested rule for `AGENTS.md`)
- Top recurring friction points or corrections
- Concrete workflow improvements ranked by impact
