# -*- coding: utf-8 -*-

"""Opens DooFree when Kodi starts, for boxes that are used for nothing else."""

import xbmc
import xbmcaddon
import xbmcgui


def main():
    monitor, home = xbmc.Monitor(), xbmcgui.Window(10000)
    # Kodi also starts this after an update; only the first run of a session counts.
    if home.getProperty('doofree.started'):
        return
    home.setProperty('doofree.started', '1')
    if xbmcaddon.Addon().getSetting('start.open') != 'true':
        return
    for _ in range(60):
        if xbmc.getCondVisibility('Window.IsActive(home)'):
            break
        if monitor.waitForAbort(0.5):
            return
    if monitor.waitForAbort(1) or xbmc.getCondVisibility('Player.HasMedia'):
        return
    if xbmc.getCondVisibility('Window.IsActive(home)'):
        xbmc.executebuiltin('ActivateWindow(Videos,plugin://plugin.video.doofree/,return)')


main()
