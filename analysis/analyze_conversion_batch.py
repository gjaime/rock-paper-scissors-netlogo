#!/usr/bin/env python3
"""Validate fixed-horizon conversion trajectories and compare seeded oscillations."""
import argparse
import csv
from datetime import datetime
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import time
from zoneinfo import ZoneInfo

import numpy as np
from .analyze_run import plt, read_metadata
from .analyze_oscillations import spectral_metrics, entropy, serializable, SPECIES, COLORS
from .outcomes import classify_counts
from .summarize_batch import read_final_rows, wilson_interval
from .provenance import snapshot_analysis_code
from .movement import movement_signature

HEADER = ('step,rock,paper,scissors,total,living_species,step_deaths,total_deaths,'
          'step_encounters,total_encounters,step_conversions,total_conversions')


def write_json(path, value):
    Path(path).write_text(json.dumps(serializable(value), indent=2, allow_nan=False)+'\n')


def write_table(path, rows):
    if not rows:
        return
    with Path(path).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def describe(values):
    values = np.array([v for v in values if v is not None], dtype=float)
    if not len(values):
        return {'count': 0}
    return {'count': len(values), 'mean': float(np.mean(values)),
            'median': float(np.median(values)), 'min': float(np.min(values)),
            'max': float(np.max(values)), 'q25': float(np.quantile(values, .25)),
            'q75': float(np.quantile(values, .75))}


def validate_trajectory(values, horizon, total):
    if values.shape != (horizon+1, 12):
        raise ValueError(f'Expected {(horizon+1, 12)} trajectory values; got {values.shape}.')
    if not np.all(np.isfinite(values)) or np.any(values < 0) or np.any(values != np.floor(values)):
        raise ValueError('Trajectory contains invalid counts.')
    if not np.array_equal(values[:, 0], np.arange(horizon+1)):
        raise ValueError('Missing or repeated simulation steps.')
    pop = values[:, 1:4]
    if not np.all(values[:, 4] == total) or not np.all(pop.sum(axis=1) == total):
        raise ValueError('Conversion failed to preserve the population.')
    if not np.array_equal(values[:, 5], np.sum(pop > 0, axis=1)):
        raise ValueError('Incorrect living-species count.')
    if np.any(values[:, 6:8] != 0):
        raise ValueError('Deaths occurred in a conversion trial.')
    if not np.array_equal(np.diff(values[:, 9]), values[1:, 8]):
        raise ValueError('Encounter counters disagree.')
    if not np.array_equal(np.diff(values[:, 11]), values[1:, 10]):
        raise ValueError('Conversion counters disagree.')
    if np.any(values[:, 10] > values[:, 8]):
        raise ValueError('More conversions than encounters.')
    if np.any((pop[:-1] == 0) & (pop[1:] > 0)):
        raise ValueError('An extinct species reappeared.')
    if np.any(np.sum(np.abs(np.diff(pop, axis=0)), axis=1) > 2*values[1:, 10]):
        raise ValueError('Population changes exceed the number of conversions.')


def analyze_batch(rows, folder, manifest):
    started = time.monotonic()
    folder = Path(folder)
    if manifest['interaction_mode'] != 'convert':
        raise ValueError('This analysis requires conversion trials.')
    n = manifest['requested_runs']; horizon = manifest['step_limit']
    total = 3*manifest['initial_per_species']
    rows = sorted(rows, key=lambda row: int(float(row['[run number]'])))
    seeds = [int(float(row['actual-seed'])) for row in rows]
    if len(rows) != n or len(set(seeds)) != n or set(seeds) != set(manifest['seeds']):
        raise ValueError('Missing trials or repeated/unexpected seeds.')
    if len(list((folder/'individual').glob('*.csv'))) != 3*n:
        raise ValueError('Missing individual exports.')
    output = folder/'analysis'; output.mkdir(exist_ok=True)
    per_run = output/'per-run'; per_run.mkdir(exist_ok=True)
    hashes = snapshot_analysis_code(output/'code')
    for name, key in [('rock-paper-scissors.nlogox', 'model_sha256'),
                      ('rock-paper-scissors.nls', 'code_sha256')]:
        if hashlib.sha256((folder/'model'/name).read_bytes()).hexdigest() != manifest[key]:
            raise ValueError('The saved model snapshot hash has changed.')

    for name, digest in manifest.get('included_source_sha256', {}).items():
        if hashlib.sha256((folder/'model'/name).read_bytes()).hexdigest() != digest:
            raise ValueError('The saved included-source snapshot hash has changed.')

    metrics_rows = []; species_rows = []; block_rows = []; examples = []
    diversities = np.empty((n, horizon+1))
    coexist = np.empty((n, horizon+1), dtype=bool)
    spectra = []; phases = []; validated_rows = 0
    late_start = max(1, horizon//3+1)
    for index, raw in enumerate(rows):
        run = int(float(raw['[run number]'])); seed = int(float(raw['actual-seed']))
        prefix = raw['run-id']+'-seed-'+str(seed)
        path = folder/'individual'/(prefix+'-populations.csv')
        with path.open() as stream:
            if stream.readline().strip() != HEADER:
                raise ValueError('Unexpected trajectory schema: '+str(path))
        values = np.loadtxt(path, delimiter=',', skiprows=1, ndmin=2)
        validate_trajectory(values, horizon, total)
        validated_rows += len(values)
        metadata = read_metadata(path); config = metadata['configuration']
        if movement_signature(config) != movement_signature(manifest):
            raise ValueError('Run movement differs from its batch manifest.')
        expected = {'seed': str(seed), 'layout': manifest['initial_layout'],
                    'interaction_mode': 'convert', 'kill_mode': 'false',
                    'step_limit': str(horizon), 'initial_total_agents': str(total),
                    'wrap_x': 'true', 'wrap_y': 'true', 'automatic_world_size': 'true',
                    'world_width': str(int(float(raw['world-width']))),
                    'world_height': str(int(float(raw['world-height']))),
                    'world_patch_count': str(int(float(raw['count patches'])))}
        for key in ['initial_rocks', 'initial_papers', 'initial_scissors']:
            expected[key] = str(manifest['initial_per_species'])
        for name in SPECIES:
            expected['initial_'+name+'_occupied_patches'] = str(manifest['initial_per_species'])
        for key, value in expected.items():
            if config.get(key) != value:
                raise ValueError(f'Unexpected configuration {key}: {config.get(key)}')
        t = values[:, 0]; pop = values[:, 1:4]
        if not np.all(pop[0] == manifest['initial_per_species']):
            raise ValueError('Unexpected initial composition.')
        if int(float(raw['ticks'])) != horizon or raw['kill-used?'] != 'false':
            raise ValueError('BehaviorSpace did not complete the requested conversion horizon.')
        counts = {name: int(pop[-1, j]) for j, name in enumerate(SPECIES)}
        if any(counts[name] != int(float(raw[name+'-count'])) for name in SPECIES):
            raise ValueError('BehaviorSpace counts differ from the trajectory.')
        first = np.flatnonzero(values[:, 11] > 0)
        start = int(first[0]) if len(first) else 0
        extinct = np.flatnonzero(np.any(pop == 0, axis=1))
        end = int(extinct[0]) if len(extinct) else len(t)
        fixation = np.flatnonzero(values[:, 5] == 1)
        first_loss = int(t[end]) if len(extinct) else None
        if int(float(raw['first-loss-step'])) != (first_loss if first_loss is not None else -1):
            raise ValueError('Recorded extinction step differs from the trajectory.')
        outcome = classify_counts(counts)
        if raw['definitive-winner'] != (outcome['winner'] or 'unresolved'):
            raise ValueError('Outcome classification disagrees with the dominance rule.')
        metrics = spectral_metrics(t[start:end], pop[start:end], total)
        h = entropy(pop, total)
        diversities[index] = h; coexist[index] = np.all(pop > 0, axis=1)
        analyzed = metrics['status'] == 'analyzed'
        species = metrics['species']
        entry = {'run': run, 'seed': seed, 'run_id': raw['run-id'], 'last_step': horizon,
                 'first_conversion_step': int(t[start]) if len(first) else None,
                 'first_extinction_step': first_loss,
                 'first_extinction_right_censored': first_loss is None,
                 'fixation_step': int(t[fixation[0]]) if len(fixation) else None,
                 'coexist_at_horizon': bool(coexist[index, -1]),
                 'first_loser': raw['first-loser'],
                 'definitive_winner': outcome['winner'] or 'unresolved',
                 'winner_basis': outcome['basis'],
                 'final_rock': counts['rock'], 'final_paper': counts['paper'],
                 'final_scissors': counts['scissors'],
                 'coexistence_start_step': start, 'coexistence_end_step': end-1,
                 'spectral_status': metrics['status'],
                 'dominant_period_steps': metrics.get('dominant_period_steps'),
                 'dominant_frequency_cycles_per_step': metrics.get('dominant_frequency_cycles_per_step'),
                 'welch_period_steps': metrics.get('welch_dominant_period_steps'),
                 'estimated_cycles': metrics.get('estimated_cycles_in_window'),
                 'at_least_three_spectral_cycles': bool(analyzed and metrics['estimated_cycles_in_window'] >= 3),
                 'mean_species_std_agents': float(np.mean([s['std_agents'] for s in species.values()])) if analyzed else None,
                 'mean_harmonic_r_squared': float(np.mean([s['harmonic_r_squared'] for s in species.values() if s['harmonic_r_squared'] is not None])) if analyzed else None,
                 'mean_diversity_full_horizon': float(np.mean(h)),
                 'mean_diversity_coexistence': float(np.mean(h[start:end])) if end > start else None,
                 'minimum_diversity': float(np.min(h)),
                 'final_diversity': float(h[-1]),
                 'total_conversions': int(values[-1, 11]),
                 'conversions_per_step': float(values[-1, 11]/horizon),
                 'source_sha256': metadata['source_sha256']}
        metrics_rows.append(entry)
        for name, item in species.items():
            species_rows.append({'run': run, 'seed': seed, 'species': name,
                                 **{key: value for key, value in item.items()
                                    if not key.startswith('_') and not isinstance(value, list)}})
        if analyzed:
            phases.append({'run': run, 'paper': species['paper']['phase_relative_to_rock_degrees'],
                           'scissors': species['scissors']['phase_relative_to_rock_degrees'],
                           'quality': entry['mean_harmonic_r_squared'],
                           'cycles': entry['estimated_cycles']})
        # Equal-duration blocks expose period/amplitude changes; only full
        # three-species blocks contribute a frequency estimate.
        block_edges = np.linspace(1, horizon+1, 4, dtype=int)
        for block in range(3):
            a, b = block_edges[block:block+2]
            eligible = bool(np.all(coexist[index, a:b]) and b-a >= 16)
            local = spectral_metrics(t[a:b], pop[a:b], total) if eligible else {}
            local_species = local.get('species', {})
            local_quality = [item['harmonic_r_squared'] for item in local_species.values()
                             if item['harmonic_r_squared'] is not None]
            block_rows.append({'run': run, 'seed': seed, 'block': block+1,
                               'start_step': int(a), 'end_step': int(b-1),
                               'three_species_throughout': eligible,
                               'dominant_period_steps': local.get('dominant_period_steps'),
                               'estimated_cycles': local.get('estimated_cycles_in_window'),
                               'mean_harmonic_r_squared': float(np.mean(local_quality)) if local_quality else None,
                               'paper_phase_relative_to_rock_degrees': local_species.get('paper', {}).get('phase_relative_to_rock_degrees'),
                               'scissors_phase_relative_to_rock_degrees': local_species.get('scissors', {}).get('phase_relative_to_rock_degrees'),
                               'mean_species_std_agents': float(np.mean(np.std(pop[a:b], axis=0))),
                               'mean_diversity': float(np.mean(h[a:b]))})
        # This spectrum uses one identical late window, conditional on
        # coexistence throughout that window. Do not pool unequal FFT grids.
        if np.all(coexist[index, late_start:]) and horizon-late_start+1 >= 16:
            late = spectral_metrics(t[late_start:], pop[late_start:], total)
            if late['status'] == 'analyzed':
                power = late['_pooled_power']
                spectra.append(power/max(np.max(power[1:]), 1e-300))
                common_frequency = late['_frequency']
        write_json(per_run/f'run-{run:03d}-seed-{seed}.json',
                   {'run_metrics': entry, 'oscillations': metrics,
                    'configuration': config, 'source': str(path),
                    'source_sha256': metadata['source_sha256']})
        if index < 3:
            examples.append((entry, pop.copy()))
        if (index+1) % 25 == 0 or index+1 == n:
            print(f'Analyzed and validated {index+1}/{n} conversion trajectories.', flush=True)

    write_table(folder/'run-outcomes.csv', metrics_rows)
    write_table(output/'run-metrics.csv', metrics_rows)
    write_table(output/'species-metrics.csv', species_rows)
    write_table(output/'time-block-metrics.csv', block_rows)
    timeseries = np.column_stack([np.arange(horizon+1), np.mean(coexist, axis=0),
                                 *np.quantile(diversities, [.25, .5, .75], axis=0)])
    np.savetxt(output/'ensemble-dynamics.csv', timeseries, delimiter=',',
               header='step,coexistence_fraction,diversity_q25,diversity_median,diversity_q75',
               comments='', fmt='%.10g')
    spectrum = None
    if spectra:
        powers = np.array(spectra)
        spectrum = {'frequency': common_frequency, 'mean_power': np.mean(powers, axis=0),
                    'q25': np.quantile(powers, .25, axis=0),
                    'q75': np.quantile(powers, .75, axis=0), 'runs': len(spectra),
                    'start_step': late_start, 'end_step': horizon}
        np.savetxt(output/'common-window-spectrum.csv',
                   np.column_stack([spectrum['frequency'], spectrum['mean_power'], spectrum['q25'], spectrum['q75']]),
                   delimiter=',', header='cycles_per_step,mean_normalized_psd,psd_q25,psd_q75', comments='')
    def circular_summary(name):
        selected = [row[name] for row in phases if row['quality'] >= .2 and row['cycles'] >= 3]
        if not selected:
            return {'count': 0}
        z = np.mean(np.exp(1j*np.radians(selected)))
        return {'count': len(selected), 'circular_mean_degrees': float(np.degrees(np.angle(z))),
                'resultant_length': float(abs(z))}
    block_summaries = []
    for number in (1, 2, 3):
        selected = [row for row in block_rows if row['block'] == number]
        block_summaries.append({'block': number, 'start_step': selected[0]['start_step'],
                                'end_step': selected[0]['end_step'],
                                'three_species_throughout': sum(row['three_species_throughout'] for row in selected),
                                'dominant_period_steps': describe([row['dominant_period_steps'] for row in selected]),
                                'mean_species_std_agents': describe([row['mean_species_std_agents'] for row in selected]),
                                'mean_diversity': describe([row['mean_diversity'] for row in selected])})
    blocks_by_run = {(row['run'], row['block']): row for row in block_rows}
    period_changes = []
    for row in metrics_rows:
        first_period = blocks_by_run[(row['run'], 1)]['dominant_period_steps']
        last_period = blocks_by_run[(row['run'], 3)]['dominant_period_steps']
        if first_period is not None and last_period is not None:
            period_changes.append(last_period-first_period)
    report = {'runs': n, 'interaction_mode': 'convert', 'initial_layout': manifest['initial_layout'],
              'steps_per_run': horizon, 'total_agents_every_step': total,
              'all_three_species_at_horizon': sum(row['coexist_at_horizon'] for row in metrics_rows),
              'first_extinctions_by_horizon': sum(row['first_extinction_step'] is not None for row in metrics_rows),
              'observed_fixations_by_horizon': sum(row['fixation_step'] is not None for row in metrics_rows),
              'coexistence_fraction_at_horizon': sum(row['coexist_at_horizon'] for row in metrics_rows)/n,
              'coexistence_fraction_wilson_95': wilson_interval(sum(row['coexist_at_horizon'] for row in metrics_rows), n),
              'observed_winner_counts': {name: sum(row['winner_basis']=='observed-fixation' and row['definitive_winner']==name for row in metrics_rows) for name in SPECIES},
              'two_species_inferred_winner_counts': {name: sum(row['winner_basis']=='inferred-two-species' and row['definitive_winner']==name for row in metrics_rows) for name in SPECIES},
              'dominant_period_steps': describe([row['dominant_period_steps'] for row in metrics_rows]),
              'dominant_frequency_cycles_per_step': describe([row['dominant_frequency_cycles_per_step'] for row in metrics_rows]),
              'mean_species_std_agents': describe([row['mean_species_std_agents'] for row in metrics_rows]),
              'mean_harmonic_r_squared': describe([row['mean_harmonic_r_squared'] for row in metrics_rows]),
              'mean_diversity_full_horizon': describe([row['mean_diversity_full_horizon'] for row in metrics_rows]),
              'observed_first_extinction_steps_conditional_on_event': describe([row['first_extinction_step'] for row in metrics_rows]),
              'conversions_per_step': describe([row['conversions_per_step'] for row in metrics_rows]),
              'phase_relative_to_rock_quality_filtered': {name: circular_summary(name) for name in ('paper', 'scissors')},
              'common_late_spectrum': {'eligible_runs': len(spectra), 'start_step': late_start, 'end_step': horizon},
              'equal_duration_blocks': block_summaries,
              'late_minus_early_block_period_steps_same_runs': describe(period_changes),
              'at_least_three_spectral_cycles': sum(row['at_least_three_spectral_cycles'] for row in metrics_rows),
              'analyzed_at': datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds'),
              'analysis_elapsed_seconds': time.monotonic()-started,
              'analysis_code_sha256': hashes,
              'software': {'python': platform.python_version(), **{name: importlib.metadata.version(name) for name in ('numpy', 'scipy', 'matplotlib')}},
              'notes': ['Each spectral estimate uses one run: first conversion through just before first extinction, or the horizon.',
                        'A spectral maximum is descriptive; it is not a significance test for a stationary oscillation.',
                        'Late-window spectral averages use equal frequency grids and are conditional on coexistence in that window.',
                        'Time-block frequency summaries exclude blocks with an extinct species; report the eligible count for each block.',
                        'Phase summaries require mean harmonic R squared >= 0.2 and at least three cycles; this is a descriptive filter.',
                        'First-extinction times are right-censored at the horizon; observed-event summaries exclude censored runs.',
                        'Species trajectories have a fixed sum; independent replicates are runs, not species or individual time steps.',
                        'Examples are the first three seeds in the saved schedule, selected independently of the observed outcome.']}
    report = serializable(report)
    write_json(folder/'batch-summary.json', report)
    write_json(output/'oscillation-batch-summary.json', report)
    write_json(folder/'validation.json',
               {'runs': n, 'unique_random_seeds': len(set(seeds)), 'steps_per_run': horizon,
                'individual_csv_files': 3*n, 'population_rows_validated': validated_rows,
                'constant_total_agents': total, 'all_runs_reach_requested_horizon': True,
                'no_deaths_in_any_run': True, 'all_configs_match_manifest': True,
                'all_counters_and_extinctions_valid': True, 'model_snapshot_hashes_verified': True})
    plot_batch(folder, report, metrics_rows, examples, timeseries, spectrum, phases)
    return report


def plot_batch(folder, report, rows, examples, timeseries, spectrum, phases):
    n = report['runs']; horizon = report['steps_per_run']; total = report['total_agents_every_step']
    fig, axes = plt.subplots(3, 2, figsize=(15, 12), constrained_layout=True)
    for ax, (entry, pop) in zip(axes[:, 0], examples):
        stride = max(1, len(pop)//10000)
        for j, name in enumerate(SPECIES):
            ax.plot(np.arange(len(pop))[::stride], pop[::stride, j], color=COLORS[j], label=name, lw=.7)
        if entry['first_extinction_step'] is not None:
            ax.axvspan(entry['first_extinction_step'], horizon, color='gray', alpha=.18)
        ax.set(title=f"Run {entry['run']}; seed {entry['seed']}", xlabel='Step', ylabel='Agents', ylim=(0, total))
        ax.legend(fontsize=8, ncol=3)
    periods = [r['dominant_period_steps'] for r in rows if r['dominant_period_steps'] is not None]
    if periods:
        axes[0, 1].hist(periods, bins='auto', color='#547d64', edgecolor='white')
        axes[0, 1].axvline(np.median(periods), color='black', ls='--', label=f'Median {np.median(periods):.1f} steps')
        axes[0, 1].legend()
    axes[0, 1].set(title='Dominant coexistence period across runs', xlabel='Steps per cycle', ylabel='Runs')
    eligible = [r for r in rows if r['dominant_period_steps'] is not None]
    if eligible:
        scatter = axes[1, 1].scatter([r['dominant_period_steps'] for r in eligible],
                                    [r['mean_species_std_agents'] for r in eligible],
                                    c=[r['mean_harmonic_r_squared'] for r in eligible],
                                    s=22, cmap='viridis', vmin=0, vmax=1, alpha=.8)
        fig.colorbar(scatter, ax=axes[1, 1], label='Mean single-frequency harmonic R²')
    axes[1, 1].set(title='Amplitude variability and spectral period', xlabel='Dominant period (steps)', ylabel='Mean species SD (agents)')
    axes[2, 1].fill_between(timeseries[:, 0], timeseries[:, 2], timeseries[:, 4], color='#547d64', alpha=.2, label='Diversity: middle 50% of runs')
    axes[2, 1].plot(timeseries[:, 0], timeseries[:, 3], color='#547d64', label='Median diversity')
    axes[2, 1].plot(timeseries[:, 0], timeseries[:, 1], color='#2864b7', ls='--', label='Fraction with all three species')
    axes[2, 1].set(title='Coexistence and diversity over the full horizon', xlabel='Step', ylabel='Fraction / normalized Shannon diversity', ylim=(0, 1.05))
    axes[2, 1].legend(fontsize=8)
    for ax in axes.flat:
        ax.grid(alpha=.2)
    fig.suptitle(f'{n} conversion runs — {horizon:,} steps — {report["initial_layout"]} — total {total}', fontsize=15)
    fig.savefig(folder/'batch-results.png', dpi=150); fig.savefig(folder/'batch-results.pdf'); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), constrained_layout=True)
    if spectrum:
        f = spectrum['frequency']; select = (f > 0) & (f <= .01)
        axes[0].fill_between(f[select], spectrum['q25'][select], spectrum['q75'][select], color='#547d64', alpha=.2, label='Middle 50% of eligible runs')
        axes[0].plot(f[select], spectrum['mean_power'][select], color='#547d64', label='Mean normalized PSD')
        axes[0].legend(fontsize=8)
        axes[0].set(title=f"Common steps {spectrum['start_step']}–{spectrum['end_step']}; {spectrum['runs']} eligible runs")
    axes[0].set(xlabel='Cycles per step', ylabel='PSD / each run\'s peak')
    if phases:
        scatter = axes[1].scatter([r['paper'] for r in phases], [r['scissors'] for r in phases],
                                  c=[r['quality'] for r in phases], cmap='viridis', vmin=0, vmax=1, s=18)
        fig.colorbar(scatter, ax=axes[1], label='Mean harmonic R²')
    axes[1].axvline(-120, color='gray', ls='--'); axes[1].axhline(120, color='gray', ls='--')
    axes[1].set(title='Phase offsets from the same per-run frequency', xlabel='Paper relative to rock (degrees)',
                ylabel='Scissors relative to rock (degrees)', xlim=(-180, 180), ylim=(-180, 180))
    for ax in axes:
        ax.grid(alpha=.2)
    fig.suptitle('Frequency and phase diagnostics; spectral peaks are descriptive', fontsize=13)
    fig.savefig(folder/'analysis/frequency-and-phase.png', dpi=150)
    fig.savefig(folder/'analysis/frequency-and-phase.pdf'); plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    report = analyze_batch(read_final_rows(folder/'raw-results.csv'), folder,
                           json.loads((folder/'manifest.json').read_text()))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
