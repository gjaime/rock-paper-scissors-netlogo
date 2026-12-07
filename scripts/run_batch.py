#!/usr/bin/env python3
"""Run seeded NetLogo elimination or fixed-horizon conversion experiments."""
import argparse
import csv
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
from pathlib import Path
import random
import secrets
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

import numpy as np
from scipy.stats import chisquare
from analysis.analyze_run import plt
from analysis.outcomes import SPECIES, classify_counts
from analysis.movement import movement_from_args, add_movement_arguments
from analysis.summarize_batch import read_final_rows, wilson_interval


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def summarize_batch(rows, folder, manifest):
    if manifest['interaction_mode']=='convert':
        from analysis.analyze_conversion_batch import analyze_batch
        return analyze_batch(rows, folder, manifest)
    winners=dict.fromkeys(SPECIES,0);losers=dict.fromkeys(SPECIES,0)
    records=[];unknown=0;times=[];survivors=[]
    for raw in sorted(rows,key=lambda row:int(float(row['[run number]']))):
        counts={name:int(float(raw[name+'-count'])) for name in SPECIES}
        outcome=classify_counts(counts)
        winner=outcome['winner']
        loser=raw['first-loser'] if raw['first-loser'] in SPECIES else None
        if winner:winners[winner]+=1
        else:unknown+=1
        if loser:losers[loser]+=1
        step=int(float(raw['first-loss-step']))
        predicted=int(float(raw['predicted-final-survivors']))
        if loser and step>=0:times.append(step)
        if winner:survivors.append(predicted)
        if raw['definitive-winner'] != (winner or 'unresolved'):
            raise ValueError('The recorded winner contradicts the remaining-species rule.')
        if raw['actual-layout']!=manifest['initial_layout'] or raw['kill-used?']!='true':
            raise ValueError('A run has unexpected layout or interaction settings.')
        records.append({'run':int(float(raw['[run number]'])),'seed':int(float(raw['actual-seed'])),
                        'run_id':raw['run-id'],'first_loser':loser or 'unresolved',
                        'first_loss_step':step,'definitive_winner':winner or 'unresolved',
                        'winner_basis':outcome['basis'],'predicted_final_survivors':predicted,
                        'stopped_step':int(float(raw['ticks'])),'rock':counts['rock'],
                        'paper':counts['paper'],'scissors':counts['scissors'],
                        'total_deaths':int(float(raw['total-deaths']))})
    n=len(records)
    if n!=manifest['requested_runs'] or len({row['seed'] for row in records})!=n:
        raise ValueError('Missing trials or repeated seeds in batch results.')
    if {row['seed'] for row in records}!=set(manifest['seeds']):
        raise ValueError('Executed seeds differ from the saved seed schedule.')
    with (folder/'run-outcomes.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,list(records[0]));writer.writeheader();writer.writerows(records)
    intervals={name:wilson_interval(winners[name],n) for name in SPECIES} if not unknown else {}
    uniform=None
    if not unknown and manifest['initial_layout']=='random':
        test=chisquare([winners[name] for name in SPECIES],[n/3]*3)
        uniform={'statistic':float(test.statistic),'degrees_of_freedom':2,'p_value':float(test.pvalue),
                 'assumption':'Equal initial counts, label-symmetric random placement, independent seeds and a known eventual outcome for every run.'}
    def stats(values):
        return {'count':len(values),'mean':float(np.mean(values)),'median':float(np.median(values)),
                'min':int(min(values)),'max':int(max(values)),
                'q25':float(np.quantile(values,.25)),'q75':float(np.quantile(values,.75))} if values else None
    report={'runs':n,'winner_counts':winners,'first_loser_counts':losers,
            'unresolved_three_species':unknown,
            'observed_fixations':sum(row['winner_basis']=='observed-fixation' for row in records),
            'rule_inferred_winners':sum(row['winner_basis']=='inferred-two-species' for row in records),
            'winner_fractions':{name:winners[name]/n for name in SPECIES},
            'winner_pointwise_wilson_95':intervals,'uniform_winner_chi_square':uniform,
            'first_loss_steps':stats(times),'predicted_final_survivors':stats(survivors),
            'notes':['Trials stop at first species extinction; winner inference is distinct from observed fixation.',
                     'First loser determines the eventual winner by the cyclic rule, so those are not independent statistical tests.',
                     'Intervals are marginal 95% Wilson intervals, not simultaneous coverage.',
                     'A large p-value does not prove equal winning probabilities.'],
            'manifest':'manifest.json'}
    write_json(folder/'batch-summary.json',report)
    fig,axes=plt.subplots(2,2,figsize=(13,9),constrained_layout=True)
    palette=['#ed7912','#249bcb','#ba2184']
    for ax,counts,label in [(axes[0,0],winners,'Rule-inferred eventual winner'),(axes[0,1],losers,'First species to disappear')]:
        proportions=np.array([counts[name]/n for name in SPECIES])
        ci=[wilson_interval(counts[name],n) for name in SPECIES]
        errors=np.array([[p-low for p,(low,high) in zip(proportions,ci)],
                         [high-p for p,(low,high) in zip(proportions,ci)]])*100
        bars=ax.bar(SPECIES,proportions*100,color=palette,yerr=errors,capsize=5)
        if manifest['initial_layout']=='random':ax.axhline(100/3,color='gray',linestyle='--',label='Symmetry expectation: 1/3')
        for bar,name,interval in zip(bars,SPECIES,ci):ax.text(bar.get_x()+bar.get_width()/2,interval[1]*100+1,f'{counts[name]}/{n}',ha='center')
        ax.set(title=label,ylabel='Percent of runs',ylim=(0,max(60,max(high for low,high in ci)*100+7)))
        if ax.get_legend_handles_labels()[0]:ax.legend(fontsize=8)
    if times:
        axes[1,0].hist(times,bins='auto',color='#547d64',edgecolor='white')
        axes[1,0].axvline(np.median(times),color='black',linestyle='--',label=f'Median: {np.median(times):g}')
        axes[1,0].legend()
    axes[1,0].set(title='Time to first extinction / known outcome',xlabel='Simulation steps',ylabel='Runs')
    if survivors:axes[1,1].hist(survivors,bins=np.arange(min(survivors)-.5,max(survivors)+1.5),color='#77669a',edgecolor='white')
    axes[1,1].set(title='Eventual survivor count inferred from the rule',xlabel='Agents of the winning species',ylabel='Runs')
    for ax in axes.flat:ax.grid(axis='y',alpha=.2)
    fig.suptitle(f"{n} elimination runs — {manifest['initial_layout']} — {manifest['initial_per_species']} per species",fontsize=15)
    fig.savefig(folder/'batch-results.png',dpi=160);fig.savefig(folder/'batch-results.pdf');plt.close(fig)
    with (folder/'loser-winner-matrix.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['first_loser',*SPECIES])
        for loser in SPECIES:writer.writerow([loser,*[sum(r['first_loser']==loser and r['definitive_winner']==winner for r in records) for winner in SPECIES]])
    return report


def run(args):
    movement=movement_from_args(args)
    root=Path(__file__).resolve().parents[1]
    now=datetime.now(ZoneInfo('America/Mexico_City'))
    prefix='batch-convert-' if args.mode=='convert' else 'batch-'
    folder=root/'runs'/(prefix+now.strftime('%Y-%m-%d_%H-%M-%S'))
    suffix=0
    while folder.exists():suffix+=1;folder=root/'runs'/(prefix+now.strftime('%Y-%m-%d_%H-%M-%S')+f'_{suffix}')
    folder.mkdir(parents=True)
    (folder/'model').mkdir();(folder/'individual').mkdir()
    master=args.master_seed if args.master_seed is not None else secrets.randbits(64)
    generator=random.Random(master)
    seeds=generator.sample(range(1,2147483647),args.runs)
    model=ET.parse(root/'rock-paper-scissors.nlogox').getroot()
    template='200-horizon-random-convert' if args.mode=='convert' else '200-first-loss-random-kill'
    experiment=next(item for item in model.find('experiments') if item.get('name')==template)
    experiment.set('name','batch-trials');experiment.set('repetitions','1')
    experiment.find('setup').text='setup'
    def parameter(name,value):
        item=next(item for item in experiment.find('constants') if item.get('variable')==name)
        item.find('value').set('value',str(value))
    for name in ['initial-rocks','initial-papers','initial-scissors']:parameter(name,args.population)
    parameter('initial-layout',json.dumps(args.layout));parameter('kill-?',str(args.mode=='kill').lower())
    parameter('max-steps',args.max_steps);parameter('save-history?','true')
    parameter('movement-mode',json.dumps(movement['movement_mode']))
    parameter('vision-radius',movement['vision_radius_patches'])
    parameter('attraction-strength',movement['attraction_strength'])
    values=experiment.find('subExperiments/subExperiment/enumeratedValueSet')
    for item in list(values):values.remove(item)
    for seed in seeds:ET.SubElement(values,'value',value=str(seed))
    export_directory=json.dumps(str((folder/'individual').resolve())+'/',ensure_ascii=False)
    experiment.find('postRun').text=f'export-results (word {export_directory} run-id "-seed-" actual-seed)'
    for item in list(model.find('experiments')):
        if item is not experiment:model.find('experiments').remove(item)
    ET.indent(model,space='  ')
    model_path=folder/'model'/'rock-paper-scissors.nlogox'
    ET.ElementTree(model).write(model_path,encoding='utf-8',xml_declaration=True)
    shutil.copy2(root/'rock-paper-scissors.nls',folder/'model'/'rock-paper-scissors.nls')
    (folder/'model/models').mkdir()
    shutil.copy2(root/'models/movement.nls',folder/'model/models/movement.nls')
    manifest={**movement,'started_at':now.isoformat(timespec='seconds'),'requested_runs':args.runs,
              'master_seed':master,'seeds':seeds,'seed_method':'Unique random 31-bit seeds sampled using the saved random master seed',
              'initial_layout':args.layout,'interaction_mode':args.mode,'initial_per_species':args.population,
              'automatic_world_size':True,'initial_target_density':.06,'step_limit':args.max_steps,
              'stop_rule':('Fixed horizon, including any post-fixation tail' if args.mode=='convert' else 'First species extinction, or safety step limit'),
              'netlogo_version':model.get('version'),'threads':args.threads,
              'model_sha256':hashlib.sha256(model_path.read_bytes()).hexdigest(),
              'code_sha256':hashlib.sha256((folder/'model'/'rock-paper-scissors.nls').read_bytes()).hexdigest(),
              'included_source_sha256':{'models/movement.nls':hashlib.sha256((folder/'model/models/movement.nls').read_bytes()).hexdigest()}}
    write_json(folder/'manifest.json',manifest)
    with (folder/'seeds.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['run','seed']);writer.writerows(enumerate(seeds,1))
    java=args.netlogo/'lib/runtime/bin/java'
    cmd=[str(java),'-Xmx1024m',f'-XX:ActiveProcessorCount={args.threads}','-Djava.awt.headless=true',
         '-Dnetlogo.extensions.dir='+str(args.netlogo/'extensions'),'--class-path',str(args.netlogo/'lib/app/*'),
         'org.nlogo.headless.Main','--model',str(model_path.resolve()),'--experiment','batch-trials',
         '--threads',str(args.threads),'--table',str((folder/'raw-results.csv').resolve())]
    manifest['command']=cmd;write_json(folder/'manifest.json',manifest)
    print(f'Running {args.runs} trials with unique random seeds. Folder: {folder}',flush=True)
    started=time.monotonic()
    with (folder/'engine.log').open('w') as log:
        result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError('NetLogo failed; see '+str(folder/'engine.log'))
    rows=read_final_rows(folder/'raw-results.csv')
    manifest['finished_at']=datetime.now(ZoneInfo('America/Mexico_City')).isoformat(timespec='seconds')
    manifest['elapsed_seconds']=time.monotonic()-started
    write_json(folder/'manifest.json',manifest)
    report=summarize_batch(rows,folder,manifest)
    expected=3*args.runs
    actual=len(list((folder/'individual').glob('*.csv')))
    if actual!=expected:raise RuntimeError(f'Expected {expected} individual CSV files, found {actual}')
    print(json.dumps(report,indent=2),flush=True)
    print('Batch complete:',folder,flush=True)
    return folder,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    add_movement_arguments(parser)
    parser.add_argument('--runs',type=int,default=200)
    parser.add_argument('--mode',choices=['kill','convert'],default='kill')
    parser.add_argument('--population',type=int,default=200)
    parser.add_argument('--layout',choices=['random','interior-Y'],default='random')
    parser.add_argument('--max-steps',type=int,help='Default: 100000 for elimination, 30000 for conversion')
    parser.add_argument('--threads',type=int,default=2)
    parser.add_argument('--master-seed',type=int,help='Optional reproducible master seed; otherwise generated randomly')
    parser.add_argument('--netlogo',type=Path,default=Path('/opt/netlogo'))
    parser.add_argument('--analyze-only',type=Path,help='Regenerate figures and summaries for a saved batch without rerunning trials')
    args=parser.parse_args()
    try:
        movement_from_args(args)
    except ValueError as error:
        parser.error(str(error))
    if args.max_steps is None:args.max_steps=30000 if args.mode=='convert' else 100000
    if min(args.runs,args.population,args.max_steps,args.threads)<1:parser.error('Counts, steps and threads must be positive.')
    if args.analyze_only:
        folder=args.analyze_only.resolve()
        report=summarize_batch(read_final_rows(folder/'raw-results.csv'),folder,json.loads((folder/'manifest.json').read_text()))
        print(json.dumps(report,indent=2))
    else:
        folder,report=run(args)


if __name__=='__main__':main()
