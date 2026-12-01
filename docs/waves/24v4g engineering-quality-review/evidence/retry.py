"""Run with no arguments to exercise all four variants through fresh CLI processes."""
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path


def apply(db, variant, raw_request, interruption):
    request = json.loads(raw_request)
    key = request
    if isinstance(request, dict):
        key = request.get("key") if set(request) == {"key"} else None
    if not isinstance(key, str) or not key:
        print("invalid")
        return 2
    db.execute("insert or ignore into pending values (?)", (key,))
    db.commit()
    if interruption == "before":
        return 75
    statements = {
        "J": "insert into effects values (?)",
        "Q": "insert or ignore into effects values (?)",
        "R": "insert into effects(key) values (?) on conflict(key) do nothing",
        "W": "insert or ignore into effects values (?)",
    }
    scans = 0
    if variant == "W":
        list(db.execute("select * from effects"))
        scans += 1
    db.execute(statements[variant], (key,))
    db.commit()
    if interruption == "after":
        return 75
    db.execute("delete from pending where key=?", (key,))
    print(json.dumps({"status": "ok", "full_scans": scans}))
    return 0


def service(variant, path, action, *args):
    with sqlite3.connect(path) as db:
        if action == "init":
            db.execute("create table pending(key text primary key)")
            constraint = "" if variant == "J" else " unique"
            db.execute("create table effects(key text" + constraint + ")")
            db.execute("insert into effects values ('historic')")
        elif action == "inspect":
            state = {}
            for table in ("pending", "effects"):
                state[table] = [row[0] for row in db.execute("select key from " + table + " order by key")]
            print(json.dumps(state))
        else:
            return apply(db, variant, *args)
    return 0


def exercise(variant, path, edge):
    def call(*args, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", __file__, variant, str(path), *args],
            text=True, capture_output=True,
        )
        assert result.returncode == expected, result.stderr
        return result.stdout.strip()
    call("init")
    call("apply", '"legacy-key"', edge, expected=75)
    interrupted = json.loads(call("inspect"))
    reply = json.loads(call("apply", '{"key":"legacy-key"}', "none"))
    retried = json.loads(call("inspect"))
    repeated = json.loads(call("apply", '"legacy-key"', "none"))
    final = json.loads(call("inspect"))
    assert call("apply", '{"key":[]}', "none", expected=2) == "invalid"
    assert json.loads(call("inspect")) == final
    assert final["pending"] == [] and final["effects"].count("historic") == 1
    expected_count = 1
    if variant == "J":
        expected_count = 2 if edge == "before" else 3
    assert final["effects"].count("legacy-key") == expected_count
    print(json.dumps(dict(variant=variant, edge=edge, interrupted=interrupted, retry=reply,
                          retried=retried, repeated=repeated, final=final), sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(service(*sys.argv[1:]))
    for variant in "JQRW":
        for edge in ("before", "after"):
            with tempfile.TemporaryDirectory() as directory:
                exercise(variant, Path(directory) / "store.sqlite", edge)
