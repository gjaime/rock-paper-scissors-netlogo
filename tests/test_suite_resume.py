"""Interrupted suites retain completed trials and rerun only missing seeds."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from scripts.run_extended_batch import completed_exports, prepare_resume, experiment_model, suite_lock

ROOT=Path(__file__).resolve().parents[1]
NAMES=['rock','scissors','lizard','paper','spock']


def triple(cell, seed):
    folder=cell/'individual';folder.mkdir(parents=True,exist_ok=True)
    prefix=folder/f'run-seed-{seed}'
    config={'schema_version':'cyclic-1','ruleset':'rpsls','species_order_csv':','.join(NAMES),
            'interaction_mode':'kill','layout':'random','seed':seed}
    config.update({'formation_'+name:'not-applicable' for name in NAMES})
    with prefix.with_name(prefix.name+'-config.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['parameter','value']);writer.writerows(config.items())
    with prefix.with_name(prefix.name+'-summary.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['seed','steps','status','total','living_species',*NAMES])
        writer.writerow([seed,1,'step-limit',5,5,*([1]*5)])
    with prefix.with_name(prefix.name+'-populations.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['step',*NAMES,'total','living_species','step_deaths','total_deaths',
                         'step_encounters','total_encounters','step_conversions','total_conversions'])
        for step in [0,1]:writer.writerow([step,*([1]*5),5,5,*([0]*6)])
    return list(folder.glob(f'run-seed-{seed}-*.csv'))


def manifest():
    return {'ruleset':'rpsls','initial_layout':'random','interaction_mode':'kill',
            'step_limit':1,'seeds':[1,2,3],'status':'running','threads':1}


class ResumeTests(unittest.TestCase):
    def test_filesystem_lock_prevents_a_second_controller(self):
        with tempfile.TemporaryDirectory() as folder:
            with suite_lock(folder):
                with self.assertRaisesRegex(RuntimeError,'suite lock'):
                    with suite_lock(folder):
                        pass
            with suite_lock(folder):
                pass

    def test_complete_and_partial_exports_are_distinguished(self):
        with tempfile.TemporaryDirectory() as folder:
            cell=Path(folder);triple(cell,1)
            (cell/'individual/run-seed-2-populations.csv').write_text('interrupted\n')
            done,partial=completed_exports(cell,manifest())
            self.assertEqual(set(done),{1})
            self.assertEqual(len(partial),1)
            self.assertIn('Incomplete export',partial[0]['reason'])

    def test_truncated_terminal_history_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as folder:
            cell=Path(folder);triple(cell,1)
            (cell/'individual/run-seed-1-populations.csv').write_text('step\n')
            done,partial=completed_exports(cell,manifest())
            self.assertFalse(done)
            self.assertEqual(len(partial),1)

    def test_foreign_seed_is_not_silently_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            cell=Path(folder);triple(cell,99)
            with self.assertRaisesRegex(ValueError,'unexpected seed'):
                completed_exports(cell,manifest())

    def test_resume_preserves_full_models_seed_schedule_data_and_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);cell=folder/'rpsls-kill';(cell/'model').mkdir(parents=True)
            paths=triple(cell,1)
            hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
            (cell/'individual/run-seed-2-populations.csv').write_text('partial-data\n')
            root=experiment_model(ET.parse(ROOT/'rock-paper-scissors-lizard-spock.nlogox').getroot(),
                                  'kill',[1,2,3],cell/'individual',1,1,'random',30)
            model=cell/'model/model.nlogox';ET.ElementTree(root).write(model)
            original_hash=hashlib.sha256(model.read_bytes()).hexdigest()
            table=cell/'raw-results.csv';table.write_text('original table\n')
            (cell/'engine.log').write_text('original engine log\n')
            current=manifest()
            current.update(model_sha256={'model.nlogox':original_hash},
                           command=['java','--model',str(model),'--table',str(table),'--threads','1'])
            (cell/'manifest.json').write_text(json.dumps(current))
            suite={'cells':['rpsls-kill'],'runs_per_cell':3,'step_limit':1,'initial_layout':'random',
                   'parallel_cells':1,'status':'running'}
            (folder/'manifest.json').write_text(json.dumps(suite))
            args=argparse.Namespace(resume=folder,jobs=1,threads=1,workspace_budget=2,share_with=None)
            _,_,resumed=prepare_resume(args)
            result=json.loads((cell/'manifest.json').read_text())
            self.assertEqual(result['seeds'],[1,2,3])
            self.assertEqual(result['completed_before_resume'],1)
            attempt=result['resume_attempts'][0]
            self.assertEqual(attempt['remaining_seeds'],[2,3])
            attempt_path=folder/attempt['attempt_model']
            values=ET.parse(attempt_path).findall('experiments/experiment/subExperiments/subExperiment/enumeratedValueSet/value')
            self.assertEqual([int(v.get('value')) for v in values],[2,3])
            self.assertEqual(hashlib.sha256(model.read_bytes()).hexdigest(),original_hash)
            self.assertEqual(table.read_text(),'original table\n')
            self.assertEqual((attempt_path.parent.parent/'previous-engine.log').read_text(),'original engine log\n')
            for p,digest in hashes.items():self.assertEqual(hashlib.sha256(Path(p).read_bytes()).hexdigest(),digest)
            self.assertFalse((cell/'individual/run-seed-2-populations.csv').exists())
            self.assertTrue(list((cell/'interrupted').rglob('run-seed-2-populations.csv')))
            self.assertTrue(resumed['resumptions'][0]['controller_sha256'])


if __name__=='__main__':unittest.main()
