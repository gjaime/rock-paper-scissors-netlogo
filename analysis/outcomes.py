"""Observed and rule-inferred species outcomes for the classic cyclic model."""
import csv
import json
from pathlib import Path

SPECIES = ('rock', 'paper', 'scissors')
BEATS = {'rock': 'scissors', 'paper': 'rock', 'scissors': 'paper'}


def classify_counts(counts):
    if set(counts) != set(SPECIES) or any(value < 0 for value in counts.values()) or sum(counts.values()) <= 0:
        raise ValueError('Expected nonnegative species counts with at least one survivor.')
    alive = [name for name in SPECIES if counts[name] > 0]
    if len(alive) == 1:
        return {'winner': alive[0], 'basis': 'observed-fixation'}
    if len(alive) == 2:
        victor = next(name for name in alive if BEATS[name] in alive)
        return {'winner': victor, 'basis': 'inferred-two-species'}
    return {'winner': None, 'basis': 'unresolved-three-species'}


def classify_run(path):
    path = Path(path)
    with path.open(newline='', encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError('Empty population CSV.')
    prefix = path.name.removesuffix('-populations.csv')
    config_path = path.with_name(prefix+'-config.csv')
    mode = None
    if config_path.exists():
        with config_path.open(newline='') as stream:
            config = {row['parameter']: row['value'] for row in csv.DictReader(stream)}
        mode = config.get('interaction_mode')
    if mode is None and float(rows[-1].get('total_deaths', 0)) > 0:
        mode = 'kill'
    initial = {name: int(rows[0][name]) for name in SPECIES}
    first_losers = []
    first_loss_step = None
    known_step = None
    first_known = None
    fixation_step = None
    for row in rows:
        counts = {name: int(row[name]) for name in SPECIES}
        outcome = classify_counts(counts)
        if all(initial.values()) and first_loss_step is None:
            gone = [name for name in SPECIES if counts[name] == 0]
            if gone:
                first_losers = gone
                first_loss_step = int(row['step'])
        if first_known is None and outcome['winner']:
            known_step = int(row['step'])
            first_known = outcome['winner']
        if fixation_step is None and outcome['basis'] == 'observed-fixation':
            fixation_step = int(row['step'])
    final = {name: int(rows[-1][name]) for name in SPECIES}
    outcome = classify_counts(final)
    if first_known and first_known != outcome['winner']:
        raise ValueError('The eventual dominance changed; this file is inconsistent with the supported rules.')
    survivor_count = None
    if outcome['winner']:
        if mode == 'kill' or outcome['basis'] == 'observed-fixation':
            survivor_count = final[outcome['winner']]
        elif mode == 'convert':
            survivor_count = sum(initial.values())
    return {'first_loser': first_losers[0] if len(first_losers)==1 else None,
            'first_losers': first_losers, 'first_loss_step': first_loss_step,
            'definitive_winner': outcome['winner'], 'winner_basis': outcome['basis'],
            'winner_known_step': known_step, 'observed_fixation_step': fixation_step,
            'predicted_final_survivors': survivor_count,
            'interaction_mode': mode, 'final_counts': final,
            'assumption': 'Continue the same cyclic rules and mixing, without births or mutation; inferred winners are distinct from observed fixation.'}


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    args=parser.parse_args()
    print(json.dumps(classify_run(args.csv),indent=2))
