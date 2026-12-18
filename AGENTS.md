# Instructions for Codex

- Keep the project dependency-free unless a change clearly requires a dependency.
- Prefer small, readable Python functions and type hints.
- Do not claim this lexical checker performs true semantic entailment.
- Preserve the three verdicts: `supported`, `partially_supported`, `not_supported`.
- Add or update unit tests for every behavior change.
- Run `python -m unittest discover -s tests -v` before finishing.
- Keep examples synthetic; do not add secrets or employer/customer data.
