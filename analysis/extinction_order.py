"""Rank extinction events without breaking ties or inventing censored outcomes."""
import numpy as np
from scipy.stats import chisquare
from .summarize_batch import wilson_interval


def extinction_events(extinction_steps):
    groups = {}
    for name, step in extinction_steps.items():
        if step is not None:
            groups.setdefault(step, []).append(name)
    events, next_rank = [], 1
    for step, names in sorted(groups.items()):
        events.append({'step': step, 'species': names, 'rank_start': next_rank,
                       'rank_end': next_rank + len(names) - 1})
        next_rank += len(names)
    return events


def rank_outcome(events, rank):
    event = next((item for item in events if item['rank_start'] <= rank <= item['rank_end']), None)
    if event is None:
        return {'status': 'censored', 'species': [], 'step': None}
    return {'status': 'unique' if len(event['species']) == 1 else 'tied',
            'species': event['species'], 'step': event['step']}


def uniform_reference(counts, monte_carlo_samples=50000):
    observed = np.array(list(counts.values()), dtype=float)
    trials = int(observed.sum())
    if trials == 0:
        return {'method': 'not-tested', 'p_value': None, 'observed_unique': 0}
    expected = trials / len(observed)
    statistic = float(np.sum((observed - expected) ** 2 / expected))
    if expected >= 5:
        result = chisquare(observed)
        method, p_value = 'Pearson chi-square', float(result.pvalue)
    else:
        # Analysis RNG is separate from the saved simulation seed schedule.
        rng = np.random.default_rng(718231)
        sampled = rng.multinomial(trials, np.ones(len(observed)) / len(observed), size=monte_carlo_samples)
        simulated = np.sum((sampled - expected) ** 2 / expected, axis=1)
        p_value = float((1 + np.count_nonzero(simulated >= statistic - 1e-12)) / (monte_carlo_samples + 1))
        method = 'Monte Carlo multinomial Pearson statistic'
    return {'method': method, 'statistic': statistic, 'p_value': p_value,
            'observed_unique': trials, 'expected_per_species': expected,
            'reference_probability': 1 / len(observed),
            'conditioning': 'Observed untied outcomes at this rank; censored/tied outcomes excluded from the test.',
            'interpretation': 'Exploratory comparison with uniform frequencies; fixed cluster geometry need not satisfy this null.'}


def summarize_ranks(records, names):
    report = {}
    for rank in (1, 2):
        outcomes = [rank_outcome(row['extinction_order'], rank) for row in records]
        counts = {name: sum(item['status'] == 'unique' and item['species'] == [name] for item in outcomes) for name in names}
        observed = sum(counts.values())
        report[str(rank)] = {
            'counts': counts, 'observed_unique': observed,
            'tied': sum(item['status'] == 'tied' for item in outcomes),
            'censored': sum(item['status'] == 'censored' for item in outcomes),
            'fraction_of_all_trials': {name: count / len(records) for name, count in counts.items()},
            'fraction_of_observed_unique': {name: count / observed for name, count in counts.items()} if observed else {},
            'wilson_95_observed_unique': {name: wilson_interval(count, observed) for name, count in counts.items()} if observed else {},
            'uniform_reference_test': uniform_reference(counts),
        }
    matrix = {first: dict.fromkeys(names, 0) for first in names}
    for record in records:
        first, second = (rank_outcome(record['extinction_order'], rank) for rank in (1, 2))
        if first['status'] == second['status'] == 'unique':
            matrix[first['species'][0]][second['species'][0]] += 1
    report['first_second_counts'] = matrix
    report['notes'] = ['Ranks refer to individual species, not distinct extinction times.',
                       'Simultaneous extinctions occupy tied ranks and are never ordered by name or ID.',
                       'First and second losers are dependent; the transition matrix is descriptive.',
                       'Uniform marginal second-loss frequencies do not imply uniform probabilities conditional on the first loser.']
    return report


def holm_adjust(p_values):
    """Holm family-wise correction; valid without independent tests."""
    result = [None] * len(p_values)
    ordered = sorted((p, index) for index, p in enumerate(p_values) if p is not None)
    previous = 0.0
    for rank, (p, index) in enumerate(ordered):
        previous = min(1.0, max(previous, (len(ordered) - rank) * p))
        result[index] = previous
    return result
