# Question authoring guide

Sources: `content/authoring/t{1,2,3}_{choice,tasks,labs}.py` and `retest.py`. Helpers: `dsl.py`. Build and validate:

```bash
.venv/bin/python content/authoring/build.py
```

Then load it: run `Install-ZainSim.command` or restart ZainSim. Changed questions become new versions.

## Rules
1. Map to skills (`taxonomy.py`) and exact pages within 3-204. Stay in scope.
2. Hard means several reasoning steps. The stem must have one defensible reading.
3. Wrong options should come from real mistakes. Tag them with a misconception so that diagnostics can report patterns.
4. Anything computable needs `calc=` written independently of the key.
5. Exhibits come from the simulator (`show(net, device, command)`), with `sim=True` and an assertion.
6. Practical tasks need a reference solution. Every goal check must fail at the start; checks that already pass must be `preserve=True`. Add alternates for other valid approaches.
7. Multiple-answer stems say how many to select. No "all of the above".

## What the build enforces
Types and difficulty per trial, equal domain mix across trials, uniqueness, scope and page range, grader round trip, oracle equality; for labs: initial score at most 34%, reference and alternates pass every check, reference scores 100% including verification and documentation, and removing any device's work costs marks.

The build cannot prove that a conceptual statement is true. Those items are labelled `author-reviewed`.
