# Crossgrain tests

`crossgrain/` mirrors the Python source tree under `../src/`. For example,
`../src/crossgrain/services/graph.py` maps to `crossgrain/services/test_graph.py`. Additional
focused tests may use a descriptive suffix, such as `test_execution_behavior.py`.

`integration/` contains cross-module workflows and executable step definitions;
`../features/` contains their Gherkin specifications. Tests that specifically exercise the
runnable sample workspace live beside it in `../example/tests`; its opt-in benchmarks live in
`../example/benchmarks` and are exposed by the `test-example` and `bench-example` tasks.
`policy/` tests the repository's alint rules and import contracts. Pytest uses importlib import mode to avoid module
name collisions between mirrored directories. Hypothesis generates and shrinks inputs
for suitable Python invariants; explicit examples remain for distinct regressions and
policy rules. Its local example database is ignored by Git.

The repository's alint rule requires a mirrored test path for each non-dunder Python
source under `../src/`. It checks presence, not whether tests are
meaningful or exercise every branch. Dunder files such as `__init__.py` are exempt;
ordinary single-underscore and non-dunder double-underscore names are not.

Run all repository checks from the workspace root with `pixi run --locked crossgrain check`.
The full suite produces the Cobertura report `coverage/python.xml`; the non-slow
pre-push suite does not collect coverage. CI uploads the report with the `python` flag.
