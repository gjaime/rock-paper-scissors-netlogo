# Simulation recording

`simulation.gif` records a real NetLogo 7.0.4 conversion run. The world frames are exported directly by NetLogo with `export-view`; synchronized curves use the exact exported population history. `simulation.png` is a still from the same recording.

- Initial layout: rectangular `interior-Y` clusters, 200 agents per species.
- World: 100 × 100 patches, periodic in both directions.
- Interaction: conversion (`kill-?` off); total population 600.
- Seed: 42. Observed steps: 0–4000.
- Sampling: one native world image per 25 steps, including zero; 161 frames, accelerated looping playback.

Regenerate from the repository root after installing `requirements-analysis.txt`:

```sh
OPENBLAS_NUM_THREADS=2 .venv/bin/python scripts/record_demo.py
```

Pass `--netlogo /path/to/netlogo` for another installation. The recorder also accepts `--layout`, `--mode`, `--seed`, `--steps` and `--frame-every`.

Only the selected GIF and still preview are published. Raw frames, complete CSV histories, initial configuration, model snapshots and the capture manifest stay under the ignored `runs/documentation/` folder. The research analyses remain **Pending publication**.

En español: el GIF procede de una corrida real, con vistas exportadas por NetLogo y curvas sincronizadas con su historial. La captura estática corresponde a esa misma grabación. Los datos completos se conservan localmente; los análisis científicos siguen **Pendientes de publicar**.
