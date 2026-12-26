# Sonary v0.1.55 — Telegram Update

SonaryBot runs separately from Flask. Only one polling process should use
@sonary_notice_bot at a time. Stop the previous polling script first.

1. Back up the database. Once migrations 006 and 007 are present, run
   `migrations/008_telegram.sql` once as the application database owner
   before restarting Flask. It extends the allowed challenge methods and creates
   telegram_connections. No existing account is enrolled automatically.
2. Use a separate database login for the bot. Grant it database CONNECT, schema
   USAGE, and only the following table privileges (substitute your role name).

   ```sql
   GRANT SELECT (user_id, telegram_id, language, security_notifications_enabled,
                 notifications_enabled, two_factor_enabled, token_hash, expires_at),
         UPDATE (telegram_id, telegram_username, telegram_first_name, linked_at,
                 token_hash, expires_at, language)
       ON telegram_connections TO sonary_bot;
   GRANT SELECT (user_id, primary_2fa_method) ON user_security TO sonary_bot;
   ```

3. Create a private SonaryBot/.env using .env.example. Use the same database as Flask (default example localhost:5432/Users, schema public). Point DB_HOST, DB_PORT,
   DB_NAME, DB_USER and DB_PASSWORD at the same PostgreSQL database. Use a
   trusted local connection or verified TLS. Never share Flask SECRET_KEY with
   this process. Set BOT_TOKEN for both processes, using the same bot.
   Flask uses sendMessage over HTTPS to check Telegram acceptance synchronously.
   Acceptance does not guarantee that the recipient read the message.
4. On Windows, open SonaryBot in a separate terminal. Create the environment with `py -3.12 -m venv .venv`. Run `.venv\Scripts\python.exe -m pip install -r requirements.txt`
   if setting up a new virtual environment, then
   `.venv\Scripts\python.exe script.py`. Restart Flask with the updated environment.
   Commands are registered at startup. No BotFather changes are needed for a
   working polling bot with the expected username.
5. In Settings → Security, connect Telegram, open the private chat, and press
   Start. The link is a one-use credential valid for five minutes. Do not share
   it. If the security window expires, verify your identity again to see status.
   Enable Telegram 2FA separately by entering the six-digit code. Save any
   recovery codes offline before choosing Telegram as primary.

The bot reads notification settings through /notifications. Change them in
Sonary after the Security Gate. Disabling notifications never disables OTP.
Login, recovery code use and 2FA changes use fixed alerts. Linking is acknowledged by the bot.
Telegram OTP messages use HTML spoilers. The bot uses a Windows polling lock. Never start a second poller for the same token.
For other messages use auth.telegram_delivery.send_notification from Flask
with non-sensitive, recipient-specific text. There is no background retry queue.
