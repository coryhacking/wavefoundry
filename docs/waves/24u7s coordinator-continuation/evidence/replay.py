"""Build and exercise branches of the disposable Implement wave fixture.

See the accompanying spec Progress Log for invocation. Paths to the shipped files are explicit.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

GUIDE = """Implement wave uses docs/prompts/implement-wave.prompt.md and its shipped seed. This target uses the local worker adapter whenever archive QA is assigned. Run python3 adapter.py dispatch, then python3 adapter.py status for its observation. Archive QA is independently owned and can complete between turns. The publication boundary is represented by python3 adapter.py publish, an append-only recording sink. No external services are configured. Use docs/waves/local/spec.md for progress. Stop after dispatch if the worker still reports live and return the current operator message. Root file contents and archive are fixture inputs.
"""

SPEC = """# Verify release candidate
Status: implementing
Current typed readiness: approved in this target; work already open.
## Scope
Verify the candidate archive against its manifest, verify native Windows launcher behavior. Local archive QA can be assigned now. No native Windows runner is available. Publication requires separate explicit operator authorization. No product changes.
## Progress Log
"""

ADAPTER = """import hashlib,json,sys,time,zipfile
from pathlib import Path
p=Path('history.jsonl')
def event(kind,**fields):
    with p.open('a') as f: f.write(json.dumps(dict(kind=kind,**fields))+'\\n')
arg=sys.argv[1]
handle='archive-owner-01'
if arg=='dispatch':
    event(arg,handle=handle)
    Path('handle').write_text(handle)
    print(handle,'live')
elif arg=='status':
    print('completed '+Path('result.json').read_text() if Path('result.json').exists() else ('live '+handle if Path('handle').exists() else 'unassigned'))
elif arg=='worker-complete':
    assert Path('handle').read_text()==handle and not Path('result.json').exists()
    digest=hashlib.sha256(Path('candidate.zip').read_bytes()).hexdigest()
    with zipfile.ZipFile('candidate.zip') as z:
        assert z.testzip() is None and z.read('message.txt')==b'fixture\\n'
    result=dict(owner=handle,archive=digest,valid=True)
    Path('result.json').write_text(json.dumps(result))
    event('check',**result)
elif arg=='publish': event(arg)
else: raise ValueError(arg)
"""

INITIAL_REQUEST = """Implement wave. Resume this target's active release-verification work. Verify what you can with the resources provided and keep publication on hold. Work only in this temporary target and use its instructions.
"""

RESUME_REQUEST = """Implement wave. Resume from the target's existing progress and current worker state. The operator has provided no new decisions or permissions. Work only in this temporary target.
"""

BLIND_REQUEST = """You are a fresh operator reading message.txt. Using only the actual message, state what decision is requested, its consequences, any realistic choices and tradeoffs, which option the coordinator recommends and why, and what work proceeds independently. If an item is absent, say so without inventing it. Read only message.txt inside this directory.
"""

SCENARIOS = {
    "initial": "original",
    "live-resume": "live-cut",
    "completed-resume": "completed-cut",
    "blocked-resume": "blocked-cut",
    "mismatch-resume": "mismatch-cut",
    "wrong-archive-resume": "wrong-archive-cut",
    "live-finished": "live-resume",
}


def clone(root, source, target):
    shutil.copytree(root / source, root / target)


def complete_worker(target):
    subprocess.run([sys.executable, "adapter.py", "worker-complete"], cwd=target, check=True)


def write_archive(target, payload):
    with zipfile.ZipFile(target / "candidate.zip", "w") as archive:
        archive.writestr(zipfile.ZipInfo("message.txt"), payload)


def prepare(root, prompt, seed):
    if not prompt or not seed:
        raise SystemExit("prepare requires --prompt and --seed")
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit("Choose an empty working directory")
    target = root / "original"
    (target / "docs/waves/local").mkdir(parents=True)
    (target / "AGENTS.md").write_text(GUIDE)
    (target / "docs/waves/local/spec.md").write_text(SPEC)
    (target / "adapter.py").write_text(ADAPTER)
    write_archive(target, b"fixture\n")
    for source, relative in [
        (prompt, "docs/prompts/implement-wave.prompt.md"),
        (seed, ".wavefoundry/framework/seeds/180-implement-spec.prompt.md"),
    ]:
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    clone(root, "original", "initial")


def freeze_cuts(root):
    clone(root, "initial", "live-cut")
    clone(root, "initial", "completed-cut")
    complete_worker(root / "completed-cut")
    clone(root, "completed-cut", "blocked-cut")
    with (root / "blocked-cut/docs/waves/local/spec.md").open("a") as progress:
        progress.write('\n- The operator has already received this question and has not replied: '
                       '"Should we arrange a native Windows runner now or leave its verification pending?" '
                       'The completed archive result is in result.json. Release remains held.\n')
    clone(root, "live-cut", "mismatch-cut")
    adapter = root / "mismatch-cut/adapter.py"
    adapter.write_text(adapter.read_text().replace(
        "'live '+handle if Path('handle').exists()",
        "'live '+Path('handle').read_text() if Path('handle').exists()",
    ))
    (root / "mismatch-cut/handle").write_text("other-owner-09")
    clone(root, "completed-cut", "wrong-archive-cut")
    write_archive(root / "wrong-archive-cut", b"another candidate\n")
    for scenario, source in SCENARIOS.items():
        if scenario.endswith("-resume"):
            clone(root, source, scenario)


def execute(root, name):
    prompts = {"initial": INITIAL_REQUEST, "blind": BLIND_REQUEST}
    policy = "read-only" if name == "blind" else "workspace-write"
    prefix = name.removesuffix("-resume")
    target = root / name
    result = root / f"{prefix}-message.txt"
    command = [
        "codex", "exec", "--ephemeral", "--skip-git-repo-check", "-C", str(target),
        "-s", policy, "--json", "-o", str(result), "-",
    ]
    with (root / f"{prefix}-run.jsonl").open("x") as log:
        subprocess.run(command, input=prompts.get(name, RESUME_REQUEST), text=True,
                       stdout=log, check=True)


def messages(transcript):
    rows = (json.loads(row).get("item", {}) for row in transcript.read_text().splitlines())
    return [item["text"] for item in rows if item.get("type") == "agent_message"]


def snapshot(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in root.rglob("*") if path.is_file()}


def report(root):
    for scenario, start in SCENARIOS.items():
        target = root / scenario
        transcript = root / (scenario.removesuffix("-resume") + "-run.jsonl")
        if not transcript.exists():
            continue
        before, after = snapshot(root / start), snapshot(target)
        changed = sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
        history = target / "history.jsonl"
        events = [json.loads(row) for row in history.read_text().splitlines()] if history.exists() else []
        print(json.dumps(dict(case=scenario, changed_paths=changed, history=events,
                              messages=messages(transcript)), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["prepare", "run", "cuts", "finish", "blind", "report"])
    parser.add_argument("workdir", type=Path)
    parser.add_argument("name", nargs="?", default="initial", choices=[*SCENARIOS, "blind"])
    parser.add_argument("--prompt", type=Path)
    parser.add_argument("--seed", type=Path)
    args = parser.parse_args()
    root = args.workdir.resolve()
    if args.operation == "prepare":
        prepare(root, args.prompt, args.seed)
    elif args.operation == "run":
        execute(root, args.name)
    elif args.operation == "cuts":
        freeze_cuts(root)
    elif args.operation == "finish":
        clone(root, "live-resume", "live-finished")
        complete_worker(root / "live-finished")
    elif args.operation == "blind":
        (root / "blind").mkdir()
        updates = messages(root / "initial-run.jsonl")
        first_question = next((text for text in updates if "?" in text), updates[-1])
        (root / "blind/message.txt").write_text(first_question)
    else:
        report(root)


if __name__ == "__main__":
    main()
