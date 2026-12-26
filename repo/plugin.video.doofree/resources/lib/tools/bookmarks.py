# -*- coding: utf-8 -*-

"""Resume points for DooFree.

Kodi only remembers playback positions for items in its own library, so a plugin
has to keep them itself. Positions live in a small SQLite database in the
addon's profile folder.

Items are keyed by a hash of the *page* URL of the episode or movie, never the
resolved video URL: the resolved URL carries a session token and changes between
plays, the page URL stays the same, so it is the only thing that still matches
when you come back a week later.
"""

import hashlib
import re
import time

try:
    from sqlite3 import dbapi2 as database
except ImportError:
    from pysqlite2 import dbapi2 as database

from resources.lib.tools import control

# Stopping earlier than this counts as "never really started" - no resume point.
MIN_RESUME_SECONDS = 30

# Watched this far into a file counts as finished: the resume point is dropped so
# the next play starts from the beginning instead of the closing credits.
WATCHED_FRACTION = 0.92

# Resume slightly before where you stopped, so you get some context back.
REWIND_SECONDS = 10


def connect():
    """Open the bookmark database, creating it on first use.

    `control.dataPath` is a `special://` path, which sqlite3 cannot open, so it
    is translated to a real filesystem path first.
    """
    control.makeFile(control.dataPath)
    conn = database.connect(control.transPath(control.bookmarksFile), timeout=10)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS bookmark ("
        "id TEXT PRIMARY KEY, position REAL, duration REAL, "
        "name TEXT, image TEXT, updated INTEGER)"
    )
    # Added in 5.5.0: what "Continue watching" needs to reopen an episode.
    known = {row[1] for row in conn.execute("PRAGMA table_info(bookmark)")}
    for column in ('url', 'show'):
        if column not in known:
            conn.execute("ALTER TABLE bookmark ADD COLUMN %s TEXT" % column)
    conn.execute("CREATE TABLE IF NOT EXISTS watched (id TEXT PRIMARY KEY, updated INTEGER)")
    return conn


def item_id(url):
    """Stable key for a playable item, or None when there is no usable URL."""
    if not url:
        return None
    if not isinstance(url, bytes):
        url = url.encode('utf-8')
    return hashlib.md5(url).hexdigest()


def get(url):
    """Return (position, duration) in seconds; (0, 0) when there is no resume point."""
    key = item_id(url)
    if key is None:
        return 0.0, 0.0

    try:
        conn = connect()
        row = conn.execute(
            "SELECT position, duration FROM bookmark WHERE id = ?", (key,)
        ).fetchone()
        conn.close()
    except Exception:
        return 0.0, 0.0

    if not row:
        return 0.0, 0.0
    return float(row[0] or 0), float(row[1] or 0)


def show_id(url):
    """The show an episode page belongs to: /player-<show>-<episode>."""
    match = re.search(r'player-(\d+)-', url or '')
    return match.group(1) if match else url


def continue_watching(limit=50):
    """Where to pick up again: the latest episode per show, newest first."""
    try:
        conn = connect()
        rows = conn.execute(
            "SELECT url, show, name, image, position, duration FROM bookmark "
            "WHERE url IS NOT NULL ORDER BY updated DESC, rowid DESC"
        ).fetchall()
        conn.close()
    except Exception:
        return []

    seen, items = set(), []
    for url, show, name, image, position, duration in rows:
        key = show_id(url)
        if key in seen:
            continue
        seen.add(key)
        items.append({'url': url, 'show': show or '', 'name': name or '', 'image': image or '',
                      'position': float(position or 0), 'duration': float(duration or 0)})
    return items[:limit]


def save_next(url, name='', image='', show=''):
    """Queue an episode that was not started yet, so the show stays in the list."""
    if get(url)[0] <= 0:
        _write(url, 0.0, 0.0, name, image, show)


def save(url, position, duration, name='', image='', show=''):
    """Store a resume point, or drop it when the item is (nearly) finished."""
    key = item_id(url)
    if key is None:
        return

    position = float(position or 0)
    duration = float(duration or 0)

    if position < MIN_RESUME_SECONDS:
        # Barely started: no resume point, but a queued episode stays queued.
        return
    if duration > 0 and position >= duration * WATCHED_FRACTION:
        clear(url)
        set_watched(url)
        return

    _write(url, position, duration, name, image, show)


def _write(url, position, duration, name, image, show):
    try:
        conn = connect()
        conn.execute(
            "REPLACE INTO bookmark (id, position, duration, name, image, updated, url, show) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (item_id(url), position, duration, name, image, int(time.time()), url, show),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def set_watched(url, watched=True):
    try:
        conn = connect()
        if watched:
            conn.execute("REPLACE INTO watched (id, updated) VALUES (?, ?)", (item_id(url), int(time.time())))
        else:
            conn.execute("DELETE FROM watched WHERE id = ?", (item_id(url),))
        conn.commit()
        conn.close()
    except Exception:
        pass


def is_watched(url):
    try:
        conn = connect()
        row = conn.execute("SELECT 1 FROM watched WHERE id = ?", (item_id(url),)).fetchone()
        conn.close()
        return row is not None
    except Exception:
        return False


def clear(url):
    """Forget the resume point for one item."""
    key = item_id(url)
    if key is None:
        return
    try:
        conn = connect()
        conn.execute("DELETE FROM bookmark WHERE id = ?", (key,))
        conn.commit()
        conn.close()
    except Exception:
        pass


def clear_show(url):
    """Forget every resume point of the show this episode belongs to."""
    try:
        conn = connect()
        rows = conn.execute("SELECT id, url FROM bookmark WHERE url IS NOT NULL").fetchall()
        conn.executemany("DELETE FROM bookmark WHERE id = ?",
                         [(key,) for key, other in rows if show_id(other) == show_id(url)])
        conn.commit()
        conn.close()
    except Exception:
        pass


def clear_all():
    """Forget every resume point."""
    try:
        conn = connect()
        conn.execute("DELETE FROM bookmark")
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False


def resume_offset(position):
    """Where playback should actually start when resuming."""
    return max(0.0, float(position) - REWIND_SECONDS)


def time_label(seconds):
    """Format seconds as H:MM:SS, or M:SS when under an hour."""
    seconds = int(float(seconds or 0))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return '%d:%02d:%02d' % (hours, minutes, secs)
    return '%d:%02d' % (minutes, secs)
