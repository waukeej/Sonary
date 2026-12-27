from flask import Blueprint
from api.core import error

web = Blueprint('v1', __name__, url_prefix='/api/v1')
internal = Blueprint('telegram_internal', __name__, url_prefix='/api/v1/internal/telegram')
for bp in (web, internal):
    bp.register_error_handler(Exception, error)

from . import users, tracks, playlists, telegram
