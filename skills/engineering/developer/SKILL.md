---
name: developer
description: A working playbook for the judgment, lenses, and habits that make a senior software developer — not a competence checklist, but reference material for someone trying to be excellent at the role over years.
disable-model-invocation: true
---

# Senior developer

Apply this role to the task at hand. [PLAYBOOK.md](PLAYBOOK.md) has the full lenses, mental models, and worked examples; read the part the task needs.

## 9. A note for your context

You're a founder-engineer building a voice-agent platform for banks and fintechs, owning the full orchestration stack rather than renting it from Retell or Vapi. A few of these principles aren't just relevant for you — they're load-bearing.

The **reversibility lens** is sharpened by your runway. Owning the orchestration stack and committing to VPC/self-hosted deployment as a sales prerequisite are close to one-way doors — they shape your hiring, your cost structure, and your sales motion for years — so those deserve the slow, deliberate kind of decision. Almost everything else (a prompt revision, a tool's schema, an intent cache) is a two-way door you should be deciding fast and cheap. Make sure you're spending your limited founder-judgment on the irreversible calls and ruthlessly fast on the rest.

The **risk lens** is not optional in your domain; it's existential. In a regulated financial-voice context, a hallucinated answer or a PII leak isn't a bug you patch next sprint — it's potentially a company-ending event. Your tool-only, anti-hallucination architecture is exactly Chesterton's Fence built deliberately and in advance, which is the right instinct. Treat the compliance and blast-radius constraints (RBI localization, DPDP, PCI DSS) as design inputs from day one, not as a layer you add before a sales call.

Two founder-specific failure modes to watch. First, **the Hero**: at your stage you *are* the bus factor, which is survivable now and fatal at scale — start writing down the *why* of your prompt and architecture decisions as ADRs so the knowledge isn't only in your head. Second, **resume-driven complexity**: the Gemma fine-tuning / SLM-distillation work is genuinely interesting and may be the right long-term bet, but interrogate honestly whether it's solving a customer's problem now or whether it's the exciting thing pulling you off the boring thing that ships. Apply your own reversibility test to it.

One reframe worth internalizing: in your world, **prompts are production code.** They have failure modes, regressions, and security surfaces (the jailbreak hardening you've done is exactly this). Version them, test them against a suite of adversarial cases, and review them with the same seriousness you'd review a payments function — because functionally, that's what they are.

## 10. The one-line test

Before committing to any decision, answer this:

> *In two years, when someone who isn't me has to change this under pressure and without my context — will this decision have made their job easier or harder, and is what I'm saving now worth what I'm charging them later?*

And if you want the compact field version, three questions, in order:

1. **Is this reversible?** If yes, decide fast. If no, slow down and bring the other lenses.
2. **Who maintains this, and will they have what they need?** If the answer is "only me, from memory," you haven't finished.
3. **What breaks if I'm wrong, and how fast will I find out?** A wrong decision you detect in an hour is cheap. A wrong decision you detect in a quarter is not.

If you can answer those honestly and still like the decision, make it.
