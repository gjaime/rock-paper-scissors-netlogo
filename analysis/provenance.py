"""Keep archived analysis source executable after package reorganization."""
import hashlib
from pathlib import Path
import shutil


def snapshot_analysis_code(destination):
    root = Path(__file__).resolve().parents[1]
    destination = Path(destination)
    sources = sorted((root/'analysis').glob('*.py'))
    sources += [root/'scripts/__init__.py', root/'scripts/run_batch.py', root/'requirements-analysis.txt']
    hashes = {}
    for source in sources:
        relative = source.relative_to(root)
        target = destination/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
        hashes[relative.as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    return hashes
