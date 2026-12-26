import hashlib
import os
import re

import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(host=os.environ['DB_HOST'], port=os.environ['DB_PORT'],
                           dbname=os.environ['DB_NAME'], user=os.environ['DB_USER'],
                           password=os.environ['DB_PASSWORD'], connect_timeout=4,
                           row_factory=dict_row, options='-c statement_timeout=6000')


def consume(db, payload, user):
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', payload):
        return 'expired', None
    hashed = hashlib.sha256(payload.encode('ascii')).hexdigest()
    with db.transaction():
        pending = db.execute('''SELECT language FROM telegram_connections
            WHERE token_hash=%s AND expires_at>clock_timestamp() FOR UPDATE''', (hashed,)).fetchone()
        if not pending:
            return 'expired', None
        try:
            with db.transaction():
                linked = db.execute('''UPDATE telegram_connections
                    SET telegram_id=%s, telegram_username=%s, telegram_first_name=%s,
                        linked_at=clock_timestamp(), token_hash=NULL, expires_at=NULL,
                        language=coalesce(language,%s)
                    WHERE token_hash=%s AND expires_at>clock_timestamp() RETURNING language''',
                    (user.id, user.username, user.first_name,
                     'en' if (user.language_code or '').startswith('en') else 'ru', hashed)).fetchone()
        except psycopg.errors.UniqueViolation:
            return 'taken', None
        return ('linked', linked['language']) if linked else ('expired', None)


def account(db, telegram_id):
    return db.execute('''SELECT c.language, c.security_notifications_enabled, c.notifications_enabled,
            c.two_factor_enabled, s.primary_2fa_method='telegram' AS is_primary
        FROM telegram_connections c JOIN user_security s USING (user_id)
        WHERE c.telegram_id=%s''', (telegram_id,)).fetchone()
