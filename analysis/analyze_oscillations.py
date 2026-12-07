#!/usr/bin/env python3
"""Analyze a saved conversion run; report frequency in cycles per simulation step."""
import argparse
import csv
from datetime import datetime
import io
import hashlib
import importlib.metadata
import platform
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import uniform_filter1d
from scipy.signal import periodogram, welch, savgol_filter, find_peaks, spectrogram
from .analyze_run import load_population, read_metadata

SPECIES = ('rock', 'paper', 'scissors')
COLORS = ('#ed7912', '#249bcb', '#ba2184')


def serializable(value):
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items() if not key.startswith('_')}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return value


def spectral_metrics(t, population, total):
    """A common descriptive frequency, plus independently measured peak intervals."""
    t = np.asarray(t, dtype=float)
    population = np.asarray(population, dtype=float)
    if len(t) < 16 or np.max(np.ptp(population, axis=0)) == 0:
        return {'status': 'insufficient_variation', 'species': {}}
    dt = float(np.median(np.diff(t)))
    if not np.allclose(np.diff(t), dt):
        raise ValueError('Spectral analysis requires uniformly sampled steps.')
    fractions = population / total
    f, power = periodogram(fractions, fs=1/dt, window='hann', detrend='linear', axis=0)
    pooled = np.sum(power, axis=1)
    index = 1 + int(np.argmax(pooled[1:]))
    frequency = float(f[index])
    period = 1/frequency
    resolution = float(f[1]-f[0])
    left = right = index
    while left > 1 and pooled[left-1] >= pooled[index]/2:
        left -= 1
    while right < len(f)-1 and pooled[right+1] >= pooled[index]/2:
        right += 1
    low = max(resolution/2, float(f[left])-resolution/2)
    high = float(f[right])+resolution/2
    wf, wp = welch(fractions, fs=1/dt, window='hann', nperseg=len(t)//2,
                    detrend='linear', axis=0)
    wi = 1 + int(np.argmax(np.sum(wp, axis=1)[1:]))
    design = np.column_stack([np.ones(len(t)), (t-np.mean(t))/max(np.ptp(t), 1),
                              np.sin(2*np.pi*frequency*t), np.cos(2*np.pi*frequency*t)])
    window = max(5, min(301, int(round(period/dt/10)) | 1))
    window = min(window, len(t) if len(t)%2 else len(t)-1)
    rows = {}
    phases = []
    for i, name in enumerate(SPECIES):
        y = population[:, i]
        coefficients = np.linalg.lstsq(design, y, rcond=None)[0]
        fitted = design @ coefficients
        amplitude = float(np.hypot(coefficients[2], coefficients[3]))
        phase = float(np.degrees(np.arctan2(coefficients[3], coefficients[2])))
        phases.append(phase)
        smooth = savgol_filter(y, window, 2)
        prominence = max(.02*total, .3*float(np.std(y)))
        peaks, _ = find_peaks(smooth, distance=max(1, int(.4*period/dt)), prominence=prominence)
        intervals = np.diff(t[peaks])
        third = max(1, len(y)//3)
        early, late = float(np.std(y[:third])), float(np.std(y[-third:]))
        sst = float(np.sum((y-np.mean(y))**2))
        rows[name] = {
            'mean_agents': float(np.mean(y)), 'std_agents': float(np.std(y)),
            'minimum_agents': float(np.min(y)), 'maximum_agents': float(np.max(y)),
            'peak_to_peak_range_agents': float(np.ptp(y)),
            'coefficient_of_variation': float(np.std(y)/np.mean(y)) if np.mean(y) else None,
            'harmonic_amplitude_agents': amplitude,
            'harmonic_phase_degrees': phase,
            'harmonic_r_squared': 1-float(np.sum((y-fitted)**2))/sst if sst else None,
            'detected_peaks': len(peaks), 'peak_steps': t[peaks].tolist(),
            'peak_periods_steps': intervals.tolist(),
            'peak_period_mean_steps': float(np.mean(intervals)) if len(intervals) else None,
            'peak_period_median_steps': float(np.median(intervals)) if len(intervals) else None,
            'peak_period_std_steps': float(np.std(intervals)) if len(intervals) else None,
            'early_third_std_agents': early, 'late_third_std_agents': late,
            'late_to_early_std_ratio': late/early if early else None,
            '_smooth': smooth,
        }
    for name, phase in zip(SPECIES, phases):
        rows[name]['phase_relative_to_rock_degrees'] = float((phase-phases[0]+180)%360-180)
    return {
        'status': 'analyzed', 'start_step': float(t[0]), 'end_step': float(t[-1]),
        'samples': len(t), 'sample_interval_steps': dt,
        'dominant_frequency_cycles_per_step': frequency,
        'dominant_period_steps': period,
        'frequency_resolution_cycles_per_step': resolution,
        'half_power_period_band_steps': [1/high, 1/low],
        'welch_dominant_period_steps': 1/float(wf[wi]),
        'estimated_cycles_in_window': float((t[-1]-t[0])*frequency),
        'peak_detection': {'smoothing_window_samples': window, 'minimum_distance_fraction_of_period': .4,
                           'prominence': 'max(0.02 * total agents, 0.3 * species std)'},
        'species': rows, '_frequency': f, '_power': power, '_pooled_power': pooled,
    }


def entropy(population, total):
    p = population/total
    return np.clip(-np.sum(p*np.log(np.maximum(p, 1e-300)), axis=1)/np.log(3), 0, 1)


def analyze(path, output=None):
    path = Path(path)
    raw = path.read_bytes()
    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    if not rows:
        raise ValueError('Empty population CSV.')
    prefix = path.name.removesuffix('-populations.csv')
    last_step = int(rows[-1]['step'])
    output = Path(output) if output else Path('runs/analysis')/f'{prefix}-through-{last_step}'
    snapshot = output/path.name
    if output.exists() and snapshot.exists() and snapshot.read_bytes() != raw:
        output = output.with_name(output.name + '-' + hashlib.sha256(raw).hexdigest()[:8])
    output.mkdir(parents=True, exist_ok=True)
    snapshot = output/path.name
    if snapshot.resolve() == path.resolve():
        raise ValueError('Choose an output folder different from the input folder.')
    snapshot.write_bytes(raw)
    for suffix in ['-config.csv', '-summary.csv']:
        source = path.with_name(prefix+suffix)
        if source.exists():
            (output/source.name).write_bytes(source.read_bytes())
    data = load_population(snapshot)
    metadata = read_metadata(snapshot)
    mode = metadata['configuration'].get('interaction_mode', metadata['summary'].get('interaction_mode'))
    if mode and mode != 'convert':
        raise ValueError('Use this analyzer for conversion runs, not elimination runs.')
    if not np.all(data['total']==data['total'][0]):
        raise ValueError('The conversion run does not preserve the total population.')
    total = float(data['total'][0])
    t = data['step']
    pop = np.column_stack([data[name] for name in SPECIES])
    if total <= 0:
        raise ValueError('A positive total population is required.')
    if not np.allclose(np.diff(t), np.diff(t)[0]):
        raise ValueError('Uniformly sampled steps are required.')
    changed = np.flatnonzero(np.any(pop != pop[0], axis=1))
    events = np.array([float(row.get('total_conversions', 0)) for row in rows])
    interactions = np.flatnonzero(events > 0)
    start = int(interactions[0]) if len(interactions) else (int(changed[0]) if len(changed) else 0)
    extinct = np.flatnonzero(np.any(pop == 0, axis=1))
    end = int(extinct[0]) if len(extinct) else len(t)
    metrics = spectral_metrics(t[start:end], pop[start:end], total)
    h = entropy(pop, total)
    conversions = int(float(rows[-1].get('total_conversions', 0)))
    encounters = int(float(rows[-1].get('total_encounters', 0)))
    report = {
        'analyzed_at': datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds'),
        'original_source': str(path), 'source_snapshot': str(snapshot),
        'metadata': metadata, 'observations': len(t), 'last_step': last_step,
        'software': {'python': platform.python_version(), **{name: importlib.metadata.version(name) for name in ['numpy','scipy','matplotlib']}},
        'analysis_code_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'method': {'periodogram': 'Hann window, linear detrending, no zero padding; sum of species fraction PSDs',
                   'welch': 'Hann window; segment length half the analysis window; default 50% overlap; linear detrending',
                   'harmonic': 'OLS: intercept + linear trend + sine + cosine at pooled dominant frequency'},
        'constant_total_agents': int(total), 'final_counts': {name: int(data[name][-1]) for name in SPECIES},
        'first_conversion_step': int(t[start]) if len(interactions) else None,
        'first_extinction_step': int(t[end]) if len(extinct) else None,
        'all_three_species_present_at_last_step': bool(np.all(pop[-1]>0)),
        'total_conversions': conversions, 'total_encounters': encounters,
        'conversions_per_step': conversions/(t[-1]-t[0]) if t[-1]>t[0] else None,
        'conversion_fraction_of_encounters': conversions/encounters if encounters else None,
        'conversions_per_initial_agent': conversions/total,
        'diversity': {'normalized_shannon_mean': float(np.mean(h)), 'normalized_shannon_min': float(np.min(h)),
                      'normalized_shannon_final': float(h[-1])},
        'oscillations': metrics,
        'notes': ['Frequencies are cycles per simulation step, not Hz.',
                  'The spectral window starts at first interaction and ends before first species extinction.',
                  'The half-power period band is a spectral-width descriptor, not a confidence interval.',
                  'Phase is estimated from a common-frequency harmonic plus a linear trend; low harmonic R² weakens its interpretation.',
                  'Amplitude and period may change over time; this analysis does not assume a perfectly periodic stationary oscillator.',
                  'The three species are constrained by a constant total and are not three independent time series.'],
    }
    fig, axes = plt.subplots(3, 2, figsize=(15, 14), constrained_layout=True)
    layout = metadata['configuration'].get('layout', 'unknown')
    fig.suptitle(f'Conversion dynamics — {layout} — {prefix}', fontsize=15)
    for i, name in enumerate(SPECIES):
        axes[0,0].plot(t, pop[:,i]/total, color=COLORS[i], label=name, linewidth=1)
    axes[0,0].set(title=f'Composition; total remains {int(total)}', xlabel='Step', ylabel='Population fraction', ylim=(0,1))
    axes[0,0].legend()
    axes[0,1].plot(t,h,color='#3e7651')
    axes[0,1].set(title='Normalized Shannon diversity', xlabel='Step', ylabel='0 = fixation; 1 = equal shares', ylim=(0,1.05))
    if metrics['status']=='analyzed':
        f = metrics['_frequency']; f0 = metrics['dominant_frequency_cycles_per_step']
        fmax = min(.5/metrics['sample_interval_steps'], max(5*f0, 8*metrics['frequency_resolution_cycles_per_step']))
        for i,name in enumerate(SPECIES):
            axes[1,0].plot(f[1:],metrics['_power'][1:,i],color=COLORS[i],label=name,alpha=.7)
        axes[1,0].plot(f[1:],metrics['_pooled_power'][1:],color='black',label='sum',linewidth=1.2)
        axes[1,0].axvline(f0,color='gray',linestyle='--',label=f'period ≈ {1/f0:.0f} steps')
        axes[1,0].set(xlim=(0,fmax),xlabel='Cycles per step',ylabel='Power spectral density',title='Hann periodogram; linear detrending')
        axes[1,0].legend(fontsize=8)
        segment = pop[start:end]/total
        size=min(len(segment),max(32,min(1024,len(segment)//5)))
        tf=None
        for i in range(3):
            sf,st,sp=spectrogram(segment[:,i],fs=1/metrics['sample_interval_steps'],window='hann',nperseg=size,noverlap=size*3//4,detrend='linear')
            tf=sp if tf is None else tf+sp
        selected=sf<=fmax
        image=axes[1,1].pcolormesh(t[start]+st,sf[selected],np.log10(np.maximum(tf[selected],1e-12)),shading='auto',rasterized=True)
        fig.colorbar(image,ax=axes[1,1],label='log₁₀ pooled PSD')
        axes[1,1].set(title='Frequency can change over time',xlabel='Step',ylabel='Cycles per step')
        for i,name in enumerate(SPECIES):
            entry=metrics['species'][name]
            peaks=np.array(entry['peak_steps'])
            intervals=np.array(entry['peak_periods_steps'])
            if len(intervals):axes[2,1].plot((peaks[:-1]+peaks[1:])/2,intervals,'o-',ms=3,color=COLORS[i],label=name)
        axes[2,1].set(title='Period between smoothed population peaks',xlabel='Midpoint step',ylabel='Steps per cycle')
        axes[2,1].legend(fontsize=8)
    else:
        for ax in [axes[1,0],axes[1,1],axes[2,1]]:
            ax.text(.5,.5,'Insufficient variation for frequency estimation',ha='center',transform=ax.transAxes)
    axes[2,0].plot(pop[:,0]/total,pop[:,1]/total,color='#888888',alpha=.5,linewidth=.5)
    scatter=axes[2,0].scatter(pop[::8,0]/total,pop[::8,1]/total,c=t[::8],s=5,cmap='viridis')
    fig.colorbar(scatter,ax=axes[2,0],label='Step')
    axes[2,0].plot([0,0,1,0],[0,1,0,0],'k:',linewidth=.7)
    axes[2,0].plot(1/3,1/3,'k+',ms=10)
    axes[2,0].set(title='Composition phase portrait',xlabel='Rock fraction',ylabel='Paper fraction',xlim=(0,1),ylim=(0,1))
    for ax in axes.flat:ax.grid(alpha=.2)
    fig.savefig(output/'oscillations.png',dpi=150)
    fig.savefig(output/'oscillations.pdf')
    plt.close(fig)
    clean=serializable(report)
    (output/'oscillation-summary.json').write_text(json.dumps(clean,indent=2,allow_nan=False)+'\n')
    if metrics['species']:
        with (output/'species-metrics.csv').open('w',newline='') as stream:
            keys=[key for key,value in metrics['species']['rock'].items() if not key.startswith('_') and not isinstance(value,list)]
            writer=csv.DictWriter(stream,['species',*keys]);writer.writeheader()
            for name in SPECIES:writer.writerow({'species':name,**{key:metrics['species'][name][key] for key in keys}})
    return clean,output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    try:report,output=analyze(args.csv,args.output)
    except (OSError,ValueError,csv.Error) as error:parser.error(str(error))
    metrics=report['oscillations']
    print('Source:',args.csv)
    print('Constant total:',report['constant_total_agents'],'| Last step:',report['last_step'])
    if metrics['status']=='analyzed':
        print(f"Dominant period: {metrics['dominant_period_steps']:.1f} steps; frequency: {metrics['dominant_frequency_cycles_per_step']:.6g} cycles/step")
        for name,row in metrics['species'].items():
            print(name, 'peak-period median:',row['peak_period_median_steps'],'phase relative to rock:',row['phase_relative_to_rock_degrees'])
    print('Artifacts:',output)


if __name__=='__main__':main()
