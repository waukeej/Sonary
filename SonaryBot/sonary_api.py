"""Private Sonary API client. Accept only identities from verified Telegram updates."""
import os
from urllib.parse import urlsplit

import httpx


class Unavailable(Exception):
    pass


def call(path, *, user_id=None, data=None):
    base = os.environ['SONARY_API_URL'].rstrip('/')
    parsed = urlsplit(base)
    if (parsed.username or parsed.password or parsed.query or parsed.fragment or
            not parsed.hostname or not (parsed.scheme == 'https' or
            (parsed.scheme == 'http' and parsed.hostname in ('localhost','127.0.0.1','::1')))):
        raise Unavailable()
    headers = {'Authorization': 'Bearer ' + os.environ['SONARY_SERVICE_TOKEN']}
    if user_id is not None:
        headers['X-Telegram-ID'] = str(user_id)
    try:
        with httpx.Client(timeout=5, trust_env=False, follow_redirects=False) as client:
            response = client.request('POST' if data else 'GET', base+'/internal/telegram/'+path,
                                      json=data, headers=headers)
        result = response.json()
        if response.status_code == 200 and result.get('success') is True:
            return result['data']
        if path == 'link/consume':
            code = result.get('error', {}).get('code')
            if code in ('LINK_EXPIRED','ALREADY_LINKED'):
                return {'status': 'expired' if code == 'LINK_EXPIRED' else 'taken'}
    except (httpx.HTTPError, ValueError, KeyError, AttributeError):
        pass
    raise Unavailable()


def account(telegram_id):
    return call('connection', user_id=telegram_id)['connection']


def consume(payload, user):
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', payload):
        return 'expired', None
    data = call('link/consume', data=dict(payload=payload, telegram_id=user.id,
                username=user.username, first_name=user.first_name, language_code=user.language_code))
    return data['status'], data.get('language')
