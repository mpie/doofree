# -*- coding: utf-8 -*-

import sys, xbmcaddon
from urllib.parse import parse_qsl

# update repo
addonInfo = xbmcaddon.Addon().getAddonInfo

params = dict(parse_qsl(sys.argv[2].replace('?', '')))

action = params.get('action')

name = params.get('name')

title = params.get('title')

year = params.get('year')

imdb = params.get('imdb')

tvdb = params.get('tvdb')

season = params.get('season')

episode = params.get('episode')

tvshowtitle = params.get('tvshowtitle')

premiered = params.get('premiered')

url = params.get('url')

show = params.get('show') or ''

image = params.get('image')

meta = params.get('meta')

select = params.get('select')

query = params.get('query')

source = params.get('source')

try:
    skin = params.get('skin')
except:
    skin = 500

# More thai params
content = params.get('content')
catid = params.get('catid')
showid = params.get('showid')
limit = params.get('limit')
channel = params.get('channel')
# End thai params

page = params.get('page')
if page is None:
    page = 0

if action is None:
    from resources.lib.indexers import navigator
    navigator.root()

elif action == 'holger':
    from resources.lib.indexers import navigator
    navigator.holger()

elif action == 'thaiLiveTV':
    from resources.lib.indexers import navigator
    navigator.thai_live_tv()

elif action == 'thaiShows':
    from resources.lib.indexers import navigator
    navigator.thai_shows()

elif action == 'playLiveTV':
    from resources.lib.tools import player
    player.player().playLiveStream(name, url, image)

elif action == 'playThaiLiveTV':
    from resources.lib.tools import player
    player.player().playLiveStream(name, url, image)

elif action == 'listShows':
    from resources.lib.indexers import thai
    thai.thai().list_shows(catid, page)

elif action == 'listEpisodes':
    from resources.lib.indexers import thai
    thai.thai().list_episodes(catid, showid, page, image, name or '')

elif action == 'sourcePage' and int(sys.argv[1]) >= 0:
    # Started from a favourite or a remote app: Kodi then waits, spinner on
    # screen, until this script ends - and it lives as long as the episode.
    # Hand over to a run Kodi does not wait for.
    import xbmc, xbmcgui, xbmcplugin
    xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
    xbmc.executebuiltin('RunPlugin(%s%s)' % (sys.argv[0], sys.argv[2]))

elif action == 'sourcePage':
    from resources.lib.indexers import thai
    thai.thai().source_page(url, name, image, show)

elif action == 'continueWatching':
    from resources.lib.indexers import thai
    thai.thai().continue_watching()

elif action == 'mySeries':
    from resources.lib.indexers import thai
    thai.thai().my_series()

elif action == 'toggleSeries':
    from resources.lib.indexers import thai
    thai.thai().toggle_series(showid, name or '', image or '', catid or '')

elif action == 'setWatched':
    from resources.lib.tools import bookmarks, control
    bookmarks.set_watched(url, select == '1')
    if select == '1':
        bookmarks.clear(url)
    control.refresh()

elif action == 'clearShow':
    from resources.lib.tools import bookmarks, control
    bookmarks.clear_show(url)
    control.refresh()

elif action == 'clearResume':
    from resources.lib.tools import bookmarks, control
    bookmarks.clear(url)
    control.refresh()

elif action == 'clearAllResume':
    from resources.lib.tools import bookmarks, control
    if bookmarks.clear_all():
        control.infoDialog('All resume points cleared')
    control.refresh()
