"""Grader entry point. Only training inputs through 2021 may enter these builds."""
import argparse
import asyncio
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import pandas as pd
import numpy as np
from run_training import ROOT, FILES

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def copy_code(work):
    for name in ('run_training.py','QuantCU_Theme_A.ipynb','training_reference.json','audit-v1.1.json'):
        shutil.copyfile(ROOT/name,work/name)

def run(work, *args):
    subprocess.run([sys.executable,'-B',*args],cwd=work,check=True,
                   env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1'))

def summary(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return {r['metric']:r['value'] for r in csv.DictReader(f)}

def compare(actual, expected, strict):
    if actual.keys()!=expected.keys():
        raise ValueError('A05 metric names changed')
    rows=[]
    for key,old in expected.items():
        new=actual[key]
        try:
            delta=float(new)-float(old)
        except ValueError:
            delta=None
        same=(new==old if delta is None else bool(np.isfinite(delta) and abs(delta)<=1e-7))
        if strict and not same:
            raise ValueError(f'A05 mismatch at {key}: {old} vs {new}')
        rows.append([key,old,new,delta,same])
    return pd.DataFrame(rows,columns=['Metric','A05','Current','Difference','Within absolute 1e-7'])

def frozen(work, inputs, reference):
    for record in reference['sources']:
        name=record['file']
        if name not in FILES or sha(inputs/name)!=record['sha256']:
            raise ValueError('Missing or changed frozen input: '+name)
        dest=work/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(inputs/name,dest)
    shutil.copytree(ROOT/'paper',work/'paper',ignore=shutil.ignore_patterns('__pycache__'))
    run(work,'run_training.py')
    (work/'first-pass').mkdir()
    for path in (work/'build').glob('A05_*.csv'):
        path.rename(work/'first-pass'/path.name)
    # The notebook preview used the original gallery. Remove copied tables and
    # figures here so the second pass cannot succeed with stale exhibits.
    for folder in ('tables','figures'):
        for path in (work/'paper'/folder).iterdir():
            if path.is_file():
                path.unlink()
    run(work,'paper/build_paper.py')
    tables=work/'paper/tables'
    names={p.name for p in (ROOT/'paper/tables').glob('*.csv')}
    if names!={p.name for p in tables.glob('*.csv')}:
        raise ValueError('Changed paper table inventory')
    for name in sorted(names):
        a,b=ROOT/'paper/tables'/name,tables/name
        if a.read_bytes()!=b.read_bytes():
            pd.testing.assert_frame_equal(pd.read_csv(a),pd.read_csv(b),check_dtype=False,rtol=0,atol=1e-7)
    print(len(names),'paper tables verified')
    for name in ['summary','weights','fees','blocks','annual','attribution']:
        key='A05_'+name+'.csv'
        if sha(work/'build'/key)!=sha(work/'first-pass'/key):
            raise ValueError('Notebook and gallery differ: '+key)
    return work/'build'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fresh',action='store_true',help='New training download in an empty workspace')
    mode.add_argument('--snapshot',type=Path,help='Existing receipted training snapshot root with data/')
    mode.add_argument('--frozen',action='store_true',help='Verify the exact original inputs offline')
    parser.add_argument('--inputs',type=Path,help='For --frozen only. Directory containing data/')
    args=parser.parse_args()
    if not __debug__ or os.getenv('PYTHONOPTIMIZE'):
        parser.error('Use Python with assertions enabled')
    if args.inputs and not args.frozen:
        parser.error('--inputs is only for --frozen')
    reference=json.loads((ROOT/'training_reference.json').read_bytes())
    if tuple(s['file'] for s in reference['sources'])!=FILES or len(reference['metrics'])!=135:
        raise ValueError('Unexpected training reference')
    output=ROOT/'build'
    output.mkdir(exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='replay-',dir=output))
    print('Isolated local workspace:',work,flush=True)
    if args.frozen:
        copy_code(work)
        tables=frozen(work,args.inputs or ROOT,reference)
        record=json.loads((tables/'run.json').read_bytes())
        print('135 metrics verified. Gallery:',work/'paper/index.html')
        label='Frozen training'
    else:
        import fresh_paper
        if args.fresh:
            copy_code(work)
            run(work,'run_training.py','--download')
        result=fresh_paper.build(work if args.fresh else args.snapshot)
        tables=result/'paper/tables'
        record=json.loads((result/'paper/run.json').read_bytes())
        print('Gallery:',result/'paper/index.html')
        label='Synthetic fixture' if record['synthetic'] else 'Fresh training'
    check=compare(summary(tables/'A05_summary.csv'),json.loads((ROOT/'a05_reference.json').read_bytes()),args.frozen)
    check['Source']=label
    check.to_csv(work/'comparison.csv',index=False)
    diff={k:record['metrics'][k]-v for k,v in reference['metrics'].items()}
    audit={'label':label,'sources':record['sources'],'metric_deltas':diff,
           'max_abs_delta':max(map(abs,diff.values())),
           'within_tolerance':sum(abs(v)<=1e-7 for v in diff.values()),
           'a05_matches':int(check.iloc[:,4].sum()),'a05_count':len(check),
           'decision_flags_changed':check.loc[check.Metric.isin(['Best','Cap_above_best']) & ~check.iloc[:,4],'Metric'].tolist()}
    (work/'verified.json').write_text(json.dumps(audit,indent=2,allow_nan=False),encoding='utf8')
    print(label, 'A05 comparison:',work/'comparison.csv')
    print('Numbers within 1e-7:',audit['within_tolerance'],'/ 135. Changed decision flags:',audit['decision_flags_changed'])

if __name__=='__main__':
    if sys.platform=='win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    main()
