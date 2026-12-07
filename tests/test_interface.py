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


if __name__ == '__main__':
    unittest.main()
