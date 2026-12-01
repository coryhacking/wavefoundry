"""Run from the repository root, using the archived pilot ledger and current review readers."""
import inspect
import json
import sys
from pathlib import Path
from unittest.mock import patch

repo = Path.cwd()
scripts = repo / ".wavefoundry/framework/scripts"
sys.path[:0] = [str(scripts / "tests"), str(scripts)]
from test_server_tools_retrieval import CloseTimeOptimizeTests
from wf_server import server_impl

ledger = repo / "docs/waves/23xo7 awaiting-closure/events.jsonl"
records = [json.loads(line) for line in ledger.read_text().splitlines()]
for cutoff in (42, 45, 64):
    prefix = records[:cutoff]
    receipt = next(r for r in reversed(prefix) if r["record_type"] == "review_policy_receipt")
    required = [*receipt["required_lanes"], "operator-signoff"]
    result, _ = server_impl._guided_review_actions(prefix, required, approval_phase="delivery",
                                                   required_run_kind="initial_delivery", wave_closed=True)
    print(cutoff, [action["action_id"] for action in result["next_actions"]])

name = "test_close_wires_optimize_before_background_refresh"
case = CloseTimeOptimizeTests(name)
case.setUp()
case.test_close_wires_optimize_before_background_refresh()
print("Current optimize/refresh order passed.")
source = inspect.getsource(case.srv.wf_close_wave_response)
optimize = "_maybe_optimize_index_on_close(root)"
refresh = "_trigger_background_index_refresh_for_paths("
swapped = source.replace(optimize, "__opt_marker__", 1).replace(refresh, optimize, 1)
with patch.object(inspect, "getsource", return_value=swapped.replace("__opt_marker__", refresh, 1)):
    try:
        case.test_close_wires_optimize_before_background_refresh()
    except AssertionError as error:
        print("Reversed source order failed the same guard:", error)
    else:
        raise AssertionError("Reversed order incorrectly passed")

# Exercise the Pause response using the retained prefix in a separate target.
import tempfile

with tempfile.TemporaryDirectory() as directory:
    target = Path(directory)
    wave = target / "docs/waves" / ledger.parent.name
    wave.mkdir(parents=True)
    current_header = (ledger.parent / "wave.md").read_text().split("Completed At:", 1)[0]
    (wave / "wave.md").write_text(current_header.replace("Status: closed", "Status: active", 1))
    (wave / "events.jsonl").write_text("\n".join(ledger.read_text().splitlines()[:45]) + "\n")
    handoff = target / "docs/agents/session-handoff.md"
    handoff.parent.mkdir(parents=True)
    handoff.write_text("# Session Handoff\n\nHold publication pending explicit operator direction.\n")
    pause = server_impl.wf_pause_wave_response(target, "23xo7", mode="create")["data"]
    assert pause["written"] and pause["status_transition"] == {"from": "active", "to": "paused"}
    assert "Status: paused" in (wave / "wave.md").read_text()
    assert "Hold publication" in handoff.read_text()
    print("Disposable Pause", pause["status_transition"], pause["next_action"])
