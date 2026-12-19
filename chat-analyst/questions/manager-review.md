---
# since: 2026-10-01   (optional: only chats that started on or after this date)
max_steps: 30
max_subagents: 8
max_parallel: 3
---
# Context
This is for my one-on-one with my manager. The report should show what I actually shipped and how I think, in language a manager can read without opening the chats. It will be run on different repos. Judge only the chats opened in this run. Do not invent work from other repos or from chats that were not opened.

My messages are the evidence of what I decided. Agent replies are evidence of what was investigated, changed, or rejected. A chat is not a feature by itself. Group chats that are the same effort.

# What to extract
From each opened chat, keep an item only when one of these is true:
- I shipped or specified a feature (a behavior a user or caller can now rely on).
- I fixed or root-caused a bug (something was wrong, and the chat shows why).
- I reduced cost, tokens, latency, or wasted work, and the chat says how.
- I made a decision that shows how I work: narrowed scope, demanded a plan, rejected an approach, asked for evidence, or stopped the agent from doing extra work.

Drop it if it is any of these:
- A typo, a one-line config tweak, or a routine rename.
- A chat that only explored and ended with no decision.
- Something the agent did that I never accepted.
- A claim about impact with no number and no concrete before/after in the chat. You may still describe the change, but label the impact `inferred` or omit the number.

# For every item, capture
1. **What changed.** One sentence a manager understands. Name the user, system, or cost that is different.
2. **Type.** `feature`, `bug`, or `cost`. A decision about how I work goes in the thought-process section, not as a fake feature.
3. **Impact.** What got better, for whom. If the chat has a number (tokens, latency, error rate, time, dollars), quote it and label it `measured`. If you are inferring, label it `inferred` and say what the chat actually shows.
4. **How I thought about it.** From my own messages: what I asked for first, what I rejected, what constraint I held (simpler, smaller diff, measure before building, ask me before assuming). Quote me. Do not retell the agent's plan as if it were mine.
5. **Evidence.** 1 to 3 short quotes with `chat_id#msg_num`, including one of mine when the item is about a decision.

# Question
Readers have already opened a slice of chats. Build the report only from those findings and from messages you verify with `read_chat`.

Read far enough into a chat to see the outcome, not only the first prompt. The decision and the fix are often near the end.

Cluster related chats into one item. Rank items by impact, not by how long the chat was.

# Output
Write this as a document I can paste into a 1:1. Plain sentences. No pep talk.

## This slice
Two or three sentences: what this repo's opened chats were mostly about, how many chats were opened, how many remain unread. If the slice is too thin for a theme, say so.

## What I shipped
A short table, then one paragraph per row. Columns: Item, Type (`feature` / `bug` / `cost`), Impact (`measured` or `inferred`).

Under each row:
- What changed
- Impact, with the label
- How I approached it (my constraint or the alternative I rejected)
- Citations

Cap at the 8 strongest items. Put weaker real work in one line under "Also in this slice" instead of inflating it.

## How I work
Three to five patterns in how I direct the work, each with a quote and a citation. Examples of the kind of pattern to notice: I ask for a plan before code on risky changes, I cut scope, I push back when the agent adds unrequested work, I ask for the error before a fix, I care about token cost. Only include a pattern the opened chats support. One chat is an example, not a pattern. Say so when it is a single example.

## Not done or still open
Work that was started in these chats and did not reach a fix or a decision. One line each. Omit if there is nothing.

## Do not claim
One short list of things a reader might assume from these chats that the chats do not actually support.
