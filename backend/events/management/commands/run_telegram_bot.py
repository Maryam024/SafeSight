import logging

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from events.bot import ApiClient, Bot, TelegramClient


class Command(BaseCommand):
    help = "Run the Telegram bot (Acknowledge buttons + reminders). Needs the backend running."

    def add_arguments(self, parser):
        parser.add_argument("--api", default="http://localhost:8000/api")

    def handle(self, *args, **opts):
        if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_ID:
            raise CommandError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in backend/.env (see .env.example)")
        logging.basicConfig(level=logging.INFO)
        bot = Bot(TelegramClient(settings.TELEGRAM_BOT_TOKEN), ApiClient(opts["api"]), settings.TELEGRAM_CHAT_ID,
                  allowed_ids=settings.TELEGRAM_ALLOWED_USER_IDS, remind_after=settings.REMIND_AFTER_S,
                  remind_every=settings.REMIND_EVERY_S, max_reminders=settings.MAX_REMINDERS)
        self.stdout.write("Bot running. Press Ctrl+C to stop.")
        try:
            bot.run()
        except KeyboardInterrupt:
            pass
