import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from analysis.provenance import snapshot_analysis_code


class AnalysisSnapshotTests(unittest.TestCase):
    def test_archived_package_runs_without_the_original_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder)/'code'
            hashes = snapshot_analysis_code(destination)
            for name, digest in hashes.items():
                self.assertEqual(hashlib.sha256((destination/name).read_bytes()).hexdigest(), digest)
            self.assertIn('analysis/__init__.py', hashes)
            self.assertIn('scripts/run_batch.py', hashes)
            result = subprocess.run([sys.executable, '-m', 'analysis.outcomes', '--help'],
                                    cwd=destination, env={**os.environ, 'PYTHONPATH': str(destination)},
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('usage:', result.stdout)

    def test_archived_code_can_snapshot_itself_in_place(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder)/'code'
            snapshot_analysis_code(destination)
            result = subprocess.run([sys.executable, '-c',
                'from analysis.provenance import snapshot_analysis_code; snapshot_analysis_code(".")'],
                cwd=destination, env={**os.environ, 'PYTHONPATH': str(destination)},
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
