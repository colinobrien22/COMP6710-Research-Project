# COMP 6710 — Software Quality Assurance Research Project

## Overview
This project investigates TypeScript repositories from the instructor-provided VS Code dataset using repository execution verification, fast-check property-based testing, and controlled asynchronous scheduling. The dataset is not distributed with this repository. Results reflect the supplied snapshots, not necessarily current upstream versions.

## Environment and setup
Experiments used macOS on ARM64, Python 3.13.7, Node.js 22.20.0 and npm 11.6.1 on the host, Docker Desktop, and VS Code 1.95.3 in the runner. Python automation uses the standard library. JavaScript dependencies are pinned in package.json and package-lock.json (fast-check 4.11.0, ts-morph 28.0.0, TypeScript 7.0.2, tsx 4.23.15).

Place the extracted instructor dataset in `dataset/`, with one repository per immediate subdirectory. From the project root:

```sh
python3 -m pip install -r requirements.txt
npm ci
docker build -t comp6710-runner:2.1 -f task2/Dockerfile .
docker build -t comp6710-property:1.0 -f task3/Dockerfile .
```

The base Dockerfile downloads the Linux ARM64 VS Code distribution; other architectures require adaptation. Dependency installation requires network access. External packages and old repository snapshots may no longer build identically. Do not execute untrusted dataset code on a privileged host. The main repository runners use disposable containers, resource limits, read-only source mounts, and restricted privileges; network access is removed before repository execution. These measures reduce risk but are not a complete security boundary. Targeted host validation uses isolated source loading and lightweight mocks, not a security sandbox.

## Task 1 — TypeScript familiarization
TypeScript syntax, AST discovery, parameter types, and fast-check generators were explored before the main experiments. Framework checks:

```sh
npx tsx tests/task3/smoke_test.ts
npx tsx tests/task3/input_generator_test.ts
npx tsx tests/task4/scheduler_test.ts
```

## Task 2 — Repository selection and execution
The scanner counts eligible files and TypeScript files (`.ts`, `.tsx`, `.mts`, `.cts`, including declarations), excluding generated/dependency directories and symlinks. Repositories with at least 5% TypeScript files qualify. The execution runner attempts dependency installation, build, existing tests and/or VS Code activation as applicable. A successful build alone is not considered runtime verification.

```sh
python3 task2/analyze_repositories.py
python3 -u task2/verify_runnable.py --resume
```

| Metric | Count |
|---|---:|
| Repositories analyzed | 430 |
| Qualifying | 299 |
| Non-qualifying | 131 |
| Eligible files | 112394 |
| TypeScript files | 35004 |
| Scan/package errors | 0 |

All 299 qualifying repositories were processed: 115 Runnable, 56 BuildFailure, 2 BuildSuccessful, 4 DeclarativeExtension, 24 DependencyFailure, 16 ManualReview, 47 RuntimeFailure, 35 Timeout. Runnable means verified under the chosen environment, not proof of complete functionality; unsuccessful repositories may work under other environments.

See [RUNNABLE.md](RUNNABLE.md), `results/repository_analysis.csv`, `results/typescript_repositories.csv`, `results/execution_results.csv`, and `results/runnable_repositories.csv`.

## Task 3 — Property-based testing
The pipeline discovers functions using TypeScript ASTs, selects accessible candidates with supported inputs, generates fast-check arbitraries, invokes original implementations, and records property outcomes and minimized counterexamples. Specialized properties supplement generic return-type contracts. Unsupported types, inaccessible functions, missing runtime context and setup failures are recorded separately. Version 2 is the final full-dataset runner; versions 1 and 3 and pilots are experimental comparisons.

```sh
python3 -u task3/run_property_tests_v2.py --resume
python3 task3/review_failures.py
node task3/validate_candidates.cjs
```

The last command loads selected original sources on the host with lightweight dependency mocks; run only against the reviewed dataset, preferably in an isolated environment. Seed 6710 is used for targeted validation. Resume uses existing checkpoints; archive existing results before attempting a fresh experiment.

### Results
115 runnable repositories processed; 21,402 reported test executions (including shrink attempts where recorded). The original CSV has 27,616 parameter-level rows: 26,311 Passed and 1,305 Failed. Multiple parameter rows and shrinking mean these are not independent tests. There are 499 distinct failed case identifiers, 70 failed files and 70 counterexample records.

| File coverage status | Count |
|---|---:|
| Tested | 205 |
| PropertyFailed | 63 |
| ExcludedTestSource | 1177 |
| NoFunction | 590 |
| NotExecuted | 247 |
| SetupFailure | 72 |
| Timeout | 7 |
| Unsupported | 2353 |
| Total | 4714 |

268 files (5.69%) reached a Tested or PropertyFailed outcome. This is not statement or branch coverage. Failed rows include invalid inputs, environment failures and weak test oracles, not just software defects. The review categorizes symptoms without changing Passed/Failed outcomes: UndefinedValueAccess 891, StringLengthLimit 128, URIOrResourceError 66, RegexSizeLimit 64, UnclassifiedException 42, Timeout 34, PropertyViolation 26, MissingFile 22, RegexSyntaxError 16, InputValidationError 10, MissingDependency 6.

Targeted validation added 106 executions: two reproduced failures and one property passing 100 runs. Together with the earlier SQLite validation, three function-level findings are documented in [DEFECT_REPORT.md](results/task3_v2/defects/DEFECT_REPORT.md). Live Preview's raw-path contract remains a qualification; full extension integration was not tested.

Primary submission: [reviewed property results](results/task3_v2/review/property_test_results_reviewed.csv). The required header preserves the assignment spelling `InputParamater`. Original results, coverage, counterexamples and targeted evidence are in `results/task3_v2/`. The targeted follow-up JSON is separate from the original CSV totals.

## Task 4 — Race-condition testing
The methodology follows the [fast-check race-condition tutorial](https://fast-check.dev/docs/tutorials/detect-race-conditions/wrapping-up/). Static discovery identifies asynchronous functions and prioritizes awaits with shared state and mutations. Selected original implementations are exercised with controlled promise scheduling, dependency fixtures/mocks and expected invariants or sequential baselines. Discovery is heuristic, not proof of races.

```sh
python3 -c 'import csv,subprocess; r=list(csv.DictReader(open("results/runnable_repositories.csv"))); subprocess.run(["npx","tsx","task4/discover_async.ts"]+[x["RepositoryName"] for x in r],check=True)'
python3 -c 'import json; from pathlib import Path; p=Path("results/task4"); d=json.loads((p/"async_candidates.json").read_text()); (p/"prioritized_candidates.json").write_text(json.dumps([x for x in d if x["awaits"]>0 and x["state"] and x["mutation"]],indent=2))'
npx tsx task4/select_race_candidates.ts
python3 task4/run_race_batch.py
python3 task4/run_race_expansion.py
python3 task4/run_race_batch3.py
python3 task4/consolidate_races.py
```

The consolidation also consumes the existing Better Comments parser pilot evidence (`results/task4/parser_race_pilot.json`); the batch commands alone do not recreate that pilot. The original pilot harness is `task4/parser_race_pilot.js` and requires the prepared Better Comments extension runtime. The scheduler smoke test is listed under Task 1. Preserve existing evidence before rerunning.

Static discovery covered 115 repositories, 4,743 files and 12,260 asynchronous candidates. Runtime evaluation covered 14 functions in 12 files, with 810 reported runs, of which 710 were controlled concurrency runs (100 were sequential checks). Six function evaluations reproduced race candidates; eight did not observe a race. The consolidated CSV contains six Y and six N file results.

| Repository | Observed consequence |
|---|---|
| Better Comments | Mixed language delimiter and first-line flag |
| PlantUML | Dictionary and completion cache diverged |
| Live Preview | Duplicate server groupings for one workspace |
| YAML | Schema metadata lost during overlapping initialization |
| React Native | Concurrent caller returned before preload completed |
| Spell Checker | Pending log write failed after close |

Primary submission: [race_condition_results.csv](results/task4/race_condition_results.csv). Supporting files: `race_test_coverage.csv`, `race_evidence.json`, `race_summary.txt` in `results/task4/`. Y means an observed controlled race candidate; N means no race observed in tested scenarios, not proof of absence. Untested files are not marked N.

## Limitations and reproducibility
Task 3 and Task 4 do not achieve the assignment's requested exhaustive file-level runtime testing. Task 3 reached property outcomes in 268/4714 files; Task 4 evaluated 12/4743 files (0.25%). Their inventory scopes differ, so denominators are reported separately. Generic properties can miss semantic defects or reject intentional behavior. Controlled mocks may differ from production dependencies and do not establish real-world reachability. The race findings are not full integration confirmations. Absolute paths in recorded CSVs refer to the original experiment machine. Raw and reviewed results are retained separately; review categories are symptom labels. Experimental versions and pilot outputs are retained for transparency, not additional final-run counts. Local logs and the original dataset are excluded from publication.
