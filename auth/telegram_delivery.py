import http.client
import json
import re
import urllib.request
import time
from pathlib import Path

import psycopg

from flask import current_app
from database import get_db


EVENTS = {
    'login': ('Новый вход в Sonary.', 'New sign-in to Sonary.'),
    'password_changed': ('Пароль Sonary изменён.', 'Your Sonary password changed.'),
    'two_factor_changed': ('Настройки 2FA Sonary изменены.', 'Your Sonary 2FA settings changed.'),
    'telegram_linked': ('✅ Telegram успешно подключён к Sonary.', '✅ Telegram connected to Sonary.'),
    'recovery_used': ('Использован резервный код Sonary.', 'A Sonary recovery code was used.'),
}


def connection(user_id, lock=False):
    return get_db().execute('''SELECT * FROM telegram_connections
        WHERE user_id=%s AND telegram_id IS NOT NULL''' + (' FOR UPDATE' if lock else ''),
        (user_id,)).fetchone()


def deliver(chat_id, text, *, otp=False):
    token = current_app.config.get('BOT_TOKEN') or ''
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]+', token):
        current_app.logger.warning('Telegram credentials unavailable')
        return False
    payload = {'chat_id': chat_id, 'text': text, 'protect_content': True,
               'link_preview_options': {'is_disabled': True}}
    if otp:
        payload['parse_mode'] = 'HTML'
    # Never log the request URL, payload, response body or transport exception.
    try:
        request = urllib.request.Request('https://api.telegram.org/bot' + token + '/sendMessage',
                                         data=json.dumps(payload).encode(),
                                         headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=6 if otp else 2) as response:
            result = json.loads(response.read(65536))
            if isinstance(result, dict) and result.get('ok') is True:
                message = result.get('result', {})
                if message.get('chat', {}).get('id') == chat_id and message.get('message_id'):
                    return True
            current_app.logger.warning('Telegram sendMessage rejected (HTTP %d)', response.status)
    except urllib.error.HTTPError as error:
        current_app.logger.warning('Telegram sendMessage HTTP %d', error.code)
        error.close()
    except (OSError, http.client.HTTPException, ValueError) as error:
        current_app.logger.warning('Telegram sendMessage transport: %s', type(error).__name__)
    return False


def polling_ready():
    root = Path(__file__).resolve().parents[1]
    bot = root / 'SonaryBot' if (root / 'SonaryBot').is_dir() else root.parent / 'SonaryBot'
    marker = bot / 'polling.ready'
    try:
        return bool(current_app.config.get('BOT_TOKEN')) and 0 <= time.time() - marker.stat().st_mtime < 35
    except OSError:
        return False


def send_otp(link, code):
    if not re.fullmatch(r'[0-9]{6}', code):
        return False
    spoiler = f'<tg-spoiler>{code}</tg-spoiler>'
    if link['language'] == 'en':
        text = (f'<b>Authentication attempt</b>\n\nYour code: {spoiler}\n\n'
                'This code is valid for 10 minutes.\n\n'
                'Do not share this code with anyone. If you did not request it, ignore this message.')
    else:
        text = (f'<b>Попытка аутентификации</b>\n\nВаш код: {spoiler}\n\n'
                'Код действителен 10 минут.\n\n'
                'Никому не сообщайте этот код. Если это были не вы, проигнорируйте сообщение.')
    return deliver(link['telegram_id'], text, otp=True)


def send_system_notification(user_id, event_type, data=None):
    # Only predefined text can reach Telegram. Never forward arbitrary event fields.
    if event_type not in EVENTS:
        return False
    return _send_notification(user_id, 'security_notifications_enabled',
                              lambda link: EVENTS[event_type][link['language'] == 'en'])


def send_notification(user_id, title, body):
    """Call only with user-facing, non-sensitive plain text."""
    return _send_notification(user_id, 'notifications_enabled',
                              lambda link: f'{title}\n\n{body}'[:4096])


def _send_notification(user_id, preference, message):
    try:
        # Catch outside the transaction so SQL errors roll back the transaction
        # or savepoint before control returns to the caller.
        with get_db().transaction():
            link = connection(user_id, lock=True)
            if not link or not link[preference]:
                return False
            delivered = deliver(link['telegram_id'], message(link))
        if delivered:
            return True
    except (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn,
            psycopg.errors.InsufficientPrivilege, psycopg.errors.LockNotAvailable):
        current_app.logger.warning('Telegram notification storage unavailable')
        return False
    except (OSError, http.client.HTTPException, ValueError, RuntimeError):
        # Exception messages, tracebacks and delivery payloads may contain secrets.
        current_app.logger.warning('Telegram notification failed')
        return False
    current_app.logger.warning('Telegram notification delivery was unsuccessful')
    return False
