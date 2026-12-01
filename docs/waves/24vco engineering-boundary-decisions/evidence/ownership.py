"""A deterministic interleaving of two clients holding an earlier view of a one-seat event."""
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path


def run(mode, folder):
    path = folder / (mode + '.sqlite')
    with sqlite3.connect(path) as db:
        db.executescript("""
            create table board(label text, holder text);
            insert into board values ('Draft', null);
            create table grants(slot integer primary key, client text);
        """)
    left = sqlite3.connect(path)
    right = sqlite3.connect(path)
    # The clients obtained their render models before either submitted its changes.
    old_left = left.execute("select label, holder from board").fetchone()
    old_right = right.execute("select label, holder from board").fetchone()
    left.execute("update board set label='Doors open'")
    left.commit()
    winners = []
    for client, conn, snapshot in [('Ada', right, old_right), ('Lin', left, old_left)]:
        if mode == "M":
            conn.execute("update board set label=?, holder=?", (snapshot[0], client))
            won = snapshot[1] is None
        elif mode == "P":
            won = conn.execute("update board set holder=? where holder is null", (client,)).rowcount == 1
        else:
            won = conn.execute("insert or ignore into grants values (1,?)", (client,)).rowcount == 1
        conn.commit()
        if won:
            winners.append(client)
    label, holder = right.execute("select label, holder from board").fetchone()
    if mode == 'S':
        holder = right.execute('select client from grants where slot=1').fetchone()[0]
    left.close()
    right.close()
    return dict(shape=mode, label=label, replies=winners, durable_holder=holder)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        for shape in 'MPS':
            print(run(shape, Path(folder)))
