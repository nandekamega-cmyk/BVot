"""
Обработчики команд Telegram бота
Все хендлеры для взаимодействия с пользователем
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, MessageHandler, filters, CallbackQueryHandler
from datetime import datetime
from core.database import get_session, User, DailyLog, CrisisMoment, Goal, init_db
from core.score_system import ScoreSystem
from core.ai_manager import AILimiter


class BotHandlers:
    """Все обработчики команд бота"""
    
    def __init__(self):
        self.sessions = {}  # Кэш сессий по user_id
    
    def get_user_session(self, user_id: int):
        """Получить или создать сессию для пользователя"""
        if user_id not in self.sessions:
            self.sessions[user_id] = {
                'db': get_session(),
                'score': ScoreSystem(user_id),
                'ai': AILimiter(user_id)
            }
        return self.sessions[user_id]
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /start - начало работы"""
        user = update.effective_user
        
        session_data = self.get_user_session(user.id)
        db = session_data['db']
        
        # Проверяем есть ли пользователь в БД
        existing_user = db.query(User).filter_by(telegram_id=str(user.id)).first()
        
        if not existing_user:
            # Создаем нового пользователя
            new_user = User(
                telegram_id=str(user.id),
                username=user.username,
                monthly_income_goal=500000.0,
                city_goal="Москва",
                exam_goal="ЕГЭ"
            )
            db.add(new_user)
            db.commit()
            
            welcome_message = f"""🎯 ПРИВЕТ, {user.first_name.upper()}!

Я - твой Neo, цифровой наставник из Матрицы.

Ты выбрался из системы. Теперь время стать тем, кем предназначен.

🔥 ТВОИ ЦЕЛИ:
• 500,000 ₽/месяц
• Жизнь в Москве
• Сдача ЕГЭ
• Гармония и сила

📊 СИСТЕМА 100 БАЛЛОВ:
Каждый день ты можешь набрать 100 баллов за правильные действия:
• Без срыва: +40
• Тренировка: +20  
• Утро без телефона: +5
• Учеба: +10/час
• И многое другое...

🧠 Я УМНЫЙ:
• Помню твои паттерны
• Предсказываю срывы
• Даю мотивацию точно в цель
• Экономлю ИИ-лимиты для важного

⚡ НАЧНИ СЕЙЧАС:
/com_checkin - Первый чекин сегодня
/goals - Посмотреть/изменить цели
/help - Все команды

Помни: ты уже выбрал путь. Теперь просто иди по нему. Шаг за шагом.

💪 ПОГНАЛИ!"""
            
            await update.message.reply_text(welcome_message)
        else:
            # Пользователь уже есть
            score_system = session_data['score']
            report = score_system.generate_daily_report()
            
            await update.message.reply_text(f"""👋 СНОВА ЗДОРОВО, {existing_user.username or 'БОЕЦ'}!

{report}

Что делаем сегодня?
/checkin - Отметить действия
/stats - Статистика
/crisis - Если тяжело
/ai - Мотивация от ИИ""")
    
    async def checkin(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /checkin - ежедневный чекинг"""
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        score = session_data['score']
        
        try:
            log = score.get_today_log()
        except Exception as e:
            await update.message.reply_text("❌ Ошибка: сначала /start")
            return
        
        # Создаем клавиатуру для быстрого чекина
        keyboard = [
            [
                InlineKeyboardButton("✅ Без срыва (+40)", callback_data="f no_fap"),
                InlineKeyboardButton("📱 Утро без телефона (+5)", callback_data="f no_phone")
            ],
            [
                InlineKeyboardButton("💪 Тренировка (+20)", callback_data="f workout"),
                InlineKeyboardButton("🏋️ Подтягивания", callback_data="f pullups")
            ],
            [
                InlineKeyboardButton("📚 ЕГЭ 1ч (+10)", callback_data="f study_1h"),
                InlineKeyboardButton("🍽 Голодание (+10)", callback_data="f fasting")
            ],
            [
                InlineKeyboardButton("🇬🇧 Язык 30мин (+10)", callback_data="f language"),
                InlineKeyboardButton("🧹 Порядок (+5)", callback_data="f clean")
            ],
            [
                InlineKeyboardButton("😴 Сон 7-8ч (+15)", callback_data="f sleep_good"),
                InlineKeyboardButton("📊 Мой счет", callback_data="f show_score")
            ],
            [
                InlineKeyboardButton("🆘 Кризис/Срыв", callback_data="f crisis"),
                InlineKeyboardButton("🤖 ИИ Мотивация", callback_data="f ai_motivation")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        current_score = score.calculate_daily_score(log)
        progress_bar = score.get_progress_bar(current_score)
        
        await update.message.reply_text(
            f"{progress_bar}\n\nВыбери действие:",
            reply_markup=reply_markup
        )
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка нажатий кнопок"""
        query = update.callback_query
        await query.answer()
        
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        score = session_data['score']
        ai = session_data['ai']
        db = session_data['db']
        
        data = query.data
        
        if data.startswith("f "):
            action = data[2:]
            
            if action == "no_fap":
                result = score.update_score("no_fap", True)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "no_phone":
                result = score.update_score("no_phone_morning", True)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "workout":
                result = score.update_score("workout_done", True)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "pullups":
                # Запрашиваем количество
                await query.edit_message_text("Сколько подтянулся? (напиши число)")
                context.user_data['awaiting_pullups'] = True
            
            elif action == "study_1h":
                result = score.update_score("study_hours", 1.0)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "fasting":
                result = score.update_score("intermittent_fasting", True)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "language":
                result = score.update_score("language_study_min", 30)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "clean":
                result = score.update_score("room_clean", True)
                await query.edit_message_text(f"{result['message']}\n{score.get_progress_bar(result['score'])}")
            
            elif action == "sleep_good":
                result = score.update_score("sleep_hours", 7.5)
                result2 = score.update_score("sleep_quality", "good")
                await query.edit_message_text(f"😴 Качественный сон записан!\n{score.get_progress_bar()}")
            
            elif action == "show_score":
                log = score.get_today_log()
                report = score.generate_daily_report()
                await query.edit_message_text(report)
            
            elif action == "crisis":
                await self.handle_crisis(update, context, is_callback=True)
            
            elif action == "ai_motivation":
                response = ai.get_smart_response("Дай мне мощную мотивацию сейчас")
                await query.edit_message_text(f"🤖 NEO ГОВОРИТ:\n\n{response}")
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка текстовых сообщений"""
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        score = session_data['score']
        ai = session_data['ai']
        db = session_data['db']
        
        text = update.message.text
        
        # Если ждем ввод подтягиваний
        if context.user_data.get('awaiting_pullups'):
            try:
                count = int(text)
                result = score.update_score("pullups_count", count)
                await update.message.reply_text(f"💪 {count} подтягиваний = +{int(count * 0.5)} баллов!\n{score.get_progress_bar(result['score'])}")
                context.user_data['awaiting_pullups'] = False
            except ValueError:
                await update.message.reply_text("Напиши число, например: 15")
            return
        
        # Проверка на кризисные сообщения
        crisis_keywords = ["хочу дрочить", "срываюсь", "тяга", "не могу", "помогите"]
        if any(kw in text.lower() for kw in crisis_keywords):
            await self.handle_crisis(update, context, message=text)
            return
        
        # Обычный запрос к ИИ
        response = ai.get_smart_response(text)
        await update.message.reply_text(f"🤖 NEO:\n\n{response}")
    
    async def handle_crisis(self, update: Update, context: ContextTypes.DEFAULT_TYPE, 
                           message: str = None, is_callback: bool = False):
        """Помощь в кризисной ситуации"""
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        ai = session_data['ai']
        db = session_data['db']
        
        # Логируем кризис
        user_db = db.query(User).filter_by(telegram_id=str(user.id)).first()
        
        crisis = CrisisMoment(
            user_id=user_db.id if user_db else 0,
            crisis_type="fap_urge",
            intensity=8,
            trigger=message[:200] if message else "Не указано",
            time_of_day=self._get_time_of_day(),
            day_of_week=datetime.utcnow().weekday()
        )
        db.add(crisis)
        db.commit()
        
        # Получаем умный ответ от ИИ (приоритет 1 - всегда доступен)
        crisis_message = message or "Кризис, нужна помощь"
        response = ai.get_smart_response(crisis_message)
        
        # Добавляем экстренные техники
        emergency_techniques = """
🚨 ЭКСТРЕННЫЕ ТЕХНИКИ:

1️⃣ ПРАВИЛО 10 МИНУТ
Просто подожди 10 минут. Тяга ослабнет.

2️⃣ ХОЛОДНАЯ ВОДА
Умойся ледяной водой или прими контрастный душ.

3️⃣ ОТОЖМИСЬ ДО ОТКАЗА
Физическая нагрузка переключит мозг.

4️⃣ ВЫЙДИ НА УЛИЦУ
Смена обстановки ломает паттерн.

5️⃣ ПОЗВОНИ ДРУГУ
Социальный контакт дает дофамин.

💭 ПОМНИ:
Это не ты слабый. Это твоя дофаминовая система требует легкого кайфа.
Но ты знаешь - настоящая сила в сопротивлении.

Каждый раз когда ты говоришь НЕТ искушению,
ты становишься на 1% сильнее.

ТЫ СПРАВИШЬСЯ! 💪"""
        
        full_response = f"""🔥 NEO НА СВЯЗИ!

{response}

{emergency_techniques}

Напиши через 15 минут как ты. Я здесь."""
        
        if is_callback:
            await update.callback_query.message.reply_text(full_response)
        else:
            await update.message.reply_text(full_response)
    
    def _get_time_of_day(self) -> str:
        hour = datetime.utcnow().hour
        if 6 <= hour < 12:
            return "утро"
        elif 12 <= hour < 18:
            return "день"
        elif 18 <= hour < 23:
            return "вечер"
        else:
            return "ночь"
    
    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /stats - статистика"""
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        score = session_data['score']
        
        weekly = score.get_weekly_stats()
        streak = score.get_streak_info()
        
        stats_text = f"""📊 СТАТИСТИКА

📈 ЗА НЕДЕЛЮ:
• Дней в системе: {weekly.get('days_tracked', 0)}
• Общий счет: {weekly.get('total_score', 0)} баллов
• Средний счет: {weekly.get('average_score', 0)}/100
• Отличных дней (80+): {weekly.get('days_excellent', 0)}
• Дней без срыва: {weekly.get('no_fap_days', 0)}
• Лучший день: {weekly.get('best_day', 0)}/100

🔥 СЕРИИ:
• Текущая: {streak.get('current', 0)} дней
• Рекорд: {streak.get('best', 0)} дней
{'' if not streak.get('is_new_record') else '🎉 НОВЫЙ РЕКОРД!'}

💡 СОВЕТ NEO:
{"Отличная работа! Продолжай в том же духе!" if weekly.get('average_score', 0) >= 80 else "Можешь лучше. Что мешает набирать 100?" if weekly.get('average_score', 0) < 50 else "Хороший прогресс! Фокус на слабых местах."}"""
        
        await update.message.reply_text(stats_text)
    
    async def goals(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /goals - цели"""
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        db = session_data['db']
        
        user_db = db.query(User).filter_by(telegram_id=str(user.id)).first()
        
        goals_text = f"""🎯 ТВОИ ЦЕЛИ

💰 ФИНАНСЫ:
• Цель: {user_db.monthly_income_goal:,.0f} ₽/месяц
• Закон притяжения: "Деньги приходят ко мне легко"

🏙 ГОРОД:
• Цель: {user_db.city_goal}
• Визуализируй: ты идешь по улицам Москвы

📚 ОБРАЗОВАНИЕ:
• Экзамен: {user_db.exam_goal}
• Каждый час учебы приближает тебя

🧘 ГАРМОНИЯ:
• Баланс тела и разума
• 100 баллов каждый день

✏️ Чтобы изменить цели, напиши:
/set_goal финансы 1000000
/set_goal город Санкт-Петербург"""
        
        await update.message.reply_text(goals_text)
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /help - справка"""
        help_text = """📚 КОМАНДЫ БОТА

🎯 ОСНОВНЫЕ:
/start - Начать работу
/checkin - Ежедневный чекинг
/stats - Статистика и прогресс
/goals - Мои цели

📝 ДЕЙСТВИЯ:
Через /checkin можно отметить:
• Без срыва (+40 баллов)
• Утро без телефона (+5)
• Тренировка (+20)
• Подтягивания (0.5 балла/раз)
• Учеба ЕГЭ (+10/час)
• Голодание (+10)
• Язык (+10/30мин)
• Порядок (+5)
• Качественный сон (+15)

🆘 ПОМОЩЬ:
/crisis - Экстренная помощь при тяге
/ai - Мотивация от ИИ
/patterns - Анализ моих паттернов

⚙️ НАСТРОЙКИ:
/set_goal - Изменить цель
/reset_today - Начать день заново

💡 СОВЕТЫ:
• Пиши боту когда тяжело
• Честно отмечай все действия
• Смотри статистику每周
• Используй ИИ-мотивацию разумно (лимит 5/день)

🧠 ПОМНИ:
Бот анализирует твои паттерны и предупреждает срывы.
Доверяй процессу. Ты в надежных руках."""
        
        await update.message.reply_text(help_text)
    
    async def patterns(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /patterns - анализ паттернов"""
        user = update.effective_user
        session_data = self.get_user_session(user.id)
        ai = session_data['ai']
        
        analysis = ai.analyze_patterns()
        await update.message.reply_text(analysis)
