import asyncio
import sys
import logging
import urllib.request
import msvcrt
from telegram.request import HTTPXRequest
import os
from pathlib import Path

from dotenv import load_dotenv
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, CommandHandler, filters

from sonary_api import account, consume, Unavailable


COMMANDS = {
    'start': ('Главное меню', 'Main menu'),
    'connect': ('🔗 Подключить аккаунт Sonary', '🔗 Connect Sonary account'),
    'security': ('🔐 Двухфакторная аутентификация', '🔐 Two-factor authentication'),
    'notifications': ('🔔 Уведомления', '🔔 Notifications'),
    'help': ('ℹ️ Помощь', 'ℹ️ Help'),
}
TEXT = {
    'welcome': ('🎵 Добро пожаловать в Sonary!\n\nЗдесь вы получаете коды 2FA, уведомления безопасности и обычные уведомления.',
                '🎵 Welcome to Sonary!\n\nGet your 2FA codes, security alerts and regular notifications here.'),
    'back': ('⬅️ Назад', '⬅️ Back'),
    'linked': ('✅ Telegram успешно подключён к Sonary.', '✅ Telegram connected to Sonary.'),
    'connected': ('✅ Telegram подключён к Sonary.', '✅ Telegram is connected to Sonary.'),
    'expired': ('❌ Ссылка подключения недействительна или устарела. Создайте новую в настройках Sonary.',
                '❌ Invalid or expired link. Create a new link in Sonary settings.'),
    'taken': ('Этот Telegram уже подключён к другому аккаунту Sonary.',
              'This Telegram account is already linked to another Sonary account.'),
    'first': ('Сначала подключите Telegram к Sonary.', 'Connect Telegram to Sonary first.'),
    'connect': ('Чтобы подключить Telegram, откройте Sonary → Настройки → Безопасность → Telegram.',
                'To connect Telegram, open Sonary → Settings → Security → Telegram.'),
    'manage': ('Изменить можно в Sonary → Настройки → Безопасность → Telegram.',
               'Manage in Sonary → Settings → Security → Telegram.'),
    'primary': ('Основной способ', 'Primary'),
    'alerts': ('Уведомления безопасности', 'Security alerts'),
    'regular': ('Обычные уведомления', 'Regular notifications'),
    'error': ('Произошла ошибка. Попробуйте позже.', 'Something went wrong. Try again later.'),
}


def language(user, preference=None):
    return int((preference or user.language_code or 'ru').lower().startswith('en'))


def keyboard(lang, home=False):
    if home:
        buttons = [(labels[lang], name) for name, labels in COMMANDS.items() if name != 'start']
    else:
        buttons = [(TEXT['back'][lang], 'menu')]
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=key)] for label, key in buttons])


def screen(user, section, payload=None):
    try:
        if payload is not None:
            status, preference = consume(payload, user)
            lang = language(user, preference)
            return TEXT[status][lang], keyboard(lang, True)
        row = account(user.id)
    except Unavailable:
        lang = language(user)
        return ('Sonary временно недоступен. Попробуйте позже.',
                'Sonary is temporarily unavailable. Please try again later.')[lang], keyboard(lang)
    lang = language(user, row and row['language'])
    def t(key):
        return TEXT[key][lang]
    def flag(value):
        return ('Да', 'Yes')[lang] if value else ('Нет', 'No')[lang]

    if section == 'help':
        message = t('welcome') + '\n\n' + '\n'.join(
            f'/{name} — {labels[lang]}' for name, labels in COMMANDS.items())
    elif section == 'connect':
        message = t('connected' if row else 'connect')
    elif section in ('notifications', 'security') and not row:
        message = t('first') + '\n' + t('connect')
    elif section == 'security':
        message = (f"🔐 Telegram 2FA: {flag(row['two_factor_enabled'])}\n"
                   f"{t('primary')}: {flag(row['is_primary'])}\n\n{t('manage')}")
    elif section == 'notifications':
        message = (f"🔔 {t('alerts')}: {flag(row['security_notifications_enabled'])}\n"
                   f"{t('regular')}: {flag(row['notifications_enabled'])}\n\n{t('manage')}")
    else:
        return t('welcome') + '\n\n' + t('connected' if row else 'connect'), keyboard(lang, True)
    return message, keyboard(lang)


def private(update):
    return (update.effective_chat and update.effective_chat.type == 'private'
            and update.effective_user and not update.effective_user.is_bot
            and update.effective_chat.id == update.effective_user.id)


async def command(update, context):
    if not private(update) or not update.message:
        return
    section = update.message.text.split()[0].split('@')[0][1:].lower()
    payload = None
    if section == 'start' and context.args:
        payload = context.args[0] if len(context.args) == 1 else ''
    text, markup = await asyncio.to_thread(screen, update.effective_user, section, payload)
    await update.message.reply_text(text, reply_markup=markup)


async def button(update, context):
    query = update.callback_query
    await query.answer()
    if not private(update) or query.data not in (*COMMANDS, 'menu'):
        return
    text, markup = await asyncio.to_thread(screen, update.effective_user, query.data)
    await query.edit_message_text(text, reply_markup=markup)


READY = Path(__file__).with_name('polling.ready')


class PollingRequest(HTTPXRequest):
    async def post(self, *args, **kwargs):
        result = await super().post(*args, **kwargs)
        READY.touch()
        return result


def watch_stop_file(app, stop):
    if stop.exists() and app.running:
        app.stop_running()
    else:
        asyncio.get_running_loop().call_later(0.5, watch_stop_file, app, stop)


async def setup_commands(app):
    if app.bot.username.lower() != 'sonary_notice_bot':
        raise SystemExit('BOT_TOKEN')
    if len(sys.argv) == 3 and sys.argv[1] == '--sonary-stop-file':
        watch_stop_file(app, Path(sys.argv[2]))
    for lang in (0, 1):
        commands = [BotCommand(key, labels[lang].split(' ', 1)[1] if key != 'start' else labels[lang])
                    for key, labels in COMMANDS.items()]
        await app.bot.set_my_commands(commands, language_code='en' if lang else None)


async def on_error(update, context):
    logging.warning('SonaryBot could not process a request')
    if isinstance(update, Update) and private(update) and update.effective_message:
        try:
            await update.effective_message.reply_text(TEXT['error'][language(update.effective_user)])
        except Exception:
            logging.warning('SonaryBot could not send the error notice')


def main():
    load_dotenv(Path(__file__).with_name('.env'))
    # Transport logs and update tracebacks can include credentials or deep links.
    for logger in ('telegram', 'httpx', 'httpcore'):
        logging.getLogger(logger).disabled = True
        logging.getLogger(logger).addHandler(logging.NullHandler())
        logging.getLogger(logger).propagate = False
    for key in ('BOT_TOKEN', 'SONARY_SERVICE_TOKEN', 'SONARY_API_URL'):
        if not os.getenv(key):
            raise SystemExit(key)
    proxy = urllib.request.getproxies().get('https')
    app = (ApplicationBuilder().token(os.environ['BOT_TOKEN'])
           .request(HTTPXRequest(proxy=proxy))
           .get_updates_request(PollingRequest(proxy=proxy))
           .post_init(setup_commands).build())
    app.add_handler(CommandHandler(list(COMMANDS), command, filters=filters.ChatType.PRIVATE))
    app.add_handler(CallbackQueryHandler(button))
    app.add_error_handler(on_error)
    with Path(__file__).with_name('polling.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        READY.unlink(missing_ok=True)
        try:
            app.run_polling(timeout=5, allowed_updates=['message', 'callback_query'])
        finally:
            READY.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        raise SystemExit('SonaryBot startup failed. Check configuration and network access.') from None
