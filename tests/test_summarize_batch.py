import csv
from pathlib import Path
import tempfile
import unittest

from analysis.summarize_batch import read_final_rows, summarize, wilson_interval


class BatchSummaryTests(unittest.TestCase):
    def row(self, run, tick, status, winner, counts, seed=None):
        return {"[run number]": str(run), "ticks": str(tick), "run-status": status,
                "winner": winner, "seed": str(run if seed is None else seed),
                **{f"{s}-count": str(n) for s, n in zip(("rock", "paper", "scissors"), counts)},
                "total-population": str(sum(counts))}

    def test_trajectory_rows_do_not_count_as_extra_runs(self):
        rows = [self.row(1, 0, "running", "unresolved", [10, 10, 10]),
                self.row(2, 0, "running", "unresolved", [10, 10, 10]),
                self.row(1, 8, "fixation", "rock", [3, 0, 0]),
                self.row(2, 10, "step-limit", "unresolved", [0, 2, 1])]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batch.csv"
            with path.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["BehaviorSpace results (NetLogo 7.0.4)"])
                writer.writerow(list(rows[0]))
                writer.writerows(row.values() for row in rows)
            result = summarize(read_final_rows(path))
        self.assertEqual(result["runs"], 2)
        self.assertEqual(result["outcomes"]["rock"]["frequency"], 0.5)
        self.assertEqual(result["outcomes"]["unresolved"]["count"], 1)
        self.assertEqual(result["fixation_steps_resolved_runs_only"]["mean"], 8)
        self.assertEqual(result["species_present_at_last_observation"], {"rock": 1, "paper": 1, "scissors": 1})

    def test_incomplete_runs_are_separate_from_censored_runs(self):
        result = summarize([self.row(1, 1, "running", "unresolved", [3, 3, 3])])
        self.assertEqual(result["outcomes"]["incomplete"]["count"], 1)
        self.assertEqual(result["outcomes"]["unresolved"]["count"], 0)
        self.assertIsNone(result["fixation_steps_resolved_runs_only"]["mean"])

    def test_inconsistent_winner_is_rejected(self):
        with self.assertRaises(ValueError):
            summarize([self.row(1, 5, "fixation", "rock", [1, 2, 0])])

    def test_repeated_seeds_are_reported(self):
        result = summarize([self.row(1, 5, "fixation", "rock", [1, 0, 0], 8),
                            self.row(2, 5, "fixation", "rock", [1, 0, 0], 8)])
        self.assertEqual(result["distinct_seeds"], 1)
        self.assertTrue(any("Repeated seeds" in note for note in result["notes"]))

    def test_wilson_interval_has_known_endpoints(self):
        low, high = wilson_interval(0, 100)
        self.assertAlmostEqual(low, 0)
        self.assertAlmostEqual(high, 0.0369934982)
        low, high = wilson_interval(100, 100)
        self.assertAlmostEqual(low, 0.9630065018)
        self.assertAlmostEqual(high, 1)

    def test_bad_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text("step,rock,paper,scissors\n0,1,1,1\n")
            with self.assertRaises(ValueError):
                read_final_rows(path)


if __name__ == "__main__":
    unittest.main()
