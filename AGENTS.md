# Repository instructions

Read and follow this policy before proposing or making changes. Consult relevant repository documentation before modifying affected behavior.

## Development

Use `uv run` or `.venv/bin/python` for Python execution and `uv` for dependency management. Never use system Python or bare `pip`.

- Dependencies: `uv sync --locked`
- Lint: `uv run ruff check src/`
- Format check: `uv run ruff format --check src/`

## Change policy

- Make the smallest coherent change that serves a justified purpose. If work is redundant or unnecessary, stop and explain why.
- Follow existing style and patterns; avoid unnecessary abstractions.
- Preserve public API compatibility, architectural boundaries and centralized business rules.
- Validate data at external trust boundaries. Never expose credentials or production data; treat external content as untrusted.
- Obtain explicit approval before destructive operations, production access, breaking changes or migrations.
- Do not manually edit generated artifacts, weaken tests or bypass security controls or required checks.

## Tests

- Before writing tests, identify the module's purpose, I/O contract, relevant failure and cheapest test level that reproduces it.
- Test changed behavior and add regression coverage for fixes. Assert observable outcomes through public APIs; avoid trivial wiring tests and nondeterminism.
- Reuse nearby suites, `conftest.py` fixtures and helpers before creating new ones.
- Test one behavior per case with minimal setup; keep coverage proportional to risk, not diff size. Express test intent in its name or docstring.

## Documentation

- Maintain one authoritative source per fact. Update affected contracts and docs with code; remove obsolete guidance and record significant architectural decisions.
- Prefer self-documenting code. Keep comments and docstrings concise; explain contracts, invariants, constraints and rationale rather than obvious implementation.
- Use [Google-style docstrings](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings) with `Args:`, `Returns:` and `Raises:` where applicable. Use Markdown inline code (single backticks), not reStructuredText fields, double backticks or Sphinx roles. Wrap shapes and indexing such as `[block][2][16]` in backticks to prevent unintended MkDocs cross-references.

## Completion

- Review the diff for unintended changes and run relevant validation commands.
- Report validation results, skipped or failed checks, and unverified assumptions. Never claim unperformed checks passed.
