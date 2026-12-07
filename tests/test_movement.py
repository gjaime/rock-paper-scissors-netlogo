"""Movement controls, archived compatibility and safeguards for matched studies."""
import argparse
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from analysis.movement import movement_settings, movement_signature, movement_from_args, add_movement_arguments
from analysis.analyze_extended_batch import validate_cell_run
from analysis.report_extended_study import load_cohorts
from scripts import run_extended_batch as batch

ROOT = Path(__file__).resolve().parents[1]
HUNT = {'movement_mode': 'hunt-prey', 'vision_radius_patches': 20, 'attraction_strength': 2}


class MovementTests(unittest.TestCase):
    def test_legacy_exports_and_zero_strength_have_the_random_dynamics_signature(self):
        self.assertEqual(movement_signature({}), ('random',))
        self.assertEqual(movement_signature(dict(HUNT, attraction_strength=0)), ('random',))
        self.assertEqual(movement_signature(dict(HUNT, vision_radius_patches=0)), ('hunt-prey', 0., 2.))
        self.assertNotEqual(movement_signature(HUNT), movement_signature({}))
        self.assertNotEqual(movement_signature(HUNT), movement_signature(dict(HUNT, vision_radius_patches=0)))

    def test_cli_defaults_and_invalid_numeric_controls(self):
        parser = argparse.ArgumentParser()
        add_movement_arguments(parser)
        self.assertEqual(movement_from_args(parser.parse_args([])), movement_settings({}))
        self.assertEqual(movement_from_args(parser.parse_args(['--movement-mode', 'hunt-prey', '--vision-radius', '0'])), dict(HUNT, vision_radius_patches=0))
        for radius, strength in [(-1, 2), (float('inf'), 2), (float('nan'), 2), (20, -1), (20, 6), (20, float('nan'))]:
            with self.subTest(radius=radius, strength=strength), self.assertRaises(ValueError):
                movement_settings(dict(HUNT, vision_radius_patches=radius, attraction_strength=strength))

    def test_all_graphical_models_offer_the_same_controls_and_include_the_engine(self):
        for name in ['rock-paper-scissors.nlogox', *[v[0] for v in batch.MODELS.values()]]:
            root = ET.parse(ROOT/name).getroot()
            controls = {item.get('variable'): item for item in root.find('widgets')}
            chooser = controls['movement-mode']
            self.assertEqual(chooser.get('display'), 'movement-mode')
            self.assertEqual(chooser.get('current'), '0')
            self.assertEqual([v.get('value') for v in chooser], ['random', 'hunt-prey'])
            self.assertEqual(float(controls['vision-radius'].text), 20)
            self.assertEqual(float(controls['attraction-strength'].get('default')), 2)
            self.assertIn('models/movement.nls', root.findtext('code'))

    def test_prepared_suite_snapshots_include_hunting_code_and_settings(self):
        args = argparse.Namespace(runs=1, max_steps=10, layout='random', master_seed=123,
            jobs=1, threads=1, heap_mb=512, netlogo=Path('/opt/netlogo'), reference_suite=None,
            movement_mode='hunt-prey', vision_radius=20, attraction_strength=2)
        with tempfile.TemporaryDirectory() as directory, patch.object(batch, 'ROOT', Path(directory)):
            for name, _ in batch.MODELS.values():
                (Path(directory)/name).write_bytes((ROOT/name).read_bytes())
            (Path(directory)/'models').mkdir()
            for source in (ROOT/'models').glob('*.nls'):
                (Path(directory)/'models'/source.name).write_bytes(source.read_bytes())
            folder, cells, manifest = batch.prepare(args)
            self.assertEqual(movement_settings(manifest), HUNT)
            for cell in cells:
                record = json.loads((cell/'manifest.json').read_text())
                self.assertEqual(movement_settings(record), HUNT)
                self.assertIn('models/movement.nls', record['model_sha256'])
                root = ET.parse(next((cell/'model').glob('*.nlogox'))).getroot()
                constants = {v.get('variable'): v.find('value').get('value') for v in root.find('experiments/experiment/constants')}
                self.assertEqual(constants['movement-mode'], '"hunt-prey"')
                self.assertEqual(float(constants['vision-radius']), 20)
                self.assertEqual(float(constants['attraction-strength']), 2)

    def test_resume_restores_original_movement_instead_of_new_cli_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            manifest = dict(HUNT, cells=[], runs_per_cell=1, step_limit=10, initial_layout='random', status='failed')
            (folder/'manifest.json').write_text(json.dumps(manifest))
            args = argparse.Namespace(resume=folder, jobs=1, threads=1, workspace_budget=2, share_with=None,
                                      movement_mode='random', vision_radius=0, attraction_strength=0)
            batch.prepare_resume(args)
            self.assertEqual(movement_from_args(args), HUNT)

    def test_analysis_rejects_wrong_dynamics_but_accepts_legacy_random_exports(self):
        config = {'ruleset':'rpsls', 'interaction_mode':'convert', 'layout':'random', 'step_limit':'10',
                  'seed':'42', 'initial_counts_csv':'1,1,1,1,1'}
        manifest = {'ruleset':'rpsls', 'interaction_mode':'convert', 'initial_layout':'random', 'step_limit':10,
                    'initial_per_species':1}
        rows = [{'step':10, 'total':5, 'living_species':5}]
        summary = dict(seed=42, steps=10, total=5, living_species=5)
        validate_cell_run(config, rows, summary, manifest)
        with self.assertRaisesRegex(ValueError, 'movement'):
            validate_cell_run(dict(config, **HUNT), rows, summary, manifest)
        validate_cell_run(dict(config, **HUNT), rows, summary, dict(manifest, **HUNT))
        with self.assertRaisesRegex(ValueError, 'movement'):
            validate_cell_run(dict(config, **HUNT), rows, summary, dict(manifest, **dict(HUNT, vision_radius_patches=0)))

    def test_layout_report_rejects_movement_as_a_confounder(self):
        with tempfile.TemporaryDirectory() as directory:
            suite = Path(directory)
            names=[]
            for variant in ('rpsls', 'rps15'):
                for layout in ('rectangular-clusters', 'random'):
                    name = variant+'-'+layout; names.append(name); cell = suite/name
                    (cell/'analysis/individual').mkdir(parents=True)
                    manifest = dict(ruleset=variant, initial_layout=layout, interaction_mode='kill', requested_runs=1,
                                    seeds=[len(names)], step_limit=10)
                    if layout == 'random': manifest.update(HUNT)
                    (cell/'manifest.json').write_text(json.dumps(manifest))
                    (cell/'analysis/summary.json').write_text('{}')
                    report = dict(seed=len(names), world_width=100, world_height=100, initial_total=600, steps=10,
                                  final_counts={'a':1}, source_sha256={'run-populations.csv':'hash'})
                    report.update(movement_settings(manifest))
                    (cell/'analysis/individual/seed-test.json').write_text(json.dumps(report))
            (suite/'manifest.json').write_text(json.dumps({'cells':names}))
            with self.assertRaisesRegex(ValueError, 'Movement settings are confounded'):
                load_cohorts([suite])


if __name__ == '__main__':
    unittest.main()
