from flask import abort, g, request, url_for
from api.core import ok, validation, payload, paged, page_args
from playlists import queries, services, routes
from . import web
from .tracks import serialize as track_list

FIELDS = {'title':'playlistTitle', 'description':'playlistDescription',
          'privacy':'privacy','track_ids':'track_ids'}


def summary(row):
    result = {k:row[k] for k in ('playlist_id','user_id','title','description','privacy','system_key')}
    result['cover_url'] = (url_for('v1.playlist_cover', playlist_id=row['playlist_id'])
                           if row['cover_filename'] else None)
    return result


@web.route('/playlists', methods=['GET','POST'])
@web.route('/playlists/<int:playlist_id>', methods=['GET','PATCH','DELETE'])
def playlists(playlist_id=None):
    uid = g.user['user_id']
    if request.method == 'DELETE':
        services.delete(g.user, [playlist_id])
        return ok({'deleted':True})
    if request.method in ('POST','PATCH'):
        data = payload(FIELDS, ['playlistCover'])
        playlist_id, errors = services.save(g.user, {FIELDS[k]:v for k,v in data.items()}, request.files, playlist_id)
        if errors:
            return validation({next((k for k,v in FIELDS.items() if v == name), name):msg
                               for name,msg in errors.items()})
    if playlist_id is None:
        filters, window = page_args(filters=True)
        return ok(paged(queries.list_owned(uid, filters, window), window,
                        lambda rows: [summary(r) for r in rows]))
    _, window = page_args() if request.method in ('GET','HEAD') else ({},(21,0))
    item = summary(services.permitted(queries.find(playlist_id), g.user))
    item['tracks'] = paged(queries.tracks(playlist_id, uid, window), window, track_list)
    return ok(item, 201 if request.method == 'POST' else 200)


@web.get('/playlists/<int:playlist_id>/cover')
def playlist_cover(playlist_id):
    return routes.cover(playlist_id)


@web.post('/playlists/<int:playlist_id>/tracks')
def add_tracks(playlist_id):
    try:
        ids = services.ids(payload(['track_ids'], json_only=True), 'track_ids')
    except ValueError:
        abort(422)
    errors = services.add_tracks(g.user, [playlist_id], ids)
    if errors:
        abort(404)
    return ok({'track_ids':ids})


@web.delete('/playlists/<int:playlist_id>/tracks/<int:track_id>')
def remove_track(playlist_id, track_id):
    services.remove_tracks(g.user, playlist_id, [track_id])
    return ok({'track_ids':[track_id]})
