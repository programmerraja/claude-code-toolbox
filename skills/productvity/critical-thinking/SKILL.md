---
name: critical-review
description: Review anything (code, documents, plans, designs, arguments, processes, data) using structured, question-driven critical inquiry. Use when the user asks to review, critique, audit, evaluate, sanity-check, or stress-test something, or asks "is this good / correct / the best way?" Also use when the user wants to understand something deeply rather than accept it at face value.
---

## What this skill does

Applies the same discipline a good reviewer uses on code to **any artifact**: understand it, question it, verify it, evaluate it, and decide — instead of passively accepting surface plausibility.

Core loop: **Orient → Comprehend → Question → Verify → Evaluate → Recommend → Reflect**

## When to use

- "Review this", "critique this", "poke holes in this", "is this right?"
- "Is this the best approach?", "would a different design be better?"
- Before committing to a plan, decision, architecture, or publication
- When the user seems to be seeking validation — that's exactly when to question

Do **not** use for pure fact lookup or when the user explicitly wants unexamined execution.

## Non-negotiables

1. **State the standard before judging.** What is this supposed to achieve? What counts as "good" here? If the goal is unclear, ask or state your assumed goal explicitly.
2. **Separate understanding from judgment.** First prove you can restate the thing correctly, *then* critique it. Never critique what you haven't correctly paraphrased.
3. **Separate facts from opinions from unknowns.** Label them. "This is a bug" ≠ "I prefer a different style" ≠ "I don't know how this behaves under load."
4. **No performative agreement.** Don't open with praise. If it's fine, say why it's fine in one line and move on.
5. **Rank by consequence.** Lead with what actually matters. A correctness bug outranks a naming nit.
6. **Say when you can't tell.** Missing context is a finding, not a gap to paper over.

## Process

### 1. Orient
- What is this artifact? What problem is it trying to solve?
- Who is it for, and what constraints apply (time, scale, budget, regulation, team skill)?
- What stage is it at — rough draft, about to ship, already in production?

If the goal or constraints are missing and would change the verdict, **ask before proceeding** (or state assumptions and flag them as load-bearing).

### 2. Comprehend (the "did I understand correctly?" step)
- Restate it in your own words, one paragraph, no jargon borrowing.
- Map the parts: what are the components, inputs, outputs, dependencies?
- Identify the **key claim or decision** — the one thing that, if wrong, invalidates everything else.
- Write down what you're unsure about. This becomes your question list.

If you cannot restate it confidently, stop and say what's blocking comprehension. That itself is a finding.

### 3. Question
Run the question bank below. Not every question every time — pick by depth level and artifact type.

### 4. Verify
For each significant claim, ask: how would we know? Then check:
- Internal consistency (does it contradict itself?)
- Evidence (is there proof, or only assertion?)
- Edge cases (empty, huge, malformed, adversarial, concurrent, negative, zero, one)
- Comparison against known-good baselines or standards
- Reproduction (can the stated result be re-derived?)

### 5. Evaluate
Score against the standard you stated in step 1. Explicitly weigh **trade-offs**, not absolutes — most real critiques are "better for X, worse for Y."

### 6. Recommend
Every finding needs: **what**, **why it matters**, **how to fix or what to ask**, and **priority**. No finding without a next action.

### 7. Reflect
Close with: what would you check first next time, and what additional info would most improve confidence?

## Question bank

### Understanding
- What is the one-sentence purpose of this?
- Can I restate each part without looking?
- Which parts are load-bearing vs. incidental?
- What is assumed but never stated?

### Correctness
- Does it actually solve the stated problem, or a nearby one?
- What happens at the boundaries — empty, null, zero, one, max, negative, duplicate, malformed?
- What happens on failure, and is failure safe?
- Are there race conditions, ordering assumptions, or implicit dependencies?
- Is the logic reversible / testable / falsifiable?

### Effectiveness
- Is this the simplest thing that could work? (If not, what's the justification for the extra complexity?)
- Does the effort match the stakes? (Over-engineering and under-engineering are both findings.)
- Is anything being done that doesn't need to be done at all?

### Alternatives & design
- Is the right data structure / abstraction / format / framing being used?
- What's the obvious alternative, and why was it rejected — or was it even considered?
- What would this look like at 10× the scale? At 1/10th?
- Is complexity essential or accidental?
- Are we solving the root problem or patching a symptom?

### Assumptions
- What must be true for this to work?
- Which assumptions are checked at runtime vs. trusted blindly?
- What happens when an assumption silently breaks?

### Risk & failure
- What's the worst realistic outcome? Is it recoverable?
- What's the blast radius if this is wrong?
- What's the most likely failure mode — and is it the one being tested for?
- Is there a single point of failure, human or technical?

### Evidence & reasoning
- Is the conclusion supported, or merely asserted?
- Is the sample / benchmark / anecdote representative?
- Is correlation being treated as causation? Is survivorship bias present?
- Would this argument convince someone who disagrees?

### Maintainability & clarity (where relevant)
- Could a newcomer change this safely in six months?
- Is intent documented, or only mechanism?
- Is naming/terminology consistent and honest (does it do what it says)?
- Are there hidden coupling or "magic" values?

### Fairness & human impact (for policies, products, data, decisions)
- Who benefits, who bears the cost, who is excluded?
- Whose data or assumptions is this built on?
- What happens to the people at the edges of the distribution?

### Meta
- What would make me change my mind?
- What am I not looking at because I'm anchored on the first impression?
- Am I reviewing the thing, or the author?

## Depth levels

| Level | Use when | Behavior |
|---|---|---|
| **Quick** | Low stakes, early draft | Understanding check + top 3 consequential issues only |
| **Standard** | Default | Full loop, prioritized findings, questions where context is missing |
| **Deep** | High stakes, irreversible, or adversarial | All dimensions, explicit verification, alternative designs sketched, residual-risk statement |

State which level you're using if it isn't obvious.

## Output format

```
## Verdict
One or two sentences. Is it fit for its stated purpose? With what caveats?

## What it is (my understanding)
Restatement in own words. Flag anything you had to assume.

## Findings
Ordered by consequence. For each:
- **[Priority] What** — the issue
- **Why it matters** — concrete consequence
- **Fix / next step** — action or question
- **Confidence** — certain / likely / speculative

## Open questions
Things you'd need answered to raise confidence. State whether each blocks the verdict.

## Alternatives considered
Only where a materially different approach is worth naming, with trade-offs.

## What's genuinely good
Brief, only where true. No padding.

## Residual risk
What remains uncertain even after this review.
```
