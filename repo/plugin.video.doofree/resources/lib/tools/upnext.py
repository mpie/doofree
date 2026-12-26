# -*- coding: utf-8 -*-

"""The "Up next" card in the corner during the last seconds of an episode."""

import xbmcaddon
import xbmcgui

PLAY, CANCEL = 'play', 'cancel'

BUTTON_PLAY, BUTTON_CANCEL, BAR = 201, 202, 301
BAR_WIDTH = 672
ACTIONS_BACK = (9, 10, 92)


def enabled():
    return xbmcaddon.Addon().getSetting('autoplay.next') != 'false'


class Card(xbmcgui.WindowXMLDialog):
    choice = None

    def onClick(self, control_id):
        if control_id in (BUTTON_PLAY, BUTTON_CANCEL):
            self.choice = PLAY if control_id == BUTTON_PLAY else CANCEL

    def onAction(self, action):
        if action.getId() in ACTIONS_BACK:
            self.choice = CANCEL

    def update(self, left, total):
        left = max(0.0, left)
        try:
            self.setProperty('seconds', str(int(left + 0.99)))
            self.getControl(BAR).setWidth(max(1, int(BAR_WIDTH * min(1.0, left / total))))
        except Exception:
            pass  # the window is still opening


def show(episode, show_name):
    card = Card('doofree-upnext.xml', xbmcaddon.Addon().getAddonInfo('path'), 'default', '1080i')
    card.setProperty('show', show_name or 'DooFree')
    card.setProperty('episode', episode.get('title') or episode['name'])
    card.setProperty('image', episode.get('image') or '')
    card.show()
    return card
