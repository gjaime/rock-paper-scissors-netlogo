"""Compare matched extended experiments and fit total/species elimination curves."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import io
import json
from pathlib import Path
import sys

import numpy as np
from scipy.stats import mannwhitneyu
from .analyze_run import fit_series, plt
from .compare_decay_batches import decline_metrics, prediction
from .extinction_order import holm_adjust
from .movement import movement_signature


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def write_table(path, rows, fields=None):
    fields = fields or list(rows[0]) if rows else fields or ['status']
    with Path(path).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def comparison_grid(end):
    if end < 8:
        raise ValueError('At least eight common steps are required for fitting.')
    uniform = np.rint(np.linspace(0, end, min(501, end + 1))).astype(int)
    # The same dense prefix is used for every run in both layouts.
    prefix = np.arange(0, min(1000, end) + 1, 5)
    return np.unique(np.r_[uniform, prefix])


def fit_population(t, population, total=False):
    population = np.asarray(population, dtype=float)
    initial = float(population[0])
    if initial <= 0 or np.ptp(population) == 0:
        return {'status': 'constant', 'drop_fraction': 0., 'models': [], 'best_model': None}
    drop = float((initial - population[-1]) / initial)
    if drop < .05:
        return {'status': 'insufficient_decline', 'drop_fraction': drop, 'models': [], 'best_model': None}
    result = fit_series(t, population, floor=1 if total else 0)
    cleaned = []
    for model in result['models']:
        entry = {key: value for key, value in model.items() if not key.startswith('_')}
        p = entry['parameters']
        entry['normalized_parameters'] = {'asymptote_fraction': p['asymptote'] / initial,
                                          'amplitude_fraction': p['amplitude'] / initial,
                                          'rate_per_step': p['rate_per_step']}
        if 'midpoint_step' in p:
            entry['normalized_parameters']['midpoint_step'] = p['midpoint_step']
        entry['eligible_for_parameter_comparison'] = bool(drop >= .5 and len(np.unique(population)) >= 8 and
            (entry['model'] != 'logistic' or entry['inflection_in_observed_window']))
        cleaned.append(entry)
    return {'status': result['status'], 'drop_fraction': drop, 'best_model': result['best_model'], 'models': cleaned}


def fit_run(task):
    path = Path(task['source'])
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != task['source_sha256']:
        raise ValueError('Trajectory changed after validation: ' + str(path))
    header = next(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    names = task['names']
    if header[:len(names) + 2] != ['step', *names, 'total']:
        raise ValueError('Species columns differ from the validated run.')
    data = np.loadtxt(io.BytesIO(raw), delimiter=',', skiprows=1, ndmin=2)
    if not np.array_equal(data[:, 0], np.arange(len(data))) or not np.all(np.isfinite(data)):
        raise ValueError('Invalid step sequence or nonfinite data.')
    populations = data[:, 1:len(names) + 2]
    if np.any(np.diff(populations, axis=0) > 0):
        raise ValueError('Expected elimination trajectories.')
    grid = comparison_grid(task['common_end'])
    fits, thresholds = [], []
    for index, name in enumerate([*names, 'total']):
        values = populations[:, index]
        model = fit_population(grid, values[grid], total=name == 'total')
        fits.append({'variant': task['variant'], 'layout': task['layout'], 'seed': task['seed'],
                     'series': name, 'source': str(path), 'source_sha256': task['source_sha256'],
                     'common_end': task['common_end'], 'samples': len(grid), **model})
        thresholds.append({'variant': task['variant'], 'layout': task['layout'], 'seed': task['seed'],
                           'series': name, **decline_metrics(data[:, 0], values)})
    return fits, thresholds


def compare_values(cluster, random, rng, repetitions=2000):
    a = np.asarray([v for v in cluster if v is not None], dtype=float)
    b = np.asarray([v for v in random if v is not None], dtype=float)
    if not len(a) or not len(b):
        return None
    am = np.median(rng.choice(a, (repetitions, len(a))), axis=1)
    bm = np.median(rng.choice(b, (repetitions, len(b))), axis=1)
    probability = 1.0 if np.ptp(np.r_[a, b]) == 0 else float(mannwhitneyu(a, b, alternative='two-sided', method='asymptotic').pvalue)
    if not np.isfinite(probability):
        raise ValueError('Nonfinite parameter-distribution test result.')
    return {'cluster_runs': len(a), 'random_runs': len(b),
            'cluster_median': float(np.median(a)), 'random_median': float(np.median(b)),
            'cluster_median_bootstrap_95': np.quantile(am, [.025, .975]).tolist(),
            'random_median_bootstrap_95': np.quantile(bm, [.025, .975]).tolist(),
            'random_minus_cluster_median': float(np.median(b) - np.median(a)),
            'difference_bootstrap_95': np.quantile(bm - am, [.025, .975]).tolist(),
            'mann_whitney_distribution_p': probability}


def compare_parameters(fits, thresholds):
    groups = defaultdict(lambda: defaultdict(list))
    statuses = Counter()
    best = Counter()
    for run in fits:
        statuses[(run['variant'], run['layout'], run['series'], run['status'])] += 1
        best[(run['variant'], run['layout'], run['series'], run['best_model'] or run['status'])] += 1
        for model in run['models']:
            if model['eligible_for_parameter_comparison']:
                for name, value in model['normalized_parameters'].items():
                    groups[(run['variant'], run['series'], model['model'], name)][run['layout']].append(value)
    rng = np.random.default_rng(618417)
    comparisons = []
    for (variant, series, model, parameter), layouts in sorted(groups.items()):
        result = compare_values(layouts['rectangular-clusters'], layouts['random'], rng)
        if result:
            comparisons.append({'variant': variant, 'series': series, 'model': model, 'parameter': parameter, **result})
    # Primary totals and exploratory species are separate, explicitly declared families.
    for total in (True, False):
        selected = [row for row in comparisons if (row['series'] == 'total') == total]
        for row, adjusted in zip(selected, holm_adjust([r['mann_whitney_distribution_p'] for r in selected])):
            row['holm_adjusted_p'] = adjusted
            row['test_family'] = 'total-population parameters' if total else 'species parameters'
    metrics = defaultdict(lambda: defaultdict(list))
    for row in thresholds:
        for name in ('first_death_step', 't99', 't90', 't50', 't10', 't90_to_t50_steps', 't90_to_t10_steps'):
            metrics[(row['variant'], row['series'], name)][row['layout']].append(row[name])
    threshold_comparisons = []
    for (variant, series, metric), layouts in sorted(metrics.items()):
        result = compare_values(layouts['rectangular-clusters'], layouts['random'], rng)
        if result:
            threshold_comparisons.append({'variant': variant, 'series': series, 'metric': metric, **result,
                'cluster_censored': sum(v is None for v in layouts['rectangular-clusters']),
                'random_censored': sum(v is None for v in layouts['random'])})
    for total in (True, False):
        selected = [row for row in threshold_comparisons if (row['series'] == 'total') == total]
        for row, adjusted in zip(selected, holm_adjust([r['mann_whitney_distribution_p'] for r in selected])):
            row['holm_adjusted_p'] = adjusted
    return comparisons, threshold_comparisons, statuses, best


def load_cohorts(suites):
    cohorts, tasks, seeds = {}, [], set()
    for suite in map(Path, suites):
        manifest = json.loads((suite / 'manifest.json').read_text())
        for name in manifest['cells']:
            folder = suite / name
            cell = json.loads((folder / 'manifest.json').read_text())
            key = (cell['ruleset'], cell['initial_layout'], cell['interaction_mode'])
            if key in cohorts:
                raise ValueError('Duplicate cohort; keep layouts separate.')
            summary = json.loads((folder / 'analysis' / 'summary.json').read_text())
            reports = [json.loads(p.read_text()) for p in (folder / 'analysis' / 'individual').glob('seed-*.json')]
            if len(reports) != cell['requested_runs'] or {r['seed'] for r in reports} != set(cell['seeds']):
                raise ValueError('A cohort is incomplete.')
            if seeds & set(cell['seeds']):
                raise ValueError('Seeds overlap across the compared suites.')
            seeds.update(cell['seeds'])
            cohorts[key] = {'folder': folder, 'manifest': cell, 'summary': summary, 'reports': reports}
    for variant in ('rpsls', 'rps15'):
        clusters = cohorts[(variant, 'rectangular-clusters', 'kill')]
        random = cohorts[(variant, 'random', 'kill')]
        conditions = lambda c: {(r['world_width'], r['world_height'], r['initial_total']) for r in c['reports']}
        if conditions(clusters) != conditions(random) or len(conditions(clusters)) != 1:
            raise ValueError('World size or initial population is confounded with layout.')
        signatures = {movement_signature(r) for c in (clusters, random) for r in c['reports']}
        signatures.update(movement_signature(c['manifest']) for c in (clusters, random))
        if len(signatures) != 1:
            raise ValueError('Movement settings are confounded with layout.')
        if clusters['manifest']['step_limit'] != random['manifest']['step_limit']:
            raise ValueError('Observation limits differ.')
        common_end = min(r['steps'] for c in (clusters, random) for r in c['reports'])
        for cohort in (clusters, random):
            for report in cohort['reports']:
                files = report['source_sha256']
                filename = next(name for name in files if name.endswith('-populations.csv'))
                tasks.append({'variant': variant, 'layout': cohort['manifest']['initial_layout'],
                              'seed': report['seed'], 'source': str(cohort['folder'] / 'individual' / filename),
                              'source_sha256': files[filename], 'names': list(report['final_counts']),
                              'common_end': common_end})
    return cohorts, tasks


def create_report(suites, output, workers=2):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    cohorts, tasks = load_cohorts(suites)
    fits, thresholds = [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for index, (run_fits, metrics) in enumerate(pool.map(fit_run, tasks, chunksize=1), 1):
            fits.extend(run_fits)
            thresholds.extend(metrics)
            if index % 25 == 0:
                print(f'Fitted {index}/{len(tasks)} elimination trajectories, total and every species.', flush=True)
    write_json(output / 'per-run-decay-fits.json', fits)
    write_table(output / 'decline-thresholds.csv', thresholds)
    model_rows = []
    for run in fits:
        for model in run['models']:
            model_rows.append({key: run[key] for key in ('variant', 'layout', 'seed', 'series', 'best_model', 'status', 'common_end', 'samples')} |
                              {key: value for key, value in model.items() if key not in ('parameters', 'normalized_parameters')} |
                              model['normalized_parameters'] |
                              {'parameters_agents': json.dumps(model['parameters'], sort_keys=True)})
    fields = ['variant','layout','seed','series','best_model','status','common_end','samples','model',
              'inflection_in_observed_window','rmse','r_squared','aicc_descriptive','residual_lag1_correlation',
              'eligible_for_parameter_comparison','asymptote_fraction','amplitude_fraction','rate_per_step','midpoint_step','parameters_agents']
    write_table(output / 'decay-parameters.csv', model_rows, fields)
    comparisons, threshold_comparisons, statuses, best = compare_parameters(fits, thresholds)
    write_json(output / 'parameter-comparisons.json', comparisons)
    write_json(output / 'threshold-comparisons.json', threshold_comparisons)
    tests = [c['summary']['extinction_ranks'][rank]['uniform_reference_test'] for c in cohorts.values() for rank in ('1','2')]
    for test, adjusted in zip(tests, holm_adjust([t['p_value'] for t in tests])):
        test['holm_across_both_layouts_p'] = adjusted
    report = {'created_at': datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds'),
              'runs': sum(c['manifest']['requested_runs'] for c in cohorts.values()),
              'elimination_runs_fitted': len(tasks),
              'cohorts': [{'variant': key[0], 'layout': key[1], 'mode': key[2], 'folder': str(c['folder']), 'summary': c['summary']} for key,c in cohorts.items()],
              'fit_status_counts': [{'variant':k[0],'layout':k[1],'series':k[2],'status':k[3],'runs':v} for k,v in statuses.items()],
              'best_descriptive_model_counts': [{'variant':k[0],'layout':k[1],'series':k[2],'model':k[3],'runs':v} for k,v in best.items()],
              'fit_windows': {v: tasks[next(i for i,t in enumerate(tasks) if t['variant']==v)]['common_end'] for v in ('rpsls','rps15')},
              'method': {'models': ['exponential','hyperbolic','logistic'], 'optimizer': 'bounded multistart nonlinear least squares',
                         'fit_grid': 'Shared within each variant: union of 501 uniform points and a 5-step dense prefix through step 1000, all within the shortest actually observed run. No extrapolated fit tails.',
                         'parameter_uncertainty': '2000 bootstrap resamples of independent runs; intervals describe between-run median parameters and differences.',
                         'distribution_test': 'Two-sided Mann-Whitney U with Holm correction; total parameters and exploratory species parameters form separate families.',
                         'eligibility': 'At least 50% observed decline and eight distinct sampled levels; logistic inflection must lie inside the observed window. All fitted and excluded cases are retained.',
                         'thresholds': 'Computed on every original step; missing crossings remain censored. Conditional comparisons report observed/censored counts.',
                         'rank_tests': 'Uniform-reference tests adjusted with Holm across both layouts, variants, modes and first/second ranks.'},
              'notes': ['AICc, R squared and residual correlations are descriptive because time samples are autocorrelated.',
                        'The Mann-Whitney test compares parameter distributions, not only medians.',
                        'Failure to reject a difference does not establish equivalence; no equivalence margin was specified.',
                        'Comparisons match world size and initial counts within each variant; the variants themselves have different densities and populations.']}
    write_json(output / 'study-report.json', report)
    figure, axes = plt.subplots(2, 2, figsize=(15, 10), constrained_layout=True)
    for row, variant in enumerate(('rpsls','rps15')):
        for column, layout in enumerate(('rectangular-clusters','random')):
            candidates = [m for m in thresholds if m['variant']==variant and m['layout']==layout and m['series']=='total' and m['t50'] is not None]
            if not candidates:
                axes[row,column].text(.5,.5,'No observed half-population crossing',ha='center')
                continue
            median = np.median([c['t50'] for c in candidates])
            representative = min(candidates,key=lambda r:abs(r['t50']-median))
            run = next(r for r in fits if r['variant']==variant and r['layout']==layout and r['seed']==representative['seed'] and r['series']=='total')
            task = next(t for t in tasks if t['variant']==variant and t['layout']==layout and t['seed']==run['seed'])
            data = np.loadtxt(task['source'],delimiter=',',skiprows=1,ndmin=2)
            total = data[:run['common_end']+1,len(task['names'])+1]
            t = np.arange(len(total))
            axes[row,column].plot(t,total/total[0],color='black',lw=1,label='Observed')
            for model in run['models']:
                axes[row,column].plot(t,prediction(model['model'],t,model['parameters'])/total[0],lw=1,label=model['model'])
            axes[row,column].set(title=f"{variant} / {layout} / seed {run['seed']}",xlabel='Step',ylabel='Fraction of initial total')
            axes[row,column].set_xscale('symlog',linthresh=50)
            axes[row,column].legend(fontsize=8)
    figure.suptitle('Representative elimination curves: seed nearest each cohort median t50')
    for suffix in ('png','pdf'):figure.savefig(output / ('representative-total-fits.'+suffix),dpi=150)
    plt.close(figure)
    for spanish in (False,True):
        lines=['# '+('Reporte del estudio extendido' if spanish else 'Extended study report'),'']
        lines += [f"{report['runs']} {'corridas; ' if spanish else 'trials; '}{len(tasks)} {'trayectorias de aniquilación ajustadas por total y especie.' if spanish else 'elimination trajectories fitted for total and every species.'}",'',
                  '| Variant | Layout | Mode | Runs | Observed fixation | Inferred only | Unresolved |', '| --- | --- | --- | ---: | ---: | ---: | ---: |']
        for c in report['cohorts']:
            summary=c['summary']
            lines.append(f"| {c['variant']} | {c['layout']} | {c['mode']} | {summary['runs']} | {summary['observed_fixations']} | {summary['inferred_winners_at_limit']} | {summary['unresolved']} |")
        lines += ['', '![Total population fits](representative-total-fits.png)', '',
                  ('Los parámetros y comparaciones están en decay-parameters.csv, parameter-comparisons.json y threshold-comparisons.json. Los ajustes se comparan usando la misma familia de curva y ventana compartida dentro de cada variante. Los intervalos bootstrap remuestrean corridas, no pasos. Los casos constantes, con caída insuficiente o sin inflexión observada se identifican; no se fuerza una sigmoide. No rechazar diferencias no demuestra equivalencia.' if spanish else
                   'Parameters and comparisons are in decay-parameters.csv, parameter-comparisons.json and threshold-comparisons.json. Fits are compared within the same model family and shared observed window for each variant. Bootstrap intervals resample trials rather than steps. Constant, insufficient-decline and unobserved-inflection cases are flagged; no sigmoid is forced. Not rejecting differences does not establish equivalence.'),'']
        (output/('REPORT.es.md' if spanish else 'REPORT.md')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference_suite',type=Path)
    parser.add_argument('random_suite',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--workers',type=int,default=2)
    args=parser.parse_args()
    output=args.output or args.random_suite/'analysis'/'study-report'
    create_report([args.reference_suite,args.random_suite],output,args.workers)
    print('Study report:',output,flush=True)


if __name__=='__main__':main()
