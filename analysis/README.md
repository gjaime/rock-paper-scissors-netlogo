# Population analysis

This package contains the public analysis code for the academic NetLogo project. Generated datasets, figures and research logs stay in the ignored `runs/` tree; selected research results are **Pending publication**.

Run modules from the repository root after installing `requirements-analysis.txt`:

| Module | Purpose |
| --- | --- |
| `analysis.report_extended_study` | Matched-layout outcome report and total/species decay parameters with bootstrap comparisons |
| `analysis.analyze_extended_batch` | Four-cell batch summaries, extinction ranks, uniform-reference tests and ensemble figures |
| `analysis.movement` | Movement metadata validation, legacy defaults and matched-study guards |
| `analysis.extinction_order` | Extinction ties, censoring, first/second loser frequencies and Holm correction |
| `analysis.analyze_cyclic_run` | Species-aware validation, plots and outcome summaries for the 5- and 15-species models |
| `analysis.outcomes` | First extinction, observed fixation and rule-inferred winner from a trajectory |
| `analysis.summarize_batch` | Summaries of NetLogo BehaviorSpace tables |
| `analysis.analyze_run` | Descriptive exponential, hyperbolic and decreasing logistic fits |
| `analysis.analyze_oscillations` | Frequency, phase, variability and diversity for one conversion run |
| `analysis.analyze_conversion_batch` | Validate and analyze fixed-horizon conversion batches |
| `analysis.compare_oscillations` | Compare conversion runs over a common observation window |
| `analysis.compare_decay_batches` | Compare elimination plateaus and decline shapes across layouts |

```sh
.venv/bin/python -m analysis.outcomes runs/RUN-ID-populations.csv
.venv/bin/python -m analysis.analyze_run runs/RUN-ID-populations.csv --output runs/analysis/curve-analysis
.venv/bin/python -m analysis.analyze_oscillations runs/RUN-ID-populations.csv
.venv/bin/python -m analysis.analyze_conversion_batch runs/batch-convert-TIMESTAMP
```

Simulation orchestration belongs to `scripts/`:

```sh
.venv/bin/python -m scripts.run_batch --runs 200
.venv/bin/python -m scripts.run_batch --mode convert --runs 200 --max-steps 30000
```

The extended-model CSV format is analyzed with `python -m analysis.analyze_cyclic_run runs/RUN-ID-rps15-populations.csv`. The classic batch runner and the older analyzers target the three-species model. Use `python -m scripts.run_extended_batch --runs 100 --max-steps 60000` for the four extended cells, then `python -m analysis.analyze_extended_batch runs/extended-suite-TIMESTAMP` to regenerate the summary.

Use `--help` with a module to inspect its options. `analysis.outcomes` and `analysis.summarize_batch` use only the Python standard library. Archived analysis-code snapshots preserve the package layout so they can be executed independently.

Only Python source files and this guide are versioned in this directory. Write generated outputs to `runs/analysis/`; other artifacts placed here are ignored.

En español: esta carpeta contiene el código de análisis, no los resultados. Ejecuta los módulos desde la raíz con `python -m analysis.NOMBRE`. Los lotes se ejecutan con `python -m scripts.run_batch`. Los resultados y bitácoras locales siguen excluidos de Git y pendientes de publicar.

Both batch runners accept `--movement-mode hunt-prey --vision-radius 20 --attraction-strength 2`; omit them for the original random walk. Movement parameters are saved in manifests and run configurations. Matched-layout comparisons require the same effective movement dynamics; legacy exports without these fields imply random movement.
