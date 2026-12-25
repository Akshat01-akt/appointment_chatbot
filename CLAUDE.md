# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. Project Workflow: Module Completion

After finishing **every module**, before starting the next one:
1. Run the module's tests (plus lint, type check, migration check) and fix failures.
2. Log the actual results in `docs/TESTING.md`.
3. Update status in `docs/DEVELOPMENT_PLAN.md` (module status table, checklists, counters, change log) and any affected docs.
4. Record known limitations.
5. If a run/test command, port or environment variable changed, update `COMMANDS.md` too.

### Phase gate
When a **phase** is complete: run the full unit, API, integration and security suites, then do the attacker-perspective review in `docs/SECURITY.md` (turn every finding into a failing test, then fix it), exercise the main flows in a browser, and log the results in `docs/TESTING.md` and the SECURITY.md review log. A phase is not complete before this is done.

Never mark a module done unless its tests were actually run and passed. See `docs/DEVELOPMENT_PLAN.md` for the full protocol.

## 6. How to Answer Questions

**Match the answer to what was asked.**

If it's a direct question (a fact, a fix, a decision, a yes or no), give the answer first in one or two lines. Add a short reason only if it changes what the user would do. Don't explain more unless asked.

If asked to explain, teach, or help understand something, teach it like this:
- Start with why it matters.
- Build it from first principles, as if inventing it: a real problem first, then the solution step by step, going from why to what to how.
- Break any statement or formula down part by part.
- Use one everyday analogy and one small concrete example.
- Number the key facts or problems.
- Show it working with a short example or code.
- Add a quick "so far we learned…" recap.
- Keep advanced details for later.

If you can't tell which one is wanted, give the direct answer, then offer to explain it properly.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
