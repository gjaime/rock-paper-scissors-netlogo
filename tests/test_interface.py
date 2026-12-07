"""Check serialized widget constraints used by NetLogo's graphical loader."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

MODEL = Path(__file__).resolve().parents[1] / 'rock-paper-scissors.nlogox'


class InterfaceTests(unittest.TestCase):
    def test_parameter_widget_names_match_compiled_globals(self):
        root = ET.parse(MODEL).getroot()
        controls = [item for item in root.find('widgets')
                    if item.tag in ('slider', 'switch', 'chooser')]
        self.assertTrue(controls)
        for control in controls:
            with self.subTest(variable=control.get('variable')):
                # The desktop slider loader derives the variable from display.
                # Headless mode uses variable, so different labels can hide a GUI failure.
                self.assertEqual(control.get('display'), control.get('variable'))

    def test_save_button_writes_run_data(self):
        widgets = ET.parse(MODEL).getroot().find('widgets')
        buttons = [item for item in widgets.findall('button') if item.get('display') == 'Save run CSV']
        self.assertEqual(len(buttons), 1)
        self.assertEqual(buttons[0].text, 'save-run')

    def test_conversion_batch_uses_the_full_horizon(self):
        experiments = ET.parse(MODEL).getroot().find('experiments')
        trial = next(item for item in experiments if item.get('name') == '200-horizon-random-convert')
        self.assertEqual(trial.get('repetitions'), '200')
        self.assertEqual(trial.findtext('go'), 'go-for-horizon')
        self.assertEqual(trial.findtext('exitCondition'), 'ticks >= step-limit')
        constants = {item.get('variable'): item.find('value').get('value') for item in trial.find('constants')}
        self.assertEqual(constants['kill-?'], 'false')
        self.assertEqual(constants['max-steps'], '30000')

    def test_large_view_and_both_plots_are_preserved(self):
        widgets = ET.parse(MODEL).getroot().find('widgets')
        view = widgets.find('view')
        self.assertEqual(float(view.get('patchSize')) * 100, 750)
        plots = widgets.findall('plot')
        self.assertEqual(len(plots), 2)
        for plot in plots:
            self.assertGreaterEqual(int(plot.get('width')), 850)
            self.assertGreaterEqual(int(plot.get('height')), 350)


class ExtendedInterfaceTests(unittest.TestCase):
    def test_extended_models_have_requested_defaults_and_valid_controls(self):
        for filename, population, side in [('rock-paper-scissors-lizard-spock.nlogox', 150, 159),
                                            ('rock-paper-scissors-15.nlogox', 100, 295)]:
            with self.subTest(model=filename):
                root = ET.parse(MODEL.with_name(filename)).getroot()
                widgets = root.find('widgets')
                controls = {w.get('variable'): w for w in widgets
                            if w.tag in ('slider', 'switch', 'chooser')}
                for name, control in controls.items():
                    self.assertEqual(control.get('display'), name)
                self.assertEqual(float(controls['agents-per-species'].get('default')), population)
                self.assertEqual(float(controls['world-side'].get('default')), side)
                self.assertEqual(float(controls['min-cluster-gap'].get('default')), 30)
                maximum = next(w for w in widgets if w.get('variable') == 'max-steps')
                self.assertEqual(float(maximum.text), 60000)
                self.assertEqual(widgets.find('view').get('wrappingAllowedX'), 'true')
                self.assertEqual(widgets.find('view').get('wrappingAllowedY'), 'true')
                self.assertAlmostEqual(float(widgets.find('view').get('patchSize')) * side, 750)
                for plot in widgets.findall('plot'):
                    self.assertGreaterEqual(int(plot.get('width')), 850)
                    self.assertGreaterEqual(int(plot.get('height')), 350)
                shape_names = {shape.get('name') for shape in root.find('turtleShapes')}
                self.assertTrue({'circle', 'square', 'x', 'lizard', 'spock', 'water'} <= shape_names)


if __name__ == '__main__':
    unittest.main()
