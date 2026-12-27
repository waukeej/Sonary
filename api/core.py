from collections import OrderedDict, deque
from datetime import date
from threading import Lock
from time import monotonic

from flask import abort, current_app, g, jsonify, request
from werkzeug.exceptions import HTTPException
from flask_wtf.csrf import CSRFError
from psycopg.errors import UniqueViolation, ForeignKeyViolation

from diary import queries, services


def ok(data, status=200):
    return jsonify(success=True, data=data), status


def fail(status, code, message, **extra):
    return jsonify(success=False, error=dict(code=code, message=message, **extra)), status


def validation(fields):
    if 'username' in fields and 'занят' in fields['username']:
        return fail(409, 'USERNAME_TAKEN', 'Username already taken')
    return fail(422, 'VALIDATION_ERROR', 'Invalid fields', fields=fields)


def error(exc):
    if isinstance(exc, CSRFError):
        return fail(400, 'CSRF_FAILED', 'Missing or invalid CSRF token')
    if isinstance(exc, (UniqueViolation, ForeignKeyViolation)):
        return fail(409, 'CONFLICT', 'Resource conflict')
    if isinstance(exc, HTTPException) and exc.code and exc.code < 500:
        response, status = fail(exc.code, exc.name.upper().replace(' ', '_'), exc.name)
        for key, value in exc.get_headers():
            if key.lower() in ('allow', 'content-range', 'retry-after'):
                response.headers[key] = value
        if status == 429:
            response.headers.setdefault('Retry-After', '60')
        return response, status
    current_app.logger.error('API failure endpoint=%s type=%s', request.endpoint, type(exc).__name__)
    return fail(500, 'INTERNAL_ERROR', 'Internal server error')


class Limits:
    """Bounded per-worker rolling limits. Keys never contain credentials."""
    def __init__(self):
        self.lock = Lock()
        self.windows = OrderedDict()

    def check(self, key, limit):
        with self.lock:
            now = monotonic()
            window = self.windows.setdefault(key, deque())
            self.windows.move_to_end(key)
            if len(self.windows) > 4096:
                self.windows.popitem(last=False)
            while window and window[0] <= now - 60:
                window.popleft()
            if len(window) >= limit:
                abort(429)
            window.append(now)


def payload(names, files=(), *, json_only=False):
    if request.is_json:
        data = request.get_json()
    elif not json_only and request.mimetype == 'multipart/form-data':
        data = request.form.to_dict()
        data.pop('csrf_token', None)
        if 'track_ids' in data:
            data['track_ids'] = request.form.getlist('track_ids')
        if any(len(request.form.getlist(k)) != 1 for k in request.form if k != 'track_ids'):
            abort(400)
    else:
        abort(415)
    if not isinstance(data, dict):
        abort(400)
    if (set(data) - set(names) or set(request.files) - set(files)
            or any(len(request.files.getlist(k)) != 1 for k in request.files)
            or not (data or request.files)):
        abort(422)
    for value in data.values():
        if isinstance(value, str):
            try:
                value.encode('utf-8')
            except UnicodeEncodeError:
                abort(422)
    return data


def page_args(*, filters=False, sort=False):
    args = request.args
    allowed = {'page', 'page_size'}
    if filters:
        allowed.update(('mood', 'date_from', 'date_to'))
    if sort:
        allowed.add('sort')
    if set(args) - allowed or any(len(args.getlist(k)) > 1 for k in args):
        abort(400)
    try:
        page = int(args.get('page', 1))
        size = int(args.get('page_size', 20))
        if not (1 <= size <= 100 and 1 <= page <= 1000000):
            abort(422)
        f = {k: date.fromisoformat(args[k]) for k in ('date_from','date_to') if k in args}
    except ValueError:
        abort(422)
    if f.get('date_from', date.min) > f.get('date_to', date.max):
        abort(422)
    if args.get('sort','') not in queries.SORTS or args.get('mood','') not in services.MOODS:
        abort(422)
    f.update({k: args[k] for k in ('sort','mood') if k in args})
    return f, (size + 1, (page - 1) * size)


def paged(rows, window, serialize):
    limit, offset = window
    return dict(items=serialize(rows[:limit-1]), page=1+offset//(limit-1),
                page_size=limit-1, has_more=len(rows) == limit)
