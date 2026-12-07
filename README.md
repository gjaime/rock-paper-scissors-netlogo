# Rock, Paper, Scissors — NetLogo

[Español](README.es.md)

A reproducible 2D population model for **NetLogo 7.0.4**, with two initial layouts, two movement modes and two interaction rules. Defaults: 200 agents per species in a periodic 100 × 100 world. The interface and code are in English; the Info tab also contains Spanish instructions.

**Extended models: 5 and 15 species**

All three models belong to this repository. The extended variants share the agent engine in `models/cyclic-competition.nls` and the rule definitions in `models/rulesets.nls`:

| Open in NetLogo | Agents per species | Initial total | Default periodic universe | Filled rectangle per species |
| --- | ---: | ---: | --- | --- |
| `rock-paper-scissors.nlogox` | 200 | 600 | 100 × 100 | 10 × 20, interior Y |
| `rock-paper-scissors-lizard-spock.nlogox` | **150** | **750** | **159 × 159** | **10 × 15**, interior ring |
| `rock-paper-scissors-15.nlogox` | **100** | **1,500** | **295 × 295** | **10 × 10**, interior ring |

RPSLS was created by [Sam Kass and Karen Bryla](https://www.samkass.com/theories/RPSSL.html) and popularized by *The Big Bang Theory*. Rock defeats scissors and lizard; scissors defeat paper and lizard; paper defeats rock and Spock; lizard defeats paper and Spock; Spock defeats rock and scissors. The [15-species variant is by David C. Lovelace](https://www.umop.com/rps15.htm).

Both rule sets can be represented by an ordered cycle: each species defeats the next `(n − 1) / 2` entries, wrapping at the end. The orders used here are:

- **5:** rock, scissors, lizard, paper, Spock. Each has two wins and two losses.
- **15:** rock, fire, scissors, snake, human, tree, wolf, sponge, paper, air, water, dragon, devil, lightning, gun. Each has seven wins and seven losses.

In the extended models, `agents-per-species` sets the equal starting populations. `initial-layout` selects `rectangular-clusters` or `random`; `kill-?` selects elimination or conversion. Group centers are equally spaced on a circle with radius 35% of the world side. Automatic sizing targets at most 3% global occupancy, then enlarges until **every pair of rectangles is separated by at least `min-cluster-gap` (30 by default), including through the periodic boundaries**. The default minimum distances between occupied patch centers are 45 and approximately 30.48 patches. Random layouts use distinct initial patches throughout the world; automatic sizes are 159 × 159 and 224 × 224 respectively. The view remains 750 × 750 pixels in both variants.

Setup freezes the seed, populations, rules, layout and movement settings. **New seed and setup** starts a new seed; **Save run CSV** exports every species, counters and the full initial configuration into `runs/`, using a timestamp plus `rpsls` or `rps15`. The configuration includes the dominance rules, colors, shapes, cluster bounds, density and measured minimum cluster separation. Keep the `models/` folder beside the model files.

With more than three species, **the first extinction does not generally determine the eventual winner**. A definitive winner is inferred only when one remaining species defeats every other survivor; otherwise the outcome remains unresolved. Simultaneous first extinctions are all recorded. Interactive runs stop at fixation or `max-steps` (60,000 by default); `go-for-horizon` continues to the exact limit and `go-for-outcome` can stop once a winner is inferable.

The extended exports have their own species-aware analysis command:

```sh
.venv/bin/python -m analysis.analyze_cyclic_run runs/RUN-ID-rps15-populations.csv \
  --output runs/analysis/rps15-example
```

It validates the trajectory against its frozen configuration and writes population curves, a species-fraction heatmap and a JSON summary with first losses, winner basis and final diversity. The existing `scripts.run_batch` and three-species fitting/oscillation tools below currently target the classic model.

**Dominance diagrams for the extended variants**

Arrows point from **winner to loser** and name the relationship: for example, rock “crushes” scissors and lizard “poisons” Spock. Equal species tie.

**5 species — all 10 distinct matchups**

```mermaid
flowchart LR
    rock["Rock"]
    scissors["Scissors"]
    lizard["Lizard"]
    paper["Paper"]
    spock["Spock"]
    rock -->|"crushes"| scissors
    rock -->|"crushes"| lizard
    scissors -->|"decapitate"| lizard
    scissors -->|"cut"| paper
    lizard -->|"eats"| paper
    lizard -->|"poisons"| spock
    paper -->|"disproves"| spock
    paper -->|"covers"| rock
    spock -->|"vaporizes"| rock
    spock -->|"smashes"| scissors
    style rock fill:#fed7aa,stroke:#334155,color:#111827
    style paper fill:#bae6fd,stroke:#334155,color:#111827
    style scissors fill:#fbcfe8,stroke:#334155,color:#111827
```

<details>
<summary>15 species — complete graph of all 105 matchups</summary>

Every node has seven outgoing arrows (wins) and seven incoming arrows (losses). The circular order above is a compact representation of these same 105 relationships. Labels summarize [David C. Lovelace’s RPS-15 relationship descriptions](https://www.umop.com/rps15.htm).

```mermaid
flowchart LR
    rock["Rock"]
    fire["Fire"]
    scissors["Scissors"]
    snake["Snake"]
    human["Human"]
    tree["Tree"]
    wolf["Wolf"]
    sponge["Sponge"]
    paper["Paper"]
    air["Air"]
    water["Water"]
    dragon["Dragon"]
    devil["Devil"]
    lightning["Lightning"]
    gun["Gun"]
    rock -->|"extinguishes"| fire
    rock -->|"crushes"| scissors
    rock -->|"crushes"| snake
    rock -->|"crushes"| human
    rock -->|"blocks growth of"| tree
    rock -->|"crushes"| wolf
    rock -->|"crushes"| sponge
    fire -->|"melts"| scissors
    fire -->|"burns"| snake
    fire -->|"burns"| human
    fire -->|"burns"| tree
    fire -->|"burns"| wolf
    fire -->|"burns"| sponge
    fire -->|"burns"| paper
    scissors -->|"cut"| snake
    scissors -->|"cut"| human
    scissors -->|"carve"| tree
    scissors -->|"cut"| wolf
    scissors -->|"cut"| sponge
    scissors -->|"cut"| paper
    scissors -->|"swish through"| air
    snake -->|"bites"| human
    snake -->|"nests in"| tree
    snake -->|"bites"| wolf
    snake -->|"swallows"| sponge
    snake -->|"nests in"| paper
    snake -->|"breathes"| air
    snake -->|"drinks"| water
    human -->|"plants"| tree
    human -->|"tames"| wolf
    human -->|"cleans with"| sponge
    human -->|"writes"| paper
    human -->|"breathes"| air
    human -->|"drinks"| water
    human -->|"slays"| dragon
    tree -->|"shelters"| wolf
    tree -->|"outlives"| sponge
    tree -->|"becomes"| paper
    tree -->|"produces"| air
    tree -->|"drinks"| water
    tree -->|"shelters"| dragon
    tree -->|"imprisons"| devil
    wolf -->|"chews"| sponge
    wolf -->|"chews"| paper
    wolf -->|"breathes"| air
    wolf -->|"drinks"| water
    wolf -->|"outruns"| dragon
    wolf -->|"bites"| devil
    wolf -->|"outruns"| lightning
    sponge -->|"soaks"| paper
    sponge -->|"uses pockets of"| air
    sponge -->|"absorbs"| water
    sponge -->|"cleanses"| dragon
    sponge -->|"cleanses"| devil
    sponge -->|"conducts"| lightning
    sponge -->|"cleans"| gun
    paper -->|"fans"| air
    paper -->|"floats on"| water
    paper -->|"rebukes"| dragon
    paper -->|"rebukes"| devil
    paper -->|"defines"| lightning
    paper -->|"outlaws"| gun
    paper -->|"covers"| rock
    air -->|"evaporates"| water
    air -->|"freezes"| dragon
    air -->|"chokes"| devil
    air -->|"creates"| lightning
    air -->|"tarnishes"| gun
    air -->|"erodes"| rock
    air -->|"extinguishes"| fire
    water -->|"drowns"| dragon
    water -->|"drowns"| devil
    water -->|"conducts"| lightning
    water -->|"rusts"| gun
    water -->|"erodes"| rock
    water -->|"extinguishes"| fire
    water -->|"rusts"| scissors
    dragon -->|"commands"| devil
    dragon -->|"breathes"| lightning
    dragon -->|"resists"| gun
    dragon -->|"rests on"| rock
    dragon -->|"breathes"| fire
    dragon -->|"resists"| scissors
    dragon -->|"spawns"| snake
    devil -->|"casts"| lightning
    devil -->|"resists"| gun
    devil -->|"hurls"| rock
    devil -->|"breathes"| fire
    devil -->|"resists"| scissors
    devil -->|"eats"| snake
    devil -->|"possesses"| human
    lightning -->|"melts"| gun
    lightning -->|"splits"| rock
    lightning -->|"ignites"| fire
    lightning -->|"melts"| scissors
    lightning -->|"strikes"| snake
    lightning -->|"strikes"| human
    lightning -->|"splits"| tree
    gun -->|"targets"| rock
    gun -->|"fires"| fire
    gun -->|"outclasses"| scissors
    gun -->|"shoots"| snake
    gun -->|"shoots"| human
    gun -->|"targets"| tree
    gun -->|"shoots"| wolf
    style rock fill:#fed7aa,stroke:#334155,color:#111827
    style paper fill:#bae6fd,stroke:#334155,color:#111827
    style scissors fill:#fbcfe8,stroke:#334155,color:#111827
```

</details>

To run **100 trials per combination**, 400 total, with a **60,000-step limit** and fresh seeds that are distinct across the entire suite:

```sh
.venv/bin/python -m scripts.run_extended_batch --runs 100 --max-steps 60000
```

Defaults are 150 agents per species in RPSLS, 100 in RPS-15 and rectangular clusters. Elimination stops at fixation or the limit; conversion retains the full window, including any post-fixation tail. Use `--layout random` for random placement or `--master-seed INTEGER` to reproduce the schedule. Two cells run concurrently by default, each using three NetLogo workspaces and up to 4 GB of heap; `--jobs` and `--threads` adjust concurrency.

The ignored `runs/extended-suite-TIMESTAMP/` folder retains seeds, model/code snapshots and hashes, BehaviorSpace tables and all three CSVs per trial. `progress.json` reports completed exports. On completion, `analysis/SUMMARY.md`, `SUMMARY.es.md`, `suite-summary.json` and PNG/PDF comparisons are generated; each cell also has its metrics and plots.

The summary records the **entire extinction order**, first and second losers, observed or inferred winners, coexistence, diversity and descriptive spectral peaks from the final window without new extinctions. Ties are retained and unobserved extinctions remain censored. Each rank has frequencies over all trials and over observed untied outcomes, marginal Wilson intervals and exploratory comparisons with **1/5 or 1/15**; the eight comparisons receive Holm adjustment. Sparse expected counts use a multinomial Monte Carlo test. Fixed cluster assignments can break spatial symmetry: these references are hypotheses to test rather than guaranteed probabilities. First and second losers are dependent; uniform marginal frequencies do not imply a uniform second loser conditional on the first.

Regenerate the summary without rerunning simulations:

```sh
.venv/bin/python -m analysis.analyze_extended_batch runs/extended-suite-TIMESTAMP
```

**Matched random-placement study and final decay report**

To add **300 random-placement trials per combination** (1,200 new trials), retaining an existing 100-per-cell cluster suite as a separate control:

```sh
.venv/bin/python -m scripts.run_extended_batch --runs 300 --layout random --max-steps 60000 \
  --reference-suite runs/extended-suite-CLUSTER-TIMESTAMP \
  --share-with runs/extended-suite-CLUSTER-TIMESTAMP --workspace-budget 8
```

`--reference-suite` fixes each universe to its actual baseline size (159 × 159 for RPSLS and 295 × 295 for RPS-15), preserving population and density while changing placement. New seeds are distinct both within the new suite and from every reference trial. This matched RPS-15 random world is larger than the ordinary automatically sized random default. `--share-with` reserves workspaces for the existing suite; cells start as capacity becomes available and the chosen thread count is recorded before each cell starts. There are 1,600 trials overall, kept in eight cohorts: 100 cluster and 300 random trials for each variant/mode.

After simulation and validation, the runner uses its archived analysis source to create `analysis/study-report/REPORT.md` and `REPORT.es.md`, `study-report.json`, outcome comparisons, and PNG/PDF figures. For **every elimination trial**, it fits the total and each species with exponential, hyperbolic and decreasing logistic candidates. Outputs include raw and population-normalized parameters, RMSE, R², descriptive AICc, residual correlation, fit status and the preferred descriptive model. Constant or insufficient-decline curves are flagged; incomplete logistic inflections are not treated as identified parameter estimates.

Fits use the same observed time window and fixed sampling grid within a variant. Population thresholds and plateau durations use all original steps, with missing crossings retained as censored observations. Between-layout parameter comparisons use the same model family, 2,000 bootstrap resamples of independent runs, and Mann–Whitney distribution tests with Holm correction in separate total/species families. The report distinguishes variability between trials from uncertainty of one trajectory; non-significance does not demonstrate equivalence. Cross-variant causal claims remain limited by their different total populations and densities.

Interrupted suites can resume with `python -m scripts.run_extended_batch --resume runs/SUITE`. Complete export triples and their original seeds are preserved; missing trials run from copied model snapshots with only the remaining seeds. Partial files are moved to an `interrupted/` archive, and original models, raw tables and logs are retained. Each recovery records its controller source and input hashes. Use a persistent process manager for unattended runs; resuming an already active runner is rejected.

To regenerate the comparative report from completed suites:

```sh
.venv/bin/python -m analysis.report_extended_study runs/CLUSTER-SUITE runs/RANDOM-SUITE
```

**Why build this in NetLogo?**

This is an academic project for exploring how a familiar game with a few local rules can produce collective population dynamics. NetLogo lets us follow individual agents, inspect their encounters and see the resulting population curves in the same experiment. This connects the microscopic rules to macroscopic patterns, the central idea of [agent-based modeling](https://www.netlogo.org/about/).

The aim is to ask reproducible questions: how does initial separation affect the onset of encounters? What changes when a loser disappears or changes species? How do coexistence, extinction, oscillation periods, amplitudes and phase offsets vary across seeds, densities and observation windows? The saved trajectories and initial settings support that analysis.

**Rock, paper, scissors: the rules**

In the classic two-player game, both players choose a gesture simultaneously:

- **Rock crushes scissors.**
- **Scissors cut paper.**
- **Paper covers rock.**

Equal gestures tie. Each gesture beats one option and loses to another, forming a cycle. The arrows point **from winner to loser**:

```mermaid
flowchart LR
    rock["Rock"] -->|crushes| scissors["Scissors"]
    scissors -->|cut| paper["Paper"]
    paper -->|covers| rock
    style rock fill:#fed7aa,stroke:#c2410c,color:#111827,stroke-width:2px
    style paper fill:#bae6fd,stroke:#0284c7,color:#111827,stroke-width:2px
    style scissors fill:#fbcfe8,stroke:#be185d,color:#111827,stroke-width:2px
```

In this model, an agent's current species is its choice in each paired encounter. Equal species stay unchanged. With different species, `kill-?` selects whether the loser dies or adopts the winner's species.

Both recordings use 200 agents per species, rectangular Y clusters, seed 42 and a periodic 100 × 100 world. Native NetLogo world frames are shown beside population curves from the same run. Playback is accelerated.

**Elimination — `kill-?` on**

![Recorded NetLogo elimination simulation: agents disappear and total population falls](docs/images/elimination.gif)

2,000 simulation steps, sampled every 20 steps. Rival encounters eliminate the losing agent, so the total population decreases. [Still preview](docs/images/elimination.png).

**Conversion — `kill-?` off**

![Recorded NetLogo conversion simulation: populations oscillate while the total stays constant](docs/images/simulation.gif)

4,000 simulation steps, sampled every 25 steps. Rival encounters convert the losing agent; species populations fluctuate while the total stays at 600. [Still preview](docs/images/simulation.png).

[Recording details and reproduction](docs/images/README.md)

**Project layout**

| Path | Contents |
| --- | --- |
| `rock-paper-scissors.nlogox`, `rock-paper-scissors.nls` | NetLogo model and agent rules |
| `models/` | Shared movement for all models, plus the extended agent engine and dominance rules |
| [analysis/](analysis/README.md) | Population analysis code |
| `scripts/` | Batch simulations and GIF recording |
| `tests/` | Automated checks |
| `docs/images/` | Published demonstrations |
| `runs/` | Local datasets and generated results; excluded from Git |

Run the Python module commands below from the project root. Analysis code is versioned in `analysis/`; generated research outputs remain local under `runs/analysis/` and **Pending publication**.

Create a `runs` folder beside the model if it is missing (`mkdir -p runs`). The whole folder is excluded by `.gitignore`.

Open **`rock-paper-scissors.nlogox`**, keeping `rock-paper-scissors.nls` and the `models/` folder beside it. NetLogo's bundled CSV extension is sufficient; Python is only needed for the optional analysis tools.

1. Select **`initial-layout`**, **`movement-mode`** and **`kill-?`**.
2. Press **Setup**, then **Run / pause**. **Step** advances one tick.
3. Read the population plots, counters and visible log.
4. Press **Save run CSV** to save the trajectory, summary and initial configuration in `runs/`, using the Setup timestamp automatically. No filename or folder dialog appears.

**Initial layouts**

| `initial-layout` | Placement |
| --- | --- |
| `interior-Y` | Filled rectangular clusters: rock upper left, scissors upper right, paper below the center |
| `random` | Uniform placement throughout the world, without replacement: one agent per initial patch |

The default Y uses 10-column × 20-row rectangles. In a 100 × 100 world, rock occupies x=21–30, y=54–73; scissors x=69–78, y=54–73; paper x=45–54, y=12–31. Group centers are approximately 120° apart on a circle of radius 28% of the side, about 48 patches apart under periodic distances. Other populations retain ten columns and enough rows; the last row may be partial. Setup rejects Y formations that overlap or reach the boundary.

Rock is an orange **circle**, paper a blue **square**, and scissors a pink **X**. Drawn size affects appearance only. Agents are turtles; patches are spatial cells. With 200 agents per species, each species initially occupies 200 distinct patches within a 10,000-patch universe.

**Movement: random walks or prey seeking**

All three variants offer the same movement controls, implemented in `models/movement.nls`:

| Control | Default | Meaning |
| --- | --- | --- |
| `movement-mode` | `random` | Uniform random walk, or `hunt-prey` to favor approaching prey |
| `vision-radius` | 20 | Detection distance in patches; **0 searches the entire world** |
| `attraction-strength` | 2 | Distance bias from 0 to 5; **0 reproduces the original random walk exactly** |

In `hunt-prey`, each agent selects the nearest agent of a species it can defeat, within its detection radius. Equal-distance targets are chosen randomly. An agent with no visible prey takes a uniform random step. Each species can both hunt its prey and be hunted by its predators; there is no separate fleeing rule.

This is a probabilistic attraction, rather than a physical gravity force. For each of the eight neighboring cells $c$, the probability of choosing it is proportional to $e^{-a d(c,p)}$, where $a$ is `attraction-strength` and $p$ is the selected prey's position at the start of the tick. Larger values favor cells closer to the target; every direction retains positive probability. Agents keep the same one-neighbor step, and all choose their destinations before anyone moves. Residual randomness permits encounters without forcing equal-speed agents into a deterministic chase.

Target selection and step probabilities use the shortest periodic Euclidean distance, including across seams, as provided by NetLogo's [distance](https://docs.netlogo.org/dict/distance.html) and [in-radius](https://docs.netlogo.org/dict/in-radius.html) primitives. Setup freezes all movement controls. The run's configuration CSV records `movement_mode`, `vision_radius_patches`, `vision_scope`, `attraction_strength` and the movement rule.

Select `hunt-prey`, leave radius 20 and strength 2, then press **Setup** and **Run / pause** to try it. Both layouts and both interaction rules remain available. The published GIFs and existing studies use `random` movement.

Both Python batch runners accept `--movement-mode hunt-prey --vision-radius 20 --attraction-strength 2`. Their default remains `random`; the existing BehaviorSpace protocols explicitly select it. Snapshots include the movement source, and resuming a suite retains its original settings. Layout-comparison tools reject mixed movement dynamics; older exports without movement fields are read as random walks. To compare movement itself, hold the population, universe, layout and interaction rule fixed, and treat movement as the experimental factor.

**Interactions and time**

At each tick all agents first move to one of eight neighboring patches according to the selected movement rule. A diagonal is one lattice step. Both axes wrap. Only sharing a destination patch counts as contact; crossing paths or exchanging patches does not count.

Each occupied patch shuffles its agents into disjoint pairs. Each agent participates at most once per tick; an unpaired agent does not fight. Each pair follows the dominance cycle above; equal species tie.

| `kill-?` at Setup | Decisive encounter | Total population |
| --- | --- | --- |
| on, default | The loser dies | Decreases |
| off | The loser adopts the winning species, color and shape | Stays equal to the initial total: 3n for equal initial populations |

There are no births, mutations or spontaneous deaths. Conversion can produce fluctuations or oscillations; their appearance is an experimental outcome. A run stops when one species remains (**fixation**) or reaches the step limit (**step-limit**, with an **unresolved** winner). Complete extinction is impossible. An extinction step of `-1` means extinction has not been observed; an initially absent species has extinction step `0`.

**Connection to Lotka–Volterra predator–prey models**

Both approaches study how interactions change population abundances and can produce fluctuations with phase differences. The [classic two-species Lotka–Volterra model](https://cmp.phys.ufl.edu/PHZ4710/files/unit5/Lotka-Volterra.html) couples prey growth and consumption with predator growth through feeding and predator mortality. Here, each of three species both defeats one rival and loses to another.

| Aspect | Classic predator–prey Lotka–Volterra | This simulation |
| --- | --- | --- |
| Interaction structure | One prey species and one predator species | Three species in a cyclic dominance relationship |
| Representation | Deterministic, continuous population equations with well-mixed interactions | Finite agents, random or prey-seeking movement, local pairings and discrete steps |
| Population changes | Prey reproduction, predation, predator reproduction and natural predator mortality | Encounter-driven elimination or conversion; no intrinsic births or spontaneous deaths |
| Total population | Generally changes | Decreases with elimination; stays constant with conversion |

The conversion rule has a closer population-level connection to **three-species cyclic Lotka–Volterra competition**, studied for example by [Reichenbach, Mobilia and Frey (2006)](https://arxiv.org/abs/q-bio/0605042). Spatial arrangement and finite-agent randomness remain explicit here. Comparing population curves, diversity, phase relationships and extinction times helps explore the consequences of those assumptions; similar-looking oscillations alone do not establish equivalent dynamics.

<details>
<summary>Optional: a mean-field connection</summary>

Let $R$, $P$ and $S$ be the rock, paper and scissors populations. If encounters are well mixed and all decisive pair types share an effective rate $k$, the conversion rules suggest:

$$
\begin{aligned}
\frac{dR}{dt} &\approx kR(S-P), \\
\frac{dP}{dt} &\approx kP(R-S), \\
\frac{dS}{dt} &\approx kS(P-R).
\end{aligned}
$$

Gains and losses cancel, giving $d(R+P+S)/dt=0$. Under the corresponding elimination approximation, each decisive encounter removes one agent:

$$
\frac{d(R+P+S)}{dt} \approx -k(RP+PS+SR).
$$

These approximations provide a bridge to population equations. The NetLogo simulation resolves local encounters directly, retaining spatial correlations, discrete counts and random fluctuations.

</details>

**Controls and reproducibility**

| Control | Default | Meaning |
| --- | ---: | --- |
| `initial-rocks`, `initial-papers`, `initial-scissors` | 200 each | Nonnegative integers, at least one agent overall |
| `initial-layout` | `interior-Y` | Rectangular clusters or random placement |
| `movement-mode` | `random` | Random walk or `hunt-prey` |
| `vision-radius` | 20 | Prey detection radius; 0 means global |
| `attraction-strength` | 2 | Hunting distance bias; 0 gives the exact random baseline |
| `kill-?` | on | Elimination on; conversion off |
| `auto-world-size?` | on | Approximately 6% initial occupancy, increasing size if Y geometry requires it |
| `world-side` | 100 | Patches per side; manual when automatic sizing is off |
| `seed` | editable | Random placement, movement and pairing seed |
| `max-steps` | 20,000 | Maximum simulated ticks |
| `log-every` | 100 | Visible log interval; the final step is also printed |
| `show-log?` | on | Visible log and automatic final summary |
| `save-history?` | on | Retain every step, including zero, for CSV export |

**Setup freezes the layout, movement controls, interaction rule, initial counts, seed, step limit and history setting for that run.** Changing `kill-?`, `initial-layout` or any movement control requires another Setup. Visible log controls can be changed while paused. The same seed and settings reproduce the trajectory in the tested NetLogo version. Y positions are fixed; random positions depend on the seed.

Automatic sizing starts at `ceil(sqrt(initial total / 0.06))`, with a minimum of 30, then enlarges until the selected layout fits. With 600 agents the universe is 100 × 100. With 3,000 agents it is 230 × 230 for Y clusters and 224 × 224 for random placement. The view remains 750 × 750 pixels; each plot is 850 × 350 pixels.

**Saving data**

**Save run CSV** saves directly into `runs/`. **File → Save** saves the NetLogo model itself. The timestamp is local system time at Setup, formatted `YYYY-MM-DD_HH-mm-ss-SSS`. Re-saving a run refreshes its three files; a numeric suffix avoids a filename already used by another export.

| Suffix | Contents |
| --- | --- |
| `-populations.csv` | Every step from zero: populations, total, deaths, encounters and conversions, per-step and cumulative |
| `-summary.csv` | Last observed state, extinction steps, timestamp, initial counts, seed, layout and interaction mode |
| `-config.csv` | Immutable `parameter,value` snapshot: universe dimensions and patch count, occupied patches per species, density, seed, NetLogo version, periodic boundaries, layout, movement settings, rules and shapes |

Export before Setup or closing NetLogo: **disk saving still requires pressing Save run CSV**. Move all three files together if organizing runs into a folder. Older population CSV files remain readable. The analysis tool discovers matching configuration and summary files beside the population CSV.

**Repeated experiments**

The default batch runs **200 elimination trials**, with 200 agents per species, random placement in a periodic 100 × 100 world, and a different random seed for every trial. It stops each trial at the **first species extinction**, records the first loser and deduces the eventual winner from the two remaining species. The safety limit is 100,000 steps; trials with three species still present remain unresolved.

After installing the analysis dependencies listed below, run:

```sh
.venv/bin/python -m scripts.run_batch --runs 200
```

Each invocation draws a new random master seed and samples distinct 31-bit trial seeds. A timestamped `runs/batch-*` folder contains `seeds.csv`, `manifest.json`, a snapshot of the model, the BehaviorSpace table, every trajectory/configuration/summary CSV, `run-outcomes.csv`, and `batch-results.png`/`.pdf`. The plots show winner and first-loser frequencies with marginal 95% Wilson intervals, first-extinction times and predicted survivor counts. All these generated data stay under the ignored `runs/` folder.

Use `--master-seed INTEGER` to reproduce a seed schedule, `--layout interior-Y` for clusters, or `--runs NUMBER` to change the batch size. To regenerate plots without new simulations, use `.venv/bin/python -m scripts.run_batch --analyze-only runs/batch-TIMESTAMP`. Only random layouts with equal initial counts justify the 1/3 symmetry comparison; inferred winners and observed fixation are recorded separately.

Tools → BehaviorSpace also includes **`200-first-loss-random-kill`**, using NetLogo's `new-seed` before every Setup and the same early stopping rule. Its individual CSV files save automatically into `runs/`; choose a table destination inside `runs/` as well. The Python runner additionally guarantees no repeated seeds within the batch and preserves the exact seed schedule and model snapshot.

For **200 conversion runs of exactly 30,000 steps**, with fresh distinct random seeds:

```sh
.venv/bin/python -m scripts.run_batch --mode convert --runs 200 --max-steps 30000
```

This uses 200 agents per species, random placement and `kill-?` off. Unlike the elimination batch, it continues to the requested horizon even after fixation, preserving every step from zero. Population remains 600. The native BehaviorSpace equivalent is `200-horizon-random-convert`. Its `go-for-horizon` procedure only changes batch stopping; interactive Run still stops at fixation.

Each `runs/batch-convert-*` folder includes all 600 individual CSV files and an automatic analysis: `analysis/run-metrics.csv`, `species-metrics.csv`, `time-block-metrics.csv`, 200 per-run JSON reports, `ensemble-dynamics.csv`, `batch-results.png`/`.pdf`, and frequency/phase diagnostics. Spectra use coexistence windows; post-extinction tails do not enter frequency estimates. Equal-duration blocks show temporal changes. First-extinction times are right-censored at the observation horizon. Spectral peaks and harmonic fits are descriptive, with the number of cycles and fit quality reported. Reanalyze with `python -m scripts.run_batch --analyze-only FOLDER` or `python -m analysis.analyze_conversion_batch FOLDER`.

To compare **elimination plateaus and decay shapes**, run another batch with `--layout interior-Y`, then:

```sh
.venv/bin/python -m analysis.compare_decay_batches runs/RANDOM-BATCH runs/CLUSTER-BATCH \
  --output runs/analysis/elimination-layout-comparison
```

The comparison records first death, time to 1%, 10%, 50% and 90% population loss, decline widths and bootstrap intervals across seeds. It plots absolute time, alignment at 10% loss, and additional scaling by the 10%-to-50% loss duration. Only windows observed in every run are used. Per-run exponential, hyperbolic and decreasing logistic fits share the same sample grid; their scores are descriptive because residuals are autocorrelated. Separate species plots show whether fixed Y arms affect the species differently.

Tools → BehaviorSpace includes `100-runs` (Y + elimination), `100-runs-random-kill`, `100-runs-clusters-convert`, and `100-runs-random-convert`. Each uses seeds 1–100, 200 agents per species, automatic sizing and a 20,000-step limit. `100-trajectories` records every tick for the default Y + elimination case; edit its settings for other combinations. `smoke-test` and `smoke-test-random-convert` are short checks.

BehaviorSpace writes its own table CSV, including run timestamps, actual dimensions and conversion counters. It disables the visible log and in-memory history for efficiency. Run one configuration at a time to compare modes clearly:

```sh
mkdir -p runs
/opt/netlogo/lib/runtime/bin/java -Xmx1024m -XX:ActiveProcessorCount=2 \
  -Djava.awt.headless=true -Dnetlogo.extensions.dir=/opt/netlogo/extensions \
  --class-path '/opt/netlogo/lib/app/*' org.nlogo.headless.Main \
  --model "$PWD/rock-paper-scissors.nlogox" \
  --experiment 100-runs-random-convert --threads 1 \
  --table "$PWD/runs/batch.csv"
python3 -m analysis.summarize_batch runs/batch.csv --json runs/statistics.json
```

The standard-library summarizer counts each run once, using its last recorded tick, and reports observed outcomes, unresolved and incomplete runs, frequencies with Wilson intervals, and fixation times among resolved runs. Its separate `definitive_outcomes` section also classifies two-species states by the dominance rule. It reports mixed settings rather than treating them as the same experiment. Three-species unresolved runs remain in the denominator. Repeating a seed with identical settings repeats the same realization.

**Research results — Pending publication**

Selected analyses and scientific figures will be published here after review. Run datasets, generated analysis folders and local research logs are excluded from this initial release. The analysis scripts below are available to generate results from your own runs.

**Curve fitting and scientific figures**

The optional analysis needs Python 3.12+ and the pinned scientific packages:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
.venv/bin/python -m analysis.analyze_run runs/RUN-ID-populations.csv --output runs/analysis/curve-analysis
```

For each declining species curve and the total, it compares bounded, multistart nonlinear least-squares fits:

- Exponential: `c + a exp(-k t)`.
- Hyperbolic: `c + a / (1 + k t)`.
- Decreasing logistic: `c + a / (1 + exp(k (t - t0)))`.

Outputs include **`curves-and-fits.png`**, a vector **PDF**, **`fits.csv`**, **`predictions.csv`**, and **`fit-summary.json`** with parameters, RMSE, R², descriptive AICc, residual autocorrelation, optimizer bounds and software versions. The figure shows observations, candidate fits and residuals. Constant series and conversion or nonmonotonic series are plotted without forcing a decreasing fit.

These fits describe the recorded window. Serially correlated residuals make AICc a descriptive comparison rather than a calibrated likelihood test. A high R² does not establish the mechanism or an eventual winner.

For conversion runs, use `.venv/bin/python -m analysis.analyze_oscillations runs/RUN-ID-populations.csv`. It archives the input snapshot and reports dominant periods, phase offsets, amplitude, diversity and conversion rates in `runs/analysis/`. `analysis/compare_oscillations.py` compares two saved oscillation reports over the same time window.

**Verification**

Integration checks run against the actual NetLogo engine and bundled Java runtime:

```sh
/opt/netlogo/lib/runtime/bin/java -Xmx512m -XX:ActiveProcessorCount=2 \
  -Djava.awt.headless=true -Dnetlogo.extensions.dir=/opt/netlogo/extensions \
  --class-path '/opt/netlogo/lib/app/*' \
  tests/VerifyModel.java "$PWD/rock-paper-scissors.nlogox"
```

Run the same command with `tests/VerifyVariants.java` and `tests/VerifyExports.java` for the layout/conversion and export checks. Run `.venv/bin/python -m unittest discover -s tests -p 'test_*.py'` for the table, interface and synthetic curve-fit tests. Checks cover both interaction rules, constant total in conversion mode, both placements, random-layout reproducibility, initial separation through periodic seams, conversion of shapes, frozen configuration, complete history, timestamped CSV files, stopping conditions and recovery of a known logistic curve.

`tests/VerifyExtended.java` checks both extended models with the same Java command, passing `rock-paper-scissors-lizard-spock.nlogox` or `rock-paper-scissors-15.nlogox` instead of the classic model. It covers the requested population/world defaults, periodic cluster separation, every ordered matchup in both modes, conversion appearance, multi-species winner inference, reproducibility and dynamic CSV exports. Run the classic `VerifyExports.java` with `-Duser.language=es -Duser.country=MX` as well to exercise localized timestamps; English and Spanish month/AM-PM formats are supported.

`tests/VerifyMovement.java` takes any of the three model paths with the same Java command. It checks local/global prey selection, periodic distances, weighted steps, simultaneous planning, encounters, conservation, frozen movement metadata and seed replay. Twelve hashes captured before the movement change verify the complete original histories, agent states and RNG continuation for both layouts and interaction modes. Strength zero must also reproduce the random walk exactly.

`tests/VerifyHorizon.java` checks that fixed-horizon conversion reproduces ordinary movement before fixation, retains an absorbing tail, records extinction times and stops at the exact requested step. Batch analysis tests reject incomplete histories, population loss, inconsistent counters and spontaneous reappearance, and check plateau thresholds and the bootstrap comparison.

Adjust `/opt/netlogo` for another installation. See the official [BehaviorSpace guide](https://docs.netlogo.org/behaviorspace) for experiment management and command-line options.

**Development workflow**

Changes use `feature/<name>` branches and pull requests targeting `main`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and validation commands.
