"""
Умная система управления лимитами ИИ
Бот сам решает, когда обращаться к ИИ, основываясь на:
- Важности ситуации
- Доступных лимитах
- Паттернах пользователя
- Контексте запроса
"""

import os
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import httpx
from sqlalchemy import and_
from core.database import get_session, AIInteraction, User, CrisisMoment


class AILimiter:
    """
    Умный менеджер лимитов ИИ
    
    DeepSeek бесплатный лимит: 382000 токенов в неделю
    Стратегия: распределяем лимит разумно, приоритизируем кризисы
    """
    
    # Лимиты
    WEEKLY_TOKEN_LIMIT = int(os.getenv("WEEKLY_TOKEN_LIMIT", 382000))
    DAILY_INTERACTION_LIMIT = int(os.getenv("DAILY_AI_LIMIT", 5))
    
    # Приоритеты обращений (1 - высший, 5 - низший)
    PRIORITY_CRISIS = 1      # Кризис, срыв, суицидальные мысли
    PRIORITY_URGE = 2        # Сильное желание сорваться
    PRIORITY_ANALYSIS = 3    # Анализ паттернов, недельный отчет
    PRIORITY_MOTIVATION = 4  # Мотивация по запросу
    PRIORITY_CHAT = 5        # Обычный чат
    
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.session = get_session()
        self.api_key = os.getenv("DEEPSEEK_API_KEY")
        self.api_url = "https://api.deepseek.com/v1/chat/completions"
    
    def get_weekly_usage(self) -> Dict[str, Any]:
        """Получить использование токенов за неделю"""
        week_ago = datetime.utcnow() - timedelta(days=7)
        
        interactions = self.session.query(AIInteraction).filter(
            and_(
                AIInteraction.user_id == self.user_id,
                AIInteraction.timestamp >= week_ago
            )
        ).all()
        
        total_tokens = sum(i.tokens_total for i in interactions)
        total_interactions = len(interactions)
        
        today = datetime.utcnow().date()
        today_interactions = [i for i in interactions if i.timestamp.date() == today]
        
        return {
            "weekly_tokens": total_tokens,
            "weekly_limit": self.WEEKLY_TOKEN_LIMIT,
            "tokens_remaining": self.WEEKLY_TOKEN_LIMIT - total_tokens,
            "usage_percent": (total_tokens / self.WEEKLY_TOKEN_LIMIT) * 100,
            "daily_count": len(today_interactions),
            "daily_limit": self.DAILY_INTERACTION_LIMIT,
            "interactions_total": total_interactions
        }
    
    def should_use_ai(self, priority: int, estimated_tokens: int = 1000) -> tuple[bool, str]:
        """
        Решить, стоит ли обращаться к ИИ
        
        Возвращает: (можно_ли_использовать, причина)
        """
        usage = self.get_weekly_usage()
        
        # Проверка дневного лимита
        if usage["daily_count"] >= self.DAILY_INTERACTION_LIMIT:
            return False, f"Дневной лимит исчерпан ({self.DAILY_INTERACTION_LIMIT}/день). Попробуй завтра."
        
        # Проверка недельного лимита с буфером 10%
        if usage["tokens_remaining"] < (estimated_tokens * 1.1):
            return False, "Недельный лимит токенов почти исчерпан. Экономим для критических ситуаций."
        
        # Приоритет 1-2 (кризисы) - всегда разрешаем
        if priority <= 2:
            return True, "Кризисная ситуация - используем ИИ"
        
        # Приоритет 3 (анализ) - разрешаем если использовано < 50% лимита
        if priority == 3:
            if usage["usage_percent"] < 50:
                return True, "Анализ паттернов - важно для прогресса"
            else:
                return False, "Лимит использован более чем на 50%. Отложим анализ."
        
        # Приоритет 4 (мотивация) - разрешаем если < 70% и сегодня было < 3 обращений
        if priority == 4:
            if usage["usage_percent"] < 70 and usage["daily_count"] < 3:
                return True, "Мотивация - полезно для прогресса"
            else:
                return False, "Мотивацию можно получить из сохраненных сообщений."
        
        # Приоритет 5 (чат) - только если < 30% лимита
        if priority == 5:
            if usage["usage_percent"] < 30:
                return True, "Свободные ресурсы - поболтаем"
            else:
                return False, "Прибережем токены для важного."
        
        return False, "Недостаточно данных для решения"
    
    def log_interaction(self, prompt: str, response: str, 
                       interaction_type: str, tokens_used: int):
        """Записать взаимодействие с ИИ"""
        usage = self.get_weekly_usage()
        
        interaction = AIInteraction(
            user_id=self.user_id,
            prompt=prompt,
            response=response,
            interaction_type=interaction_type,
            prompt_tokens=len(prompt) // 4,  # Примерная оценка
            response_tokens=len(response) // 4,
            tokens_total=tokens_used,
            daily_count=usage["daily_count"] + 1,
            weekly_tokens_used=usage["weekly_tokens"] + tokens_used
        )
        
        self.session.add(interaction)
        self.session.commit()
    
    def get_smart_response(self, message: str, context: Dict = None) -> Optional[str]:
        """
        Умный запрос к ИИ с автоматическим определением приоритета
        
        Бот сам решает:
        1. Насколько важен этот запрос
        2. Стоит ли тратить токены
        3. Какой ответ будет наиболее полезен
        """
        # Определяем приоритет по ключевым словам
        crisis_keywords = ["хочу дрочить", "срываюсь", "не могу", "помогите", "тяга", "урге"]
        motivation_keywords = ["мотивация", "устал", "нет сил", "опустились руки"]
        analysis_keywords = ["проанализируй", "почему я", "какая закономерность", "паттерн"]
        
        message_lower = message.lower()
        
        if any(kw in message_lower for kw in crisis_keywords):
            priority = self.PRIORITY_URGE
            interaction_type = "crisis_help"
        elif any(kw in message_lower for kw in motivation_keywords):
            priority = self.PRIORITY_MOTIVATION
            interaction_type = "motivation"
        elif any(kw in message_lower for kw in analysis_keywords):
            priority = self.PRIORITY_ANALYSIS
            interaction_type = "analysis"
        else:
            priority = self.PRIORITY_CHAT
            interaction_type = "general"
        
        # Проверяем лимиты
        can_use, reason = self.should_use_ai(priority)
        
        if not can_use:
            # Возвращаем заранее заготовленный ответ вместо ИИ
            return self._get_fallback_response(priority, message)
        
        # Формируем умный промпт с контекстом
        full_prompt = self._build_contextual_prompt(message, context)
        
        try:
            response = self._call_deepseek(full_prompt)
            
            # Логируем
            tokens_used = len(full_prompt) // 4 + len(response) // 4
            self.log_interaction(message, response, interaction_type, tokens_used)
            
            return response
            
        except Exception as e:
            return f"ИИ временно недоступен. Но помни: {self._get_fallback_response(priority, message)}"
    
    def _build_contextual_prompt(self, message: str, context: Dict = None) -> str:
        """Построить промпт с полным контекстом о пользователе"""
        
        # Получаем данные пользователя
        user = self.session.query(User).filter_by(telegram_id=str(self.user_id)).first()
        
        # Последние 7 дней статистики
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_logs = self.session.query(DailyLog).filter(
            and_(
                DailyLog.user_id == user.id if user else 0,
                DailyLog.date >= week_ago
            )
        ).all()
        
        # Последние кризисы
        recent_crises = self.session.query(CrisisMoment).filter(
            and_(
                CrisisMoment.user_id == user.id if user else 0,
                CrisisMoment.timestamp >= week_ago
            )
        ).order_by(CrisisMoment.timestamp.desc()).limit(5).all()
        
        system_prompt = f"""Ты - Neo, личный ИИ-помощник и наставник пользователя.
Твоя цель: помочь ему достичь целей (500k рублей/месяц, Москва, ЕГЭ, гармония) через осознанность и дисциплину.

ФИЛОСОФИЯ:
- Ты как Морфеус из Матрицы - мудрый, поддерживающий, но прямой
- Используешь принципы фильма "Секрет" и закона притяжения
- Не осуждаешь за срывы, а анализируешь их
- Празднуешь победы, даже маленькие
- Говоришь как старший брат, который прошел через то же самое

ЦЕЛИ ПОЛЬЗОВАТЕЛЯ:
- Заработок: {user.monthly_income_goal if user else 500000} руб/месяц
- Город: {user.city_goal if user else 'Москва'}
- Экзамен: {user.exam_goal if user else 'ЕГЭ'}

СТАТИСТИКА ЗА НЕДЕЛЮ:
- Средние баллы в день: {sum(l.daily_score for l in recent_logs) / max(len(recent_logs), 1):.1f}/100
- Дней без срывов: {sum(1 for l in recent_logs if l.no_fap)}
- Средний сон: {sum(l.sleep_hours for l in recent_logs) / max(len(recent_logs), 1):.1f} часов
- Среднее настроение: {sum(l.mood_morning for l in recent_logs) / max(len(recent_logs), 1):.1f}/10

ПАТТЕРНЫ КРИЗИСОВ:
{chr(10).join([f"- {c.crisis_type}: {c.pattern_detected or c.trigger}" for c in recent_crises[:3]]) if recent_crises else "Пока нет данных"}

ВАЖНО:
- Ответь кратко (до 500 символов), если это не глубокий анализ
- Будь конкретным, давай actionable советы
- Используй метафоры Матрицы, если уместно
- Напоминай о целях, но не занудно
- Если видишь паттерн - укажи на него

Сообщение пользователя: {message}

Ответь как Neo:"""
        
        return system_prompt
    
    def _call_deepseek(self, prompt: str) -> str:
        """Вызов DeepSeek API"""
        if not self.api_key:
            raise Exception("API ключ не настроен")
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": "Ты - Neo, мудрый наставник из Матрицы. Помогаешь пользователю стать лучшей версией себя."},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 1000,
            "temperature": 0.7
        }
        
        with httpx.Client(timeout=30.0) as client:
            response = client.post(self.api_url, json=data, headers=headers)
            response.raise_for_status()
            result = response.json()
            return result["choices"][0]["message"]["content"]
    
    def _get_fallback_response(self, priority: int, message: str) -> str:
        """Заготовленные ответы когда ИИ недоступен"""
        
        fallbacks = {
            self.PRIORITY_CRISIS: [
                "🔥 СТОП. Глубокий вдох. Ты уже проходил через это и побеждал. Встань, пройдись, выпей воды. Это просто дофаминовая ловушка.",
                "⚡ ТРЕВОГА. Твой мозг ищет легкий дофамин. Но ты знаешь - настоящая сила в сопротивлении. 10 отжиманий прямо сейчас!",
                "🛑 КРИЗИС. Вспомни свою цель - 500k, Москва, свобода. Один срыв отдаляет тебя от этого. Ты сильнее!"
            ],
            self.PRIORITY_URGE: [
                "💪 Тяга пройдет через 10-15 минут. Просто пережди. Включи холодную воду на лицо.",
                "🎯 Напоминание: каждый раз когда ты resisting urge, ты становишься сильнее. Это как качать мышцу воли.",
                "🧠 Это не ты хочешь, это твоя дофаминовая система. Обмани её - сделай 20 приседаний."
            ],
            self.PRIORITY_MOTIVATION: [
                "🌟 Ты уже выбрался из матрицы один раз. Сможешь и снова. Вспомни тот заряд в Москве - он внутри тебя.",
                "💎 Закон притяжения: ты притягиваешь то, чем являешься. Стань тем, кто зарабатывает 500k - действуй как он уже сейчас.",
                "🚀 Каждая маленькая победа сегодня - это шаг к той жизни. 100 баллов = 1% ближе к мечте."
            ],
            self.PRIORITY_ANALYSIS: [
                "📊 Посмотри статистику за неделю в /stats. Паттерны видны в цифрах.",
                "🔍 Обычно срывы случаются когда: недосып + стресс + скука. Что из этого сейчас?",
                "📈 Твой прогресс не линейный. Спады - часть пути. Главное - общая траектория вверх."
            ],
            self.PRIORITY_CHAT: [
                "🤖 ИИ экономит токены для важных моментов. Но я здесь! Чем помочь?",
                "💬 Поболтаем позже, когда будет больше лимитов. А сейчас - действие!",
                "🎮 Хочешь челлендж на сегодня? Давай наберем 100 баллов!"
            ]
        }
        
        import random
        return random.choice(fallbacks.get(priority, fallbacks[self.PRIORITY_CHAT]))
    
    def analyze_patterns(self) -> str:
        """Автоматический анализ паттернов поведения"""
        # Получаем все кризисы
        crises = self.session.query(CrisisMoment).filter_by(user_id=self.user_id).all()
        
        if len(crises) < 3:
            return "Пока мало данных для анализа. Продолжай записывать кризисы!"
        
        # Анализируем паттерны
        day_of_week_counts = {}
        time_of_day_counts = {}
        trigger_counts = {}
        
        for crisis in crises:
            dow = crisis.day_of_week
            tod = crisis.time_of_day
            trigger = crisis.trigger.split()[0] if crisis.trigger else "unknown"
            
            day_of_week_counts[dow] = day_of_week_counts.get(dow, 0) + 1
            time_of_day_counts[tod] = time_of_day_counts.get(tod, 0) + 1
            trigger_counts[trigger] = trigger_counts.get(trigger, 0) + 1
        
        # Находим слабые места
        weak_day = max(day_of_week_counts, key=day_of_week_counts.get) if day_of_week_counts else None
        weak_time = max(time_of_day_counts, key=time_of_day_counts.get) if time_of_day_counts else None
        common_trigger = max(trigger_counts, key=trigger_counts.get) if trigger_counts else None
        
        days_ru = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
        
        analysis = f"""🔍 АНАЛИЗ ПАТТЕРНОВ:

📅 Слабый день: {days_ru[weak_day] if weak_day is not None else 'не определен'}
⏰ Слабое время: {weak_time or 'не определено'}
🎯 Частый триггер: {common_trigger or 'не определен'}

💡 РЕКОМЕНДАЦИИ:
1. В {days_ru[weak_day] if weak_day is not None else 'этот день'} будь особенно внимателен
2. Подготовь план для {weak_time or 'критического времени'} заранее
3. Избегай триггера "{common_trigger}" или имей стратегию

🧠 Помни: осознанность - первое оружие против матрицы."""
        
        return analysis
