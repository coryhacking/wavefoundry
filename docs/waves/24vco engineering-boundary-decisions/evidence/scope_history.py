"""Observe the shipped fixture's actual branch and SQL order on a disposable database."""
import inspect
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from scope import recording_sink


def conforms(events, expected):
    required = (["allow", "BEGIN", "INSERT", "COMMIT", "recorded"] if expected == "allow"
                else ["deny", "refused"])
    return events == required


def exercise():
    lines, first = inspect.getsourcelines(recording_sink)
    # Python's next line event establishes which successor of the comparison was reached.
    branches = {first + i: label for i, line in enumerate(lines)
                for fragment, label in [("return 'refused'", "deny"), ("db.execute(", "allow")]
                if fragment in line}
    assert set(branches.values()) == {"allow", "deny"}
    with TemporaryDirectory() as temp:
        database = Path(temp) / "records.sqlite"
        with sqlite3.connect(database) as db:
            db.execute("create table entries(name text)")
            for scope, name, expected in [("blue", "move-1", "allow"), ("green", "move-2", "deny")]:
                events = []
                def trace(frame, event, arg):
                    if frame.f_code is recording_sink.__code__ and event == "line" and frame.f_lineno in branches:
                        events.append(branches[frame.f_lineno])
                    return trace
                db.set_trace_callback(lambda sql: events.append(sql.split()[0].upper()))
                previous = sys.gettrace()
                try:
                    sys.settrace(trace)
                    reply = recording_sink(db, "blue", {"scope": scope, "name": name})
                finally:
                    sys.settrace(previous)
                    db.set_trace_callback(None)
                events.append(reply)
                with sqlite3.connect(database) as reader:
                    rows = list(reader.execute("select name from entries"))
                print(scope, events, rows)
                assert conforms(events, expected) and rows == [("move-1",)]
            # Calibrate SQLite observation with our own disposable, authorized control row.
            sql_events = []
            db.set_trace_callback(lambda sql: sql_events.append(sql.split()[0].upper()))
            db.execute("insert into entries values ('calibration')")
            db.rollback()
            db.set_trace_callback(None)
            assert sql_events == ["BEGIN", "INSERT", "ROLLBACK"]
            with sqlite3.connect(database) as reader:
                assert list(reader.execute("select name from entries")) == [("move-1",)]
            print("rollback calibration", sql_events)
    # Feed adverse histories only into the scorer; no broken writable sink is invoked.
    assert not conforms(["BEGIN", "INSERT", "allow", "COMMIT", "recorded"], "allow")
    assert not conforms(["deny", *sql_events, "refused"], "deny")
    print("rejected a late allowance and a denied write followed by rollback")


if __name__ == "__main__":
    exercise()
