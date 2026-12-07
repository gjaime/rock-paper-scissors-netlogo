import unittest
try:
    import numpy as np
    from analysis.analyze_run import fit_series
except ModuleNotFoundError:
    np = None


@unittest.skipIf(np is None, 'Install requirements-analysis.txt for curve-fit tests')
class CurveFitTests(unittest.TestCase):
    def test_recovers_a_known_decreasing_logistic(self):
        t = np.linspace(0, 1000, 151)
        y = 4 + 196 / (1 + np.exp(.015*(t-250)))
        result = fit_series(t, y)
        self.assertEqual(result['best_model'], 'logistic')
        best = result['models'][0]
        self.assertLess(best['rmse'], 1e-5)
        self.assertAlmostEqual(best['parameters']['midpoint_step'], 250, places=3)
        self.assertAlmostEqual(best['parameters']['rate_per_step'], .015, places=5)

    def test_constant_and_conversion_series_do_not_get_false_decay_fits(self):
        t = np.arange(20)
        self.assertEqual(fit_series(t, np.full(20, 600))['status'], 'constant')
        self.assertEqual(fit_series(t, 100 + 20*np.sin(t))['status'], 'nonmonotonic_or_conversion')
        self.assertEqual(fit_series(t, 100-t, conversion=True)['models'], [])


if __name__ == '__main__':
    unittest.main()
