# Contributing

Thanks for looking. Bug reports, fixes and ideas are all welcome. For anything
bigger than a fix, open an issue first so we can agree on the shape before you
spend the time.

## Set up

You need Python 3.12 or newer.

```bash
git clone https://github.com/pockanoodles/Mahoraga.git
cd Mahoraga
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

That gives you `mahoraga`. Ollama and the coding
agents (aider, opencode) are only needed to run a real audit, not to work on the
code or run the tests.

The router and app live in [pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).

## Test

```bash
pytest -m "not slow"
```

This is what CI runs, and it takes a minute or two. The tests mock Ollama and
every HTTP call, so they need no models, no network and no API key. The `slow`
marker is kept for long-running tests; the study has none today.

## Branches and pull requests

`main` is the trunk and is always releasable. Work on a short-lived branch named
for the kind of change (`feat/`, `fix/`, `chore/`, `docs/`), open a pull request,
and merge once CI is green. Commits are one plain sentence with a type prefix,
the way `git log` already reads: `fix: mine tests the task's code in src-layout
repos`.

Match the code around you. A module's docstring says why it exists, comments are
short, modules stay small and single-purpose, and dead code is deleted rather than
commented out (git keeps it).

## The claims rule

A number is publishable only through `experiments/claims.json` and `mahoraga bench
verify`. Every figure quoted in the README, the docs or the website must be a
claim in that file, bound to the committed per-case artifact it was computed from.
`mahoraga bench verify` recomputes each one and fails the build if the digits differ,
so a published number cannot drift from its data. To publish a new number, commit
the artifact and add the claim. To change one, change the data behind it.

## Releases

A release is a tag. Set the version in `mahoraga/__version__.py`,
merge, then push `vX.Y.Z`. The Release workflow builds the packages,
checks the tag matches the version, and publishes to PyPI and GitHub Releases
(the Docker image left with the router). To try the build without publishing, run the workflow by hand from a
branch.

## Security

Please report vulnerabilities privately; see [SECURITY.md](SECURITY.md).
