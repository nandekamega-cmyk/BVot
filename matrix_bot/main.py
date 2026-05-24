"""
MATRIX BOT - Главный файл запуска
Твой Neo-помощник для выхода из матрицы
"""

import os
import logging
from dotenv import load_dotenv
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

# Загружаем переменные окружения
load_dotenv()

# Импортируем обработчики
from handlers.commands import BotHandlers
from core.database import init_db

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


async def daily_reminder(context):
    """Ежедневное напоминание в 9 утра"""
    job_context = context.job_data
    handlers = job_context['handlers']
    
    # Получаем всех пользователей (пока один)
    # В будущем можно сделать рассылку всем
    
    reminder_text = """☀️ ДОБРОЕ УТРО, БОЕЦ!

Сегодня новый день - новая возможность стать на 1% лучше.

🎯 НАПОМИНАНИЕ О ЦЕЛЯХ:
• 500k рублей/месяц
• Москва ждет тебя
• ЕГЭ - твой билет в будущее

📊 ПЛАН НА СЕГОДНЯ:
1. Подъем без телефона (+5 баллов)
2. Контрастный душ
3. Завтрак чемпиона
4. Учеба/работа с фокусом
5. Тренировка (+20 баллов)
6. Без срыва (+40 баллов)

💭 ЗАКОН ПРИТЯЖЕНИЯ:
"Я притягиваю возможности и использую их"

/checkin - Начни день правильно!

Ты уже выбрался из матрицы. Теперь время победить в ней. 💪"""
    
    # Отправляем сообщение (нужно сохранить chat_id пользователя)
    # Пока просто логируем
    logger.info("Daily reminder sent")


async def evening_check(context):
    """Вечерний чек-ин в 21:00"""
    logger.info("Evening check reminder")
    
    check_text = """🌙 ВЕЧЕРНИЙ ЧЕК-ИН

Как прошел день?

📊 Сколько баллов набрал?
🔥 Были ли кризисы? Как справился?
💪 Что получилось хорошо?

Напиши мне о дне или используй /checkin чтобы отметить действия.

Помни: даже 60 баллов - это лучше чем 0.
Главное - не останавливаться."""


def main():
    """Запуск бота"""
    
    # Получаем токен
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    
    if not token or token == "your_bot_token_here":
        print("❌ ОШИБКА: Не настроен TELEGRAM_BOT_TOKEN")
        print("\n📝 ИНСТРУКЦИЯ:")
        print("1. Создай бота у @BotFather в Telegram")
        print("2. Скопируй токен")
        print("3. Вставь в файл .env: TELEGRAM_BOT_TOKEN=your_token")
        print("\nТакже нужно настроить:")
        print("- DEEPSEEK_API_KEY (опционально, для ИИ)")
        print("- USER_ID (твой Telegram ID)")
        return
    
    # Инициализируем БД
    init_db()
    print("✅ База данных готова")
    
    # Создаем приложение
    application = Application.builder().token(token).build()
    
    # Создаем обработчики команд
    handlers = BotHandlers()
    
    # Регистрируем команды
    application.add_handler(CommandHandler("start", handlers.start))
    application.add_handler(CommandHandler("checkin", handlers.checkin))
    application.add_handler(CommandHandler("stats", handlers.stats))
    application.add_handler(CommandHandler("goals", handlers.goals))
    application.add_handler(CommandHandler("help", handlers.help_command))
    application.add_handler(CommandHandler("patterns", handlers.patterns))
    application.add_handler(CommandHandler("crisis", lambda u, c: handlers.handle_crisis(u, c)))
    
    # Обработка кнопок
    application.add_handler(CallbackQueryHandler(handlers.button_callback))
    
    # Обработка текстовых сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_message))
    
    # Планировщик задач
    scheduler = AsyncIOScheduler()
    
    # Ежедневное напоминание в 9:00
    scheduler.add_job(
        daily_reminder,
        CronTrigger(hour=9, minute=0),
        job_data={'handlers': handlers}
    )
    
    # Вечерний чек-ин в 21:00
    scheduler.add_job(
        evening_check,
        CronTrigger(hour=21, minute=0)
    )
    
    scheduler.start()
    print("✅ Планировщик запущен")
    
    # Запуск бота
    print("\n🤖 MATRIX BOT ЗАПУЩЕН!")
    print("=" * 50)
    print("Твой Neo готов помогать!")
    print("=" * 50)
    print("\nКоманды:")
    print("  /start - Начало работы")
    print("  /checkin - Ежедневный чекинг")
    print("  /stats - Статистика")
    print("  /goals - Цели")
    print("  /help - Помощь")
    print("\nНажми Ctrl+C для остановки\n")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    from telegram import Update
    main()
