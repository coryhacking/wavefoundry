# Initialization replay notebook

Owner: Engineering
Status: active
Last verified: 2026-12-15

This appendix preserves the study as run on macOS. Use a disposable offline account with a provisioned tool environment and model caches only. Keep credentials out of the test home. Run from the repository root with Python 3.14 and assertions enabled. Save each Python example in the indicated file under a new local scratch folder at `.wavefoundry/work/261bt/`. Use a different folder of the same depth if it already exists. These scripts use temporary copies. They do not create live installations. Timing, edit races and provider behavior can vary.

See [the report](project-initialization-performance.md) for commands and assumptions. For the phase-one calibration use the audit example up to but excluding the first `pair("entry"` call and append the indented calibration block below. Run with the same interpreter as the audit example.

## draftprobe.py

```python
"""Exploratory Phase 2 subset. Run with -B. Only targets temporary directories."""
import ast
import hashlib
import json
import platform
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/scripts"))
from render_agent_surfaces import reconcile_lifecycle_prompt_baselines

owned = "docs/prompts/create-wave.prompt.md"
policy = b"Operator policy: require a named owner before admission.\n"
targets = {3: "docs/repo-profile.json", 5: "docs/agents/implementer.md",
           6: "docs/ARCHITECTURE.md", 7: "docs/QUALITY_SCORE.md",
           9: "docs/prompts/prompt-surface-manifest.json"}
source = "def invoice_total(lines):\n    return sum(lines)\n"
symbol = "invoice_total"
digest = lambda data: hashlib.sha256(data).hexdigest()
ms = lambda start: (perf_counter_ns() - start) / 1e6


def fixture(root, n):
    (root / "src").mkdir()
    (root / "src/billing.py").write_text(source)
    for i in range(n):
        (root / f"src/q{i:04}.sql").write_text(f"SELECT amount FROM invoices_{i};\n")
    (root / owned).parent.mkdir(parents=True)
    (root / owned).write_bytes(policy)
    rendered = reconcile_lifecycle_prompt_baselines(root)
    assert rendered and owned not in rendered and (root / owned).read_bytes() == policy
    assert not reconcile_lifecycle_prompt_baselines(root)
    # Warm identical inputs before every arm. Retain renderer provenance.
    for p in (root / "src").iterdir():
        p.read_bytes()
    return {name: digest((root / name).read_bytes()) for name in rendered}


def stamp(folder, pattern):
    result = {}
    for path in sorted(folder.glob(pattern)):
        st = path.stat()
        result[path] = (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    return result


def inventory(root, prompts, reads):
    folder, pattern = ("docs/prompts", "*.prompt.md") if prompts else ("src", "*")
    version = stamp(root / folder, pattern)
    evidence = {}
    for path in version:
        data = path.read_bytes()
        reads.append(path)
        name = path.relative_to(root).as_posix()
        evidence[name] = digest(data)
        if path.suffix == ".py":
            tree = ast.parse(data)
            evidence["symbols"] = {node.name: f"{name}:{node.lineno}"
                                   for node in tree.body if isinstance(node, ast.FunctionDef)}
        elif path.suffix == ".sql":
            assert data.startswith(b"SELECT amount FROM invoices_")
    return (root / folder, pattern, version, evidence)


def current(snapshot):
    folder, pattern, version, evidence = snapshot
    if stamp(folder, pattern) != version:
        raise ValueError("stale inventory")
    return evidence


def cite(evidence, name):
    if name not in evidence["symbols"]:
        raise ValueError("unverified symbol")
    return f'{name} ({evidence["symbols"][name]})'


def manifest(prompts, rendered):
    if prompts.get(owned) != digest(policy) or set(prompts) != set(rendered) | {owned}:
        raise ValueError("operator prompt or inventory changed")
    if any(prompts[k] != v for k, v in rendered.items()):
        raise ValueError("renderer drift")
    return {"operator": owned, "rendered": rendered}


def trial(n, arm):
    reuse, parallel = "I" in arm, "C" in arm
    with TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        rendered = fixture(root, n)
        reads = {r: [] for r in targets}
        times = {}
        start = perf_counter_ns()

        def publish(row, body):
            path = root / targets[row]
            path.parent.mkdir(exist_ok=True)
            path.write_text(body if isinstance(body, str) else json.dumps(body, sort_keys=True))

        base = inventory(root, False, reads[3])
        publish(3, base[-1])
        times[3] = ms(start)
        batch = perf_counter_ns()
        surfaces = inventory(root, True, reads[5])
        manifest(surfaces[-1], rendered)
        prep = ms(batch)

        def draft(row):
            begin = perf_counter_ns()
            facts = current(base) if reuse else inventory(root, False, reads[row])[-1]
            ref = cite(facts, symbol)
            count = sum(k.endswith(".sql") for k in facts)
            body = {5: f"Role: implementer\nCheck {ref} before changing invoice logic.\n",
                    6: f"{ref} sums lines. The project has {count} SQL queries.\n",
                    7: f"Test empty lines and negative amounts for {ref}.\n"}[row]
            return row, body, ms(begin)

        if parallel:
            with ThreadPoolExecutor(max_workers=3) as pool:
                drafts = list(pool.map(draft, (5, 6, 7)))
        else:
            drafts = list(map(draft, (5, 6, 7)))
        for row, body, duration in drafts:
            begin = perf_counter_ns()
            publish(row, body)
            times[row] = duration + ms(begin) + (prep if row == 5 else 0)
        batch_ms = ms(batch)
        begin = perf_counter_ns()
        facts = current(base) if reuse else inventory(root, False, reads[9])[-1]
        prompts = current(surfaces) if reuse else inventory(root, True, reads[9])[-1]
        publish(9, dict(manifest(prompts, rendered), reference=cite(facts, symbol)))
        times[9] = ms(begin)
        total = ms(start)

        outputs = {str(p.relative_to(root)): p.read_bytes() for p in (root / "docs").rglob("*")
                   if p.is_file()}
        assert outputs[owned] == policy and all(k in outputs for k in targets.values())
        assert len(outputs) == len(targets) + len(rendered) + 1
        assert len(json.loads(outputs[targets[3]])) == n + 2
        for row in (5, 6, 7, 9):
            assert b"invoice_total (src/billing.py:1)" in outputs[targets[row]]
        seen = set()
        cells = []
        for row, paths in reads.items():
            repeats = 0
            for path in paths:
                repeats += path in seen
                seen.add(path)
            cells.append(f"{times[row]:.3f}/{len(paths)}/{repeats}")
        return outputs, cells, batch_ms, total, len(rendered)


def controls():
    def reject(reason, fn, *args):
        try:
            fn(*args)
        except ValueError as exc:
            assert str(exc) == reason
        else:
            raise AssertionError(reason)
    with TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        rendered = fixture(root, 8)
        snapshot = inventory(root, False, [])
        reject("unverified symbol", cite, snapshot[-1], "InvoiceService")
        (root / "src/billing.py").write_text(source.replace(symbol, "invoice_other"))
        reject("stale inventory", current, snapshot)
        reject("unverified symbol", cite, inventory(root, False, [])[-1], symbol)
        (root / owned).write_bytes(b"replacement")
        reject("operator prompt or inventory changed", manifest, inventory(root, True, [])[-1], rendered)


if __name__ == "__main__":
    assert sys.flags.dont_write_bytecode and __debug__
    controls()
    print("# Discovery and drafting replay for 262ty\n")
    print("Run `python3 -B .wavefoundry/work/261bt/draftprobe.py` from the checkout.",
          platform.system(), platform.machine(), "Python", platform.python_version(), "\n")
    print("R repeats discovery serially. I reuses both inventories serially. C repeats with three threads. IC combines both changes. Compare R with I or C and I with IC within each trial.\n")
    print("Cells show milliseconds / content reads / repeat reads. Batch and total are wall milliseconds.\n")
    print("|SQL|Trial|Arm|2.3|2.5|2.6|2.7|2.9|2.5–7 batch|Total|")
    print("|---|---|---|---|---|---|---|---|---|---|")
    summaries = []
    for n in (8, 500):
        arms = ["R", "I", "C", "IC"]
        totals = {arm: [] for arm in arms}
        reference = None
        for i in range(3):
            for arm in (arms if i % 2 == 0 else arms[::-1]):
                out, cells, batch, total, count = trial(n, arm)
                if reference is None:
                    reference = out
                assert out == reference
                totals[arm].append(total)
                print(f"|{n}|{i+1}|{arm}|" + "|".join(cells) + f"|{batch:.3f}|{total:.3f}|")
        summaries.append(f"{n} SQL files, median [min, max] ms — " + ", ".join(
            f"{a} {median(t):.3f} [{min(t):.3f}, {max(t):.3f}]" for a, t in totals.items()))
    print("\n" + "\n\n".join(summaries))
    print(f"\nAll document bytes matched within each size, including {count} renderer outputs and the existing operator prompt. All negative controls passed.")
```

## auditprobe.py

```python
"""Disposable install audit replay for 262ty. Run from repository root with -B."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
from time import perf_counter
from unittest.mock import patch

source = Path(__file__).resolve().parents[2] / "framework"
template = (source / "install/install-log.template.md").read_text()


def put(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


with tempfile.TemporaryDirectory(dir="/private/tmp") as tmp:
    root = Path(tmp).resolve()
    os.chdir(root)
    os.environ.pop("PYTHONPYCACHEPREFIX", None)
    os.environ.update(PROJECT_ROOT=str(root), PYTHONDONTWRITEBYTECODE="1",
                      WAVEFOUNDRY_DISABLE_BYTECODE_CACHE="1")
    scripts = root / ".wavefoundry/framework/scripts"
    shutil.copytree(source / "scripts", scripts, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    sys.path.insert(0, str(scripts))
    import install_log_lib as log
    from wf_server import server_impl as server
    from wf_server.upgrade_handlers import wf_audit_install_response as audit

    ledger = root / log.INSTALL_LOG_REL_PATH
    body = template.replace("- [ ] 1.", "- [x] 1.")
    put(ledger, body)
    (root / "docs").mkdir()
    docs = source.parents[1]/"docs"
    sample = "# Sample\n\nOwner: Engineering\nStatus: active\nLast verified: 2026-12-15\n"
    for file in [*docs.glob("agents/*.md"), *docs.glob("prompts/*.md"),
                 docs/"agents/specialists/council-chair.md", docs/"contributing/build-and-verification.md", docs/"ARCHITECTURE.md", docs/"QUALITY_SCORE.md", docs/"workflow-config.json",docs/"references/project-overview.md",
                 docs/"prompts/prompt-surface-manifest.json"]:
        put(root/"docs"/file.relative_to(docs), file.read_text().replace("](", "] ("))
    for name in ["README.md","references/project-context-memory.md","agents/personas/README.md","waves/README.md"]:
        put(root/"docs"/name,sample)
    rows = log.filter_phase(log.parse_log(body), 2)
    assert len(rows) == 21
    saved = {}
    for row in rows:
        if row.artifact_path and row.number != "2.2":
            path = root / row.artifact_path
            if path.exists():
                saved[row.number] = path.read_text()
                path.unlink()
    gates = ledger.with_name("guard-overrides.json")
    baseline = "Install baseline: full complete; scanned_at=2026-12-15T01:00:00+00:00; requested_files=1; scanner_version=1; rules_current=true\n"
    validate = server.run_validate
    cache = None
    records = []

    def pair(label, refresh=False, expected=None):
        global cache
        results = []
        for mode in ["full", "fresh" if refresh else "reuse"]:
            def lint(target):
                global cache
                assert target == root
                start = perf_counter()
                value = cache if mode == "reuse" else validate(target)
                if mode == "fresh":
                    cache = value
                lint.ms = 1000*(perf_counter()-start)
                return value

            with patch.object(server, "run_validate", lint):
                start = perf_counter()
                d = audit(root, stage=lambda _: None)["data"]
                elapsed = 1000*(perf_counter()-start)
            status = d["status"]
            decision = d.get("row", {}).get("number", status)
            if status != "next_step" and decision != status:
                decision = status + "/" + decision
            if d.get("gate_reminder"):
                decision += "*"
            pending = d["pending_lint"]["count"]
            results.append((elapsed, lint.ms, decision, pending, d))
        a,b = results
        assert a[2] == expected, a[4].get("errors",[])[:3]
        if label in ("unrelated","late"):
            assert a[2] != b[2]
        else:
            assert a[4] == b[4]
        records.append((label,mode,a,b))

    def blocker(label):
        unrelated = root/"docs/references/project-context-memory.md"
        put(unrelated, sample+"\n[broken](absent.md)\n")
        pair(label,False,"lint_errors")
        if label == "late":
            pair("forced",True,"lint_errors")
        put(unrelated,sample)

    pair("entry",True,"2.1")
    for i,row in enumerate(rows):
        n = row.number
        changed = bool(row.artifact_path and n != "2.2")
        if changed:
            put(root/row.artifact_path, saved.get(n, {
                "2.4.3":"[policy]\nfalse_positive_confirmations_required=2\nconfirmation_valid_days=30\n",
                "2.3":"{}","2.13.5":"kind: Component\n"}.get(n,sample)))
        if n == "2.1.5":
            put(gates,'{"framework_edit_allowed":{"enabled":true}}')
        if n == "2.4.4":
            body += "\n"+baseline
        if n == "2.13.7":
            put(gates,"{}")
            assert not any(server.wf_gate_status_response(root)["data"]["gates"].values())
        mark = "~" if n == "2.2" else "x"
        body = body.replace(f"- [ ] {n} —",f"- [{mark}] {n} —")
        put(ledger,body)
        expected = rows[i+1].number if i+1<len(rows) else "complete"
        if n == "2.13.5":
            expected += "*"
        if n == "2.15":
            blocker("late")
        pair(n,changed or n in ("2.13","2.15"),expected)
        if n == "2.1":
            blocker("unrelated")
            pair("resume",True,expected)
        if n == "2.4.4":
            put(ledger, body+baseline.replace("files=1","files=2"))
            pair("conflict",False,"install_prerequisite/2.4.4")
            put(ledger,body)
            pair("restored",True,expected)

    normal = [r for r in records if r[0].startswith("2.")]
    assert len(normal) == 21
    print("21 rows, full / variant audit ms and embedded lint ms")
    for side in (2,3):
        print(*(round(sum(r[side][j] for r in normal),1) for j in (0,1)))
    print("| After | Full ms | Variant ms | Lint | Pending | Full decision | Variant |")
    print("|---|---:|---:|---|---:|---|---|")
    for label,mode,a,b in records:
        print(f"| {label} | {a[0]:.1f} | {b[0]:.1f} | {mode} | {a[3]} | {a[2]} | {b[2] if a[2]!=b[2] else '='} |")
```

## phasecheck.py

```python
    for i in range(3):
        start = perf_counter()
        d = audit(root, phase=1, stage=lambda _:None)["data"]
        print(round(perf_counter()-start,4),d["status"], d.get("phase"))
        assert d["status"]=="phase_complete"
```

## indexprobe.py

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
            end = done.result()
            out,_ = p.communicate("\n",timeout=60)
            print(out,flush=True)
            assert p.returncode == 0
            stamps = [float(l.split()[1])-start for l in lines+out.splitlines() if l.startswith(("docs ","code ","CHECK "))]
            print("ROW",n,bg,*[round(x,3) for x in (fg,end,*stamps)],flush=True)

def controls(home):
    root = home/"control"
    fixture(root,8)
    shutil.copytree(framework/"scripts/tests",root/scripts/"tests")
    names = ["sql_setup_fault_preserves_graph_and_unchanged_retry_matches_clean",
             "interrupted_build_survives_process_restart_as_not_ready",
             "unchanged_retry_heals_a_dirty_epoch",
             "layer_crossing_inverse_docs_edit_survives_code_only_build",
             "real_monitor_defers_to_other_process_build_then_rearms",
             "second_in_process_acquire_refuses_and_keeps_the_first"]
    tests = ["test_indexer","test_index_state_store","test_index_source_guard","test_index_build_lock_process_hold"]
    cmd = [sys.executable,"-B","-m","unittest","-v",*["tests."+t for t in tests]]
    for name in names:
        cmd.extend(["-k",name])
    subprocess.run(cmd,cwd=root/scripts,env=dict(os.environ,PYTHONPATH=str(root/scripts/"tests")),check=True,timeout=90)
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
    if "twenty" not in excerpt():
        print("forcing disposable full rebuild",flush=True)
        run("--full")
        health = loaded_health()
        assert "twenty" in excerpt()
    assert handlers._index_layer_readiness(health)=="current" and health["code_present"]
    os.chdir(home.parent)

def main(home):
    for name in [".wavefoundry/venv",".wavefoundry/cache",".cache/huggingface"]:
        target = home/name
        target.parent.mkdir(exist_ok=True)
        subprocess.run(["cp","-cR",Path.home()/name,target],check=True,timeout=60)
    os.environ.update(HOME=str(home),HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",UV_OFFLINE="1",
                      PIP_NO_INDEX="1",PYTHONDONTWRITEBYTECODE="1",HF_HUB_DISABLE_TELEMETRY="1")
    if "--controls" in sys.argv:
        return controls(home)
    for n in [8,500]:
        for pair in range(3):
            for bg in [bool(pair%2),not bool(pair%2)]:
                with tempfile.TemporaryDirectory(dir=home) as d:
                    trial(Path(d),n,bg)

if __name__=="__main__":
    if sys.argv[1:]==["read"]:
        reader()
    else:
        with tempfile.TemporaryDirectory(dir="/private/tmp") as d:
            main(Path(d))
```

## Draft observations


Run `python3 -B .wavefoundry/work/261bt/draftprobe.py` from the checkout. Darwin arm64 Python 3.14.8

R repeats discovery serially. I reuses both inventories serially. C repeats with three threads. IC combines both changes. Compare R with I or C and I with IC within each trial.

Cells show milliseconds / content reads / repeat reads. Batch and total are wall milliseconds.

|SQL|Trial|Arm|2.3|2.5|2.6|2.7|2.9|2.5–7 batch|Total|
|---|---|---|---|---|---|---|---|---|---|
|8|1|R|0.460/9/0|0.883/21/9|0.387/9/9|0.359/9/9|0.849/21/21|1.636|2.946|
|8|1|I|0.410/9/0|0.651/12/0|0.160/0/0|0.160/0/0|0.296/0/0|0.975|1.682|
|8|1|C|0.488/9/0|1.871/21/9|1.190/9/9|1.226/9/9|1.015/21/21|2.385|3.893|
|8|1|IC|0.448/9/0|1.047/12/0|0.496/0/0|0.398/0/0|0.327/0/0|1.463|2.240|
|8|2|IC|0.433/9/0|1.045/12/0|0.499/0/0|0.448/0/0|0.331/0/0|1.432|2.197|
|8|2|C|0.440/9/0|1.674/21/9|1.197/9/9|1.075/9/9|0.852/21/21|2.155|3.448|
|8|2|I|0.492/9/0|0.949/12/0|0.226/0/0|0.200/0/0|0.343/0/0|1.380|2.215|
|8|2|R|0.445/9/0|0.879/21/9|0.382/9/9|0.362/9/9|0.821/21/21|1.628|2.896|
|8|3|R|0.421/9/0|0.907/21/9|0.390/9/9|0.363/9/9|0.895/21/21|1.665|2.983|
|8|3|I|0.459/9/0|0.713/12/0|0.193/0/0|0.171/0/0|0.294/0/0|1.085|1.838|
|8|3|C|0.500/9/0|1.800/21/9|1.135/9/9|1.048/9/9|0.903/21/21|2.304|3.712|
|8|3|IC|0.449/9/0|1.062/12/0|0.413/0/0|0.361/0/0|0.370/0/0|1.463|2.283|
|500|1|R|16.810/501/0|17.869/513/501|14.098/501/501|13.426/501/501|14.379/513/513|45.416|76.607|
|500|1|I|14.136/501/0|4.302/12/0|3.343/0/0|3.274/0/0|3.421/0/0|10.923|28.481|
|500|1|C|14.011/501/0|46.598/513/501|44.663/501/501|45.957/501/501|14.645/513/513|47.378|76.036|
|500|1|IC|13.954/501/0|13.015/12/0|12.503/0/0|12.648/0/0|4.112/0/0|13.920|31.987|
|500|2|IC|14.167/501/0|13.232/12/0|12.017/0/0|12.175/0/0|3.463/0/0|13.625|31.256|
|500|2|C|13.886/501/0|46.496/513/501|45.641/501/501|45.752/501/501|14.335/513/513|47.047|75.270|
|500|2|I|13.814/501/0|3.944/12/0|3.281/0/0|3.248/0/0|3.364/0/0|10.478|27.657|
|500|2|R|14.412/501/0|15.470/513/501|14.329/501/501|13.985/501/501|14.303/513/513|43.806|72.523|
|500|3|R|14.849/501/0|15.267/513/501|14.735/501/501|14.865/501/501|15.694/513/513|44.889|75.433|
|500|3|I|17.475/501/0|4.753/12/0|3.414/0/0|3.394/0/0|3.534/0/0|11.566|32.577|
|500|3|C|14.228/501/0|44.310/513/501|43.596/501/501|43.199/501/501|17.367/513/513|44.788|76.385|
|500|3|IC|14.561/501/0|12.642/12/0|12.008/0/0|11.516/0/0|3.445/0/0|13.183|31.190|

8 SQL files, median [min, max] ms — R 2.946 [2.896, 2.983], I 1.838 [1.682, 2.215], C 3.712 [3.448, 3.893], IC 2.240 [2.197, 2.283]

500 SQL files, median [min, max] ms — R 75.433 [72.523, 76.607], I 28.481 [27.657, 32.577], C 76.036 [75.270, 76.385], IC 31.256 [31.190, 31.987]

All document bytes matched within each size, including 11 renderer outputs and the existing operator prompt. All negative controls passed.

## Interpretation and controls

Test serial inventory reuse first. It removed 48 and 2,016 repeated content reads respectively in each trial. Serial reuse beat the entire repeated serial range for both sizes. Threads slowed the small repeated case and fell within baseline variation for 500 files. The combined arm showed no reliable advantage over serial reuse. Recheck with real agent traces before adoption, especially if agents already read selectively or model waits dominate. Reject reuse on stale evidence or output drift.

- Each arm starts with a fresh warm temporary tree, one Python file and numbered single-statement SQL files. Fixture creation, renderer setup, warm reads, verification and cleanup are outside the clock. No sleeps, model calls or retries. Host load and OS caches were uncontrolled.
- 2.3 publishes source hashes and AST citations. Assume operator decisions and scan prerequisites complete. Before 2.5, inventory the 11 lifecycle baselines and one customized prompt. R and C rescan all sources for each draft and 2.9, which also rereads the prompts. I and IC check directory membership and file metadata on reuse. These checks cost time and do not count as content reads. The comparison bundles source and prompt reuse.
- Role, architecture and quality drafts share read-only inputs. The coordinator alone publishes the three distinct files in order after joining, then writes the manifest. Keep gate decisions, audits and log advancement serial. Personas and TechDocs require verified upstream inputs. These omitted steps, indexing, first query, readiness, tokens and final audit are unmeasured. This is a five-artifact simulation, with no claim about actual install savings.
- Row times include draft and ordered write, with prompt preparation charged to 2.5. Batch includes thread startup and join. Use total elapsed time directly. Overlapping rows cannot be summed. Repeat counts use successful path reads after first access in logical row order within an arm.
- Verified citations to `src/billing.py:1` and all document bytes. A same-length rename rejected the old snapshot and removed the old symbol on rescan. AST lookup rejected fabricated `InvoiceService`. The actual renderer preserved customized `create-wave.prompt.md` and wrote nothing on repeat. A forced replacement failed manifest validation. Metadata checks assume quiet inputs and cannot guarantee safety against concurrent mutation.
