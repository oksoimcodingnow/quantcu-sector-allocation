"""Execute only the QuantCU training notebook. Default to verified local inputs."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import nbformat as nb
import numpy as np
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parent
FILES = ("data/first_window/adjusted_200411_200911.csv",
         "data/training/daily_200411_202112.csv",
         "data/training/spy_agg_200912_202112.csv")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true",
                        help="Allow missing training CSVs to be downloaded. Never overwrite cached inputs.")
    args = parser.parse_args()
    if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
        raise SystemExit("Assertions must be enabled.")
    ref = json.loads((ROOT / "training_reference.json").read_text(encoding="utf-8"))
    expected = {s["file"]:s["sha256"] for s in ref["sources"]}
    assert set(expected) == set(FILES)
    for name in FILES:
        f = ROOT / name
        if not f.exists():
            if not args.download:
                raise SystemExit(f"Offline input missing: {name}. Use --download for a fresh training run.")
        elif hashlib.sha256(f.read_bytes()).hexdigest() != expected[name] and not args.download:
            raise SystemExit(f"Fingerprint mismatch: {name}. Preserve the original and investigate.")
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    book = nb.read(ROOT / "QuantCU_Theme_A.ipynb",4)
    if args.download:
        book.cells = [c for c in book.cells if "reference-exhibit" not in c.metadata.get("tags", [])]
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        tmp = Path(scratch)
        os.environ.update(QUANTCU_MODE="download" if args.download else "offline",
                          QUANTCU_EXPORT=str(tmp), MPLCONFIGDIR=str(tmp/"mpl"),
                          IPYTHONDIR=str(tmp/"ipython"), JUPYTER_RUNTIME_DIR=str(tmp/"runtime"))
        client = NotebookClient(book,kernel_name="python3",timeout=150,resources={"metadata":{"path":str(ROOT)}})
        client.km = client.create_kernel_manager()
        client.km.kernel_spec.argv = [sys.executable,"-m","ipykernel_launcher","-f","{connection_file}"]
        # Inherited Agg conflicts with the IPython display hook in the pinned stack.
        profile = Path(os.environ["IPYTHONDIR"]) / "profile_default"
        profile.mkdir(parents=True, exist_ok=True)
        config = profile / "ipython_config.py"
        if not config.exists():
            config.write_text(
                "c = get_config()\nc.IPKernelApp.kernel_class = 'ipykernel.ipkernel.IPythonKernel'\nc.InteractiveShellApp.extensions = []\n",
                encoding="utf8")
        client.execute(env={k:v for k,v in os.environ.items() if k.upper() != "MPLBACKEND"})
        nb.validate(book)
        actual = json.loads((tmp/"run.json").read_text(encoding="utf-8"))
        actual_hashes = {s["file"]:s["sha256"] for s in actual["sources"]}
        assert set(actual_hashes)==set(FILES)
        for name in FILES:
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==actual_hashes[name]
        if actual_hashes == expected:
            assert actual["metrics"].keys()==ref["metrics"].keys()
            for key, value in actual["metrics"].items():
                np.testing.assert_allclose(value,ref["metrics"][key],rtol=0,atol=1e-7,err_msg=key)
            print("Reference fingerprints and training metrics verified.")
        else:
            if not args.download:
                raise RuntimeError("Training inputs changed during replay.")
            print("NEW DATA VINTAGE. Inspect build/run.json before using these results.")
        nb.write(book,tmp/"executed.ipynb")
        for item in tmp.iterdir():
            if item.is_file():
                item.replace(out/item.name)
    print("Completed through 2021-12. Results are in build/.")

if __name__ == "__main__":
    if sys.platform=="win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    main()

