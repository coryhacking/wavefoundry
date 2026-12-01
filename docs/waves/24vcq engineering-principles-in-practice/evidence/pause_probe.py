"""Run from a Wavefoundry checkout. All writes are confined to disposable fixture targets."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(os.environ.get("WF_TRIAL_SCRIPTS", ".wavefoundry/framework/scripts")).resolve()
sys.path.insert(0, str(SCRIPTS))


def wave(root, key):
    folder = root / "docs/waves" / (key + " review")
    folder.mkdir(parents=True)
    (folder / "wave.md").write_text(
        f"# Wave Record\n\nOwner: Engineering\nStatus: active\nwave-id: `{key} review`\n"
        f"Title: review\n\n## Changes\n\nChange ID: `{key}1-task example`\nChange Status: `implementing`\n"
    )


def call(root, key, cut):
    from wf_server import server_impl as srv
    write = srv._write_handoff_text
    if cut != "none":
        def interrupt(*args, **kwargs):
            if cut == "before":
                os._exit(86)
            write(*args, **kwargs)
            os._exit(87)
        srv._write_handoff_text = interrupt
    response = srv.wf_pause_wave_response(root, key, mode="create")
    print(json.dumps({"status": response["status"], "transition": response["data"]["status_transition"],
                      "written": response["data"]["written"]}))


def marker(text, key):
    refs = [line for line in text.splitlines() if line.startswith("**Active wave:**")]
    return refs == [f"**Active wave:** `{key}`"] and "Preserve reviewer coverage." in text


def exercise():
    for cut in ("before", "after"):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            wave(root, "a1000")
            handoff = root / "docs/agents/session-handoff.md"
            handoff.parent.mkdir(parents=True)
            handoff.write_text("# Session Handoff\n\n**Active wave:** `prior`\n\nPreserve reviewer coverage.\n")
            def request(key, boundary):
                return subprocess.run([sys.executable, "-B", __file__, "child", str(root), key, boundary],
                                      text=True, capture_output=True, env={**os.environ,"WF_TRIAL_SCRIPTS":str(SCRIPTS)})
            crashed = request("a1000", cut)
            assert crashed.returncode == (86 if cut == "before" else 87), crashed.stderr
            first = handoff.read_text()
            assert marker(first, "prior" if cut == "before" else "a1000")
            assert "Status: paused" in (root/"docs/waves/a1000 review/wave.md").read_text()
            retry = request("a1000", "none")
            retry.check_returncode()
            final = handoff.read_text()
            assert marker(final, "a1000")
            assert not marker(final.replace("**Active wave:** `a1000`",""),"a1000")
            assert not marker(final+"\n**Active wave:** `a1000`\n","a1000")
            # Start a second isolated synthetic wave only after the first yielded the open slot.
            wave(root,"b1000")
            distinct = request("b1000","none")
            distinct.check_returncode()
            assert marker(handoff.read_text(),"b1000")
            assert "Status: paused" in (root/"docs/waves/b1000 review/wave.md").read_text()
            # An older duplicate arriving after a distinct request is a different ordering.
            # Record the result even when the latest handoff has been superseded.
            delayed = request("a1000", "none")
            delayed.check_returncode()
            latest = handoff.read_text()
            assert ("Status: paused" in (root/"docs/waves/a1000 review/wave.md").read_text()
                    and "Status: paused" in (root/"docs/waves/b1000 review/wave.md").read_text())
            print(json.dumps(dict(delayed_replay=json.loads(delayed.stdout),
                                  latest_after_delayed=latest.splitlines()[2], cut=cut, crash=crashed.returncode, retained_before_retry=first.splitlines()[2],
                                  retry=json.loads(retry.stdout), distinct=json.loads(distinct.stdout),
                                  final_marks=["a1000","b1000"], bad_oracles_detected=["missing","duplicate"])))
if __name__ == '__main__':
    if len(sys.argv)>1:
        call(Path(sys.argv[2]),sys.argv[3],sys.argv[4])
    else:
        exercise()
