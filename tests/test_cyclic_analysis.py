"""Extended trajectories must use all species and their exported dominance rules."""
import csv
from pathlib import Path
import tempfile
import unittest

from analysis.analyze_cyclic_run import describe, dominant_survivor, load_run


class CyclicAnalysisTests(unittest.TestCase):
    def fixture(self, folder, n=5, mode='kill'):
        names = ['rock', 'scissors', 'lizard', 'paper', 'spock'] if n == 5 else [f'species{i}' for i in range(n)]
        beats = {name: {names[(i + offset) % n] for offset in range(1, (n + 1) // 2)}
                 for i, name in enumerate(names)}
        config = {'schema_version': 'cyclic-1', 'ruleset': 'rpsls' if n == 5 else 'rps15',
                  'seed': '42', 'species_order_csv': ','.join(names), 'initial_counts_csv': ','.join(['1'] * n),
                  'interaction_mode': mode, 'layout': 'random', 'world_width': '100', 'world_height': '100'}
        config.update({'beats_' + name: ','.join(sorted(targets)) for name, targets in beats.items()})
        prefix = Path(folder) / 'fixture'
        with prefix.with_name('fixture-config.csv').open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['parameter', 'value'])
            writer.writerows(config.items())
        header = ['step', *names, 'total', 'living_species', 'step_deaths', 'total_deaths',
                  'step_encounters', 'total_encounters', 'step_conversions', 'total_conversions']
        initial = dict(zip(header, [0, *([1] * n), n, n, 0, 0, 0, 0, 0, 0]))
        final = dict(initial, step=1)
        rows = [initial, final]
        return prefix.with_name('fixture-populations.csv'), header, names, beats, rows

    def write(self, path, header, rows):
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=header)
            writer.writeheader()
            writer.writerows(rows)

    def test_dynamic_species_counts_and_unresolved_first_extinction(self):
        for n in (5, 15):
            with self.subTest(species=n), tempfile.TemporaryDirectory() as folder:
                path, header, names, beats, rows = self.fixture(folder, n)
                rows[1].update({names[0]: 0, 'total': n - 1, 'living_species': n - 1,
                                'step_deaths': 1, 'total_deaths': 1, 'step_encounters': 1, 'total_encounters': 1})
                self.write(path, header, rows)
                config, actual, rules, loaded = load_run(path)
                report = describe(config, actual, rules, loaded)
                self.assertEqual(report['first_losers'], [names[0]])
                self.assertEqual(report['first_loss_step'], 1)
                self.assertEqual(report['definitive_winner'], 'unresolved')
                self.assertEqual(len(report['final_counts']), n)

    def test_inference_requires_a_species_that_defeats_every_survivor(self):
        with tempfile.TemporaryDirectory() as folder:
            _, _, names, beats, _ = self.fixture(folder)
        self.assertEqual(dominant_survivor(names, [1, 1, 1, 0, 0], beats), 'rock')
        self.assertEqual(dominant_survivor(names, [1, 0, 1, 0, 1], beats), 'unresolved')
        self.assertEqual(dominant_survivor(names, [0, 0, 0, 4, 0], beats), 'paper')

    def test_conversion_totals_and_invalid_accounting(self):
        with tempfile.TemporaryDirectory() as folder:
            path, header, names, _, rows = self.fixture(folder, mode='convert')
            rows[1].update({names[0]: 2, names[1]: 0, 'living_species': 4,
                            'step_conversions': 1, 'total_conversions': 1,
                            'step_encounters': 1, 'total_encounters': 1})
            self.write(path, header, rows)
            load_run(path)
            rows[1]['total'] = 4
            self.write(path, header, rows)
            with self.assertRaisesRegex(ValueError, 'totals'):
                load_run(path)
            rows[1]['total'] = 5
            rows[1]['total_conversions'] = 2
            self.write(path, header, rows)
            with self.assertRaisesRegex(ValueError, 'Cumulative'):
                load_run(path)

    def test_simultaneous_first_losses_are_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as folder:
            path, header, names, _, rows = self.fixture(folder)
            rows[1].update({names[3]: 0, names[4]: 0, 'total': 3, 'living_species': 3,
                            'step_deaths': 2, 'total_deaths': 2, 'step_encounters': 2, 'total_encounters': 2})
            self.write(path, header, rows)
            report = describe(*load_run(path))
            self.assertEqual(report['first_losers'], ['paper', 'spock'])
            self.assertEqual(report['definitive_winner'], 'rock')


if __name__ == '__main__':
    unittest.main()
