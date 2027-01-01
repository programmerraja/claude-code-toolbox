---
name: code-mental-model
description: Build a lasting theory and code mental model of any codebase or subsystem by extracting a minimal, runnable standalone blueprint — or by guiding the user to build it themselves. Use when the user wants to understand, learn, map, or internalize how a codebase, library integration, or business-logic feature works.
disable-model-invocation: true
---

# Code Mental Model

Turn complex codebases (any language or stack) into a lasting **executable mental model** in two phases: a 1-screen theory map, then a minimal standalone runnable program.

## Workflow

### Phase 1: Theory Mental Model (1 Screen Max)

Before writing code, compress the target area to fit on **one screen**:

1. **Spine vs. Leaves:** Name the ~5–10 core files/modules that own control flow, and explicitly label the rest as leaf adapters/helpers to ignore for now.
2. **ASCII Flow / Hierarchy:** Draw the runtime call order, data flow, or type hierarchy in ≤ 15 lines.
3. **Essential vs. Accidental Complexity:** Call out what is required by the framework/problem vs. what is historical overengineering or misleading naming in the repo.

### Phase 2: Code Mental Model (Minimal Standalone Program)

Inspect the actual repo code first (never guess APIs or flow). Match the repo's language, then branch based on what the target code actually is:

#### Branch A: Framework / SDK / Third-Party Heavy
*(e.g., realtime SDKs, web frameworks, workflow engines, queues, ORMs)*

1. **Strip all app-specific logic** (configs, telemetry, retries, feature flags).
2. **Search for every library/SDK API the repo actually calls** — include only what is used, nothing else.
3. **Use the real library and real types** (never fake stand-in classes).
4. **Order the file top-to-bottom in runtime call order** (state → handlers/hooks → lifecycle → entrypoint → runner).
5. **Explain internals in comments:** what happens under the hood (buffers, sockets, threads, event loops) and **ordering gotchas** (what breaks if step A runs after step B).

#### Branch B: Pure Business Logic (No Third-Party SDK)
*(e.g., pricing engine, state machine, router, scheduler, parser)*

1. **Extract the core data structures and schema** (inputs, state, outputs).
2. **Extract the core algorithm / state transitions** without I/O, logging, or defensive boilerplate.
3. **Build a minimal standalone program** with 2–3 concrete input scenarios that print step-by-step state transitions.

### Required Rules for Every Minimal Program

- **`repo:` breadcrumbs:** Every major section/function has a comment pointing to the real `path/to/file -> symbol` in the codebase.
- **Runnable & verified:** Run or compile-check the standalone file offline and verify lint/types pass. State clearly what was tested offline vs. what requires live credentials/infra.
- **Scratch hygiene:** Place standalone files in an isolated/temporary location and remind the user not to commit scratch files unless intended.

### Optional Mode: "Let Me Build It" (Only When Requested)

Use this **only** when the user explicitly asks to build/solve it themselves (e.g., *"let me build it"*, *"give me the problem"*, *"challenge me"*):

1. **Frame the problem:** State what the feature must solve in plain terms — do **not** show the repo's implementation yet.
2. **List real constraints to consider:** Existing state/contracts, concurrency or ordering rules, failure/edge cases, bussniess logic and performance limits the real code has to respect.
3. **Prompt the user:** Give 2–3 short tips and ask them to write a minimal script (data structures + core flow) to solve it.
4. **Diff & debrief:** When they share their code or design, compare it against the real repo — call out what they nailed, which subtle edge cases the repo handles, and anywhere their minimal version is cleaner than the repo's.

### Phase 3: Recall Lock-In (1 Minute)

Reading creates recognition; recall creates a mental compiler. End with **1–2 sharp recall checks**:
- *"What breaks if you swap step X and step Y?"*
- *"Close the file and trace scenario Z from memory — I'll check it against the real code."*
