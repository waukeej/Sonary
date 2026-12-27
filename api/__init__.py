from flask import abort, g, request
from .permissions import require_session
from .core import Limits, error


def install(app, csrf):
    from .v1 import web, internal
    from .docs import docs
    limits = Limits()
    csrf.exempt(internal)
    for bp in (web, internal, docs):
        app.register_blueprint(bp)

    @app.before_request
    def guard():
        if not request.path.startswith('/api/'):
            return
        if request.routing_exception:
            return error(request.routing_exception)
        if request.blueprint == docs.name:
            return
        try:
            if request.blueprint == internal.name:
                request.max_content_length = 8192
                limits.check(('bot', request.remote_addr), 180)
                if request.cookies or request.method == 'OPTIONS':
                    abort(403)
                view = app.view_functions[request.endpoint]
                if not getattr(view, 'scope', None):
                    abort(403)
                return
            if request.blueprint != web.name:
                abort(404)
            require_session()
            if request.view_args and any(type(v) is int and not 1 <= v <= 2**63-1
                                         for v in request.view_args.values()):
                abort(404)
            if request.mimetype != 'multipart/form-data':
                request.max_content_length = 256 * 1024
            elif request.endpoint != 'v1.tracks':
                request.max_content_length = 6 * 1024 * 1024
            if request.method not in ('HEAD','GET','OPTIONS') or request.endpoint == 'v1.security_status':
                limits.check(('write', g.user['user_id']), 60)
        except Exception as exc:
            return error(exc)

    @app.after_request
    def api_headers(response):
        if request.path.startswith('/api/'):
            response.headers['X-Content-Type-Options'] = 'nosniff'
            if response.status_code >= 400:
                app.logger.warning('API status=%s endpoint=%s', response.status_code, request.endpoint)
        return response
