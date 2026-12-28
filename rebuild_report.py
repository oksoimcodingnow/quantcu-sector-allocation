"""Offline renderer. Takes only a numerical report directory and trusted manifest digest."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import pandas as pd
from synthetic_exhibits import render_exhibits
from evaluation_runner import LABEL

REQUIRED = ('wealth','weights','summary','fee_stress','benchmark_comparisons',
            'annual_returns','annual_breaches','crisis','attribution','fixed_benchmark_fee')

def rebuild(report, digest, destination):
    if report.is_symlink() or destination.exists():
        raise ValueError("Use a regular report directory and a new destination")
    def read(name):
        path = report / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing or linked file: ' + name)
        return path.read_bytes()
    manifest = read("manifest.json")
    if hashlib.sha256(manifest).hexdigest() != digest:
        raise ValueError("Manifest digest mismatch")
    expected = json.loads(manifest)
    if {p.name for p in report.iterdir()} != set(expected) | {'manifest.json'}:
        raise ValueError("Missing or extra report members")
    needed = {'result-' + key + '.csv' for key in REQUIRED} | {'status.json'}
    if not needed <= set(expected):
        raise ValueError("Missing numerical inputs")
    data = {}
    for path in report.iterdir():
        if path.name == 'manifest.json':
            continue
        raw = read(path.name)
        if hashlib.sha256(raw).hexdigest() != expected[path.name]:
            raise ValueError("Changed file: " + path.name)
        if path.name in needed:
            data[path.name] = raw
    status = json.loads(data['status.json'])
    if status['data'] != LABEL or status['evaluation_authorized'] is not False:
        raise ValueError("Only synthetic archives may be rehearsed")
    stop = status["stop_replay"]
    order = ("status","signal","scheduled_sale","sale","first_reserve")
    if set(stop) - set(order):
        raise ValueError("Unknown stop record fields")
    status["stop_replay"] = {k:stop[k] for k in order if k in stop}
    frames = {}
    for key in REQUIRED:
        f = pd.read_csv(BytesIO(data['result-'+key+'.csv']),index_col=0,float_precision="round_trip")
        if not f.pop('Data').eq(LABEL).all():
            raise ValueError("Unexpected scope")
        if key in ('wealth','weights'):
            f.index = pd.PeriodIndex(f.index, freq='M')
        if key == 'fee_stress':
            f.columns = f.columns.astype(int)
        f.index.name = None
        frames[key] = f
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        output = render_exhibits(Path(tmp)/'rebuilt',frames,status)
        for file in output.glob('*.csv'):
            original = pd.read_csv(report/file.name)
            recreated = pd.read_csv(file)
            pd.testing.assert_frame_equal(original,recreated,check_dtype=False,atol=1e-10,rtol=1e-10)
        output.rename(destination)
    return destination

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('manifest_sha256')
    parser.add_argument('destination',type=Path)
    args = parser.parse_args()
    print(rebuild(args.report,args.manifest_sha256,args.destination))


