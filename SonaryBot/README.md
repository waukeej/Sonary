# SonaryBot · API v1

Run one polling instance of @sonary_notice_bot alongside Sonary. Only Flask
needs PostgreSQL credentials and the Users schema through migration 008.
The bot requires no database account, SQL grants or Flask session key.

1. Install dependencies in this directory with
   `.venv\Scripts\python.exe -m pip install -r requirements.txt`.
2. Fill in the private .env from .env.example. Match BOT_TOKEN to the bot
   configured in Flask. Use a separate random SONARY_SERVICE_TOKEN shared
   only with Flask. Grant telegram:link and telegram:connection in the Flask
   environment. Use HTTPS for any non-loopback SONARY_API_URL.
3. Start Flask and run `.venv\Scripts\python.exe script.py` or use the
   parent project's start_sonary.bat to start both. Stop older polling jobs first.
   Rotate service credentials in both private files and restart both processes
   together. Keep tokens out of logs, chat messages and version control.
4. In Settings → Security, open the private Telegram link and press Start.
   The link expires after five minutes and works once. Verify the OTP in
   Sonary to enable Telegram 2FA separately. Store recovery codes offline.

The client uses the verified private update's user ID for connection status
and link consumption. It reports outages without falling back to SQL.
The /notifications command displays preferences. Changes require the
website's Security Gate. Flask sends OTPs directly through the Telegram Bot
API even when ordinary notifications are off. See ../API_ARCHITECTURE.md.
