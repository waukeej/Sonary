import hashlib
import secrets
from contextlib import contextmanager

import psycopg
from flask import current_app

from auth import telegram_delivery as telegram
from database import get_db


STORAGE_ERRORS = (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedColumn,
                  psycopg.errors.InsufficientPrivilege, psycopg.errors.LockNotAvailable)
UNAVAILABLE = 'Telegram временно недоступен.'


@contextmanager
def telegram_storage():
    # Scope the savepoint to SQL against telegram_connections only.
    db = get_db()
    try:
        with db.transaction():
            yield db
    except STORAGE_ERRORS:
        current_app.logger.warning('Telegram connection table unavailable')
        raise
    except psycopg.Error as error:
        current_app.logger.error('Telegram storage failure (SQLSTATE %s)', error.sqlstate)
        raise


def read_link(user_id, *, lock=False):
    try:
        with telegram_storage():
            return True, telegram.connection(user_id, lock=lock)
    except STORAGE_ERRORS:
        return False, None


def require_storage(user_id):
    from auth import security
    available, link = read_link(user_id, lock=True)
    if not available:
        raise security.SecurityError(UNAVAILABLE, 503)
    return link


def clear_pending(user_id):
    try:
        with telegram_storage() as db:
            db.execute('DELETE FROM telegram_connections WHERE user_id=%s AND telegram_id IS NULL', (user_id,))
    except STORAGE_ERRORS:
        return


def telegram_state(user_id):
    available, link = read_link(user_id)
    return {
        'telegram_available': available and telegram.polling_ready(),
        'telegram_linked': bool(link),
        'telegram': bool(link and link['two_factor_enabled']),
        'telegram_username': link['telegram_username'] if link else None,
        'security_notifications': bool(link and link['security_notifications_enabled']),
        'regular_notifications': bool(link and link['notifications_enabled']),
    }


def telegram_action(user, data, action):
    from auth import security
    try:
        return security.atomic(_action)(user, data, action)
    except STORAGE_ERRORS:
        return {'error': UNAVAILABLE}, 503


def _action(user, data, action):
    from auth import security
    uid = user['user_id']
    row = security.locked_security(uid)
    security.require_gate(row, user, 'overview')
    db = get_db()
    link = require_storage(uid)
    if action == 'link':
        if not current_app.config.get('BOT_TOKEN'):
            raise security.SecurityError(UNAVAILABLE, 503)
        raw = secrets.token_urlsafe(32)
        language = data.get('language')
        created = db.execute("""INSERT INTO telegram_connections(user_id,token_hash,expires_at,language)
            VALUES (%s,%s,clock_timestamp()+interval '5 minutes',%s)
            ON CONFLICT (user_id) DO UPDATE SET token_hash=excluded.token_hash,
                issued_at=excluded.issued_at, expires_at=excluded.expires_at, language=excluded.language
            WHERE telegram_connections.telegram_id IS NULL
              AND telegram_connections.issued_at <= clock_timestamp()-interval '60 seconds'
            RETURNING user_id""", (uid, hashlib.sha256(raw.encode()).hexdigest(),
                                   language if language in ('ru', 'en') else None)).fetchone()
        if not created:
            raise security.SecurityError('Ссылка уже создана или Telegram подключён. Обновите настройки через минуту.', 429)
        return {'url': 'https://t.me/sonary_notice_bot?start=' + raw}
    if not link:
        raise security.SecurityError('Сначала подключите Telegram к Sonary.')
    if action == 'preferences':
        if any(data.get(k) not in ('0', '1') for k in ('security', 'regular')):
            raise security.SecurityError('Недопустимое действие.')
        db.execute("""UPDATE telegram_connections SET security_notifications_enabled=%s,
            notifications_enabled=%s WHERE user_id=%s""",
            (data['security'] == '1', data['regular'] == '1', uid))
    elif action == 'unlink':
        if data.get('confirm') != '1':
            raise security.SecurityError('Подтвердите отключение Telegram.')
        if row['primary_2fa_method'] == 'telegram' and not (
                security.active_email(row, user) or row['totp_secret']):
            raise security.SecurityError('Сначала выключите Telegram 2FA или подключите другой способ.')
        if link['two_factor_enabled']:
            disable_method(row, user, 'telegram')
        db.execute('DELETE FROM telegram_connections WHERE user_id=%s', (uid,))
        security.bump(row, user)
    else:
        raise security.SecurityError('Недопустимое действие.')
    return {'state': security.public_state(security.locked_security(uid))}


def disable_method(row, user, method):
    from auth import security
    db = get_db()
    uid = row['user_id']
    if method == 'telegram':
        db.execute('UPDATE telegram_connections SET two_factor_enabled=false WHERE user_id=%s', (uid,))
    elif method == 'email':
        db.execute('UPDATE user_security SET email_enabled=false,verified_email=NULL WHERE user_id=%s', (uid,))
    else:
        db.execute('UPDATE user_security SET totp_secret=NULL,last_totp_step=-1 WHERE user_id=%s', (uid,))
    updated = security.locked_security(uid)
    methods = enabled_methods(updated, user)
    primary = row['primary_2fa_method']
    if primary == method:
        primary = methods[0] if methods else None
    db.execute('UPDATE user_security SET two_factor_enabled=%s,primary_2fa_method=%s WHERE user_id=%s',
               (primary is not None, primary, uid))
    if primary is None:
        db.execute('DELETE FROM security_recovery_codes WHERE user_id=%s', (uid,))


def enabled_methods(row, user):
    from auth import security
    methods = []
    if security.active_email(row, user):
        methods.append('email')
    if row['totp_secret']:
        methods.append('totp')
    if telegram_state(row['user_id'])['telegram']:
        methods.append('telegram')
    return methods
