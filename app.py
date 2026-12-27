from flask import Flask, g, render_template, request, jsonify
from config import load_config
from database import close_db
from flask_wtf.csrf import CSRFProtect, CSRFError
from auth.routes import bp as auth_bp, load_current_user
from auth.security_routes import bp as security_bp
from main.routes import bp as main_bp
from pathlib import Path
from profile_backend.routes import bp as profile_bp, profile_data
from diary.routes import bp as diary_bp
from playlists.routes import bp as playlists_bp
from playlists import queries as playlist_queries
from diary.routes import view_track


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(load_config())
    if test_config:
        app.config.update(test_config)
    if not app.config.get('SECRET_KEY'):
        raise RuntimeError('SECRET_KEY must be configured')
    from api import install
    csrf = CSRFProtect()
    install(app, csrf)
    csrf.init_app(app)
    app.teardown_appcontext(close_db)
    @app.before_request
    def website_user():
        if request.endpoint != 'static' and not request.path.startswith('/api/'):
            load_current_user()

    app.register_blueprint(auth_bp)
    app.register_blueprint(security_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(diary_bp)
    app.register_blueprint(playlists_bp)
    @app.context_processor
    def playlist_context():
        if not g.get('user'):
            return {'user_playlists': [], 'available_tracks': []}
        uid = g.user['user_id']
        return {
            'user_playlists': playlist_queries.choices(uid),
            'available_tracks': [view_track(r) for r in playlist_queries.available(uid)],
            'account': profile_data(g.user, counts=False),
            'in_frame': request.headers.get('Sec-Fetch-Dest') == 'iframe',
        }
    app.context_processor(lambda: {'is_member': g.get('user') is not None})

    @app.url_defaults
    def static_version(endpoint, values):
        if endpoint == 'static' and 'filename' in values:
            path = Path(app.static_folder) / values['filename']
            versions = g.setdefault('asset_versions', {})
            if path not in versions:
                try:
                    versions[path] = str(path.stat().st_mtime_ns)
                except OSError:
                    return
            values['v'] = versions[path]

    @app.after_request
    def private_response(response):
        if (request.method == 'GET' and response.status_code == 200 and response.mimetype == 'text/html'
                and request.headers.get('Sec-Fetch-Dest') == 'document' and g.get('user')
                and 'data-player-user=' in response.get_data(as_text=True)):
            response.set_data(render_template('layouts/player_shell.html'))
        if request.endpoint == 'static' and request.args.get('v') and response.status_code == 200:
            response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
        elif request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response

    def error_response(error):
        if request.path.startswith('/api/'):
            from api.core import error as api_error
            return api_error(error)
        code = getattr(error, 'code', 500)
        messages = {400: 'Некорректный запрос. Обновите страницу и попробуйте снова.',
                    403: 'Доступ запрещён.', 404: 'Страница не найдена.',
                    413: 'Размер запроса превышает допустимый лимит.',
                    500: 'Не удалось выполнить запрос. Попробуйте позже.'}
        message = messages.get(code, 'Ошибка запроса.')
        if request.path.startswith(('/auth/', '/settings/')) or request.accept_mimetypes.best == 'application/json':
            return jsonify(error=message), code
        return render_template('404.html', error_code=code, error_message=message), code

    for code in (400, 403, 404, 413, 500):
        app.register_error_handler(code, error_response)
    app.register_error_handler(CSRFError, error_response)
    return app


def run_local():
    import sys
    app = create_app()
    if len(sys.argv) != 3 or sys.argv[1] != '--sonary-stop-file':
        app.run(debug=False)
        return
    from werkzeug.serving import make_server
    stop = Path(sys.argv[2])
    with make_server('127.0.0.1', 5000, app, threaded=True) as server:
        server.timeout = 0.3
        while not stop.exists():
            server.handle_request()


if __name__ == '__main__':
    run_local()
