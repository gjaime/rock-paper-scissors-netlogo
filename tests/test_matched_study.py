"""Matched worlds, bounded scheduling and decay-parameter inference."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from analysis.report_extended_study import comparison_grid, fit_population, compare_values
from scripts.run_extended_batch import reference_settings, reserved_workspaces, resolve_threads, experiment_model

ROOT=Path(__file__).resolve().parents[1]


class MatchedStudyTests(unittest.TestCase):
    def test_random_models_keep_the_reference_universe(self):
        model=ET.parse(ROOT/'rock-paper-scissors-15.nlogox').getroot()
        model=experiment_model(model,'kill',[12],Path('/tmp/test-matched'),60000,100,'random',295)
        constants={item.get('variable'):item.find('value').get('value') for item in model.find('experiments/experiment/constants')}
        self.assertEqual(constants['auto-world-size?'],'false')
        self.assertEqual(constants['world-side'],'295')
        self.assertEqual(constants['initial-layout'],'"random"')

    def test_scheduler_respects_peer_capacity_and_stays_useful_after_it_finishes(self):
        self.assertEqual(resolve_threads(3,8,6,0),2)
        self.assertEqual(resolve_threads(3,8,6,2),0)
        self.assertEqual(resolve_threads(3,8,3,2),3)
        self.assertEqual(resolve_threads(3,8,0,3),3)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'manifest.json').write_text(json.dumps({'cells':['a','b','c'],'parallel_cells':2}))
            for name,status in [('a','running'),('b','pending'),('c','simulated')]:
                (root/name).mkdir()
                (root/name/'manifest.json').write_text(json.dumps({'status':status,'threads':3}))
            self.assertEqual(reserved_workspaces(root),6)
            (root/'a/manifest.json').write_text(json.dumps({'status':'simulated','threads':3}))
            self.assertEqual(reserved_workspaces(root),3)

    def test_reference_reads_actual_worlds_and_every_reserved_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            names=['rpsls-kill','rps15-kill','rpsls-convert','rps15-convert']
            (root/'manifest.json').write_text(json.dumps({'cells':names}))
            for i,name in enumerate(names):
                (root/name/'individual').mkdir(parents=True)
                (root/name/'manifest.json').write_text(json.dumps({'seeds':[100+i]}))
                if name.endswith('-kill'):
                    n,side,pop=(5,159,150) if name.startswith('rpsls') else (15,295,100)
                    with (root/name/'individual/run-config.csv').open('w',newline='') as stream:
                        writer=csv.writer(stream);writer.writerow(['parameter','value'])
                        writer.writerows({'world_width':side,'world_height':side,'wrap_x':'true','wrap_y':'true',
                                          'initial_counts_csv':','.join([str(pop)]*n)}.items())
            worlds,seeds=reference_settings(root)
            self.assertEqual(worlds,{'rpsls':159,'rps15':295})
            self.assertEqual(seeds,{100,101,102,103})

    def test_common_grid_is_observed_and_resolves_the_early_decline(self):
        grid=comparison_grid(20000)
        self.assertEqual(grid[0],0)
        self.assertEqual(grid[-1],20000)
        self.assertIn(5,grid)
        self.assertIn(1000,grid)
        self.assertTrue(np.all(np.diff(grid)>0))

    def test_known_logistic_parameters_and_flags_for_incomplete_curves(self):
        t=np.arange(0,1001,2)
        y=5+145/(1+np.exp(.02*(t-350)))
        result=fit_population(t,y)
        logistic=next(row for row in result['models'] if row['model']=='logistic')
        self.assertAlmostEqual(logistic['parameters']['midpoint_step'],350,delta=1)
        self.assertAlmostEqual(logistic['parameters']['rate_per_step'],.02,delta=.0001)
        self.assertTrue(logistic['eligible_for_parameter_comparison'])
        self.assertEqual(fit_population(t,np.ones(len(t))*150)['status'],'constant')
        self.assertEqual(fit_population(t,np.linspace(150,148,len(t)))['status'],'insufficient_decline')

    def test_bootstrap_resamples_runs_and_reports_ties_and_missing_crossings(self):
        result=compare_values([1,1,None],[2,2,2],np.random.default_rng(7),repetitions=100)
        self.assertEqual(result['cluster_runs'],2)
        self.assertEqual(result['random_runs'],3)
        self.assertEqual(result['difference_bootstrap_95'],[1,1])
        self.assertIsNone(compare_values([None],[2],np.random.default_rng(7)))
        self.assertEqual(compare_values([1,1],[1,1],np.random.default_rng(7),100)['mann_whitney_distribution_p'],1)


if __name__=='__main__':unittest.main()
