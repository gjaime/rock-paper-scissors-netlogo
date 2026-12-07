# Contributing

Use English for code and primary documentation; keep the Spanish README synchronized.

1. Branch from an up-to-date `main` using `feature/<short-description>`.
2. Make a focused change and run the checks relevant to it.
3. Push the feature branch and open a pull request against `main`.
4. Describe the resulting behavior and validation in the PR. Address review feedback on the same branch; merge through the PR.

Do not push project changes directly to `main`. The one-time bootstrap commit only establishes the ignore policy; the initial project import is submitted in `feature/initial-release`.

Install the optional scientific dependencies and run the Python checks:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
OPENBLAS_NUM_THREADS=2 .venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

For NetLogo behavior changes, run the relevant Java integration checks from README.md with your NetLogo installation. These checks use the actual model engine.

Keep generated datasets, analysis outputs and local research logs under the ignore rules. Selected research results are pending publication; publish them separately when explicitly selected.

En español: trabaja en ramas `feature/<nombre>`, abre un PR contra `main` e incluye la validación. Conserva los resultados de análisis locales hasta seleccionar cuáles publicar.
