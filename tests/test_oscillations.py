import unittest
try:
    import numpy as np
    from analysis.analyze_oscillations import spectral_metrics
except ModuleNotFoundError:
    np=None


@unittest.skipIf(np is None, 'Install requirements-analysis.txt')
class OscillationTests(unittest.TestCase):
    def test_recovers_known_period_and_phase_offsets(self):
        t=np.arange(2000.)
        population=np.column_stack([200+40*np.sin(2*np.pi*t/100+phase) for phase in [0,2*np.pi/3,4*np.pi/3]])
        result=spectral_metrics(t,population,600)
        self.assertAlmostEqual(result['dominant_period_steps'],100,places=5)
        self.assertAlmostEqual(result['species']['paper']['phase_relative_to_rock_degrees'],120,places=5)
        self.assertAlmostEqual(result['species']['scissors']['phase_relative_to_rock_degrees'],-120,places=5)
        self.assertAlmostEqual(result['species']['rock']['harmonic_amplitude_agents'],40,places=5)

    def test_constant_composition_has_no_frequency(self):
        result=spectral_metrics(np.arange(100.),np.full((100,3),200.),600)
        self.assertEqual(result['status'],'insufficient_variation')

    def test_irregular_sampling_is_rejected(self):
        t=np.arange(100.)
        t[50:]+=.5
        with self.assertRaises(ValueError):
            spectral_metrics(t,np.column_stack([t,100-t,np.ones(100)]),201)


if __name__=='__main__':unittest.main()
