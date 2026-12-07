"""Validate extended NetLogo suites and summarize extinction, coexistence and spectra."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.signal import periodogram
from .analyze_run import plt
from .analyze_cyclic_run import load_run, describe
from .movement import movement_settings, movement_signature
from .summarize_batch import wilson_interval
from .extinction_order import extinction_events, summarize_ranks, holm_adjust


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def distribution(values):
    values = [value for value in values if value is not None]
    if not values:
        return {'count': 0}
    a = np.asarray(values, dtype=float)
    return {'count': len(a), 'mean': float(a.mean()), 'median': float(np.median(a)),
            'q25': float(np.quantile(a, .25)), 'q75': float(np.quantile(a, .75)),
            'min': float(a.min()), 'max': float(a.max())}


def stable_tail_spectrum(populations, last_extinction, mode):
    """Descriptive pooled peak, using only the final fixed-survivor-set window."""
    start = (last_extinction + 1) if last_extinction is not None else 0
    alive = populations[-1] > 0
    tail = populations[start:, alive]
    if mode != 'convert' or alive.sum() < 2 or len(tail) < 512 or np.max(np.ptp(tail, axis=0)) == 0:
        return {'status': 'insufficient-window-or-variation', 'start_step': start}
    fractions = tail / tail.sum(axis=1, keepdims=True)
    frequency, power = periodogram(fractions, fs=1, window='hann', detrend='linear', axis=0)
    pooled = power.sum(axis=1)
    peak = 1 + int(np.argmax(pooled[1:]))
    return {'status': 'descriptive-peak', 'start_step': start, 'samples': len(tail),
            'frequency_cycles_per_step': float(frequency[peak]),
            'period_steps': float(1 / frequency[peak]),
            'frequency_resolution': float(frequency[1] - frequency[0]),
            'cycles_in_window': float((len(tail) - 1) * frequency[peak]),
            'peak_bin_power_fraction': float(pooled[peak] / pooled[1:].sum())}


def validate_cell_run(config, rows, summary, manifest):
    if movement_signature(config) != movement_signature(manifest):
        raise ValueError("Run movement differs from the manifest.")
    if config['ruleset'] != manifest['ruleset'] or config['interaction_mode'] != manifest['interaction_mode']:
        raise ValueError('Run has the wrong ruleset or mode.')
    if config['layout'] != manifest['initial_layout'] or int(config['step_limit']) != manifest['step_limit']:
        raise ValueError('Run layout or step limit differs from the manifest.')
    if any(int(value) != manifest['initial_per_species'] for value in config['initial_counts_csv'].split(',')):
        raise ValueError('Unexpected starting population.')
    horizon = manifest['step_limit']
    if rows[-1]['step'] > horizon:
        raise ValueError('Trajectory exceeds its horizon.')
    if manifest['interaction_mode'] == 'convert' and rows[-1]['step'] != horizon:
        raise ValueError('Conversion trajectory must include the entire fixed horizon.')
    if manifest['interaction_mode'] == 'kill' and rows[-1]['step'] < horizon and rows[-1]['living_species'] != 1:
        raise ValueError('Elimination trajectory stopped before fixation or the limit.')
    for name in ('seed', 'steps', 'total', 'living_species'):
        expected = int(config['seed']) if name == 'seed' else rows[-1][{'steps': 'step'}.get(name, name)]
        if int(summary[name]) != expected:
            raise ValueError('Summary does not match the full trajectory.')


def analyze_cell(folder):
    folder = Path(folder)
    manifest = json.loads((folder / 'manifest.json').read_text())
    paths = sorted((folder / 'individual').glob('*-populations.csv'))
    if len(paths) != manifest['requested_runs']:
        raise ValueError(f'{folder.name}: missing or extra trajectories ({len(paths)}).')
    expected_files = 3 * manifest['requested_runs']
    if len(list((folder / 'individual').glob('*.csv'))) != expected_files:
        raise ValueError('Expected population, summary and config CSVs for every trial.')
    output = folder / 'analysis'
    output.mkdir(exist_ok=True)
    (output / 'individual').mkdir(exist_ok=True)
    records = []
    seen = set()
    samples = np.unique(np.linspace(0, manifest['step_limit'], min(601, manifest['step_limit'] + 1), dtype=int))
    ensembles = []
    species_names = None
    rules = None
    for path in paths:
        config, names, beats, rows = load_run(path)
        seed = int(config['seed'])
        if seed not in manifest['seeds'] or seed in seen:
            raise ValueError('Repeated or unexpected seed in executed runs.')
        seen.add(seed)
        summary_path = path.with_name(path.name.replace('-populations.csv', '-summary.csv'))
        with summary_path.open(newline='') as stream:
            summaries = list(csv.DictReader(stream))
        if len(summaries) != 1:
            raise ValueError('Expected one summary row.')
        validate_cell_run(config, rows, summaries[0], manifest)
        if species_names is not None and (names != species_names or beats != rules):
            raise ValueError('Mixed rule definitions in one cell.')
        species_names, rules = names, beats
        report = describe(config, names, beats, rows)
        populations = np.asarray([[row[name] for name in names] for row in rows], dtype=float)
        extinct = [step for step in report['extinction_steps'].values() if step is not None]
        last_extinction = max(extinct) if extinct else None
        fixation = next((row['step'] for row in rows if row['living_species'] == 1), None)
        alive = [name for name in names if rows[-1][name] > 0]
        wins = {name: len(beats[name] & set(alive)) for name in alive}
        regular = len(alive) % 2 == 1 and all(value == (len(alive) - 1) // 2 for value in wins.values())
        report['extinction_order'] = extinction_events(report['extinction_steps'])
        report.update(fixation_step=fixation, last_extinction_step=last_extinction,
                      final_living_species=len(alive), surviving_outdegrees=wins,
                      surviving_tournament_regular=regular,
                      spectrum=stable_tail_spectrum(populations, last_extinction, manifest['interaction_mode']))
        report['source_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                   (path, summary_path, path.with_name(path.name.replace('-populations.csv', '-config.csv')))}
        write_json(output / 'individual' / f'seed-{seed}.json', report)
        records.append(report)
        # Short kill trajectories are absorbing fixations; carry counts, not encounters.
        indices = np.minimum(samples, len(rows) - 1)
        ensembles.append(populations[indices])
        del rows, populations
    if seen != set(manifest['seeds']):
        raise ValueError('Executed seeds differ from the saved schedule.')
    count = len(records)
    observed = {name: sum(r['definitive_winner'] == name and r['outcome_basis'] == 'observed-fixation' for r in records) for name in species_names}
    inferred = {name: sum(r['definitive_winner'] == name and r['outcome_basis'] != 'observed-fixation' for r in records) for name in species_names}
    unresolved = sum(r['definitive_winner'] == 'unresolved' for r in records)
    fixations = sum(observed.values())
    first_losses = {name: sum(name in r['first_losers'] for r in records) for name in species_names}
    summary = {**movement_settings(manifest), 'ruleset': manifest['ruleset'], 'mode': manifest['interaction_mode'], 'runs': count,
               'step_limit': manifest['step_limit'], 'observed_fixations': fixations,
               'fixation_fraction': fixations / count, 'fixation_wilson_95': wilson_interval(fixations, count),
               'inferred_winners_at_limit': sum(inferred.values()), 'unresolved': unresolved,
               'observed_winner_counts': observed, 'inferred_winner_counts': inferred,
               'first_loser_counts': first_losses,
               'censored_first_extinctions': sum(r['first_loss_step'] is None for r in records),
               'censored_fixations': count - fixations,
               'first_extinction_steps_observed': distribution([r['first_loss_step'] for r in records]),
               'fixation_steps_observed': distribution([r['fixation_step'] for r in records]),
               'final_living_species': distribution([r['final_living_species'] for r in records]),
               'final_population': distribution([r['final_total'] for r in records]),
               'final_effective_species': distribution([r['final_effective_species'] for r in records]),
               'regular_surviving_tournament_runs': sum(r['surviving_tournament_regular'] for r in records),
               'tail_spectral_periods': distribution([r['spectrum'].get('period_steps') for r in records]),
               'notes': ['All run frequencies use the full trial count, including unresolved outcomes.',
                         'Missing extinction/fixation events are right-censored at the observation limit.',
                         'Event-time summaries describe observed events only; no unobserved time is imputed.',
                         'Spectral peaks use the final fixed-survivor-set window, require 512 samples and are descriptive.',
                         'Fixed cluster assignments do not justify a uniform-winner probability benchmark.',
                         'Simultaneous first losses are counted for each species involved.']}
    summary['extinction_ranks'] = summarize_ranks(records, species_names)
    write_rank_outputs(output, records, species_names, summary['extinction_ranks'])
    write_json(output / 'summary.json', summary)
    with (output / 'run-metrics.csv').open('w', newline='') as stream:
        fields = ['seed', 'steps', 'first_loss_step', 'fixation_step', 'definitive_winner', 'outcome_basis',
                  'final_total', 'final_living_species', 'final_effective_species', 'last_extinction_step']
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({key: report[key] for key in fields} for report in records)
    ensemble = np.asarray(ensembles)
    average = ensemble.mean(axis=0)
    with (output / 'ensemble-populations.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['step', *species_names, 'total'])
        writer.writerows([int(step), *values, float(values.sum())] for step, values in zip(samples, average))
    figure, axes = plt.subplots(2, 3, figsize=(17, 10), constrained_layout=True)
    x = np.arange(len(species_names))
    axes[0, 0].bar(x, list(observed.values()), label='Observed fixation')
    axes[0, 0].bar(x, list(inferred.values()), bottom=list(observed.values()), label='Inferred at limit')
    axes[0, 0].set(xticks=x, xticklabels=species_names, ylabel='Runs', title=f'Winners ({unresolved} unresolved)')
    axes[0, 0].tick_params(axis='x', rotation=60)
    axes[0, 0].legend(fontsize=8)
    live = [r['final_living_species'] for r in records]
    axes[0, 1].hist(live, bins=np.arange(.5, len(species_names) + 1.5), edgecolor='white')
    axes[0, 1].set(xlabel='Living species at limit', ylabel='Runs', title='Surviving species')
    axes[0, 2].plot(samples, np.mean(ensemble.sum(axis=2), axis=0), color='black')
    bounds = np.quantile(ensemble.sum(axis=2), [.1, .9], axis=0)
    axes[0, 2].fill_between(samples, *bounds, alpha=.2)
    axes[0, 2].set(xlabel='Step', ylabel='Total agents', title='Ensemble mean and 10–90% range')
    for name, values in zip(species_names, average.T):
        axes[1, 0].plot(samples, values, label=name, linewidth=1)
    axes[1, 0].set(xlabel='Step', ylabel='Mean agents', title='Population by species')
    axes[1, 0].legend(ncol=3, fontsize=6)
    first = [r['first_loss_step'] for r in records if r['first_loss_step'] is not None]
    if first:
        axes[1, 1].hist(first, bins='auto', edgecolor='white')
    axes[1, 1].set(xlabel='Step', ylabel='Runs', title='Observed first extinctions')
    periods = [r['spectrum']['period_steps'] for r in records if 'period_steps' in r['spectrum']]
    if periods:
        axes[1, 2].hist(periods, bins='auto', edgecolor='white')
    axes[1, 2].set(xlabel='Steps per cycle', ylabel='Runs', title='Descriptive tail spectral peaks')
    figure.suptitle(f"{manifest['ruleset']} / {manifest['interaction_mode']} — {count} runs")
    for suffix in ('png', 'pdf'):
        figure.savefig(output / ('batch-results.' + suffix), dpi=150)
    plt.close(figure)
    return summary, records



def write_rank_outputs(output, records, names, ranks):
    with (output / 'extinction-order.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['seed', 'step', 'rank_start', 'rank_end', 'species'])
        for record in records:
            for event in record['extinction_order']:
                writer.writerow([record['seed'], event['step'], event['rank_start'], event['rank_end'], ';'.join(event['species'])])
    with (output / 'rank-frequencies.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['rank', 'species', 'count', 'all_trials', 'observed_unique', 'tied', 'censored', 'fraction_all', 'fraction_observed_unique'])
        for rank in ('1', '2'):
            item = ranks[rank]
            for name in names:
                writer.writerow([rank, name, item['counts'][name], len(records), item['observed_unique'], item['tied'], item['censored'],
                                 item['fraction_of_all_trials'][name], item['fraction_of_observed_unique'].get(name)])
    matrix = np.array([[ranks['first_second_counts'][left][right] for right in names] for left in names])
    with (output / 'first-second-matrix.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['first_loser', *names])
        writer.writerows([name, *values] for name, values in zip(names, matrix))
    figure, axes = plt.subplots(3, 1, figsize=(13, 15), constrained_layout=True)
    for axis, rank in zip(axes[:2], ('1', '2')):
        item = ranks[rank]
        observed = item['observed_unique']
        values = np.array([item['fraction_of_observed_unique'].get(name, 0) for name in names])
        errors = None
        if observed:
            ci = np.array([item['wilson_95_observed_unique'][name] for name in names]).T
            errors = np.maximum(0, np.vstack([values - ci[0], ci[1] - values]))
        axis.bar(names, values, yerr=errors, capsize=3)
        axis.axhline(1 / len(names), color='black', linestyle='--', label=f'Uniform reference: 1/{len(names)}')
        axis.set(ylabel='Fraction among observed untied outcomes',
                 title=f"Extinction rank {rank}: {observed} unique, {item['tied']} tied, {item['censored']} censored")
        axis.tick_params(axis='x', rotation=45)
        axis.legend(fontsize=8)
    image = axes[2].imshow(matrix, cmap='Blues', vmin=0)
    axes[2].set(xticks=range(len(names)), xticklabels=names, yticks=range(len(names)), yticklabels=names,
                xlabel='Second loser', ylabel='First loser', title='Observed untied first → second transitions')
    axes[2].tick_params(axis='x', rotation=45)
    figure.colorbar(image, ax=axes[2], label='Trials')
    for suffix in ('png', 'pdf'):
        figure.savefig(output / ('extinction-ranks.' + suffix), dpi=150)
    plt.close(figure)

def analyze_suite(folder):
    folder = Path(folder)
    manifest = json.loads((folder / 'manifest.json').read_text())
    cells, all_records, seen = [], [], set()
    for name in manifest['cells']:
        summary, records = analyze_cell(folder / name)
        seeds = {row['seed'] for row in records}
        if seeds & seen:
            raise ValueError('Seeds are repeated across suite cells.')
        seen |= seeds
        cells.append(summary)
        all_records.append(records)
    if len(seen) != manifest['total_runs']:
        raise ValueError('Suite is incomplete.')
    tests = [cell['extinction_ranks'][rank]['uniform_reference_test'] for cell in cells for rank in ('1', '2')]
    for test, adjusted in zip(tests, holm_adjust([test['p_value'] for test in tests])):
        test['holm_adjusted_p_value'] = adjusted
    for name, cell in zip(manifest['cells'], cells):
        write_json(folder / name / 'analysis' / 'summary.json', cell)
    report = {'runs': len(seen), 'step_limit': manifest['step_limit'], 'cells': cells,
              'rank_test_family': 'Holm adjustment across available first/second-rank uniform-reference tests in all four cells.'}
    output = folder / 'analysis'
    output.mkdir(exist_ok=True)
    write_json(output / 'suite-summary.json', report)
    labels = [f"{row['ruleset']}\n{row['mode']}" for row in cells]
    figure, axes = plt.subplots(2, 2, figsize=(13, 10), constrained_layout=True)
    proportions = np.array([row['fixation_fraction'] for row in cells])
    ci = np.array([row['fixation_wilson_95'] for row in cells]).T
    axes[0, 0].bar(labels, 100 * proportions, yerr=100 * np.maximum(0, np.vstack([proportions - ci[0], ci[1] - proportions])), capsize=4)
    axes[0, 0].set(ylabel='Percent of trials', title='Observed fixation (marginal 95% Wilson intervals)', ylim=(0, 105))
    axes[0, 1].boxplot([[r['final_living_species'] for r in records] for records in all_records], tick_labels=labels)
    axes[0, 1].set(ylabel='Living species', title='Species remaining at observation limit')
    axes[1, 0].boxplot([[r['final_total'] / r['initial_total'] for r in records] for records in all_records], tick_labels=labels)
    axes[1, 0].set(ylabel='Fraction of initial population', title='Population retained')
    grid = np.linspace(0, manifest['step_limit'], 601)
    for label, records in zip(labels, all_records):
        events = np.array([r['fixation_step'] for r in records if r['fixation_step'] is not None])
        fraction = np.array([(events <= step).sum() / len(records) for step in grid])
        axes[1, 1].plot(grid, fraction, label=label.replace('\n', ' / '))
    axes[1, 1].set(xlabel='Step', ylabel='Fraction of trials', title='Cumulative observed fixation', ylim=(0, 1))
    axes[1, 1].legend(fontsize=8)
    for suffix in ('png', 'pdf'):
        figure.savefig(output / ('suite-comparison.' + suffix), dpi=150)
    plt.close(figure)
    for language in ('en', 'es'):
        spanish = language == 'es'
        lines = ['# ' + ('Resumen de las variantes extendidas' if spanish else 'Extended variants summary'), '',
                 f"{len(seen)} {'corridas; límite' if spanish else 'trials; limit'}: {manifest['step_limit']:,} pasos / steps.", '',
                 '| Variant | Mode | Runs | Observed fixation | Inferred at limit | Unresolved | Median living species |',
                 '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
        for cell in cells:
            lines.append(f"| {cell['ruleset']} | {cell['mode']} | {cell['runs']} | {cell['observed_fixations']} | {cell['inferred_winners_at_limit']} | {cell['unresolved']} | {cell['final_living_species']['median']:g} |")
        lines += ['', '![Comparison](suite-comparison.png)', '',
                  ('Las corridas sin fijación están censuradas a la derecha. Las frecuencias incluyen todos los ensayos; los picos espectrales son descriptivos. Población inicial y densidad difieren entre variantes.' if spanish else
                   'Runs without fixation are right-censored. Frequencies include every trial; spectral peaks are descriptive. Initial population and density differ between variants.'), '']
        (output / ('SUMMARY.es.md' if spanish else 'SUMMARY.md')).write_text('\n'.join(lines), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze_suite(args.suite), indent=2))


if __name__ == '__main__':
    main()
