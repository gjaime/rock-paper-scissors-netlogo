#!/usr/bin/env python3
"""Compare elimination plateaus and decline shapes across two seeded ensembles."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.special import expit
from .analyze_run import plt, fit_series, read_metadata, MODEL_COLORS
from .analyze_conversion_batch import describe, write_json, write_table
from .summarize_batch import read_final_rows
from .provenance import snapshot_analysis_code
from .movement import movement_signature

FRACTIONS = {'t99': .99, 't90': .90, 't75': .75, 't50': .50, 't25': .25, 't10': .10}
SERIES = ('rock', 'paper', 'scissors', 'total')
PALETTE = {'random': '#2e7f91', 'interior-Y': '#b16b26'}


def decline_metrics(t, y):
    t = np.asarray(t); y = np.asarray(y)
    if len(t) != len(y) or len(t) < 2 or np.any(np.diff(t) <= 0) or np.any(np.diff(y) > 0):
        raise ValueError('Expected a monotone decline and increasing steps.')
    changed = np.flatnonzero(y < y[0])
    result = {'first_death_step': int(t[changed[0]]) if len(changed) else None}
    for key, fraction in FRACTIONS.items():
        reached = np.flatnonzero(y <= fraction*y[0])
        result[key] = int(t[reached[0]]) if len(reached) else None
    result['t90_to_t50_steps'] = result['t50']-result['t90'] if result['t50'] is not None else None
    result['t90_to_t10_steps'] = result['t10']-result['t90'] if result['t10'] is not None else None
    if len(t) > 100 and np.array_equal(t, np.arange(len(t))):
        drops = y[:-100]-y[100:]; a = int(np.argmax(drops))
        result.update({'largest_100_step_loss': int(drops[a]), 'largest_100_step_loss_start': a})
    else:
        result.update({'largest_100_step_loss': None, 'largest_100_step_loss_start': None})
    return result


def prediction(model, t, parameters):
    c = parameters['asymptote']; a = parameters['amplitude']; k = parameters['rate_per_step']
    if model == 'exponential':
        return c+a*np.exp(-k*t)
    if model == 'hyperbolic':
        return c+a/(1+k*t)
    return c+a*expit(-k*(t-parameters['midpoint_step']))


def bootstrap_median_difference(left, right, rng, repetitions=2000):
    left = np.array([v for v in left if v is not None], dtype=float)
    right = np.array([v for v in right if v is not None], dtype=float)
    if not len(left) or not len(right):
        return None
    differences = np.median(rng.choice(right, (repetitions, len(right))), axis=1)-np.median(rng.choice(left, (repetitions, len(left))), axis=1)
    return {'difference_of_medians': float(np.median(right)-np.median(left)),
            'bootstrap_percentile_95': np.quantile(differences, [.025, .975]).tolist(),
            'resamples': repetitions, 'left_runs': len(left), 'right_runs': len(right)}


def compare(folders, output):
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    snapshot_analysis_code(output/'code')
    cohorts = {}; thresholds = []; species_thresholds = []; validated_rows = 0
    for folder in folders:
        folder = Path(folder).resolve(); manifest = json.loads((folder/'manifest.json').read_text())
        if cohorts and movement_signature(manifest) != movement_signature(next(iter(cohorts.values()))['manifest']):
            raise ValueError('Movement settings are confounded with layout.')
        layout = manifest['initial_layout']
        if manifest['interaction_mode'] != 'kill' or layout in cohorts:
            raise ValueError('Supply one elimination batch per layout.')
        records = read_final_rows(folder/'raw-results.csv'); entries = []
        if len(records) != manifest['requested_runs']:
            raise ValueError('Incomplete batch.')
        observed_seeds = [int(float(row['actual-seed'])) for row in records]
        if len(set(observed_seeds)) != len(records) or set(observed_seeds) != set(manifest['seeds']):
            raise ValueError('Unexpected or repeated seeds.')
        for raw in sorted(records, key=lambda r: int(float(r['[run number]']))):
            seed = int(float(raw['actual-seed'])); run = int(float(raw['[run number]']))
            path = folder/'individual'/(raw['run-id']+'-seed-'+str(seed)+'-populations.csv')
            data = np.loadtxt(path, delimiter=',', skiprows=1, ndmin=2)
            t = data[:, 0]; pop = data[:, 1:5]; initial = 3*manifest['initial_per_species']
            if data.shape[1] != 12 or not np.all(np.isfinite(data)) or np.any(data < 0) or np.any(data != np.floor(data)):
                raise ValueError('Invalid elimination trajectory: '+str(path))
            if not np.array_equal(t, np.arange(len(t))) or np.any(np.diff(pop, axis=0) > 0):
                raise ValueError('Nonmonotone elimination trajectory or missing ticks.')
            if not np.all(pop[:, 3] == pop[:, :3].sum(axis=1)) or not np.all(pop[:, 3]+data[:, 7] == initial):
                raise ValueError('Elimination population accounting failed.')
            if not np.array_equal(-np.diff(pop[:, 3]), data[1:, 6]) or np.any(data[:, 10:12] != 0):
                raise ValueError('Unexpected deaths or conversions.')
            if not np.array_equal(np.diff(data[:, 9]), data[1:, 8]):
                raise ValueError('Encounter accounting failed.')
            living = np.sum(pop[:, :3] > 0, axis=1)
            if not np.array_equal(living, data[:, 5]) or np.any(living[:-1] != 3):
                raise ValueError('Expected stopping at the first species extinction.')
            if int(t[-1]) != int(float(raw['ticks'])):
                raise ValueError('Terminal tick differs from BehaviorSpace.')
            metadata = read_metadata(path); config = metadata['configuration']
            if movement_signature(config) != movement_signature(manifest):
                raise ValueError('Run movement differs from its batch manifest.')
            expected = {'layout': layout, 'interaction_mode': 'kill', 'kill_mode': 'true',
                        'seed': str(seed), 'initial_total_agents': str(initial),
                        'world_width': '100', 'world_height': '100', 'world_patch_count': '10000',
                        'wrap_x': 'true', 'wrap_y': 'true'}
            for key, value in expected.items():
                if config.get(key) != value:
                    raise ValueError(f'Configuration mismatch: {path}: {key}.')
            if initial != 600 or not np.all(pop[0, :3] == 200):
                raise ValueError('This comparison requires 200 initial agents per species.')
            entry = {'layout': layout, 'run': run, 'seed': seed, 'source': str(path),
                     'source_sha256': metadata['source_sha256'], 'last_step': int(t[-1]),
                     **decline_metrics(t, pop[:, 3])}
            thresholds.append(entry)
            for j, name in enumerate(SERIES[:3]):
                species_thresholds.append({'layout': layout, 'run': run, 'seed': seed, 'species': name,
                                           **decline_metrics(t, pop[:, j])})
            entries.append({'metrics': entry, 'population': pop.copy()})
            validated_rows += len(data)
        cohorts[layout] = {'folder': str(folder), 'manifest': manifest, 'entries': entries}
    if set(cohorts) != {'random', 'interior-Y'}:
        raise ValueError('Expected random and interior-Y batches.')
    write_table(output/'run-decline-metrics.csv', thresholds)
    write_table(output/'species-decline-metrics.csv', species_thresholds)
    common_end = min(r['last_step'] for r in thresholds)
    aligned_end = min(r['last_step']-r['t90'] for r in thresholds)
    scaled_end = min(5., min((r['last_step']-r['t90'])/r['t90_to_t50_steps'] for r in thresholds))
    fit_indices = np.unique(np.rint(np.linspace(0, common_end, min(501, common_end+1))).astype(int))
    fit_rows = []; fits = []; curve_rows = []; grids = {}
    for layout, cohort in cohorts.items():
        entries = cohort['entries']
        absolute = np.array([r['population'][:common_end+1]/np.array([200, 200, 200, 600]) for r in entries])
        aligned = np.array([r['population'][r['metrics']['t90']:r['metrics']['t90']+aligned_end+1, 3]/600 for r in entries])
        scaled_grid = np.linspace(0, scaled_end, 501)
        scaled = np.array([np.interp(r['metrics']['t90']+scaled_grid*r['metrics']['t90_to_t50_steps'],
                                    np.arange(len(r['population'])), r['population'][:, 3]/600) for r in entries])
        grids[layout] = {'absolute': np.quantile(absolute, [.1, .5, .9], axis=0),
                         'aligned': np.quantile(aligned, [.1, .5, .9], axis=0),
                         'scaled': np.quantile(scaled, [.1, .5, .9], axis=0)}
        for coordinate, x, quantiles in [('absolute', np.arange(common_end+1), grids[layout]['absolute'][:, :, 3]),
                                         ('aligned_t90', np.arange(aligned_end+1), grids[layout]['aligned']),
                                         ('scaled_t90_to_t50', scaled_grid, grids[layout]['scaled'])]:
            curve_rows.extend({'layout': layout, 'coordinate': coordinate, 'time': float(a),
                               'population_fraction_q10': float(b), 'population_fraction_median': float(c),
                               'population_fraction_q90': float(d)} for a,b,c,d in zip(x, *quantiles))
        for index, record in enumerate(entries):
            y = record['population'][:common_end+1, 3]
            result = fit_series(fit_indices, y[fit_indices], floor=1)
            entry = {'layout': layout, 'run': record['metrics']['run'], 'seed': record['metrics']['seed'],
                     'best_model': result['best_model'], 'models': []}
            for model in result['models']:
                p = prediction(model['model'], np.arange(common_end+1), model['parameters'])
                clean = {k:v for k,v in model.items() if not k.startswith('_')}
                clean['full_window_rmse'] = float(np.sqrt(np.mean((y-p)**2)))
                clean['full_window_r_squared'] = float(1-np.sum((y-p)**2)/np.sum((y-np.mean(y))**2))
                entry['models'].append(clean)
                fit_rows.append({'layout': layout, 'run': entry['run'], 'seed': entry['seed'],
                                 'best_model': result['best_model'], 'model': model['model'],
                                 'full_window_rmse': clean['full_window_rmse'],
                                 'full_window_r_squared': clean['full_window_r_squared'],
                                 'aicc_descriptive': clean['aicc_descriptive'],
                                 'inflection_in_observed_window': clean['inflection_in_observed_window'],
                                 'residual_lag1_correlation_on_fit_grid': clean['residual_lag1_correlation'],
                                 'parameters': json.dumps(clean['parameters'], sort_keys=True)})
            fits.append(entry)
            if (index+1) % 50 == 0:
                print(f'{layout}: fit {index+1}/{len(entries)} total population curves.', flush=True)
    write_table(output/'curve-comparison.csv', curve_rows)
    write_table(output/'decay-fits.csv', fit_rows)
    write_json(output/'per-run-fits.json', fits)
    rng = np.random.default_rng(20261206)
    differences = {}
    for key in ['first_death_step', *FRACTIONS, 't90_to_t50_steps', 't90_to_t10_steps']:
        differences[key] = bootstrap_median_difference(
            [r[key] for r in thresholds if r['layout']=='random'],
            [r[key] for r in thresholds if r['layout']=='interior-Y'], rng)
    report = {'analyzed_at': datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds'),
              'batches': {layout: {'folder': c['folder'], 'runs': len(c['entries']),
                                  'master_seed': c['manifest']['master_seed']} for layout,c in cohorts.items()},
              'initial_agents_per_species': 200, 'world_side': 100,
              'common_absolute_window_steps': [0, common_end],
              'common_onset_aligned_window_steps': [0, aligned_end],
              'common_scaled_window': [0, scaled_end],
              'threshold_definitions': {'t99': 'First time total <= 99% of its initial value; near-plateau duration',
                                        't90': 'First time total <= 90%; decline alignment origin',
                                        't50': 'First time total <= 50%', 't10': 'First time total <= 10%'},
              'fit_grid': {'samples': len(fit_indices), 'start_step': 0, 'end_step': common_end,
                           'method': 'Existing bounded multistart exponential, hyperbolic and decreasing logistic fits; equal approximately uniform sample grid for every run; floor 1 agent'},
              'cohort_metrics': {}, 'cluster_minus_random_median_differences': differences,
              'bootstrap_seed': 20261206,
              'population_rows_validated': validated_rows,
              'notes': ['Only common windows observed in every run are compared; stopped histories are never extended as constant tails.',
                        'Each run is an independent replicate. Bootstrap intervals resample runs within each layout.',
                        'AICc and R squared are descriptive; serially correlated residuals prevent interpreting them as calibrated model tests.',
                        'Time alignment removes the t90 delay; additional time scaling fixes the t90-to-t50 width to one.',
                        'Fixed species assignments to Y arms may create species asymmetry; this ensemble does not assume 1/3 winners.']}
    for layout in cohorts:
        subset = [r for r in thresholds if r['layout']==layout]
        relevant = [r for r in fits if r['layout']==layout]
        best = {model: sum(r['best_model']==model for r in relevant) for model in MODEL_COLORS}
        logistic = [m for r in relevant for m in r['models'] if m['model']=='logistic']
        report['cohort_metrics'][layout] = {
            'thresholds': {key: describe([r[key] for r in subset]) for key in ['first_death_step', *FRACTIONS, 't90_to_t50_steps', 't90_to_t10_steps', 'largest_100_step_loss']},
            'best_model_counts': best,
            'logistic_inflection_inside_common_window': sum(m['inflection_in_observed_window'] for m in logistic),
            'logistic_fits': len(logistic),
            'best_model_full_window_r_squared': describe([r['models'][0]['full_window_r_squared'] for r in relevant if r['models']])}
    write_json(output/'comparison-summary.json', report)
    write_json(output/'validation.json', {'runs': len(thresholds), 'population_rows_validated': validated_rows,
                                        'all_kill_mode': True, 'all_initial_counts_and_worlds_match': True,
                                        'all_steps_monotone_and_accounted_for': True,
                                        'source_hashes_recorded': True})
    plot_comparison(output, cohorts, thresholds, fits, grids, common_end, aligned_end, scaled_grid)
    return report


def plot_comparison(output, cohorts, thresholds, fits, grids, common_end, aligned_end, scaled_grid):
    fig, axes = plt.subplots(3, 2, figsize=(15, 13), constrained_layout=True)
    for layout, cohort in cohorts.items():
        color = PALETTE[layout]; label = f'{layout} (n={len(cohort["entries"])})'
        absolute = grids[layout]['absolute'][:, :, 3]
        for ax, end in [(axes[0,0], common_end), (axes[0,1], min(300, common_end))]:
            x = np.arange(end+1); q = absolute[:, :end+1]
            ax.fill_between(x, q[0], q[2], color=color, alpha=.16)
            ax.plot(x, q[1], color=color, label=label)
        for ax, x, key in [(axes[1,0], np.arange(aligned_end+1), 'aligned'), (axes[1,1], scaled_grid, 'scaled')]:
            q = grids[layout][key]
            ax.fill_between(x, q[0], q[2], color=color, alpha=.16)
            ax.plot(x, q[1], color=color, label=label)
    axes[0,0].set(title='Absolute time; middle 80% of runs', xlabel='Step', ylabel='Total / 600')
    axes[0,1].set(title='Initial plateau and encounter delay', xlabel='Step', ylabel='Total / 600')
    axes[1,0].set(title='Declines aligned at 10% population loss', xlabel='Steps since t90', ylabel='Total / 600')
    axes[1,1].set(title='Alignment plus equal t90-to-t50 width', xlabel='(step − t90) / (t50 − t90)', ylabel='Total / 600')
    keys = ['first_death_step', 't99', 't90', 't50']
    for offset, layout in [(-.17, 'random'), (.17, 'interior-Y')]:
        values = [[r[key] for r in thresholds if r['layout']==layout and r[key] is not None] for key in keys]
        boxes = axes[2,0].boxplot(values, positions=np.arange(len(keys))+offset, widths=.28,
                                  patch_artist=True, showfliers=False, manage_ticks=False)
        for box in boxes['boxes']:
            box.set_facecolor(PALETTE[layout]); box.set_alpha(.7)
    axes[2,0].set(xticks=np.arange(len(keys)), xticklabels=['First death', '1% lost', '10% lost', '50% lost'],
                  yscale='log', ylabel='Step (log scale)', title='Threshold-time variability across seeds')
    for x, layout in enumerate(['random', 'interior-Y']):
        subset = [r for r in fits if r['layout']==layout]; bottom = 0
        for model, color in MODEL_COLORS.items():
            number = sum(r['best_model']==model for r in subset)
            axes[2,1].bar(x, number/len(subset)*100, bottom=bottom, color=color, label=model if x==0 else None)
            if number:axes[2,1].text(x, bottom+number/len(subset)*50, str(number), ha='center', va='center', color='white')
            bottom += number/len(subset)*100
    axes[2,1].set(xticks=[0,1], xticklabels=['random', 'interior-Y'], ylabel='Percent of runs',
                  title=f'Best descriptive fit: common steps 0–{common_end}')
    axes[2,1].legend(fontsize=8)
    for ax in axes[:2].flat:
        ax.legend(fontsize=8); ax.set_ylim(0, 1.03)
    for ax in axes.flat:
        ax.grid(alpha=.2)
    fig.suptitle('Elimination: random placement versus rectangular Y clusters', fontsize=16)
    fig.savefig(output/'decline-comparison.png', dpi=150); fig.savefig(output/'decline-comparison.pdf'); plt.close(fig)
    fig, axes = plt.subplots(4, 2, figsize=(13, 13), constrained_layout=True, sharex=True, sharey=True)
    for column, layout in enumerate(['random', 'interior-Y']):
        for j, name in enumerate(SERIES):
            q = grids[layout]['absolute'][:, :, j]; ax = axes[j, column]
            ax.fill_between(np.arange(common_end+1), q[0], q[2], color=PALETTE[layout], alpha=.2)
            ax.plot(np.arange(common_end+1), q[1], color=PALETTE[layout])
            ax.set(title=f'{layout}: {name}', xlabel='Step', ylabel='Population / initial', ylim=(0,1.03)); ax.grid(alpha=.2)
    fig.suptitle('Species and total declines: medians and middle 80% of seeded runs')
    fig.savefig(output/'species-decline.png', dpi=150); fig.savefig(output/'species-decline.pdf'); plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batches', type=Path, nargs=2)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.batches, args.output)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
