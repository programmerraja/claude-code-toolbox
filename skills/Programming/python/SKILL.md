---
name: python
description: Python correctness and performance review. Use when writing or reviewing performance-sensitive Python, profiling slow code, or working on asyncio services.
---

# Python efficiency

Benchmark before optimizing, and keep an optimization only if the measurement shows it helps.

- For asyncio code, read [asyncio.md](asyncio.md).
- For the general Python checklist (data structures, allocations, I/O, typing), read [checklist.md](checklist.md).

## Practical review sequence

Before merging a performance-sensitive piece of code:

1. Is it correct and readable?
2. Are tests adequate?
3. Are data structures appropriate?
4. Are there unnecessary repeated loops or allocations?
5. Are I/O and external calls batched?
6. Are exceptions used for exceptional cases?
7. Is there actual profiling evidence showing the current bottleneck?
8. Does the optimization still make the code easier to maintain?
