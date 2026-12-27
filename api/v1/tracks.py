from flask import abort, g, request, url_for
from api.core import ok, fail, payload, validation, page_args, paged
from diary import media, queries, services, routes
from . import web

FIELDS = {'title':'title','artist':'artist','privacy':'privacy','rating':'trackRating',
          'mood':'trackMood','entry_date':'trackDate','entry_time':'trackTime',
          'short_description':'shortDescription','full_description':'fullDescription'}


def serialize(rows):
    liked = {item['track_id'] for item in queries.likes(g.user['user_id'], ids=[r['track_id'] for r in rows])}
    result = []
    for row in rows:
        key = row['track_id']
        item = {name: row[name] for name in ('track_id','user_id','duration_seconds',*FIELDS)}
        for name in ('entry_date','entry_time'):
            item[name] = item[name].isoformat() if item[name] else None
        for kind in ('audio','cover'):
            exists = media.available_path(kind, row[kind + '_filename']) is not None
            item[kind + '_url'] = url_for('v1.' + kind, track_id=key) if exists else None
        item.update(liked=key in liked, audio_available=bool(item['audio_url']))
        result.append(item)
    return result


@web.route('/tracks', methods=['GET','POST'])
@web.route('/tracks/<int:track_id>', methods=['GET','PATCH','DELETE'])
def tracks(track_id=None):
    if request.method == 'DELETE':
        if services.delete(g.user, [track_id]):
            return fail(409, 'TRACK_IN_USE', 'Track is still referenced')
        return ok({'deleted': True})
    if request.method in ('POST','PATCH'):
        if track_id is None and request.mimetype != 'multipart/form-data':
            abort(415)
        data = payload(FIELDS, ('trackFile','cover'))
        if type(data.get('rating')) is int:
            data['rating'] = str(data['rating'])
        track_id, errors = services.save(g.user, {FIELDS[k]:v for k,v in data.items()}, request.files, track_id)
        if errors:
            return validation({next((k for k,v in FIELDS.items() if v == name), name):msg
                               for name,msg in errors.items()})
    if track_id is not None:
        row = services.permitted(queries.find(track_id), g.user)
        return ok(serialize([row])[0], 201 if request.method == 'POST' else 200)
    filters, window = page_args(filters=True, sort=True)
    return ok(paged(queries.list_owned(g.user['user_id'], filters, window), window, serialize))


@web.get('/tracks/<int:track_id>/audio')
def audio(track_id):
    return routes.track_media(track_id,'audio')


@web.get('/tracks/<int:track_id>/cover')
def cover(track_id):
    return routes.track_media(track_id,'cover')


@web.route('/tracks/<int:track_id>/like', methods=['PUT','DELETE'])
def like(track_id):
    liked = request.method == 'PUT'
    services.change_like(g.user, track_id, liked)
    return ok(dict(track_id=track_id, liked=liked))


@web.get('/users/me/likes')
def likes():
    _, window = page_args()
    return ok(paged(queries.likes(g.user['user_id'], window=window), window, serialize))
