import os
import logging
from telegram.ext import ApplicationBuilder


# Функция для отправки уведомлений
async def load_logs(bot, chat_id, logs: str):
    try:
        await bot.send_document(chat_id=chat_id, document=open(logs, 'rb'),
                                filename=os.path.basename(logs),
                                caption="📝 Логи скрипта")
        logging.info("Файл логов успешно отправлен.")
    except Exception as e:
        logging.error(f"Ошибка при отправке файла логов: {e}")


# Функция для отправки логов
async def send_notification(bot, chat_id, message):
    try:
        await bot.send_message(chat_id=chat_id, text=message)
        logging.info(f"Отправлено уведомление Telegram: {message}")
    except Exception as e:
        logging.error(f"Ошибка при отправке уведомления Telegram: {e}")


# Основная функция для запуска бота
async def run_bot_async(tocken):
    application = ApplicationBuilder().token(tocken).build()

    logging.info("🤖 Бот запущен. Ожидание команд...")
    await application.start()
    await application.updater.start_polling()