import unittest
try:
    import numpy as np
    from analysis.compare_decay_batches import decline_metrics, bootstrap_median_difference
except ModuleNotFoundError:
    np = None


@unittest.skipIf(np is None, 'Install requirements-analysis.txt')
class DeclineComparisonTests(unittest.TestCase):
    def test_plateau_and_thresholds_are_separate_from_decline_width(self):
        t = np.arange(101)
        y = np.clip(100-2*np.maximum(0, t-20), 0, 100)
        result = decline_metrics(t, y)
        self.assertEqual(result['first_death_step'], 21)
        self.assertEqual(result['t99'], 21)
        self.assertEqual(result['t90'], 25)
        self.assertEqual(result['t50'], 45)
        self.assertEqual(result['t10'], 65)
        self.assertEqual(result['t90_to_t50_steps'], 20)

    def test_missing_threshold_is_censored(self):
        result = decline_metrics(np.arange(20), np.full(20, 600))
        self.assertIsNone(result['first_death_step'])
        self.assertIsNone(result['t50'])

    def test_increasing_populations_are_rejected(self):
        with self.assertRaises(ValueError):
            decline_metrics([0, 1, 2], [600, 599, 600])

    def test_bootstrap_preserves_a_known_between_group_difference(self):
        result = bootstrap_median_difference([2]*5, [5]*5, np.random.default_rng(4), 100)
        self.assertEqual(result['difference_of_medians'], 3)
        self.assertEqual(result['bootstrap_percentile_95'], [3, 3])


if __name__ == '__main__':
    unittest.main()
