# Concurrent initialization replay

Owner: Engineering
Status: active
Last verified: 2026-12-15

## Decision before timing

Compare A (foreground, serial drafts), B (background code, serial drafts) and C (background code, two concurrent drafts). Run ABC, BCA, CAB on clean targets with identical warm caches and fixed CPU inference. Rotate first position. Keep all failed attempts in the record. Do not silently substitute a retry or pool cold and warm observations.

For the pilot, start the clock at index setup. Dispatch two isolated agents after the first correct docs result. In A and B wait for the first agent before starting the second. In C launch both together. Require one grounded architecture statement and one grounded policy statement, each with its assigned source. End the pilot at the later of draft return and verified docs, code and graph. Record actual dispatch time and worker duration. Measure idle time waiting for indexing after drafting. Exclude fixture creation, downloads, real host restart, publication and final audit from this pilot.

For a rollout decision repeat all three arms on authorized disposable project copies through actual restart, all Phase 2 rows, artifact verification and final audit. Require at least three complete matched blocks per project and cache condition. Measure from project start to the later of terminal audit and current indexes. Count operator waits, retries, failures, agent calls and tokens separately. Compare content, SQL relationships, citations, custom files, audit blockers and correct resume against a clean control. Reject any loss of quality or recovery. Require median savings over A larger than its maximum minus minimum and no delay to full completion. Compare C with B to isolate drafting. An incomplete or noisy comparison is inconclusive.

## Field checks

Measure machine installation separately. Start a second project with the same runtime and verify the first project's files and indexes remain unchanged. On native Windows verify Python resolution first, use a verified archive and test both indexing choices. Restart the host while code is pending, open a competing connection, cancel a stalled audit and check stage evidence, cleanup and the first unchecked row. Resume without starting a duplicate worker. Repeat with a document edited during indexing and compare actual results before and after an incremental update. Retain the Windows version, host, timings, worker outcome and artifact differences without private source content.

## Captured draft responses

The pilot used the installer source before the restart message ordering repair (Git blob `f4bd0d790845d4af1feab82fb067b6c4256937d6`) and architecture guide `e0816673478bab75c6789056ab353246bfa96338`. A replay takes the current checkout. Record its revision and avoid comparing unlike fixtures across arms. The table preserves the returned wording for independent scoring.

| Trial | Architecture | Policy |
| --- | --- | --- |
| 1A | Fresh ZIP installs default to background code indexing; pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Cobalt invoices settle in 17 days (`docs/billing.md`). |
| 2B | Fresh ZIP installs default to background code indexing. Pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Cobalt invoices settle in 17 days (`docs/billing.md`). |
| 3C | Fresh ZIP installs default to background code indexing. Pass `--foreground` to both preview and apply to wait (`docs/install.md`). | The policy draft specifies a 17-day settlement window for Cobalt invoices (`docs/billing.md`). |
| 4B | Fresh ZIP installs default to background code indexing; pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Cobalt invoices settle in seventeen days (`docs/billing.md`). |
| 5C | Fresh ZIP installs default to background code indexing; pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Cobalt invoices settle in seventeen days (`docs/billing.md`). |
| 6A | Fresh ZIP installs default to background code indexing; pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Cobalt invoices settle in 17 days (`docs/billing.md`). |
| 7C | Fresh ZIP installs index code in the background by default. Pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Under the draft policy, Cobalt invoices settle in 17 days (`docs/billing.md`). |
| 8A | Fresh ZIP installs default to background code indexing. Pass `--foreground` to both preview and apply to wait (`docs/install.md`). | Cobalt invoices settle in 17 days (`docs/billing.md`). |
| 9B | Fresh ZIP installs default to background code indexing. Pass `--foreground` to both preview and apply to wait (docs/install.md). | Cobalt invoices settle in 17 days (docs/billing.md). |

## Local pilot

Save the Python block as `pilot.py` under the active wave's disposable work directory, two levels below `.wavefoundry`. On macOS with a warm tool environment and cached models, run `WAVEFOUNDRY_EMBED_PROVIDER=cpu ~/.wavefoundry/venv/bin/python3 -B path/to/pilot.py A` from the repository root. Substitute B or C for each scheduled trial and use `--controls` separately for the mid-build edit. The script copies caches into a temporary home and runs offline. It uses macOS copy-on-write and POSIX alarms. Keep logs private. This is a local probe, unsuitable for native Windows.

The index driver uses the [earlier notebook](initialization-replay.md#indexprobepy) with 500 generated SQL tables, the fresh installer module and the fresh-install section from the working tree. When the driver prints DISPATCH, send the following assignments to separate fresh agents. The host controls concurrency outside Python. Give each agent only its own packet. Record monotonic seconds on the driver machine immediately before dispatch and after response. Subtract the first DISPATCH number (index start). The ROW fields after size and background flag are elapsed foreground return, build finish, docs hit, code hit and index verification. Discard no runs on account of timing.

- Shared instruction — Wave 265le measured Phase 2 provisional draft only. Use only this supplied evidence. No tools, retrieval, files, queries, approvals or delegation. Reply only one sentence under 24 words citing the given path.
- Architecture draft — docs/install.md says “Fresh ZIP preview includes the indexing mode in the approved fingerprint. Background code indexing is the default. Pass `--foreground` to both preview and apply to wait.” Mention default and override.
- Policy draft — docs/billing.md says “Cobalt invoices settle in seventeen days.” Give the settlement window.

Verify both facts and citations against the input before counting a draft. These packets test drafting with shared excerpts. They omit discovery and substantive repository authoring. The code and docs query assertions check specific text. Graph presence alone cannot prove edge equivalence.

```python
"""Offline macOS setup measurements. Run with the warm tool venv."""
from pathlib import Path
import json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

here = Path(__file__).resolve()
framework = here.parents[2] / "framework"
scripts = Path(".wavefoundry/framework/scripts")
clock = time.monotonic

def reader():
    import signal
    signal.alarm(230)
    sys.path.insert(0, str(scripts.resolve()))
    from wf_server import server_impl as server, index_handlers as handlers
    root = Path.cwd()
    index = server.WaveIndex(root)
    for layer, query, path, marker in [
        ("docs", "cobalt invoice settlement window", "billing.md", "seventeen"),
        ("code", "invoice_total", "billing.py", "sum(amounts)")]:
        if layer == "code":
            input()
            index = server.WaveIndex(root)
        response = getattr(server, layer+"_search_response")(index, query, limit=3)
        payload = json.dumps(response)
        data = response["data"]
        print(layer, clock(), data["search_mode"], flush=True)
        assert data["search_mode"] in ("semantic","hybrid") and not data.get("fallback_reason"), payload[:1300]
        assert any(row["path"].endswith(path) and marker in json.dumps(row) for row in data["results"]), payload[:1300]
        if layer == "code":
            break
        print("NEXT", flush=True)
    health = index._layer_health()
    graph = handlers._graph_health_summary(root)["project"]
    print("CHECK", clock(), handlers._index_layer_readiness(health), graph, health["current_hash_count"])
    assert handlers._index_layer_readiness(health) == "current" and health["code_present"]
    assert graph["present"] and graph["node_count"]

def fixture(root, n):
    base = root / ".wavefoundry/framework"
    shutil.copytree(framework/"scripts", base/"scripts", ignore=shutil.ignore_patterns("tests","__pycache__"))
    for f in ("VERSION","model-set-verification-manifest.json"):
        shutil.copy(framework/f, base/f)
    docs = root/"docs"
    docs.mkdir()
    (docs/"workflow-config.json").write_text(json.dumps({"indexing":{"project_include_prefixes":{"code":["src/"],"docs":["docs/"]}}}))
    (docs/"billing.md").write_text("# Cobalt invoice settlement window\n\nCobalt invoices settle in seventeen days.\n")
    src = root/"src"
    src.mkdir()
    (src/"billing.py").write_text("def invoice_total(amounts):\n    return sum(amounts)\n")
    (docs/"install.md").write_text((framework.parents[1]/'docs/architecture/data-and-control-flow.md').read_text().split('## Fresh-install entry')[1].split('## Primary Control Paths')[0])
    shutil.copy(framework/'scripts/fresh_install.py',src/'fresh_install.py')
    for i in range(n):
        (src/f"ledger{i}.sql").write_text(f"CREATE TABLE ledger{i} (id INTEGER PRIMARY KEY, amount DECIMAL(10,2));\n")

def trial(root,n,bg):
    fixture(root,n)
    log = root/".wavefoundry/logs/project-background-build.log"
    cmd = [sys.executable,"-B",str(scripts/"setup_index.py"),"--root",str(root)]
    if bg:
        cmd.append("--background-code")
    start = clock()
    result = subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=150)
    fg = clock()-start
    if result.returncode: print(result.stdout[-1500:],flush=True)
    result.check_returncode()
    def finish():
        if not bg:
            return fg
        while clock()-start < 180:
            if "Done. Project index update complete." in log.read_text():
                return clock()-start
            time.sleep(.05)
        raise RuntimeError(log.read_text()[-1200:])
    with ThreadPoolExecutor(1) as pool:
        done = pool.submit(finish)
        with subprocess.Popen([sys.executable,"-B",here,"read"],cwd=root,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,text=True) as p:
            lines = []
            for line in p.stdout:
                if line.strip()=="NEXT":
                    break
                lines.append(line)
            print(lines,flush=True)
            assert any(l.startswith('docs ') for l in lines), lines
            print('DISPATCH',start,clock(),flush=True)
            end = done.result()
            out,_ = p.communicate("\n",timeout=60)
            print(out,flush=True)
            assert p.returncode == 0
            stamps = [float(l.split()[1])-start for l in lines+out.splitlines() if l.startswith(("docs ","code ","CHECK "))]
            print("ROW",n,bg,*[round(x,3) for x in (fg,end,*stamps)],flush=True)

def controls(home):
    root = home/"control"
    fixture(root,8)
    setup = [sys.executable,"-B",scripts/"setup_index.py","--root",root]
    log = root/".wavefoundry/logs/project-background-build.log"
    def run(*flags):
        result = subprocess.run(setup+list(flags),cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                text=True,timeout=150)
        assert result.returncode==0, result.stdout[-1200:]
    run("--background-code")
    os.chdir(root)
    sys.path.insert(0,str((root/scripts).resolve()))
    from wf_server import server_impl as server, index_handlers as handlers
    def loaded_health():
        reader = server.WaveIndex(root)
        reader._ensure_loaded()
        return reader._layer_health()
    health = loaded_health()
    graph = handlers._graph_health_summary(root)["project"]
    print("early",health["docs_present"],health["code_present"],graph,flush=True)
    assert health["docs_present"] and not health["code_present"] and graph["present"]
    (root/"docs/billing.md").write_text("# Revised invoice settlement window\n\nPayment takes twenty days.\n")
    marker = "Done. Project index update complete."
    assert marker not in log.read_text()
    deadline = clock()+150
    while marker not in log.read_text():
        assert clock()<deadline,log.read_text()[-1200:]
        time.sleep(.1)
    stale = loaded_health()["stale_paths"]
    print("after edit",stale,flush=True)
    def excerpt():
        response = server.docs_search_response(server.WaveIndex(root),"cobalt invoice settlement window",limit=3)
        row = next(r for r in response["data"]["results"] if r["path"].endswith("billing.md"))
        print("served",row["excerpt"],flush=True)
        return row["excerpt"]
    old = "seventeen" in excerpt()
    public = server.index_health_response(server.WaveIndex(root))["data"]
    print("before retry", public["readiness_overview"], public["semantic_ready"])
    if old:
        assert "docs/billing.md" in stale and not public["semantic_ready"]
    else:
        assert "twenty" in excerpt()
    try:
        run()
    except AssertionError as exc:
        if "Implicit precision conversion refused" not in str(exc):
            raise
        print("automatic retry refused precision conversion, retrying with cpu",flush=True)
        os.environ["WAVEFOUNDRY_EMBED_PROVIDER"]="cpu"
        run()
    health = loaded_health()
    print("after retry",handlers._index_layer_readiness(health),flush=True)
    assert "twenty" in excerpt()
    assert handlers._index_layer_readiness(health)=="current" and health["code_present"]
    assert server.index_health_response(server.WaveIndex(root))["data"]["semantic_ready"]
    os.chdir(home.parent)

def main(home):
    for name in [".wavefoundry/venv",".wavefoundry/cache",".cache/huggingface/hub"]:
        target = home/name
        target.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(["cp","-cR",Path.home()/name,target],check=True,timeout=60)
    os.environ.update(HOME=str(home),HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",UV_OFFLINE="1",
                      PIP_NO_INDEX="1",PYTHONDONTWRITEBYTECODE="1",HF_HUB_DISABLE_TELEMETRY="1")
    if "--controls" in sys.argv:
        return controls(home)
    with tempfile.TemporaryDirectory(dir=home) as d:
        trial(Path(d),500,sys.argv[1] != 'A')

if __name__=="__main__":
    if sys.argv[1:]==["read"]:
        reader()
    else:
        with tempfile.TemporaryDirectory(dir="/private/tmp") as d:
            main(Path(d))

```
