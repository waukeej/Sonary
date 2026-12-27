from flask import g, request, url_for
from api.permissions import require_profile_access
from auth import queries, security
from database import get_db
from profile_backend.services import update_profile
from api.core import ok, payload, validation
from . import web

FIELDS = ('username','display_name','bio','city','profile_visibility')


def profile(row):
    require_profile_access(row)
    result = {k: row[k] for k in ('user_id', *FIELDS)}
    result['avatar_url'] = (url_for('v1.avatar', user_id=row['user_id'])
                            if row['avatar_filename'] else None)
    return result


@web.route('/users/me', methods=['GET','PATCH'])
def me():
    if request.method == 'PATCH':
        data = payload(FIELDS, ['avatar'])
        errors = update_profile(g.user, data, request.files)
        if errors:
            return validation(errors)
        g.user = queries.find_user(g.user['user_id'])
    return ok(profile(g.user))


@web.get('/users/<int:user_id>')
def user(user_id):
    return ok(profile(queries.find_user(user_id)))


@web.get('/users/<int:user_id>/avatar')
def avatar(user_id):
    from profile_backend.routes import serve_avatar
    row = queries.find_user(user_id)
    require_profile_access(row)
    return serve_avatar(row['avatar_filename'])


@web.get('/security/status')
def security_status():
    with get_db().transaction():
        state = security.security_status(g.user['user_id'])
    return ok(dict(enabled=state['enabled'], primary=state['primary'],
                   methods=[name for name in ('email','totp','telegram') if state[name]],
                   telegram_linked=state['telegram_linked'],
                   telegram_available=state['telegram_available']))
