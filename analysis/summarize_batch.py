#!/usr/bin/env python3
"""Summarize NetLogo BehaviorSpace table CSV, counting each run once."""

import argparse
import csv
import json
import math
from pathlib import Path
import statistics
from .outcomes import classify_counts

SPECIES = ("rock", "paper", "scissors")
REQUIRED = {"[run number]", "ticks", "run-status", "winner", "rock-count",
            "paper-count", "scissors-count", "total-population", "seed"}


def read_final_rows(path):
    """Read the BehaviorSpace preamble and retain the last tick of each run."""
    final = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next((row for row in reader if row and row[0] == "[run number]"), None)
        if header is None or not REQUIRED <= set(header):
            raise ValueError("Expected BehaviorSpace table CSV with this model's metrics.")
        for values in reader:
            if not values or not any(values):
                continue
            if len(values) != len(header):
                raise ValueError(f"Malformed CSV record on line {reader.line_num}.")
            row = dict(zip(header, values))
            run = row["[run number]"]
            step = float(row["ticks"])
            if not math.isfinite(step) or step < 0 or not step.is_integer():
                raise ValueError(f"Invalid tick for run {run}.")
            if run not in final or step >= float(final[run]["ticks"]):
                final[run] = row
    if not final:
        raise ValueError("The CSV has no completed or partial run records.")
    return list(final.values())


def integer(row, key):
    value = float(row[key])
    if not math.isfinite(value) or not value.is_integer():
        raise ValueError(f"Expected an integer for {key} in run {row['[run number]']}.")
    return int(value)


def wilson_interval(successes, trials):
    """Two-sided 95% Wilson score interval for an observed event frequency."""
    z = 1.959963984540054
    p = successes / trials
    denominator = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denominator
    radius = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def summarize(rows):
    n = len(rows)
    if n == 0:
        raise ValueError("At least one run is required.")
    outcomes = dict.fromkeys((*SPECIES, "unresolved", "incomplete", "inferred-stop"), 0)
    present = dict.fromkeys(SPECIES, 0)
    durations = []
    survivor_counts = []
    seeds = set()
    settings = set()
    observed_winners = dict.fromkeys(SPECIES, 0)
    inferred_winners = dict.fromkeys(SPECIES, 0)
    unknown_winners = 0
    for row in rows:
        counts = [integer(row, f"{name}-count") for name in SPECIES]
        total = integer(row, "total-population")
        if min(counts) < 0 or sum(counts) != total or total <= 0:
            raise ValueError(f"Inconsistent population counts in run {row['[run number]']}.")
        definite = classify_counts(dict(zip(SPECIES, counts)))
        if definite['basis'] == 'observed-fixation':
            observed_winners[definite['winner']] += 1
        elif definite['basis'] == 'inferred-two-species':
            inferred_winners[definite['winner']] += 1
        else:
            unknown_winners += 1
        live = sum(value > 0 for value in counts)
        status = row["run-status"]
        winner = row["winner"]
        if status == "fixation":
            if winner not in SPECIES or live != 1 or counts[SPECIES.index(winner)] <= 0:
                raise ValueError(f"Invalid fixation outcome in run {row['[run number]']}.")
            outcomes[winner] += 1
            durations.append(integer(row, "ticks"))
        elif status == "winner-inferred":
            if live != 2 or winner != "unresolved":
                raise ValueError(f"Invalid first-loss stop in run {row['[run number]']}.")
            outcomes['inferred-stop'] += 1
        elif status in ("step-limit", "running"):
            if live <= 1 or winner != "unresolved":
                raise ValueError(f"Invalid unresolved outcome in run {row['[run number]']}.")
            outcomes["unresolved" if status == "step-limit" else "incomplete"] += 1
        else:
            raise ValueError(f"Unknown run status: {status!r}.")
        for name, count in zip(SPECIES, counts):
            present[name] += count > 0
        survivor_counts.append(total)
        seeds.add(integer(row, "seed"))
        settings.add(tuple(row.get(key, "") for key in
                           ("initial-rocks", "initial-papers", "initial-scissors", "world-side", "max-steps", "initial-layout", "kill-?",
                            "movement-mode", "vision-radius", "attraction-strength")))
    frequencies = {
        outcome: {"count": count, "frequency": count / n,
                  "wilson_95": wilson_interval(count, n)}
        for outcome, count in outcomes.items()
    }
    notes = ["Observed fixation is reported separately from rule-inferred eventual winners. Three-species runs remain unresolved."]
    if len(seeds) < n:
        notes.append("Repeated seeds occur: identical settings and seeds repeat the same realization.")
    if len(settings) > 1:
        notes.append("Multiple parameter settings occur: pooled frequencies combine different experiments.")
    if outcomes["incomplete"]:
        notes.append("Incomplete runs were still running at their last recorded tick; do not interpret this file as a finished batch.")
    return {
        "runs": n,
        "distinct_seeds": len(seeds),
        "parameter_settings": len(settings),
        "outcomes": frequencies,
        "definitive_outcomes": {
            "observed_winners": observed_winners, "inferred_winners": inferred_winners,
            "unresolved_three_species": unknown_winners,
            "empirical_frequency_bounds_with_unresolved_runs": {
                name: [(observed_winners[name]+inferred_winners[name])/n,
                       (observed_winners[name]+inferred_winners[name]+unknown_winners)/n]
                for name in SPECIES}},
        "species_present_at_last_observation": present,
        "survivors_at_last_observation": {
            "mean": statistics.mean(survivor_counts), "min": min(survivor_counts), "max": max(survivor_counts)},
        "fixation_steps_resolved_runs_only": {
            "count": len(durations),
            "mean": statistics.mean(durations) if durations else None,
            "median": statistics.median(durations) if durations else None,
            "min": min(durations) if durations else None,
            "max": max(durations) if durations else None,
        },
        "notes": notes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="BehaviorSpace table CSV, final-only or per-step")
    parser.add_argument("--json", type=Path, dest="json_path", help="Write a machine-readable summary")
    args = parser.parse_args()
    try:
        result = summarize(read_final_rows(args.csv))
        if args.json_path:
            args.json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Runs: {result['runs']} | Distinct seeds: {result['distinct_seeds']}")
    for outcome, values in result["outcomes"].items():
        low, high = values["wilson_95"]
        print(f"{outcome:12s} {values['count']:5d}  {values['frequency']:7.2%}  (95% Wilson: {low:.2%}–{high:.2%})")
    definite = result['definitive_outcomes']
    print('Definitive winners (observed / inferred):')
    for name in SPECIES:
        print(f"{name}: {definite['observed_winners'][name]} / {definite['inferred_winners'][name]}")
    print('Winner still unknown:', definite['unresolved_three_species'])
    duration = result["fixation_steps_resolved_runs_only"]
    if duration["count"]:
        print(f"Fixation steps, resolved runs only: mean={duration['mean']:.1f}, median={duration['median']:g}, n={duration['count']}")
    for note in result["notes"]:
        print(note)


if __name__ == "__main__":
    main()
