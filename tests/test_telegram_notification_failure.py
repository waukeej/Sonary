import logging

import pytest
from auth import telegram_delivery
from test_security import setup, login, post


@pytest.mark.parametrize('failure', ['missing_table', 'exception', 'rejected'])
def test_login_survives_notification_failure(setup, monkeypatch, caplog, failure):
    app, client, db, uid, _ = setup
    caplog.set_level(logging.WARNING)
    secret = 'private-test-token-must-not-be-logged'

    def connection(*args, **kwargs):
        if failure == 'missing_table':
            return db.execute('SELECT * FROM pg_temp.absent_telegram_connections').fetchone()
        return {'telegram_id': 123, 'language': 'en', 'security_notifications_enabled': True}

    def deliver(*args):
        if failure == 'exception':
            raise RuntimeError(secret)
        return False

    monkeypatch.setattr(telegram_delivery, 'connection', connection)
    monkeypatch.setattr(telegram_delivery, 'deliver', deliver)
    result = login(client)
    assert result.status_code == 200 and result.json['redirect']
    with client.session_transaction() as cookie:
        assert cookie['user_id'] == uid
    # A missing notification table must not poison an outer DB transaction.
    assert db.execute('SELECT user_id FROM users WHERE user_id=%s', (uid,)).fetchone()
    assert 'Telegram notification' in caplog.text
    assert secret not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_login_delivers_notification_normally(setup, monkeypatch, caplog):
    app, client, db, uid, _ = setup
    sent = []
    monkeypatch.setattr(telegram_delivery, 'connection', lambda *args, **kwargs: {
        'telegram_id': 123, 'language': 'en', 'security_notifications_enabled': True,
    })
    monkeypatch.setattr(telegram_delivery, 'deliver',
                        lambda chat, text: sent.append((chat, text)) or True)
    assert login(client).status_code == 200
    assert sent == [(123, 'New sign-in to Sonary.')]
    assert 'Telegram notification' not in caplog.text
    sent.clear()
    assert post(client, '/auth/login', identity='secureuser', password='wrong').status_code == 401
    assert not sent


def test_auth_database_errors_are_not_suppressed(setup, monkeypatch):
    app, client, db, uid, _ = setup

    def broken_auth(*args):
        raise RuntimeError('auth database failed')

    monkeypatch.setattr('auth.services.authenticate', broken_auth)
    with pytest.raises(RuntimeError, match='auth database failed'):
        login(client)
