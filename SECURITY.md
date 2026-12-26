# Security

Sonary is an early development release, not a production-ready platform.

Do not publish vulnerability details, working exploits, cookies, passwords, private files, or keys in public Issues. A dedicated confidential security reporting channel will be added later. Until then, request a private means of communication from the maintainer without disclosing technical details in a public discussion.

Do not use real user data when reproducing an issue. Do not publish `.env`, database dumps, or the contents of `instance/`.

## Telegram

Protect both local environment files. Never publish bot credentials, OTPs, link URLs or recovery codes. A spoiler only conceals the code visually. Use a dedicated database role for the bot as described in SonaryBot/README.md. Revoke exposed bot credentials via BotFather, replace both local tokens and restart both services. Keep a second factor or unused recovery code available before disconnecting Telegram.
