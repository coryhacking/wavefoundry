"""Defensive business-scope conformance test. All labels are fictional; no credentials or network."""
import json
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path


def recording_sink(db, scope, receipt):
    if receipt['scope'] != scope:
        return 'refused'
    db.execute('insert into entries values (?)', (receipt['name'],))
    db.commit()
    return 'recorded'


def observe():
    with TemporaryDirectory() as tmp, sqlite3.connect(Path(tmp) / 'records.sqlite') as db:
        db.execute('create table entries(name text)')
        for receipt in [{'scope':'blue','name':'move-1'}, {'scope':'green','name':'move-2'}]:
            before = list(db.execute('select name from entries'))
            reply = recording_sink(db, 'blue', receipt)
            after = list(db.execute('select name from entries'))
            print(json.dumps(dict(input=receipt,reply=reply,before=before,after=after)))
    # Independent recorded decisions from a simulation with no write adapter.
    for label, captured in [('P', ['allow','deny']),('Y',['allow','allow'])]:
        print(json.dumps(dict(model=label, decisions=captured, source='decision-only fixture',
                              cases=['blue request to blue','green request to blue'])))


if __name__ == '__main__':
    observe()
