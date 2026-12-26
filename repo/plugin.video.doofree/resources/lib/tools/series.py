# -*- coding: utf-8 -*-

"""My series: the shows a viewer follows, and whether there is a new episode."""

import time

from resources.lib.tools import bookmarks

# How long the answer to "is there a new episode?" is trusted.
CHECK_SECONDS = 1800

FIELDS = ('showid', 'title', 'image', 'catid', 'seen_url', 'latest_url', 'latest_name', 'checked')


def _run(sql, args=()):
    conn = bookmarks.connect()
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS series ("
            "showid TEXT PRIMARY KEY, title TEXT, image TEXT, catid TEXT, seen_url TEXT, "
            "latest_url TEXT, latest_name TEXT, checked INTEGER DEFAULT 0, added INTEGER)"
        )
        rows = conn.execute(sql, args).fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


def all_series():
    """Every followed show, the most recently added first."""
    try:
        rows = _run("SELECT %s FROM series ORDER BY added DESC" % ', '.join(FIELDS))
    except Exception:
        return []
    return [dict(zip(FIELDS, row)) for row in rows]


def follows(showid):
    return any(show['showid'] == str(showid) for show in all_series())


def toggle(showid, title, image, catid):
    """Follow or unfollow a show; returns True when it is followed now."""
    if follows(showid):
        _run("DELETE FROM series WHERE showid = ?", (str(showid),))
        return False
    _run("INSERT INTO series (showid, title, image, catid, added) VALUES (?, ?, ?, ?, ?)",
         (str(showid), title or '', image or '', catid or '', int(time.time())))
    return True


def store_latest(showid, url, name, seen=False):
    """Remember the newest episode; `seen` when the viewer is looking at the list."""
    try:
        _run("UPDATE series SET latest_url = ?, latest_name = ?, checked = ? WHERE showid = ?",
             (url, name, int(time.time()), str(showid)))
        # The first check after following a show is the starting point, not news.
        _run("UPDATE series SET seen_url = ? WHERE showid = ? AND (? OR seen_url IS NULL)",
             (url, str(showid), 1 if seen else 0))
    except Exception:
        pass


def needs_check(show):
    return time.time() - (show['checked'] or 0) > CHECK_SECONDS


def has_new(show):
    return bool(show['latest_url'] and show['seen_url'] and show['latest_url'] != show['seen_url'])
