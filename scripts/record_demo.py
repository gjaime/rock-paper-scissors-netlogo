#!/usr/bin/env python3
"""Record native NetLogo world frames with synchronized population plots as a GIF."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zoneinfo import ZoneInfo

os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir())/'rps-matplotlib'))
import matplotlib
matplotlib.use('Agg')
from matplotlib import font_manager
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
COLORS = ('#ed7912', '#249bcb', '#ba2184')
SPECIES = ('rock', 'paper', 'scissors')


def record(args):
    stamp = datetime.now(ZoneInfo('America/Mexico_City')).strftime('%Y-%m-%d_%H-%M-%S-%f')
    folder = ROOT/'runs/documentation'/('gif-'+stamp)
    model = folder/'model'; model.mkdir(parents=True)
    for name in ('rock-paper-scissors.nlogox', 'rock-paper-scissors.nls', 'models/movement.nls'):
        (model/name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT/name, model/name)
    command = [str(args.netlogo/'lib/runtime/bin/java'), '-Xmx512m', '-XX:ActiveProcessorCount=2',
               '-Djava.awt.headless=true', '-Dnetlogo.extensions.dir='+str(args.netlogo/'extensions'),
               '--class-path', str(args.netlogo/'lib/app/*'), str(ROOT/'scripts/RecordDemo.java'),
               str(model/'rock-paper-scissors.nlogox'), str(folder), str(args.steps),
               str(args.frame_every), str(args.seed), str(args.population), args.layout, args.mode]
    subprocess.run(command, check=True)
    with (folder/'frames.csv').open() as stream:
        frames = list(csv.DictReader(stream))
    source = next(folder.glob('*-populations.csv'))
    data = np.loadtxt(source, delimiter=',', skiprows=1)
    assert np.array_equal(data[:, 0], np.arange(args.steps+1))
    assert np.all(data[:, 4] == data[:, 1:4].sum(axis=1))
    if args.mode == 'convert':
        assert np.all(data[:, 4] == 3*args.population)
    config_path = next(folder.glob('*-config.csv'))
    with config_path.open() as stream:
        config = {row['parameter']: row['value'] for row in csv.DictReader(stream)}
    for row in frames:
        step = int(row['step'])
        assert all(int(row[name]) == int(data[step, i+1]) for i, name in enumerate(SPECIES))
        assert int(row['total']) == int(data[step, 4])

    font_path = font_manager.findfont('DejaVu Sans')
    title_font = ImageFont.truetype(font_path, 24)
    text_font = ImageFont.truetype(font_path, 15)
    small_font = ImageFont.truetype(font_path, 12)
    fig, axes = plt.subplots(2, 1, figsize=(5, 5), dpi=100,
                             gridspec_kw={'height_ratios': [2, 1]})
    fig.subplots_adjust(left=.14, right=.97, bottom=.09, top=.94, hspace=.5)
    lines = [axes[0].plot([], [], color=color, lw=1.3, label=name)[0]
             for name, color in zip(SPECIES, COLORS)]
    total_line = axes[1].plot([], [], color='#222222', lw=1.5)[0]
    top = max(args.population+50, int(np.ceil(data[:, 1:4].max()/50)*50)+25)
    axes[0].set(title='Population by species', ylabel='Agents', ylim=(0, top))
    axes[0].legend(loc='upper left', ncol=3, fontsize=8)
    axes[1].set(title='Total population', ylabel='Agents', ylim=(0, 3*args.population*1.08))
    for ax in axes:
        ax.set_xlim(0, args.steps); ax.set_xlabel('Step'); ax.grid(alpha=.2)
        ax.tick_params(labelsize=8)
    output = args.output.resolve(); output.parent.mkdir(parents=True, exist_ok=True)
    preview = output.with_suffix('.png')
    palette = None; rendered = []
    preview_index = int(.75*(len(frames)-1))
    for index, row in enumerate(frames):
        step = int(row['step']); segment = data[:step+1]
        for i, line in enumerate(lines):
            line.set_data(segment[:, 0], segment[:, i+1])
        total_line.set_data(segment[:, 0], segment[:, 4])
        fig.canvas.draw()
        chart = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy())
        canvas = Image.new('RGB', (1070, 660), 'white')
        draw = ImageDraw.Draw(canvas)
        draw.text((20, 12), 'Rock, Paper, Scissors — NetLogo', font=title_font, fill='#19212b')
        rule = 'Conversion: kill-? off' if args.mode == 'convert' else 'Elimination: kill-? on'
        draw.text((20, 48), f'{rule}  ·  {args.layout}  ·  seed {args.seed}  ·  {args.population} initially per species',
                  font=text_font, fill='#344355')
        draw.text((20, 74), f"Native NetLogo world: {config['world_width']} × {config['world_height']}, periodic boundaries",
                  font=small_font, fill='#344355')
        with Image.open(folder/row['file']) as native:
            view = native.convert('RGB').resize((500, 500), Image.Resampling.LANCZOS)
            canvas.paste(view, (20, 95))
        canvas.paste(chart, (550, 90))
        draw.text((20, 611), f"Step {step:,} / {args.steps:,}     Rock {row['rock']}     Paper {row['paper']}     Scissors {row['scissors']}     Total {row['total']}",
                  font=text_font, fill='#19212b')
        draw.text((20, 637), f'Accelerated playback · {args.frame_every} simulation steps per frame · plots use the recorded population history',
                  font=small_font, fill='#586473')
        if index == preview_index:
            canvas.save(preview, optimize=True)
        if palette is None:
            palette = canvas.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
        rendered.append(canvas.quantize(palette=palette, dither=Image.Dither.NONE))
    plt.close(fig)
    duration = max(10, round(1000/args.fps/10)*10)
    durations = [duration]*len(rendered); durations[0] = 900; durations[-1] = 1400
    rendered[0].save(output, save_all=True, append_images=rendered[1:], duration=durations,
                     loop=0, disposal=1, optimize=False)
    with Image.open(output) as animation:
        assert animation.n_frames == len(frames)
        assert animation.size == (1070, 660)
    manifest = {'created_at': datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds'),
                'seed': args.seed, 'layout': args.layout, 'mode': args.mode,
                'initial_per_species': args.population, 'steps': args.steps,
                'frame_every': args.frame_every, 'frames': len(frames),
                'frame_duration_ms': duration, 'first_hold_ms': 900, 'last_hold_ms': 1400,
                'gif': str(output), 'preview': str(preview), 'source': str(source),
                'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'model_sha256': hashlib.sha256((model/'rock-paper-scissors.nlogox').read_bytes()).hexdigest(),
                'code_sha256': hashlib.sha256((model/'rock-paper-scissors.nls').read_bytes()).hexdigest(),
                'included_source_sha256': {'models/movement.nls': hashlib.sha256((model/'models/movement.nls').read_bytes()).hexdigest()},
                'movement_mode': 'random',
                'gif_sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'command': command}
    (folder/'capture-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(f'Saved {len(frames)} native simulation frames: {output} ({output.stat().st_size/1024/1024:.2f} MiB)')
    print('Still preview:', preview)
    print('Raw frames, model snapshot, configuration and complete CSV history:', folder)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--netlogo', type=Path, default=Path('/opt/netlogo'))
    parser.add_argument('--steps', type=int, default=4000)
    parser.add_argument('--frame-every', type=int, default=25)
    parser.add_argument('--fps', type=float, default=12)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--population', type=int, default=200)
    parser.add_argument('--layout', choices=['interior-Y', 'random'], default='interior-Y')
    parser.add_argument('--mode', choices=['kill', 'convert'], default='convert')
    parser.add_argument('--output', type=Path, default=ROOT/'docs/images/simulation.gif')
    args = parser.parse_args()
    if min(args.steps, args.frame_every, args.population, args.fps) <= 0:
        parser.error('Steps, frame interval, population and playback speed must be positive.')
    record(args)


if __name__ == '__main__':
    main()
