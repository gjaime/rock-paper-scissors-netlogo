"""Check extinction ranks, suite schedules and stopping without long simulations."""
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from analysis.extinction_order import extinction_events, rank_outcome, summarize_ranks, uniform_reference, holm_adjust
from analysis.analyze_extended_batch import validate_cell_run, stable_tail_spectrum
from scripts.run_extended_batch import seed_schedule, experiment_model, MODELS
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


class ExtinctionRankTests(unittest.TestCase):
    def test_ties_are_not_broken_by_species_order(self):
        events = extinction_events({'rock': 12, 'paper': 12, 'scissors': 20, 'spock': None})
        self.assertEqual(rank_outcome(events, 1)['status'], 'tied')
        self.assertEqual(rank_outcome(events, 2)['status'], 'tied')
        self.assertEqual(rank_outcome(events, 3)['species'], ['scissors'])
        self.assertEqual(rank_outcome(events, 4)['status'], 'censored')
        self.assertEqual(events[0]['rank_end'], 2)

    def test_unique_second_loss_and_censored_denominators(self):
        names = ['a', 'b', 'c', 'd', 'e']
        records = [{'extinction_order': extinction_events({'a': 5, 'b': 9})},
                   {'extinction_order': extinction_events({'b': 2})},
                   {'extinction_order': extinction_events({})}]
        result = summarize_ranks(records, names)
        self.assertEqual(result['1']['observed_unique'], 2)
        self.assertEqual(result['2']['observed_unique'], 1)
        self.assertEqual(result['2']['censored'], 2)
        self.assertEqual(result['2']['fraction_of_all_trials']['b'], 1/3)
        self.assertEqual(result['2']['fraction_of_observed_unique']['b'], 1)
        self.assertEqual(result['first_second_counts']['a']['b'], 1)

    def test_uniform_reference_uses_sparse_monte_carlo_and_large_sample_chisquare(self):
        sparse = uniform_reference(dict.fromkeys('abcde', 1), monte_carlo_samples=500)
        self.assertIn('Monte Carlo', sparse['method'])
        self.assertEqual(sparse['p_value'], 1)
        self.assertEqual(uniform_reference(dict.fromkeys('abcde', 20))['p_value'], 1)
        self.assertIsNone(uniform_reference(dict.fromkeys('abcde', 0))['p_value'])
        self.assertEqual(holm_adjust([.01, None, .04, .03]), [.03, None, .06, .06])


class ExtendedBatchTests(unittest.TestCase):
    def test_schedule_is_replayable_and_unique_across_all_four_cells(self):
        schedule = seed_schedule(100, 917253)
        self.assertEqual(schedule, seed_schedule(100, 917253))
        self.assertNotEqual(schedule, seed_schedule(100, 917254))
        seeds = [seed for cell in schedule for seed in cell]
        self.assertEqual(len(seeds), 400)
        self.assertEqual(len(set(seeds)), 400)

    def test_model_experiments_use_the_correct_stop_and_full_seed_schedule(self):
        for variant, (filename, population) in MODELS.items():
            for mode in ('kill', 'convert'):
                with self.subTest(variant=variant, mode=mode):
                    model = experiment_model(ET.parse(ROOT / filename).getroot(), mode, [12, 34],
                                             ROOT / 'runs' / 'test', 60000, population, 'rectangular-clusters')
                    trial = model.find('experiments/experiment')
                    self.assertEqual(trial.findtext('go'), 'go' if mode == 'kill' else 'go-for-horizon')
                    self.assertEqual(trial.findtext('exitCondition'), 'finished?' if mode == 'kill' else 'ticks >= step-limit')
                    self.assertEqual([int(v.get('value')) for v in trial.findall('subExperiments/subExperiment/enumeratedValueSet/value')], [12, 34])
                    constants = {item.get('variable'): item.find('value').get('value') for item in trial.find('constants')}
                    self.assertEqual(constants['max-steps'], '60000')
                    self.assertEqual(constants['agents-per-species'], str(population))

    def test_incomplete_trajectories_are_rejected_and_absorbing_kill_is_accepted(self):
        config = {'ruleset': 'rpsls', 'interaction_mode': 'convert', 'layout': 'rectangular-clusters',
                  'step_limit': '60', 'seed': '42', 'initial_counts_csv': '150,150,150,150,150'}
        manifest = {'ruleset': 'rpsls', 'interaction_mode': 'convert', 'initial_layout': 'rectangular-clusters',
                    'step_limit': 60, 'initial_per_species': 150}
        rows = [{'step': 30, 'total': 750, 'living_species': 3}]
        summary = {'seed': '42', 'steps': '30', 'total': '750', 'living_species': '3'}
        with self.assertRaisesRegex(ValueError, 'entire fixed horizon'):
            validate_cell_run(config, rows, summary, manifest)
        config['interaction_mode'] = manifest['interaction_mode'] = 'kill'
        with self.assertRaisesRegex(ValueError, 'before fixation'):
            validate_cell_run(config, rows, summary, manifest)
        rows[0]['living_species'] = 1
        summary['living_species'] = '1'
        validate_cell_run(config, rows, summary, manifest)

    def test_spectrum_uses_final_survivor_set_and_finds_known_period(self):
        t = np.arange(2000)
        signal = np.column_stack([300 + 60*np.sin(2*np.pi*t/100), 300 - 60*np.sin(2*np.pi*t/100), np.zeros(len(t))])
        result = stable_tail_spectrum(signal, 199, 'convert')
        self.assertEqual(result['start_step'], 200)
        self.assertAlmostEqual(result['period_steps'], 100)
        self.assertNotEqual(stable_tail_spectrum(signal[:200], None, 'convert')['status'], 'descriptive-peak')


if __name__ == '__main__':
    unittest.main()
