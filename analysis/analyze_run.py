#!/usr/bin/env python3
"""Compare descriptive decay fits for an exported NetLogo population trajectory."""
import argparse
import csv
import hashlib
import importlib.metadata
import platform
import json
import math
import os
from pathlib import Path
import tempfile

os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'rps-matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares
from scipy.special import expit
from .outcomes import classify_run

SERIES = ('total', 'rock', 'paper', 'scissors')
MODEL_COLORS = {'exponential': '#2864b7', 'hyperbolic': '#c57812', 'logistic': '#a12f86'}


def load_population(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not {'step', *SERIES} <= set(reader.fieldnames or []):
            raise ValueError('Expected a population CSV with step, total, rock, paper and scissors.')
        rows = list(reader)
    if len(rows) < 2:
        raise ValueError('At least two observed steps are required.')
    data = {key: np.array([float(row[key]) for row in rows]) for key in ('step', *SERIES)}
    if any(not np.all(np.isfinite(value)) for value in data.values()):
        raise ValueError('Population data must be finite.')
    if np.any(np.diff(data['step']) <= 0) or data['step'][0] < 0:
        raise ValueError('Steps must be nonnegative and strictly increasing.')
    if any(np.any(value < 0) or np.any(value != np.floor(value)) for value in data.values()):
        raise ValueError('Steps and populations must be nonnegative integers.')
    if not np.array_equal(data['total'], data['rock'] + data['paper'] + data['scissors']):
        raise ValueError('Species populations do not sum to the total.')
    return data


def read_metadata(path):
    path = Path(path)
    prefix = path.name.removesuffix('-populations.csv')
    config_path = path.with_name(prefix + '-config.csv')
    summary_path = path.with_name(prefix + '-summary.csv')
    config = {}
    summary = {}
    if config_path.exists():
        with config_path.open(newline='', encoding='utf-8') as stream:
            config = {row['parameter']: row['value'] for row in csv.DictReader(stream)}
    if summary_path.exists():
        with summary_path.open(newline='', encoding='utf-8') as stream:
            summary = next(csv.DictReader(stream), {})
    return {'configuration': config, 'summary': summary,
            'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def evaluate(model, x, p):
    c, a, k = p[:3]
    if model == 'exponential':
        return c + a * np.exp(-k * x)
    if model == 'hyperbolic':
        return c + a / (1 + k * x)
    if model == 'logistic':
        return c + a * expit(-k * (x - p[3]))
    raise ValueError(model)


def fit_series(t, y, *, floor=0, conversion=False):
    """Fit unweighted nonlinear least squares; comparisons are descriptive."""
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    if np.ptp(y) == 0:
        return {'status': 'constant', 'constant': float(y[0]), 'models': [], 'best_model': None}
    if conversion or np.any(np.diff(y) > 0):
        return {'status': 'nonmonotonic_or_conversion', 'models': [], 'best_model': None}
    if len(t) < 8 or t[-1] <= t[0]:
        return {'status': 'insufficient_data', 'models': [], 'best_model': None}
    span = float(t[-1] - t[0])
    scale = max(float(np.max(y)), 1)
    x = (t - t[0]) / span
    normalized = y / scale
    lower_c = floor / scale
    c0 = max(lower_c + 1e-8, min(float(normalized[-1]) / 2, .5))
    half = float(x[np.argmin(np.abs(normalized - (normalized[0] + normalized[-1]) / 2))])
    candidates = []
    for model in MODEL_COLORS:
        lower = [lower_c, 0, 1e-8]
        upper = [1.1, 3, 10000]
        starts = [[c0, max(float(normalized[0]) - c0, .1), rate] for rate in [1, 10, 60]]
        if model == 'logistic':
            lower += [-2]
            upper += [2]
            starts = [[c0, 1, rate, midpoint] for rate in [10, 40, 100] for midpoint in [half, 0]]
        solutions = []
        for start in starts:
            try:
                result = least_squares(lambda p: evaluate(model, x, p) - normalized,
                                       start, bounds=(lower, upper), x_scale='jac', max_nfev=2000)
                if result.success and np.all(np.isfinite(result.fun)):
                    solutions.append(result)
            except (ValueError, np.linalg.LinAlgError):
                continue
        if not solutions:
            continue
        solution = min(solutions, key=lambda item: np.dot(item.fun, item.fun))
        prediction = evaluate(model, x, solution.x) * scale
        residual = y - prediction
        rss = float(np.dot(residual, residual))
        n = len(y)
        # Include the estimated residual variance as a likelihood parameter.
        k_params = len(solution.x) + 1
        aicc = n * math.log(max(rss / n, np.finfo(float).tiny)) + 2*k_params + 2*k_params*(k_params+1)/(n-k_params-1)
        sst = float(np.sum((y - np.mean(y))**2))
        parameters = {'asymptote': float(solution.x[0] * scale),
                      'amplitude': float(solution.x[1] * scale),
                      'rate_per_step': float(solution.x[2] / span)}
        if model == 'logistic':
            parameters['midpoint_step'] = float(t[0] + solution.x[3] * span)
        lag = None
        if np.std(residual[:-1]) > 1e-12 and np.std(residual[1:]) > 1e-12:
            lag = float(np.corrcoef(residual[:-1], residual[1:])[0, 1])
        candidates.append({'model': model, 'parameters': parameters,
                           'inflection_in_observed_window': bool(t[0] <= parameters['midpoint_step'] <= t[-1]) if model == 'logistic' else None,
                           'rmse': math.sqrt(rss/n), 'r_squared': 1 - rss/sst,
                           'aicc_descriptive': aicc, 'residual_lag1_correlation': lag,
                           '_prediction': prediction})
    candidates.sort(key=lambda item: item['aicc_descriptive'])
    return {'status': 'fitted' if candidates else 'fit_failed', 'models': candidates,
            'best_model': candidates[0]['model'] if candidates else None}


def analyze(path, output):
    data = load_population(path)
    metadata = read_metadata(path)
    outcome = classify_run(path)
    conversion = outcome['interaction_mode'] == 'convert'
    results = {name: fit_series(data['step'], data[name], floor=1 if name=='total' else 0,
                                conversion=conversion) for name in SERIES}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    figure, axes = plt.subplots(4, 2, figsize=(15, 15), constrained_layout=True)
    figure.suptitle(f'Population trajectories and descriptive fits — {Path(path).name}', fontsize=16)
    predictions = {'step': data['step']}
    fit_rows = []
    for index, name in enumerate(SERIES):
        y = data[name]
        result = results[name]
        left, right = axes[index]
        left.plot(data['step'], y, color='#222222', linewidth=1.2, label='Observed')
        predictions[f'{name}_observed'] = y
        for model in result['models']:
            label = model['model']
            predicted = model['_prediction']
            left.plot(data['step'], predicted, color=MODEL_COLORS[label], linewidth=1.2,
                      label=f"{label} (RMSE {model['rmse']:.2f})")
            right.plot(data['step'], y-predicted, color=MODEL_COLORS[label], linewidth=.8, label=label)
            predictions[f'{name}_{label}'] = predicted
            fit_rows.append({'series': name, **{key: value for key, value in model.items()
                                               if key not in ('_prediction', 'parameters')},
                             'parameters': json.dumps(model['parameters'], sort_keys=True)})
        left.set(title=f'{name.capitalize()} — {result["best_model"] or result["status"]}', ylabel='Agents', xlabel='Step')
        right.axhline(0, color='black', linewidth=.6)
        right.set(title='Residuals: observed − fitted', ylabel='Agents', xlabel='Step')
        if not result['models']:
            right.text(.5, .5, 'Constant series: no decay fit' if result['status']=='constant'
                       else 'No decreasing fit applied to conversion or nonmonotonic data',
                       ha='center', va='center', transform=right.transAxes, wrap=True)
        for ax in (left, right):
            ax.grid(alpha=.2)
        left.legend(fontsize=8)
        if result['models']:
            right.legend(fontsize=8)
    figure.savefig(output/'curves-and-fits.png', dpi=150)
    figure.savefig(output/'curves-and-fits.pdf')
    plt.close(figure)
    fields = ['series', 'model', 'inflection_in_observed_window', 'rmse', 'r_squared', 'aicc_descriptive', 'residual_lag1_correlation', 'parameters']
    with (output/'fits.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader(); writer.writerows(fit_rows)
    with (output/'predictions.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(predictions)
        writer.writerows(zip(*predictions.values()))
    serializable = {name: {**result, 'models': [{key: value for key, value in model.items() if key!='_prediction'}
                                              for model in result['models']]}
                    for name, result in results.items()}
    decline = {}
    t = data['step']; total = data['total']
    if not conversion and np.all(np.diff(total) <= 0):
        changes = np.flatnonzero(np.diff(total) < 0)
        half = np.flatnonzero(total <= total[0]/2)
        decline = {'first_death_step': float(t[changes[0]+1]) if len(changes) else None,
                   'half_population_step': float(t[half[0]]) if len(half) else None}
        if t[-1]-t[0] >= 100:
            first_end = int(np.searchsorted(t, t[0]+100))
            ends = np.searchsorted(t, t+100)
            starts = np.flatnonzero(ends < len(t))
            losses = total[starts] - total[ends[starts]]
            i = int(np.argmax(losses)); a = int(starts[i]); b = int(ends[a])
            decline.update({'deaths_in_first_100_steps': float(total[0]-total[first_end]),
                            'largest_drop_over_100_steps': {'start':float(t[a]),'end':float(t[b]),'deaths':float(losses[i])}})
    report = {'source': str(Path(path)), 'observations': len(data['step']),
              'first_step': float(data['step'][0]), 'last_step': float(data['step'][-1]),
              'metadata': metadata, 'series': serializable, 'outcome': outcome, 'decline_diagnostics': decline,
              'software': {'python': platform.python_version(), **{name: importlib.metadata.version(name) for name in ['numpy', 'scipy', 'matplotlib']}},
              'fit_method': {'optimizer': 'scipy.optimize.least_squares, bounded multistart, unweighted',
                             'ranking': 'minimum descriptive AICc among converged candidates',
                             'normalization': 'time divided by observed span; population divided by maximum observed population',
                             'normalized_parameter_bounds': {'asymptote': '[0, 1.1]; total lower bound is 1 / maximum total',
                                                              'amplitude': [0, 3], 'rate': [1e-8, 10000], 'logistic_midpoint': [-2, 2]},
                             'equations': {'exponential': 'c + a exp(-k t)', 'hyperbolic': 'c + a / (1 + k t)',
                                           'logistic': 'c + a / (1 + exp(k (t - t0)))'}},
              'notes': ['Fits describe the recorded window and do not identify a biological mechanism.',
                        'AICc is descriptive here: serially correlated residuals violate the IID Gaussian likelihood assumption.',
                        'Conversion and nonmonotonic series are plotted without forcing a decreasing curve.',
                        'No confidence intervals or eventual winner probabilities are inferred from these fits.']}
    (output/'fit-summary.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--output', type=Path, default=Path('runs/analysis/curve-analysis'))
    args = parser.parse_args()
    try:
        report = analyze(args.csv, args.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    for name, result in report['series'].items():
        if result['models']:
            best = result['models'][0]
            print(f"{name}: {best['model']}; RMSE={best['rmse']:.3f}; R²={best['r_squared']:.5f}")
        else:
            print(f"{name}: {result['status']}")
    print(f'Figures and fit tables: {args.output}')


if __name__ == '__main__':
    main()
