"""Offline paper replay. Run from the repository root."""
import sys, os, json, hashlib, tempfile, shutil, asyncio
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run_training import ROOT, FILES, nb, NotebookClient, np

def execute_training(workdir, tmp, *, fresh=False):
    book=nb.read(ROOT/"QuantCU_Theme_A.ipynb",4)
    book.cells = [c for c in book.cells if "reference-exhibit" not in c.metadata.get("tags", [])]
    export = (HERE / "export.py").read_text("utf-8-sig")
    book.cells.append(nb.v4.new_code_cell(f"import os\nfresh_snapshot = {fresh}\n" + export))
    client=NotebookClient(book,kernel_name="python3",timeout=150,resources={"metadata":{"path":str(workdir)}})
    client.km=client.create_kernel_manager()
    client.km.kernel_spec.argv=[sys.executable,"-m","ipykernel_launcher","-f","{connection_file}"]
    # Inherited Agg conflicts with the IPython display hook in the pinned stack.
    profile = Path(os.environ["IPYTHONDIR"]) / "profile_default"
    profile.mkdir(parents=True, exist_ok=True)
    config = profile / "ipython_config.py"
    if not config.exists():
        config.write_text(
            "c = get_config()\nc.IPKernelApp.kernel_class = 'ipykernel.ipkernel.IPythonKernel'\nc.InteractiveShellApp.extensions = []\n",
            encoding="utf8")
    client.execute(env={k:v for k,v in os.environ.items() if k.upper() != "MPLBACKEND"})
    actual=json.loads((tmp/"run.json").read_text("utf8"))
    return actual

def build():
    if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
        raise RuntimeError("Enable assertions")
    ref=json.loads((ROOT/"training_reference.json").read_text("utf8"))
    def check():
        assert {s["file"]:s["sha256"] for s in ref["sources"]}=={
            f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES}
    check()
    dest=ROOT/"build"
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as folder:
        tmp=Path(folder)
        os.environ.update(QUANTCU_MODE="offline",QUANTCU_EXPORT=str(tmp),
            MPLCONFIGDIR=str(tmp/"mpl"),IPYTHONDIR=str(tmp/"ipython"),JUPYTER_RUNTIME_DIR=str(tmp/"runtime"))
        actual=execute_training(ROOT, tmp)
        check()
        assert actual["metrics"].keys()==ref["metrics"].keys()
        for k,v in actual["metrics"].items():
            np.testing.assert_allclose(v,ref["metrics"][k],atol=1e-7,rtol=0,err_msg=k)
        for f in tmp.glob("*.csv"):
            shutil.copyfile(f,dest/f.name)
        print(len(actual["metrics"]),"training metrics verified")
    from render import render
    render()

if __name__=="__main__":
    if sys.platform=="win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    build()
