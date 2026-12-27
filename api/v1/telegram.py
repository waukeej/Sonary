from types import SimpleNamespace
import re
from flask import abort, request
from api.core import fail, ok, payload
from api.permissions import require_scope
from database import get_db
from auth import telegram_connections
from . import internal


def identity(value):
    if type(value) is not int or not 1 <= value < 2**52:
        abort(422)
    return value


@internal.get('/connection')
@require_scope('telegram:connection')
def connection():
    value = request.headers.get('X-Telegram-ID','')
    if not re.fullmatch('[1-9][0-9]{0,15}', value):
        abort(422)
    row = telegram_connections.account(get_db(), identity(int(value)))
    return ok({'connection':row})


@internal.post('/link/consume')
@require_scope('telegram:link')
def link():
    data = payload(['telegram_id','payload','first_name','username','language_code'], json_only=True)
    raw = data.get('payload')
    if not isinstance(raw, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',raw):
        abort(422)
    for k in ('username','first_name','language_code'):
        v = data.get(k)
        if v is not None and (not isinstance(v,str) or len(v)>256 or '\x00' in v):
            abort(422)
    user = SimpleNamespace(id=identity(data.get('telegram_id')), username=data.get('username'),
                           first_name=data.get('first_name'),language_code=data.get('language_code'))
    status, language = telegram_connections.consume(get_db(), raw, user)
    if status == 'expired':
        return fail(404, 'LINK_EXPIRED', 'Invalid or expired link')
    if status == 'taken':
        return fail(409, 'ALREADY_LINKED', 'Telegram account already linked')
    return ok(dict(status=status, language=language))
