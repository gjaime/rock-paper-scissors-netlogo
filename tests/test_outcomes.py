import csv
from pathlib import Path
import tempfile
import unittest
from analysis.outcomes import classify_counts, classify_run


class OutcomeTests(unittest.TestCase):
    def test_each_absent_species_determines_the_remaining_winner(self):
        self.assertEqual(classify_counts({'rock':0,'paper':2,'scissors':3})['winner'],'scissors')
        self.assertEqual(classify_counts({'rock':2,'paper':0,'scissors':3})['winner'],'rock')
        self.assertEqual(classify_counts({'rock':2,'paper':3,'scissors':0})['winner'],'paper')

    def test_three_alive_is_unresolved_and_one_is_observed(self):
        self.assertIsNone(classify_counts({'rock':1,'paper':1,'scissors':1})['winner'])
        self.assertEqual(classify_counts({'rock':0,'paper':4,'scissors':0})['basis'],'observed-fixation')

    def test_first_loss_time_is_distinct_from_fixation_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'example-populations.csv'
            with path.open('w',newline='') as stream:
                writer=csv.writer(stream)
                writer.writerow(['step','rock','paper','scissors','total_deaths'])
                writer.writerows([[0,2,2,2,0],[3,1,1,0,4],[9,0,1,0,5]])
            result=classify_run(path)
        self.assertEqual(result['first_loser'],'scissors')
        self.assertEqual(result['first_loss_step'],3)
        self.assertEqual(result['winner_known_step'],3)
        self.assertEqual(result['observed_fixation_step'],9)
        self.assertEqual(result['definitive_winner'],'paper')
        self.assertEqual(result['predicted_final_survivors'],1)


if __name__=='__main__':unittest.main()
