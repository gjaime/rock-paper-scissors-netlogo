import unittest
try:
    import numpy as np
    from analysis.analyze_conversion_batch import validate_trajectory
except ModuleNotFoundError:
    np = None


@unittest.skipIf(np is None, 'Install requirements-analysis.txt')
class ConversionBatchTests(unittest.TestCase):
    def trajectory(self):
        values = np.zeros((33, 12))
        values[:, 0] = np.arange(33)
        values[:, 1:4] = [3, 3, 3]
        values[10:, 1:4] = [4, 3, 2]
        values[20:, 1:4] = [3, 4, 2]
        values[:, 4] = 9; values[:, 5] = 3
        values[[7, 10, 20], 8] = 1
        values[:, 9] = np.cumsum(values[:, 8])
        values[[10, 20], 10] = 1
        values[:, 11] = np.cumsum(values[:, 10])
        return values

    def test_accepts_constant_total_conversion_accounting(self):
        validate_trajectory(self.trajectory(), 32, 9)

    def test_rejects_an_early_stop(self):
        with self.assertRaisesRegex(ValueError, 'Expected'):
            validate_trajectory(self.trajectory()[:-1], 32, 9)

    def test_rejects_population_loss(self):
        values = self.trajectory(); values[20:, 1] -= 1; values[20:, 4] -= 1
        with self.assertRaisesRegex(ValueError, 'preserve'):
            validate_trajectory(values, 32, 9)

    def test_rejects_counter_mismatch(self):
        values = self.trajectory(); values[10, 11] = 0
        with self.assertRaisesRegex(ValueError, 'Conversion counters'):
            validate_trajectory(values, 32, 9)

    def test_rejects_spontaneous_reappearance(self):
        values = self.trajectory()
        values[20:, 1:4] = [5, 4, 0]; values[20:, 5] = 2
        values[21:, 1:4] = [5, 3, 1]; values[21:, 5] = 3
        values[20:22, 8] = 10; values[20:22, 10] = 10
        values[:, 9] = np.cumsum(values[:, 8]); values[:, 11] = np.cumsum(values[:, 10])
        with self.assertRaisesRegex(ValueError, 'reappeared'):
            validate_trajectory(values, 32, 9)


if __name__ == '__main__':
    unittest.main()
