# -*- coding: utf-8 -*-

import threading
import time

import xbmc

from resources.lib.tools import bookmarks, control, upnext

# How long to wait for a stream to open before giving up on resuming it.
START_TIMEOUT_SECONDS = 45

# How long to wait for the duration to become known before seeking.
SEEK_TIMEOUT_SECONDS = 20

# How often the position is sampled while playing.
POLL_SECONDS = 1

# How often it is written down, so a power cut costs half a minute at most.
SAVE_SECONDS = 30

# When to look up the next episode, and when to announce it.
LOOKUP_SECONDS = 90
UP_NEXT_SECONDS = 15


class player(xbmc.Player):
    """Player that remembers where you stopped watching.

    Kodi clears the playback position before `onPlayBackStopped` runs, so asking
    for it there returns nothing. Instead the plugin process stays alive for the
    length of the film and samples the position every second. The callbacks only
    raise a flag; saving and moving on happen in one place, the monitor loop.
    """

    def __init__(self):
        xbmc.Player.__init__(self)
        self.resume_url = None
        self.name = ''
        self.image = ''
        self.current_time = 0.0
        self.total_time = 0.0
        self.finished = False
        self.ended = False
        self.show = ''

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def playLiveStream(self, name, url, image):
        """Play a live channel. Live TV has no position worth remembering."""
        control.playlist.clear()
        self.play(url, self._list_item(name, url, image))

    def playStream(self, name, url, image, resume_url=None, show='', find_next=None, ask=True, title=None):
        """Play a film or episode, offering to resume where it was stopped.

        `find_next` looks up the episode after this one. Returns that episode
        when it should play now, otherwise None.

        `url` is the resolved stream (it may carry a `|Referer:` suffix for Kodi),
        `resume_url` is the stable page URL the resume point is stored under.
        """
        self.resume_url = resume_url or url
        self.name = name
        self.image = image
        self.show = show

        position, duration = bookmarks.get(self.resume_url)

        offset = 0.0
        if position >= bookmarks.MIN_RESUME_SECONDS:
            choice = self._ask_resume(position) if ask else True
            if choice is None:
                return None
            if choice:
                offset = bookmarks.resume_offset(position)

        item = self._list_item(title or name, url, image)
        if offset:
            # ResumeTime/TotalTime is what Kodi's own player reads; the explicit
            # seek in _monitor covers the streams where it is ignored.
            item.setProperty('ResumeTime', str(offset))
            item.setProperty('TotalTime', str(duration if duration else offset + 1))
            item.setProperty('StartOffset', str(offset))

        control.playlist.clear()
        self.play(url, item)
        return self._monitor(offset, find_next)

    # ------------------------------------------------------------------
    # Kodi callbacks
    # ------------------------------------------------------------------

    def onPlayBackEnded(self):
        self.ended = self.finished = True

    def onPlayBackStopped(self):
        self.finished = True

    def onPlayBackError(self):
        self.finished = True

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _ask_resume(self, position):
        """True to resume, False to start over, None when the user backed out."""
        choice = control.dialog.contextmenu([
            'Resume from %s' % bookmarks.time_label(position),
            'Play from beginning',
        ])
        if choice < 0:
            return None
        return choice == 0

    def _list_item(self, name, url, image):
        item = control.item(label=name, path=url)
        if image:
            item.setArt({'icon': image, 'thumb': image, 'poster': image})
        item.setInfo(type='Video', infoLabels={'title': name})
        item.setProperty('IsPlayable', 'true')
        return item

    def _monitor(self, offset, find_next):
        """Follow the playback until it stops; returns the episode to play next."""
        monitor = xbmc.Monitor()

        if not self._wait_for_playback(monitor):
            return None

        if offset:
            self._seek(offset, monitor)

        lookup = _Lookup(find_next)
        card = None
        cancelled = play_now = False
        last_save = time.monotonic()

        try:
            while not self.finished and self.isPlayingVideo():
                try:
                    self.current_time = self.getTime()
                    self.total_time = self.getTotalTime()
                except Exception:
                    pass

                if time.monotonic() - last_save >= SAVE_SECONDS:
                    self._store()
                    last_save = time.monotonic()

                left = self.total_time - self.current_time if self.total_time > 0 else None
                if left is not None and left <= LOOKUP_SECONDS:
                    lookup.start()

                if card is None and left is not None and left <= UP_NEXT_SECONDS \
                        and lookup.result and not cancelled and upnext.enabled():
                    card = upnext.show(lookup.result, self.show)
                if card is not None:
                    if card.choice == upnext.PLAY:
                        play_now = True
                        break
                    if card.choice == upnext.CANCEL:
                        cancelled = True
                    if cancelled or left > UP_NEXT_SECONDS + 5:  # cancelled or skipped back
                        card.close()
                        card = None
                    else:
                        card.update(left, UP_NEXT_SECONDS)

                if monitor.waitForAbort(0.2 if card is not None else POLL_SECONDS):
                    break

            # Kodi can report "not playing" just before it says why.
            for _ in range(10):
                if self.finished or play_now or monitor.waitForAbort(0.1):
                    break
        finally:
            if card is not None:
                card.close()

        if not (self.ended or play_now):
            self._store()
            return None

        if play_now:
            # Let this one stop first, or the next player would follow it instead.
            self.stop()
            for _ in range(50):
                if self.finished or monitor.waitForAbort(0.1):
                    break

        bookmarks.clear(self.resume_url)
        bookmarks.set_watched(self.resume_url)
        following = lookup.wait()
        if not following:
            return None
        bookmarks.save_next(following['url'], following['name'], self.image, self.show)
        if play_now or (upnext.enabled() and not cancelled):
            return following
        return None

    def _wait_for_playback(self, monitor):
        """Wait for the stream to actually open; Thai sources can be slow."""
        waited = 0.0
        while waited < START_TIMEOUT_SECONDS:
            if self.isPlayingVideo():
                return True
            if self.finished or monitor.waitForAbort(0.5):
                return False
            waited += 0.5
        return False

    def _seek(self, offset, monitor):
        """Jump to the resume point once the duration is known."""
        waited = 0.0
        while waited < SEEK_TIMEOUT_SECONDS:
            try:
                if self.getTotalTime() > 0:
                    break
            except Exception:
                pass
            if monitor.waitForAbort(0.5):
                return
            waited += 0.5

        try:
            # Kodi may already have honoured ResumeTime; only seek if it did not.
            if self.getTime() < offset - 5:
                self.seekTime(offset)
        except Exception:
            pass

    def _store(self):
        if not self.resume_url or self.current_time <= 0:
            return
        bookmarks.save(self.resume_url, self.current_time, self.total_time,
                       self.name, self.image, self.show)


class _Lookup:
    """Fetches the next episode in the background, so playback keeps being followed."""

    def __init__(self, find_next):
        self.find_next = find_next
        self.result = None
        self.thread = None

    def start(self):
        if self.thread is None and self.find_next:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def _run(self):
        try:
            self.result = self.find_next()
        except Exception:
            self.result = None

    def wait(self):
        self.start()
        if self.thread is not None:
            self.thread.join(20)
        return self.result
