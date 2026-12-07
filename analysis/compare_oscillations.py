#!/usr/bin/env python3
"""Compare conversion analyses over the same time window, using archived CSVs."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from .analyze_run import load_population
from .analyze_oscillations import spectral_metrics, entropy, serializable, SPECIES, COLORS


def compare(report_paths, output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    sources=[]
    for path in report_paths:
        path=Path(path);report=json.loads(path.read_text())
        snapshot=path.parent/Path(report['source_snapshot']).name
        data=load_population(snapshot)
        if not np.all(data['total']==data['total'][0]):raise ValueError('Only constant-total conversion runs are comparable here.')
        sources.append((path,report,snapshot,data))
    start=max(item[1]['oscillations']['start_step'] for item in sources)
    end=min(item[1]['oscillations']['end_step'] for item in sources)
    if end<=start:raise ValueError('No shared coexistence window.')
    fig,axes=plt.subplots(2,2,figsize=(15,10),constrained_layout=True)
    cases=[];rows=[]
    case_colors=['#2e6d50','#794da2']
    for i,(path,report,snapshot,data) in enumerate(sources):
        select=(data['step']>=start)&(data['step']<=end)
        t=data['step'][select];pop=np.column_stack([data[name][select] for name in SPECIES]);total=data['total'][select][0]
        metrics=spectral_metrics(t,pop,total)
        layout=report['metadata']['configuration'].get('layout','unknown')
        h=entropy(pop,total)
        with snapshot.open(newline='') as stream:raw=list(csv.DictReader(stream))
        a=int(np.flatnonzero(select)[0]);b=int(np.flatnonzero(select)[-1])
        conversions=float(raw[b].get('total_conversions',0))-float(raw[a].get('total_conversions',0))
        encounters=float(raw[b].get('total_encounters',0))-float(raw[a].get('total_encounters',0))
        table={'layout':layout,'run_id':report['metadata']['configuration'].get('run_id'),
               'start_step':start,'end_step':end,'samples':len(t),'total_agents':total,
               'dominant_period_steps':metrics['dominant_period_steps'],
               'dominant_frequency_cycles_per_step':metrics['dominant_frequency_cycles_per_step'],
               'mean_species_std_agents':float(np.mean([entry['std_agents'] for entry in metrics['species'].values()])),
               'mean_shannon_diversity':float(np.mean(h)),'minimum_shannon_diversity':float(np.min(h)),
               'conversions_per_step':conversions/(end-start),
               'conversion_fraction_of_encounters':conversions/encounters if encounters else None}
        for name in SPECIES:table[name+'_median_peak_period_steps']=metrics['species'][name]['peak_period_median_steps']
        rows.append(table)
        cases.append({'analysis':str(path),'source_sha256':report['metadata']['source_sha256'],'metrics':metrics,'comparison':table})
        for j,name in enumerate(SPECIES):axes[0,i].plot(t,pop[:,j]/total,color=COLORS[j],label=name,linewidth=.8)
        axes[0,i].set(title=layout,xlabel='Step',ylabel='Population fraction',ylim=(0,1));axes[0,i].legend(fontsize=9)
        f=metrics['_frequency'];power=metrics['_pooled_power'];f0=metrics['dominant_frequency_cycles_per_step']
        axes[1,0].plot(f[1:],power[1:]/np.max(power[1:]),color=case_colors[i],label=f'{layout}: {1/f0:.0f} steps')
        axes[1,1].plot(t,h,color=case_colors[i],label=layout,linewidth=.8)
    axes[1,0].set(title='Spectra on the same frequency grid',xlabel='Cycles per step',ylabel='PSD / its maximum',xlim=(0,.01))
    axes[1,1].set(title='Composition diversity',xlabel='Step',ylabel='Normalized Shannon entropy',ylim=(0,1.05))
    for ax in axes.flat:ax.grid(alpha=.2)
    axes[1,0].legend();axes[1,1].legend()
    fig.suptitle(f'Conversion comparison — common steps {start:g}–{end:g}; one run per layout',fontsize=16)
    fig.savefig(output/'comparison.png',dpi=150);fig.savefig(output/'comparison.pdf');plt.close(fig)
    result={'common_start_step':start,'common_end_step':end,'cases':cases,
            'notes':['One seeded run per layout: these are descriptive differences, not an estimate of a causal layout effect.',
                     'Both spectra use identical sampling and window bounds; their finite frequency resolution must be considered.',
                     'Periodic peaks and amplitudes may vary with time, even if the pooled spectral peak coincides.']}
    (output/'comparison-summary.json').write_text(json.dumps(serializable(result),indent=2,allow_nan=False)+'\n')
    with (output/'comparison.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,list(rows[0]));writer.writeheader();writer.writerows(rows)
    for row in rows:print(json.dumps(row))
    return serializable(result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analyses',nargs=2,type=Path,help='Two oscillation-summary.json files')
    parser.add_argument('--output',type=Path,default=Path('runs/analysis/conversion-comparison'))
    args=parser.parse_args()
    try:compare(args.analyses,args.output)
    except (OSError,ValueError,csv.Error) as error:parser.error(str(error))


if __name__=='__main__':main()
