"""Validate and plot the extended models' species-aware CSV exports."""
import argparse
import csv
import json
import math
import os
import tempfile
from pathlib import Path

from .movement import movement_settings


def csv_values(value):
    return next(csv.reader([value]))


def dominant_survivor(names, counts, beats):
    alive = [name for name, count in zip(names, counts) if count > 0]
    dominant = [name for name in alive if all(other == name or other in beats[name] for other in alive)]
    return dominant[0] if len(dominant) == 1 else 'unresolved'


def load_run(path):
    """Read dynamic species columns and their frozen rules; reject inconsistent data."""
    path = Path(path)
    if not path.name.endswith('-populations.csv'):
        raise ValueError('Expected a timestamped -populations.csv file.')
    config_path = path.with_name(path.name.replace('-populations.csv', '-config.csv'))
    with config_path.open(newline='', encoding='utf-8-sig') as stream:
        config = {row['parameter']: row['value'] for row in csv.DictReader(stream)}
    if config.get('schema_version') != 'cyclic-1':
        raise ValueError('This analyzer expects an extended-model cyclic-1 export.')
    movement_settings(config)
    names = csv_values(config['species_order_csv'])
    n = len(names)
    if n not in (5, 15) or len(set(names)) != n:
        raise ValueError('Expected five or fifteen distinct species.')
    beats = {name: set(csv_values(config['beats_' + name])) for name in names}
    for name in names:
        if name in beats[name] or len(beats[name]) != (n - 1) // 2 or not beats[name] <= set(names):
            raise ValueError('Invalid balanced dominance matrix.')
        for other in names:
            if name != other and ((other in beats[name]) == (name in beats[other])):
                raise ValueError('Every different-species pair must have exactly one winner.')
    initial = [int(value) for value in csv_values(config['initial_counts_csv'])]
    if len(initial) != n or any(value < 1 for value in initial):
        raise ValueError('Invalid initial counts.')
    mode = config['interaction_mode']
    if mode not in ('kill', 'convert'):
        raise ValueError('Unknown interaction mode.')
    with path.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        expected = ['step', *names, 'total', 'living_species', 'step_deaths', 'total_deaths',
                    'step_encounters', 'total_encounters', 'step_conversions', 'total_conversions']
        if reader.fieldnames != expected:
            raise ValueError('Population columns do not match the frozen species order.')
        rows = [{key: int(value) for key, value in row.items()} for row in reader]
    if not rows:
        raise ValueError('No population samples.')
    previous = None
    for step, row in enumerate(rows):
        counts = [row[name] for name in names]
        if row['step'] != step or any(value < 0 for value in row.values()):
            raise ValueError('Steps must be consecutive from zero and counts nonnegative.')
        if row['total'] != sum(counts) or row['total'] < 1 or row['living_species'] != sum(value > 0 for value in counts):
            raise ValueError('Population totals or living-species counter are inconsistent.')
        if row['total'] != sum(initial) - row['total_deaths']:
            raise ValueError('Deaths do not account for population change.')
        if mode == 'convert' and (row['total'] != sum(initial) or row['total_deaths'] != 0):
            raise ValueError('Conversion must conserve population.')
        if mode == 'kill' and row['total_conversions'] != 0:
            raise ValueError('Elimination cannot include conversions.')
        if row['step_deaths'] + row['step_conversions'] > row['step_encounters']:
            raise ValueError('Decisive actions exceed encounters.')
        if previous is None:
            if counts != initial or any(row[key] != 0 for key in expected[n + 3:]):
                raise ValueError('Initial state does not match configuration or has nonzero counters.')
        else:
            for name in names:
                if previous[name] == 0 and row[name] > 0:
                    raise ValueError('An extinct species cannot reappear.')
                if mode == 'kill' and row[name] > previous[name]:
                    raise ValueError('Elimination species counts cannot increase.')
            for counter in ('deaths', 'encounters', 'conversions'):
                if row['total_' + counter] != previous['total_' + counter] + row['step_' + counter]:
                    raise ValueError('Cumulative counters are inconsistent.')
            if row['step_encounters'] > previous['total'] // 2:
                raise ValueError('Encounters exceed disjoint pairing capacity.')
        previous = row
    return config, names, beats, rows


def describe(config, names, beats, rows):
    extinctions = {name: next((row['step'] for row in rows if row[name] == 0), None) for name in names}
    observed = [value for value in extinctions.values() if value is not None]
    first = min(observed) if observed else None
    last = rows[-1]
    counts = [last[name] for name in names]
    proportions = [value / last['total'] for value in counts if value > 0]
    winner = dominant_survivor(names, counts, beats)
    return {
        **movement_settings(config),
        'ruleset': config['ruleset'], 'seed': int(config['seed']),
        'steps': last['step'], 'interaction_mode': config['interaction_mode'], 'layout': config['layout'],
        'world_width': int(config['world_width']), 'world_height': int(config['world_height']),
        'initial_total': rows[0]['total'], 'final_total': last['total'],
        'final_counts': dict(zip(names, counts)), 'extinction_steps': extinctions,
        'first_loss_step': first,
        'first_losers': [name for name in names if first is not None and extinctions[name] == first],
        'definitive_winner': winner,
        'outcome_basis': ('observed-fixation' if len(proportions) == 1 else
                          'inferred-dominates-all-survivors' if winner != 'unresolved' else 'unresolved'),
        'final_shannon_diversity': -sum(p * math.log(p) for p in proportions),
        'final_effective_species': math.exp(-sum(p * math.log(p) for p in proportions)),
        'total_deaths': last['total_deaths'], 'total_conversions': last['total_conversions'],
    }


def analyze(path, output):
    config, names, beats, rows = load_run(path)
    report = describe(config, names, beats, rows)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'rps-matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    steps = [row['step'] for row in rows]
    populations = np.array([[row[name] for row in rows] for name in names])
    fig, axes = plt.subplots(3, 1, figsize=(13, 12), constrained_layout=True)
    colors = plt.get_cmap('tab20')(np.linspace(0, 1, len(names)))
    for name, values, color in zip(names, populations, colors):
        axes[0].plot(steps, values, label=name, color=color, linewidth=1)
    axes[0].legend(ncol=5, fontsize=8)
    axes[0].set(ylabel='Agents', title=f"{config['ruleset'].upper()} | {config['interaction_mode']} | seed {config['seed']}")
    axes[1].plot(steps, [row['total'] for row in rows], color='black')
    axes[1].set(ylabel='Total agents', xlabel='Step')
    mesh = axes[2].pcolormesh(np.arange(len(rows) + 1) - .5, np.arange(len(names) + 1) - .5,
                              populations / np.array([row['total'] for row in rows]), vmin=0, vmax=1,
                              shading='flat', cmap='viridis')
    axes[2].set(yticks=range(len(names)), yticklabels=names, xlabel='Step', ylabel='Species')
    fig.colorbar(mesh, ax=axes[2], label='Fraction of total')
    for suffix in ('png', 'pdf'):
        fig.savefig(output / ('populations.' + suffix), dpi=150)
    plt.close(fig)
    (output / 'summary.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output', type=Path, default=Path('runs/analysis/cyclic-run'))
    args = parser.parse_args()
    report = analyze(args.csv, args.output)
    print(f"{report['ruleset']}: {report['steps']} steps; winner={report['definitive_winner']}")
    print(f'Figures and summary: {args.output}')


if __name__ == '__main__':
    main()
