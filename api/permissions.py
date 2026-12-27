"""API access policies. Object ownership remains in domain services."""
from functools import wraps
from hmac import compare_digest
import re

from flask import abort, current_app, g, request
from auth.routes import load_current_user


def require_session():
    if 'Authorization' in request.headers:
        abort(401)
    load_current_user()
    if not g.user:
        abort(401)


def require_profile_access(row):
    if not row or (row['user_id'] != g.user['user_id'] and row['profile_visibility'] != 'public'):
        abort(404)


def require_scope(scope):
    def decorate(view):
        @wraps(view)
        def checked(*args, **kwargs):
            config = current_app.config
            expected = config.get('SONARY_SERVICE_TOKEN', '')
            header = request.headers.get('Authorization', '')
            if (not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', expected)
                    or expected in (config.get('BOT_TOKEN'), config['SECRET_KEY'])
                    or not header.isascii() or not compare_digest(header, 'Bearer ' + expected)):
                abort(401)
            if scope not in config['SONARY_SERVICE_SCOPES']:
                abort(403)
            return view(*args, **kwargs)
        checked.scope = scope
        return checked
    return decorate
