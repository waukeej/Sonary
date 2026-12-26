import importlib.util
import re
from pathlib import Path
from types import SimpleNamespace

import pyotp
import pytest
from auth import security, telegram_delivery
from test_security import setup, login, post, PASSWORD


@pytest.fixture
def bot():
    path = Path(__file__).resolve().parents[1] / 'SonaryBot' / 'connections.py'
    spec = importlib.util.spec_from_file_location('bot_connections', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


USER = SimpleNamespace(id=5000000001, username=None, first_name='Example', language_code='en')
ROOT = '/settings/security/'
LINK = ROOT + 'telegram/link'
UNLINK = ROOT + 'telegram/unlink'


@pytest.fixture(autouse=True)
def configured_bot(setup, monkeypatch):
    monkeypatch.setitem(setup[0].config, 'BOT_TOKEN', True)
    monkeypatch.setattr(telegram_delivery, 'deliver', lambda *args: False)


def gate(client):
    return post(client, ROOT + 'gate', step='password', action='overview', method='', password=PASSWORD)


def hide_telegram_table(db):
    # Never fall back to the real table when testing a missing migration.
    db.execute('SET LOCAL search_path TO pg_temp, pg_catalog')
    db.execute('ALTER TABLE pg_temp.telegram_connections RENAME TO offline_connections')
    db.execute('ALTER TABLE pg_temp.security_challenges DROP CONSTRAINT security_challenges_method_check')
    db.execute("ALTER TABLE pg_temp.security_challenges ADD CHECK (method IN ('email','totp'))")


def test_security_without_telegram_table(setup):
    _, client, db, _, mail = setup
    hide_telegram_table(db)
    assert login(client).json['redirect']
    assert gate(client).json['verified']
    state = client.get('/settings/security').json
    assert not state['telegram_available'] and not state['telegram_linked']
    assert post(client, LINK).status_code == 503
    assert post(client, ROOT + 'setup', method='email', use_gate='1').status_code == 200
    state = post(client, ROOT + 'confirm', code=mail[-1][1], use_gate='1').json['state']
    assert state['primary'] == 'email'
    secret = post(client, ROOT + 'setup', method='totp', use_gate='1').json['secret']
    state = post(client, ROOT + 'confirm', code=pyotp.TOTP(secret).now(), use_gate='1').json['state']
    assert state['email'] and state['totp']


def test_missing_table_does_not_bypass_telegram_factor(enabled):
    client, db, _, _, recovery, _ = enabled
    hide_telegram_table(db)
    post(client, '/auth/logout')
    result = login(client).json
    assert result['requires_2fa'] and not result['sent'] and result['error']
    assert client.get('/security-test-protected').status_code != 200
    assert post(client, '/auth/second-factor', code='123456').status_code == 400
    assert post(client, '/auth/second-factor', recovery='1', code=recovery[0]).json['redirect']
    assert not gate(client).json['verified']
    assert not post(client, ROOT + 'gate', step='send').json['sent']


def link_token(client):
    assert login(client).json['redirect']
    assert gate(client).json['verified']
    url = post(client, LINK, language='ru').json['url']
    assert re.fullmatch(r'https://t.me/sonary_notice_bot\?start=[\w-]{43}', url)
    return url.split('=')[1]


def test_link_one_use_and_unique(setup, bot):
    app, client, db, uid, _ = setup
    token = link_token(client)
    assert post(client, LINK).status_code == 429
    assert bot.consume(db, token, USER) == ('linked', 'ru')
    assert bot.consume(db, token, USER)[0] == 'expired'
    state = client.get('/settings/security').json
    assert state['telegram_linked'] and not state['telegram'] and 'telegram_id' not in state
    assert not bot.account(db, USER.id)['two_factor_enabled']
    db.execute("""INSERT INTO users(username,email,password_hash)
                SELECT 'another','another@example.test',password_hash FROM users WHERE user_id=%s""", (uid,))
    other = app.test_client()
    post(other, '/auth/login', identity='another', password=PASSWORD)
    gate(other)
    payload = post(other, LINK).json['url'].split('=')[1]
    assert bot.consume(db, payload, USER)[0] == 'taken'
    assert not other.get('/settings/security').json['telegram_linked']


def test_expired_link(setup, bot):
    _, client, db, _, _ = setup
    token = link_token(client)
    db.execute("UPDATE telegram_connections SET expires_at=now()-interval '1 second'")
    assert bot.consume(db, token, USER)[0] == 'expired'
    assert bot.account(db, USER.id) is None


def ready(db):
    db.execute("UPDATE telegram_connections SET last_sent_at=now()-interval '61 seconds'")


@pytest.fixture
def enabled(setup, bot, monkeypatch):
    app, client, db, uid, mail = setup
    codes = []
    notices = []
    monkeypatch.setattr(telegram_delivery, 'deliver', lambda chat, text: notices.append((chat, text)) or True)
    monkeypatch.setattr(telegram_delivery, 'send_otp', lambda link, code: codes.append(code) or True)
    assert bot.consume(db, link_token(client), USER)[0] == 'linked'
    assert post(client, ROOT + 'setup', method='telegram', use_gate='1').status_code == 200
    assert re.fullmatch(r'\d{6}', codes[-1])
    reply = post(client, ROOT + 'confirm', use_gate='1', code=codes[-1]).json
    assert reply['state']['primary'] == 'telegram'
    assert notices[-1][0] == USER.id
    ready(db)
    return client, db, codes, notices, reply['recovery_codes'], mail


def test_primary_resend_login_and_gate(enabled):
    client, db, codes, notices, _, _ = enabled
    post(client, '/auth/logout')
    assert login(client).json['sent']
    old = codes[-1]
    item = db.execute("SELECT * FROM security_challenges WHERE purpose='login'").fetchone()
    assert 590 < (item['expires_at'] - security.now()).total_seconds() <= 600
    assert item['code_hash'] != old
    assert not post(client, '/auth/second-factor/resend').json['sent']
    ready(db)
    assert post(client, '/auth/second-factor/resend').json['sent']
    assert post(client, '/auth/second-factor', code=old).status_code == 400
    assert post(client, '/auth/second-factor', code=codes[-1]).json['redirect']
    assert post(client, '/auth/second-factor', code=codes[-1]).status_code == 401
    assert 'вход' in notices[-1][1]
    ready(db)
    assert not gate(client).json['verified']
    assert post(client, ROOT + 'gate', step='send').json['sent']
    assert post(client, ROOT + 'gate', step='factor', code=codes[-1]).json['verified']
    grant = db.execute("SELECT expires_at FROM security_challenges WHERE purpose='reauth'").fetchone()
    assert 115 < (grant['expires_at'] - security.now()).total_seconds() <= 120


def test_telegram_failure_recovery(enabled, monkeypatch):
    client, db, codes, _, recovery, _ = enabled
    monkeypatch.setattr(telegram_delivery, 'send_otp', lambda *args: False)
    post(client, '/auth/logout')
    assert not login(client).json['sent']
    assert db.execute("SELECT code_hash FROM security_challenges WHERE purpose='login'").fetchone()['code_hash'] is None
    assert post(client, '/auth/second-factor', recovery='1', code=recovery[0]).json['redirect']


def test_telegram_failed_delivery_fallback(enabled, monkeypatch):
    client, db, codes, _, _, mail = enabled
    post(client, ROOT + 'setup', method='email', use_gate='1')
    assert post(client, ROOT + 'confirm', use_gate='1', code=mail[-1][1]).json['state']['email']
    db.execute("UPDATE user_security SET last_sent_at=now()-interval '61 seconds'")
    monkeypatch.setattr(telegram_delivery, 'send_otp', lambda *args: False)
    post(client, '/auth/logout')
    result = login(client).json
    assert not result['sent'] and result['alternatives'] == ['email']
    assert post(client, '/auth/second-factor/resend', method='totp').status_code == 400
    assert post(client, '/auth/second-factor/resend', method='email').json['sent']
    assert post(client, '/auth/second-factor', code=mail[-1][1]).json['redirect']


def test_telegram_attempt_limit(enabled):
    client, db, codes, *_ = enabled
    post(client, '/auth/logout')
    assert login(client).json['sent']
    wrong = '111111' if codes[-1] != '111111' else '222222'
    for _ in range(5):
        assert post(client, '/auth/second-factor', code=wrong).status_code == 400
    assert post(client, '/auth/second-factor', code=codes[-1]).status_code == 429


def test_telegram_unlink_last_factor(enabled, bot):
    client, db, *_ = enabled
    assert post(client, UNLINK).status_code == 400
    assert post(client, ROOT + 'telegram/preferences', security='1', regular='0').status_code == 200
    assert not bot.account(db, USER.id)['notifications_enabled']
    assert post(client, UNLINK, confirm='1').status_code == 400
    assert bot.account(db, USER.id)['two_factor_enabled']
    result = post(client, ROOT + 'manage', action='disable', method='telegram', use_gate='1')
    assert not result.json['state']['enabled']
    state = post(client, UNLINK, confirm='1').json['state']
    assert not state['enabled'] and not state['telegram_linked'] and state['primary'] is None
    assert not bot.account(db, USER.id)


def test_telegram_unlink_gate_and_remaining_primary(enabled):
    client, db, codes, _, _, mail = enabled
    post(client, ROOT + 'setup', method='email', use_gate='1')
    assert post(client, ROOT + 'confirm', use_gate='1', code=mail[-1][1]).json['state']['email']
    db.execute("UPDATE security_challenges SET expires_at=now()-interval '1 second'")
    assert post(client, UNLINK, confirm='1').status_code == 401
    assert not gate(client).json['verified']
    assert post(client, ROOT + 'gate', step='send').json['sent']
    assert post(client, ROOT + 'gate', step='factor', code=codes[-1]).json['verified']
    state = post(client, UNLINK, confirm='1').json['state']
    assert state['enabled'] and state['primary'] == 'email' and not state['telegram_linked']


def test_telegram_as_secondary(enabled):
    client, db, codes, _, _, mail = enabled
    post(client, ROOT + 'setup', method='email', use_gate='1')
    post(client, ROOT + 'confirm', use_gate='1', code=mail[-1][1])
    assert post(client, ROOT + 'manage', action='primary', method='email', use_gate='1').status_code == 200
    post(client, '/auth/logout')
    assert 'telegram' in login(client).json['alternatives']
    assert post(client, '/auth/second-factor/resend', method='telegram').json['sent']
    assert post(client, '/auth/second-factor', code=codes[-1]).json['redirect']
    ready(db)
    assert 'telegram' in gate(client).json['alternatives']
    assert post(client, ROOT + 'gate', step='send', method='telegram').json['sent']
    assert post(client, ROOT + 'gate', step='factor', code=codes[-1]).json['verified']
