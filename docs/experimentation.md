# Experiments and evaluation

The repository ignores `experiments/` by default so local prompt banks and
model outputs do not get committed accidentally. Anything that backs a
published number is opted in explicitly by a negation in `.gitignore` and
declared in [`experiments/claims.json`](../experiments/claims.json), so
publishing evidence is a deliberate, reviewable act rather than a side effect
of a run. `mahoraga bench verify` fails if a claimed artifact is missing — see
[Results](RESULTS.md).

The live batch runs, routing simulations and replays live in
[pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).
