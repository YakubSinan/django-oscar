# SEN4013 state machine tests

These tests exercise the configured order and order-line status pipelines in
django-oscar. The workflow specification and fixtures are in `conftest.py`.

## Run locally on Windows

From the repository root, create an isolated environment and install the test tools:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]" hypothesis pytest-cov
```

Run the line, cascade and consistency tests assigned to Huseyin:

```powershell
.\.venv\Scripts\python.exe -m pytest --sqlite tests/sen4013/test_lines_and_cascade.py -v -rx
```

Run all SEN4013 cases and generate branch coverage:

```powershell
.\.venv\Scripts\python.exe -m pytest --sqlite tests/sen4013 -v --cov=oscar.apps.order --cov-branch --cov-report=term --cov-report=html
```

Open `htmlcov/index.html` to inspect the coverage report. The `--sqlite` option
uses an in-memory test database; a PostgreSQL server is not required for this suite.

## Local verification on 11 December 2026

The suite was reproduced on Windows with Python 3.12.0, Django 6.1.4,
pytest 9.2.0, pytest-django 4.14.0, Hypothesis 6.173.0, coverage.py 7.18.0 and
pytest-cov 7.1.0, against Oscar 4.2.2. These versions describe this verification
environment rather than a lockfile for every supported platform.

| Group | Scope | Cases | Result |
| --- | --- | ---: | --- |
| LN | Valid, invalid and self-transitions of a line | 49 | 49 passed |
| CA | Cascade and partial cancellation | 11 | 11 passed |
| CO | Order-line consistency requirements | 2 | 2 expected failures |
| All SEN4013 tests | Order, line, cascade and random sequences | 117 | 115 passed, 2 expected failures |

The complete SEN4013 suite exercised all 25 executable statements in the four
selected `available_statuses()` / `set_status()` methods and all 14 measured
branches in the two `set_status()` methods. This is not 100% coverage of Oscar,
the whole order package, or every business requirement.

## Interpret the expected failures

- **INC-02:** an order can become `Shipped` even when all its lines are `Cancelled`.
- **INC-03:** a line can become `Shipped` while its order remains `Pending`.

These scenarios document desired cross-object business rules that the configured
pipelines do not currently enforce. `xfail` does not mean that they are fixed.

The markers use `strict=True` and `raises=AssertionError`: the documented failed
assertion is expected, but an unrelated runtime exception must fail the test run.
An unexpected pass also fails the run, prompting a review of the incident.

To inspect the current assertion failures without the expected-failure handling:

```powershell
.\.venv\Scripts\python.exe -m pytest --sqlite tests/sen4013/test_lines_and_cascade.py -k test_co_ --runxfail -v --tb=short
```

This diagnostic command currently reports two failed assertions and exits with
code 1. If future application validation rejects a transition with a domain
exception, review the expected behaviour and update these tests explicitly;
the exception must not silently disappear into `xfail`.

The shared fixture patches the model class attributes because pipeline settings
are read at import time. It also disables Whoosh search-index updates while each
test runs; search behaviour is outside this suite's scope.

## Review and assistance

This follow-up tightens the existing consistency-test markers and records a
separate local verification. The original suite remains in its original commits.
The review, local execution and documentation were completed with AI assistance
under Huseyin Hunkar's direction.
