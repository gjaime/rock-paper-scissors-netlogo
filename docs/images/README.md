# Simulation recordings

These GIFs record real NetLogo 7.0.4 runs. World frames are exported directly by NetLogo with `export-view`; synchronized curves use each run's exact exported population history. The PNG previews are stills from the same recordings.

Both runs start with rectangular `interior-Y` clusters, 200 agents per species, a 100 × 100 periodic world and seed 42.

| Recording | Rule | Steps | Sample interval | Frames |
| --- | --- | ---: | ---: | ---: |
| [Elimination](elimination.gif) | `kill-?` on: losers die | 2000 | 20 steps | 101 |
| [Conversion](simulation.gif) | `kill-?` off: losers convert, total remains 600 | 4000 | 25 steps | 161 |

Playback is accelerated and loops. [Elimination still](elimination.png) · [Conversion still](simulation.png).

Regenerate from the repository root after installing `requirements-analysis.txt`:

```sh
OPENBLAS_NUM_THREADS=2 .venv/bin/python scripts/record_demo.py --mode kill --steps 2000 --frame-every 20 --output docs/images/elimination.gif
OPENBLAS_NUM_THREADS=2 .venv/bin/python scripts/record_demo.py
```

Pass `--netlogo /path/to/netlogo` for another installation. The recorder also accepts `--layout`, `--seed`, `--population` and `--fps`.

Only these selected demonstrations are published. Raw frames, complete CSV histories, initial configurations, model snapshots and capture manifests stay under the ignored `runs/documentation/` folder. The research analyses remain **Pending publication**.

En español: ambas grabaciones proceden de corridas reales, con vistas exportadas por NetLogo y curvas sincronizadas con su historial. Una muestra aniquilación y caída del total; la otra muestra conversión con total constante. Los datos completos se conservan localmente; los análisis científicos siguen **Pendientes de publicar**.
