"""Penyimpanan data polling (SQLite), agar polling tidak hilang saat bot restart."""
import json
import sqlite3

db = sqlite3.connect("polling.db")
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS polls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER, channel_id INTEGER, message_id INTEGER, creator_id INTEGER,
    title TEXT, options TEXT,
    ends_at INTEGER, multi INTEGER, comments INTEGER,
    closed INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS votes (
    poll_id INTEGER, user_id INTEGER, option INTEGER, comment TEXT,
    PRIMARY KEY (poll_id, user_id, option)
);
""")


def create_poll(guild_id, channel_id, creator_id, title, options, ends_at, multi, comments):
    with db:
        cur = db.execute(
            "INSERT INTO polls (guild_id, channel_id, creator_id, title, options, ends_at, multi, comments)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (guild_id, channel_id, creator_id, title, json.dumps(options), ends_at, int(multi), int(comments)),
        )
    return cur.lastrowid


def set_message(poll_id, message_id):
    with db:
        db.execute("UPDATE polls SET message_id=? WHERE id=?", (message_id, poll_id))


def delete_poll(poll_id):
    with db:
        db.execute("DELETE FROM polls WHERE id=?", (poll_id,))


def get_poll(poll_id):
    row = db.execute("SELECT * FROM polls WHERE id=?", (poll_id,)).fetchone()
    if row is None:
        return None
    poll = dict(row)
    poll["options"] = json.loads(poll["options"])
    return poll


def all_poll_ids():
    return [r["id"] for r in db.execute("SELECT id FROM polls WHERE message_id IS NOT NULL")]


def expired_poll_ids(now):
    rows = db.execute("SELECT id FROM polls WHERE closed=0 AND message_id IS NOT NULL AND ends_at<=?", (now,))
    return [r["id"] for r in rows]


def close_poll(poll_id):
    with db:
        db.execute("UPDATE polls SET closed=1, ends_at=MIN(ends_at, CAST(strftime('%s','now') AS INTEGER)) WHERE id=?",
                (poll_id,))


def toggle_vote(poll_id, user_id, option, multi):
    """Klik pertama = memilih, klik lagi = batal. Mengembalikan True jika jadi memilih."""
    key = (poll_id, user_id, option)
    with db:
        if db.execute("SELECT 1 FROM votes WHERE poll_id=? AND user_id=? AND option=?", key).fetchone():
            db.execute("DELETE FROM votes WHERE poll_id=? AND user_id=? AND option=?", key)
            return False
        if not multi:  # pilihan tunggal: hapus pilihan lama
            db.execute("DELETE FROM votes WHERE poll_id=? AND user_id=?", (poll_id, user_id))
        db.execute("INSERT INTO votes (poll_id, user_id, option) VALUES (?,?,?)", key)
    return True


def counts(poll_id, total_options):
    result = [0] * total_options
    for r in db.execute("SELECT option, COUNT(*) n FROM votes WHERE poll_id=? GROUP BY option", (poll_id,)):
        result[r["option"]] = r["n"]
    return result


def voter_count(poll_id):
    return db.execute("SELECT COUNT(DISTINCT user_id) n FROM votes WHERE poll_id=?", (poll_id,)).fetchone()["n"]


def user_options(poll_id, user_id):
    rows = db.execute("SELECT option FROM votes WHERE poll_id=? AND user_id=? ORDER BY option", (poll_id, user_id))
    return [r["option"] for r in rows]


def set_comment(poll_id, user_id, option, text):
    with db:
        db.execute("UPDATE votes SET comment=? WHERE poll_id=? AND user_id=? AND option=?",
                (text, poll_id, user_id, option))


def get_comments(poll_id):
    return db.execute("SELECT user_id, option, comment FROM votes WHERE poll_id=? AND comment IS NOT NULL"
                    " ORDER BY option", (poll_id,)).fetchall()
