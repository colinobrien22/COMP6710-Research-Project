# Task 3 — Reproduced function-level findings

These findings concern original dataset implementations. No dataset fixes were applied. They are isolated function-level observations, not full extension integration confirmations.

## BUG-001 — SQLite object equality
- Source: `AlexCovizzi-vscode-sqlite/src/resultview/html/src/utils.ts`
- Function: `objectEquals`
- Property: reflexivity for ordinary nonempty objects.
- Input: `objectEquals({a:0}, {a:0})` (the property passes the same generated object twice).
- Expected: `true`; observed: `false`.
- Seed: 6710; path: `0:0:0:0:0`; runs: 1; shrinks: 4.
- Root cause: `for ... in` over the array of keys iterates array indices instead of actual object keys.
- Assessment: reproduced logic defect.
- Evidence: [counterexamples.json](../counterexamples.json).

## BUG-002 — Live Preview percent character handling
- Source: `microsoft-vscode-livepreview/src/utils/pathUtil.ts`
- Function: `EscapePathParts`
- Input: `a%.html`; expected: `a%25.html`; observed: `URIError: URI malformed`.
- Baseline: `example.html` returned unchanged.
- Seed: 6710; path: `0:0:0`; runs: 1; shrinks: 2; executions: 3.
- Root cause: `decodeURI` is applied before encoding path segments, so a literal percent character can cause an exception.
- Assessment: reproduced raw-filename handling failure. A literal percent is legal in a filename, and the helper documentation describes escaping a file path. Some callers may supply already encoded endpoints; production reachability and the exact encoding precondition have not been established by integration testing.
- Evidence: [targeted_validation.json](../targeted_validation.json).

## BUG-003 — CSS Modules import matching
- Source: `clinyong-vscode-css-modules/src/utils/path.ts`
- Function: `findImportModule`
- Input: valid JavaScript import identifier `a$` in a fixture importing `./style.css`.
- Expected: `./style.css`; observed: empty string.
- Baseline: ordinary identifier returned `./style.css`.
- Seed: 6710; path: `0:0:0`; runs: 1; shrinks: 2; executions: 3.
- Root cause: the identifier is interpolated into a regular expression without literal escaping; `$` is interpreted as an anchor.
- Assessment: reproduced function-level matching defect. Completion and definition caller tokenizers also restrict accepted characters; end-to-end behavior was not tested.
- Evidence: [targeted_validation.json](../targeted_validation.json).

## Candidate not confirmed — Python Type Hint
`njqdev-vscode-python-typehint/src/typeSearch.ts`, `classWithSameName`: the original minimized input `(` is not a valid Python class identifier. The targeted Unicode identifier property passed 100 runs with seed 6710. This does not establish absence of defects. The original failure is retained as evidence of behavior outside the tested realistic identifier domain.

## Interpretation
Three function-level findings are recorded, including the qualified Live Preview raw-path failure. The 1,305 original failed CSV rows are not a count of defects. The additional 106 targeted executions are recorded separately; the original CSV is unchanged. Other counterexamples remain unconfirmed unless independently validated.
