# -*- coding: utf-8 -*-

try:
    from sqlite3 import dbapi2 as database
except:
    from pysqlite2 import dbapi2 as database

import sys

import xbmc

from resources.lib.tools import control


def addView(content):
    try:
        skin = control.skin
        record = (skin, content, str(control.getCurrentViewId()))
        control.makeFile(control.dataPath)
        dbcon = database.connect(control.viewsFile)
        dbcur = dbcon.cursor()
        dbcur.execute("CREATE TABLE IF NOT EXISTS views (""skin TEXT, ""view_type TEXT, ""view_id TEXT, ""UNIQUE(skin, view_type)"");")
        dbcur.execute("DELETE FROM views WHERE skin = '%s' AND view_type = '%s'" % (record[0], record[1]))
        dbcur.execute("INSERT INTO views Values (?, ?, ?)", record)
        dbcon.commit()

        view_name = control.infoLabel('Container.Viewmode')
        skin_name = control.addon(skin).getAddonInfo('name')
        skin_icon = control.addon(skin).getAddonInfo('icon')

        control.infoDialog(view_name, heading=skin_name, sound=True, icon=skin_icon)
    except:
        return


def set_view(content, view_dict=None):
    """Switch the listing that was just built to its preferred view.

    Kodi loads the listing after the plugin hands it over, so wait until the
    container really shows this folder. Checking the content type alone is not
    enough: the previous screen can have the same type.
    """
    monitor = xbmc.Monitor()
    folder = sys.argv[0] + sys.argv[2]
    for _ in range(0, 100):
        if (control.infoLabel('Container.FolderPath') == folder
                and control.condVisibility('Container.Content(%s)' % content)
                and not control.condVisibility('Container.IsUpdating')):
            view = saved_view(content) or (view_dict or {}).get(control.skin)
            if view:
                control.execute('Container.SetViewMode(%s)' % view)
            return
        if monitor.waitForAbort(0.1):
            return


def saved_view(content):
    """The view the user stored for this content type, if any."""
    try:
        dbcon = database.connect(control.viewsFile)
        try:
            row = dbcon.execute("SELECT view_id FROM views WHERE skin = ? AND view_type = ?",
                                (control.skin, content)).fetchone()
        finally:
            dbcon.close()
        return row[0] if row else None
    except Exception:
        return None
