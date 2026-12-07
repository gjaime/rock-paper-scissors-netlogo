# Repository instructions

- Work on `feature/<short-description>` branches. Project changes reach `main` through pull requests; do not push them directly to `main`.
- Keep the code, interface and primary README in English. Update README.es.md when user-facing instructions change. Prefer "academic project" / "proyecto académico" when describing the project.
- Put analysis modules in `analysis/` and simulation entry points in `scripts/`; keep Python source out of the repository root. Use module commands such as `python -m analysis.analyze_run` and `python -m scripts.run_batch` from the repository root.
- Generated run data, analysis output folders and local ANALYSIS_LOG files are unpublished and ignored. Publish selected research artifacts only when explicitly requested. Public results currently say "Pending publication" / "Pendiente de publicar".
- Run the relevant tests before updating a PR. Python checks: `OPENBLAS_NUM_THREADS=2 .venv/bin/python -m unittest discover -s tests -p 'test_*.py'`.
- For changes to NetLogo behavior, use the bundled runtime and the relevant Java integration checks described in README.md when NetLogo is available.
- Preserve saved datasets and model snapshots. Do not run large simulation batches unless requested.
