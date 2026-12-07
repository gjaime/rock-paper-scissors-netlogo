#!/usr/bin/env python3
"""Run a reproducible 2 x 2 suite: five/fifteen species, elimination/conversion."""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from copy import deepcopy
from contextlib import contextmanager
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import os
from pathlib import Path
import random
import secrets
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from analysis.provenance import snapshot_analysis_code
from analysis.movement import (movement_settings, movement_signature, movement_from_args, add_movement_arguments)

ROOT = Path(__file__).resolve().parents[1]
MODELS = {'rpsls': ('rock-paper-scissors-lizard-spock.nlogox', 150),
          'rps15': ('rock-paper-scissors-15.nlogox', 100)}


def now():
    return datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds')


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(path)


def seed_schedule(count, master_seed):
    seeds = random.Random(master_seed).sample(range(1, 2147483647), count * 4)
    return [seeds[start:start + count] for start in range(0, len(seeds), count)]


def experiment_model(model, mode, seeds, output, steps, population, layout, world_side=None,
                     movement_mode="random", vision_radius=20, attraction_strength=2):
    model = deepcopy(model)
    experiments = model.find('experiments')
    experiments.clear()
    trial = ET.SubElement(experiments, 'experiment', name='extended-trials', repetitions='1',
                          sequentialRunOrder='true', runMetricsEveryStep='false')
    ET.SubElement(trial, 'setup').text = 'setup'
    ET.SubElement(trial, 'go').text = 'go-for-horizon' if mode == 'convert' else 'go'
    ET.SubElement(trial, 'exitCondition').text = 'ticks >= step-limit' if mode == 'convert' else 'finished?'
    metrics = ET.SubElement(trial, 'metrics')
    for name in ('ticks', 'actual-seed', 'run-status', 'winner', 'definitive-winner',
                 'outcome-basis', 'living-species', 'species-counts', 'total-population',
                 'first-losers', 'first-loss-step', 'total-deaths', 'total-conversions'):
        ET.SubElement(metrics, 'metric').text = name
    constants = ET.SubElement(trial, 'constants')
    settings = {'agents-per-species': population, 'min-cluster-gap': 30, 'max-steps': steps,
                'auto-world-size?': 'true', 'show-log?': 'false', 'save-history?': 'true',
                'kill-?': str(mode == 'kill').lower(), 'initial-layout': json.dumps(layout),
                'movement-mode': json.dumps(movement_mode), 'vision-radius': vision_radius,
                'attraction-strength': attraction_strength}
    if world_side is not None:
        settings.update({'auto-world-size?': 'false', 'world-side': world_side})
    for name, value in settings.items():
        control = ET.SubElement(constants, 'enumeratedValueSet', variable=name)
        ET.SubElement(control, 'value', value=str(value))
    sub = ET.SubElement(ET.SubElement(trial, 'subExperiments'), 'subExperiment')
    values = ET.SubElement(sub, 'enumeratedValueSet', variable='seed')
    for seed in seeds:
        ET.SubElement(values, 'value', value=str(seed))
    directory = json.dumps(str(Path(output).resolve()) + '/')
    ET.SubElement(trial, 'postRun').text = f'export-results (word {directory} run-id "-seed-" actual-seed)'
    return model



def reference_settings(folder, movement=None):
    """Match actual baseline universes and exclude every baseline trial seed."""
    folder = Path(folder).resolve()
    manifest = json.loads((folder / 'manifest.json').read_text())
    excluded = set()
    for name in manifest['cells']:
        cell = json.loads((folder / name / 'manifest.json').read_text())
        excluded.update(cell['seeds'])
        if movement is not None and movement_signature(cell) != movement_signature(movement):
            raise ValueError('Reference suite uses different movement settings.')
    worlds = {}
    for variant, (_, population) in MODELS.items():
        files = sorted((folder / (variant + '-kill') / 'individual').glob('*-config.csv'))
        if not files:
            raise ValueError('Reference suite needs at least one completed kill run per variant.')
        with files[0].open(newline='') as stream:
            config = {row['parameter']: row['value'] for row in csv.DictReader(stream)}
        if movement is not None and movement_signature(config) != movement_signature(movement):
            raise ValueError('Reference run uses different movement settings.')
        side = int(config['world_width'])
        if int(config['world_height']) != side or config['wrap_x'] != 'true' or config['wrap_y'] != 'true':
            raise ValueError('Reference world must be a periodic square.')
        if any(int(n) != population for n in config['initial_counts_csv'].split(',')):
            raise ValueError('Reference populations differ from the extended model defaults.')
        worlds[variant] = side
    return worlds, excluded


def reserved_workspaces(folder):
    """Reserve slots for the peer's active cells and any immediately queued cells."""
    if folder is None:
        return 0
    folder = Path(folder)
    suite = json.loads((folder / 'manifest.json').read_text())
    possible = []
    for name in suite['cells']:
        cell = json.loads((folder / name / 'manifest.json').read_text())
        if cell['status'] in ('pending', 'running'):
            possible.append(cell['threads'])
    return sum(sorted(possible, reverse=True)[:suite['parallel_cells']])


def resolve_threads(maximum, budget, peer, active):
    available = budget - peer - active
    # Avoid starting a long cell with one worker when two were requested.
    minimum = min(2, maximum)
    return min(maximum, available) if available >= minimum else 0


def set_cell_threads(cell, threads):
    manifest = json.loads((cell / 'manifest.json').read_text())
    if manifest['status'] != 'pending':
        raise ValueError('Cannot change resources after a cell starts.')
    command = manifest['command']
    command[command.index('--threads') + 1] = str(threads)
    for i, argument in enumerate(command):
        if argument.startswith('-XX:ActiveProcessorCount='):
            command[i] = f'-XX:ActiveProcessorCount={threads}'
    manifest.update(threads=threads, command=command)
    write_json(cell / 'manifest.json', manifest)

def prepare(args):
    movement = movement_from_args(args)
    base = ROOT / 'runs' / ('extended-suite-' + datetime.now(ZoneInfo('America/Mexico_City')).strftime('%Y-%m-%d_%H-%M-%S'))
    folder = base
    suffix = 0
    while folder.exists():
        suffix += 1
        folder = base.with_name(base.name + f'_{suffix}')
    folder.mkdir(parents=True)
    reference = getattr(args, 'reference_suite', None)
    worlds, excluded = reference_settings(reference, movement) if reference else ({}, set())
    master = args.master_seed if args.master_seed is not None else secrets.randbits(64)
    schedules = seed_schedule(args.runs, master)
    while excluded.intersection(seed for cell in schedules for seed in cell):
        if args.master_seed is not None:
            raise ValueError('The supplied master seed repeats a reference-suite seed; choose another master.')
        master = secrets.randbits(64)
        schedules = seed_schedule(args.runs, master)
    cells = []
    for index, (variant, mode) in enumerate((('rpsls', 'kill'), ('rps15', 'kill'),
                                            ('rpsls', 'convert'), ('rps15', 'convert'))):
        filename, population = MODELS[variant]
        cell = folder / f'{variant}-{mode}'
        (cell / 'individual').mkdir(parents=True)
        (cell / 'model' / 'models').mkdir(parents=True)
        for source in sorted((ROOT / 'models').glob('*.nls')):
            shutil.copy2(source, cell / 'model' / 'models' / source.name)
        model = experiment_model(ET.parse(ROOT / filename).getroot(), mode, schedules[index],
                                 cell / 'individual', args.max_steps, population, args.layout, worlds.get(variant),
                                 movement["movement_mode"], movement["vision_radius_patches"], movement["attraction_strength"])
        ET.indent(model, space='  ')
        model_path = cell / 'model' / filename
        ET.ElementTree(model).write(model_path, encoding='utf-8', xml_declaration=True)
        hashes = {str(p.relative_to(cell / 'model')): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in (cell / 'model').rglob('*') if p.is_file()}
        manifest = {**movement, 'ruleset': variant, 'interaction_mode': mode, 'requested_runs': args.runs,
                    'initial_per_species': population, 'initial_layout': args.layout,
                    'step_limit': args.max_steps, 'min_cluster_gap': 30,
                    'stop_rule': 'fixed-horizon' if mode == 'convert' else 'fixation-or-limit',
                    'seeds': schedules[index], 'status': 'pending', 'model_sha256': hashes,
                    'threads': args.threads, 'created_at': now(),
                    'world_side': worlds.get(variant), 'matched_reference_suite': str(Path(reference).resolve()) if reference else None}
        cmd = [str(args.netlogo / 'lib/runtime/bin/java'), f'-Xmx{args.heap_mb}m',
               f'-XX:ActiveProcessorCount={args.threads}', '-Djava.awt.headless=true',
               '-Dnetlogo.extensions.dir=' + str(args.netlogo / 'extensions'),
               '--class-path', str(args.netlogo / 'lib/app/*'), 'org.nlogo.headless.Main',
               '--model', str(model_path), '--experiment', 'extended-trials',
               '--threads', str(args.threads), '--table', str(cell / 'raw-results.csv')]
        manifest['command'] = cmd
        write_json(cell / 'manifest.json', manifest)
        with (cell / 'seeds.csv').open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['run', 'seed'])
            writer.writerows(enumerate(schedules[index], 1))
        cells.append(cell)
    code_hashes = snapshot_analysis_code(folder / 'analysis' / 'code')
    manifest = {**movement, 'created_at': now(), 'status': 'prepared', 'runs_per_cell': args.runs,
                'total_runs': 4 * args.runs, 'step_limit': args.max_steps,
                'master_seed': master, 'seed_method': 'Globally distinct random 31-bit seeds from the saved random master seed',
                'initial_layout': args.layout, 'parallel_cells': args.jobs,
                'threads_per_cell': args.threads, 'heap_mb_per_cell': args.heap_mb,
                'cells': [cell.name for cell in cells], 'analysis_code_sha256': code_hashes,
                'reference_suite': str(Path(reference).resolve()) if reference else None,
                'share_with_suite': str(Path(args.share_with).resolve()) if getattr(args, 'share_with', None) else None,
                'workspace_budget': getattr(args, 'workspace_budget', args.jobs * args.threads),
                'matched_worlds': worlds, 'reference_seeds_excluded': len(excluded)}
    write_json(folder / 'manifest.json', manifest)
    return folder, cells, manifest


def execute_cell(cell):
    manifest = json.loads((cell / 'manifest.json').read_text())
    manifest.update(status='running', started_at=now())
    write_json(cell / 'manifest.json', manifest)
    started = time.monotonic()
    with (cell / 'engine.log').open('w') as stream:
        process = subprocess.Popen(manifest['command'], stdout=stream, stderr=subprocess.STDOUT)
        manifest['engine_pid'] = process.pid
        write_json(cell / 'manifest.json', manifest)
        code = process.wait()
    manifest.update(finished_at=now(), elapsed_seconds=time.monotonic() - started,
                    status='simulated' if code == 0 else 'failed', returncode=code)
    write_json(cell / 'manifest.json', manifest)
    if code != 0:
        raise RuntimeError(f'NetLogo exited {code}; see {cell / "engine.log"}')
    print(f'Simulated: {cell.name}', flush=True)
    return cell




@contextmanager
def suite_lock(folder):
    """A filesystem lock also protects against controllers in another PID namespace."""
    stream = (Path(folder) / 'runner.lock').open('a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            if stream.tell() == 0:
                stream.write(b'0'); stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        stream.close()
        raise RuntimeError('Another controller holds the suite lock: ' + str(folder)) from error
    try:
        yield
    finally:
        if os.name == 'nt':
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        stream.close()

def completed_exports(cell, manifest):
    """Recognize complete export triples; return partial files for preservation."""
    suffixes = ('-populations.csv', '-summary.csv', '-config.csv')
    groups = {}
    for path in (cell / 'individual').glob('*.csv'):
        suffix = next((value for value in suffixes if path.name.endswith(value)), None)
        if suffix is None:
            raise ValueError('Unexpected file in individual exports: ' + str(path))
        groups.setdefault(path.name.removesuffix(suffix), {})[suffix] = path
    completed, partial = {}, []
    for prefix, files in groups.items():
        try:
            seed = int(prefix.rsplit('-seed-', 1)[1])
        except (IndexError, ValueError):
            raise ValueError('Cannot identify the export seed: ' + prefix)
        if seed not in manifest['seeds']:
            raise ValueError('Export contains an unexpected seed: ' + str(seed))
        try:
            if set(files) != set(suffixes):
                raise ValueError('Incomplete export triple')
            with files['-config.csv'].open(newline='') as stream:
                config = {row['parameter']: row['value'] for row in csv.DictReader(stream)}
            with files['-summary.csv'].open(newline='') as stream:
                summaries = list(csv.DictReader(stream))
            if len(summaries) != 1:
                raise ValueError('Incomplete summary')
            summary = summaries[0]
            names = next(csv.reader([config['species_order_csv']]))
            if config.get('schema_version') != 'cyclic-1' or config['ruleset'] != manifest['ruleset']:
                raise ValueError('Unexpected configuration schema or ruleset')
            if movement_signature(config) != movement_signature(manifest):
                raise ValueError('Unexpected movement settings')
            if config['interaction_mode'] != manifest['interaction_mode'] or config['layout'] != manifest['initial_layout']:
                raise ValueError('Unexpected interaction or placement')
            if int(config['seed']) != seed or int(summary['seed']) != seed:
                raise ValueError('Seed mismatch')
            if any('formation_' + name not in config for name in names):
                raise ValueError('Truncated configuration')
            steps = int(summary['steps'])
            if steps > manifest['step_limit'] or summary['status'] not in ('fixation', 'step-limit'):
                raise ValueError('Invalid terminal state')
            if manifest['interaction_mode'] == 'convert' and steps != manifest['step_limit']:
                raise ValueError('Incomplete conversion horizon')
            if steps < manifest['step_limit'] and int(summary['living_species']) != 1:
                raise ValueError('Incomplete elimination horizon')
            with files['-populations.csv'].open('rb') as stream:
                stream.seek(0, 2)
                stream.seek(max(0, stream.tell() - 8192))
                last = stream.read().splitlines()[-1].decode('utf-8')
            row = next(csv.reader([last]))
            if len(row) != len(names) + 9 or int(row[0]) != steps:
                raise ValueError('Truncated population history')
            if int(row[len(names)+1]) != int(summary['total']) or int(row[len(names)+2]) != int(summary['living_species']):
                raise ValueError('Terminal population mismatch')
            if any(int(row[i+1]) != int(summary[name]) for i,name in enumerate(names)):
                raise ValueError('Terminal species mismatch')
        except (ValueError, KeyError, IndexError, csv.Error) as error:
            partial.append({'prefix': prefix, 'reason': str(error), 'files': list(files.values())})
            continue
        if seed in completed:
            raise ValueError('Duplicate complete exports for seed ' + str(seed))
        completed[seed] = list(files.values())
    return completed, partial


def prepare_resume(args):
    folder = Path(args.resume).resolve()
    manifest = json.loads((folder / 'manifest.json').read_text())
    # Older controllers predate filesystem locking; a recent heartbeat is a
    # conservative guard even when their recorded PID belongs to another namespace.
    if manifest.get('status') == 'running' and not manifest.get('locking_protocol'):
        progress_path = folder / 'progress.json'
        if progress_path.exists():
            heartbeat = json.loads(progress_path.read_text()).get('updated_at')
            if heartbeat and (datetime.now(ZoneInfo('America/Mexico_City')) - datetime.fromisoformat(heartbeat)).total_seconds() < 45:
                raise ValueError('The legacy runner has a recent heartbeat; confirm it has stopped before resuming.')
    previous_pid = manifest.get('runner_pid')
    # A PID from another namespace may refer to a different process; verify command identity.
    if previous_pid and previous_pid != os.getpid():
        command_file = Path('/proc') / str(previous_pid) / 'cmdline'
        if command_file.exists() and b'scripts.run_extended_batch' in command_file.read_bytes():
            raise ValueError('The recorded runner still appears active; do not resume it twice.')
    args.runs = manifest['runs_per_cell']
    args.max_steps = manifest['step_limit']
    args.layout = manifest['initial_layout']
    movement = movement_settings(manifest)
    args.movement_mode = movement['movement_mode']
    args.vision_radius = movement['vision_radius_patches']
    args.attraction_strength = movement['attraction_strength']
    if not args.share_with and manifest.get('share_with_suite'):
        args.share_with = Path(manifest['share_with_suite'])
    stamp = datetime.now(ZoneInfo('America/Mexico_City')).strftime('%Y-%m-%d_%H-%M-%S-%f')
    cells = [folder / name for name in manifest['cells']]
    recovery = []
    for cell in cells:
        current = json.loads((cell / 'manifest.json').read_text())
        for name, digest in current['model_sha256'].items():
            if hashlib.sha256((cell / 'model' / name).read_bytes()).hexdigest() != digest:
                raise ValueError('Frozen model changed: ' + str(cell / 'model' / name))
        completed, partial = completed_exports(cell, current)
        preserved = []
        for entry in partial:
            target = cell / 'interrupted' / stamp
            target.mkdir(parents=True, exist_ok=True)
            for source in entry['files']:
                digest = hashlib.sha256(source.read_bytes()).hexdigest()
                destination = target / source.name
                source.rename(destination)
                preserved.append({'file': str(destination.relative_to(folder)), 'sha256': digest, 'reason': entry['reason']})
        remaining = [seed for seed in current['seeds'] if seed not in completed]
        record = {'at': now(), 'completed_before_resume': len(completed),
                  'remaining_seeds': remaining, 'preserved_partial_files': preserved}
        if remaining:
            attempt = cell / 'resume' / stamp
            shutil.copytree(cell / 'model', attempt / 'model')
            if (cell / 'engine.log').exists():
                shutil.copy2(cell / 'engine.log', attempt / 'previous-engine.log')
            model_path = next((attempt / 'model').glob('*.nlogox'))
            root = ET.parse(model_path).getroot()
            values = root.find('experiments/experiment/subExperiments/subExperiment/enumeratedValueSet')
            for value in list(values):
                values.remove(value)
            for seed in remaining:
                ET.SubElement(values, 'value', value=str(seed))
            ET.indent(root, space='  ')
            ET.ElementTree(root).write(model_path, encoding='utf-8', xml_declaration=True)
            command = list(current.get('initial_command', current['command']))
            command[command.index('--model') + 1] = str(model_path)
            command[command.index('--table') + 1] = str(attempt / 'raw-results.csv')
            current.setdefault('initial_command', current['command'])
            current.setdefault('initial_started_at', current.get('started_at'))
            current['command'] = command
            current['status'] = 'pending'
            record['attempt_model'] = str(model_path.relative_to(folder))
            record['attempt_model_sha256'] = hashlib.sha256(model_path.read_bytes()).hexdigest()
        else:
            current['status'] = 'simulated'
        current.setdefault('resume_attempts', []).append(record)
        current['completed_before_resume'] = len(completed)
        current.pop('engine_pid', None)
        write_json(cell / 'manifest.json', current)
        recovery.append({'cell': cell.name, **record})
    controller = folder / 'analysis' / ('controller-resume-' + stamp)
    hashes = snapshot_analysis_code(controller)
    manifest.setdefault('resumptions', []).append({'at': now(), 'python': sys.version,
        'controller': str(controller.relative_to(folder)), 'controller_sha256': hashes, 'cells': recovery})
    manifest['resumed_at'] = now()
    manifest['parallel_cells'] = args.jobs
    manifest['threads_per_cell'] = args.threads
    manifest['workspace_budget'] = args.workspace_budget
    write_json(folder / 'manifest.json', manifest)
    return folder, cells, manifest

def run(args):
    if args.resume:
        folder = Path(args.resume).resolve()
        with suite_lock(folder):
            prepared = prepare_resume(args)
            return run_prepared(args, *prepared)
    prepared = prepare(args)
    with suite_lock(prepared[0]):
        return run_prepared(args, *prepared)


def run_prepared(args, folder, cells, manifest):
    print(f'Suite: {folder}', flush=True)
    manifest['locking_protocol'] = 'file-lock-v1'
    manifest.setdefault('started_at', now())
    manifest.update(status='running', runner_pid=os.getpid())
    write_json(folder / 'manifest.json', manifest)
    failures = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        active, queued = {}, [cell for cell in cells if json.loads((cell / 'manifest.json').read_text())['status'] == 'pending']
        previous = None
        while active or queued:
            peer = reserved_workspaces(getattr(args, 'share_with', None))
            allocated = sum(threads for _, threads in active.values())
            budget = getattr(args, 'workspace_budget', args.jobs * args.threads)
            while queued and len(active) < args.jobs:
                threads = resolve_threads(args.threads, budget, peer, allocated)
                if not threads:
                    break
                cell = queued.pop(0)
                set_cell_threads(cell, threads)
                active[pool.submit(execute_cell, cell)] = (cell, threads)
                allocated += threads
            if active:
                done, _ = wait(active, timeout=15, return_when=FIRST_COMPLETED)
            else:
                time.sleep(15)
                done = []
            for future in done:
                cell, _ = active.pop(future)
                try:
                    future.result()
                except Exception as error:
                    failures.append(str(error))
                    print(str(error), flush=True)
            progress = {cell.name: len(list((cell / 'individual').glob('*-config.csv'))) for cell in cells}
            write_json(folder / 'progress.json', {'updated_at': now(), 'completed_exports': progress,
                                                  'total': sum(progress.values()), 'expected': 4 * args.runs,
                                                  'queued_cells': [cell.name for cell in queued],
                                                  'active_workspaces': sum(threads for _, threads in active.values()),
                                                  'peer_reserved_workspaces': peer})
            if progress != previous:
                print(f'Exported: {sum(progress.values())}/{4 * args.runs} {progress}', flush=True)
                previous = progress
    if failures:
        manifest.update(status='failed', errors=failures, finished_at=now())
        write_json(folder / 'manifest.json', manifest)
        raise RuntimeError('; '.join(failures))
    manifest['status'] = 'analyzing'
    write_json(folder / 'manifest.json', manifest)
    try:
        # Always analyze with the source archived before any simulations started.
        command = [sys.executable, '-m', 'analysis.analyze_extended_batch', str(folder)]
        with (folder / 'analysis' / 'engine.log').open('w') as stream:
            subprocess.run(command, cwd=folder / 'analysis' / 'code', stdout=stream,
                           stderr=subprocess.STDOUT, check=True)
        report = json.loads((folder / 'analysis' / 'suite-summary.json').read_text())
        if manifest.get('reference_suite'):
            manifest['status'] = 'fitting-and-reporting'
            write_json(folder / 'manifest.json', manifest)
            command = [sys.executable, '-m', 'analysis.report_extended_study',
                       manifest['reference_suite'], str(folder)]
            with (folder / 'analysis' / 'study-report.log').open('w') as stream:
                subprocess.run(command, cwd=folder / 'analysis' / 'code', stdout=stream,
                               stderr=subprocess.STDOUT, check=True)
    except Exception as error:
        manifest.update(status='analysis-failed', error=str(error), finished_at=now())
        write_json(folder / 'manifest.json', manifest)
        raise
    manifest.update(status='complete', finished_at=now())
    write_json(folder / 'manifest.json', manifest)
    print(json.dumps(report, indent=2), flush=True)
    print(f'Complete: {folder}', flush=True)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_movement_arguments(parser)
    parser.add_argument('--runs', type=int, default=100, help='Trials in each of the four cells')
    parser.add_argument('--max-steps', type=int, default=60000)
    parser.add_argument('--layout', choices=['rectangular-clusters', 'random'], default='rectangular-clusters')
    parser.add_argument('--jobs', type=int, default=2, help='Concurrent cells')
    parser.add_argument('--threads', type=int, default=3, help='NetLogo workspaces per cell')
    parser.add_argument('--heap-mb', type=int, default=4096)
    parser.add_argument('--master-seed', type=int)
    parser.add_argument('--netlogo', type=Path, default=Path('/opt/netlogo'))
    parser.add_argument('--analyze-only', type=Path)
    parser.add_argument('--resume', type=Path, help='Resume an interrupted suite, preserving complete exports and the original seed schedule')
    parser.add_argument('--reference-suite', type=Path, help='Match baseline universes, exclude its seeds and generate a comparative final report')
    parser.add_argument('--share-with', type=Path, help='Account for another active suite when scheduling workers')
    parser.add_argument('--workspace-budget', type=int, default=8, help='Maximum shared NetLogo workspaces')
    args = parser.parse_args()
    try:
        movement_from_args(args)
    except ValueError as error:
        parser.error(str(error))
    if min(args.runs, args.max_steps, args.jobs, args.threads, args.heap_mb) < 1:
        parser.error('Counts, steps, concurrency and heap size must be positive.')
    if args.workspace_budget < min(2, args.threads):
        parser.error('workspace-budget must allow at least min(2, threads) workers.')
    if args.resume and args.analyze_only:
        parser.error('Choose either --resume or --analyze-only.')
    if args.analyze_only:
        from analysis.analyze_extended_batch import analyze_suite
        print(json.dumps(analyze_suite(args.analyze_only.resolve()), indent=2))
    else:
        run(args)


if __name__ == '__main__':
    main()
