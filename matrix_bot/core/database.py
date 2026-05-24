"""
База данных для хранения всех данных пользователя
Паттерны, срывы, победы, прогресс - всё сохраняется для анализа
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

Base = declarative_base()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///matrix_bot.db")

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


class User(Base):
    """Основной профиль пользователя"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(String, unique=True, nullable=False)
    username = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Цели
    monthly_income_goal = Column(Float, default=500000.0)  # 500k рублей
    city_goal = Column(String, default="Москва")
    exam_goal = Column(String, default="ЕГЭ")
    
    # Статистика
    total_score = Column(Integer, default=0)
    current_streak = Column(Integer, default=0)
    best_streak = Column(Integer, default=0)
    
    # Связи
    daily_logs = relationship("DailyLog", back_populates="user", cascade="all, delete-orphan")
    habits = relationship("Habit", back_populates="user", cascade="all, delete-orphan")
    crisis_moments = relationship("CrisisMoment", back_populates="user", cascade="all, delete-orphan")
    ai_interactions = relationship("AIInteraction", back_populates="user", cascade="all, delete-orphan")


class DailyLog(Base):
    """Ежедневные записи и чекины"""
    __tablename__ = "daily_logs"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Баллы за день
    daily_score = Column(Integer, default=0)
    max_possible_score = Column(Integer, default=100)
    
    # Основные привычки
    no_fap = Column(Boolean, default=False)  # Без мастурбации (+40 баллов)
    no_phone_morning = Column(Boolean, default=False)  # Подъем без телефона (+5)
    workout_done = Column(Boolean, default=False)  # Тренировка (+20)
    pullups_count = Column(Integer, default=0)  # Подтягивания (0.5 * count)
    study_hours = Column(Float, default=0.0)  # Часы учебы ЕГЭ (10 баллов/час)
    intermittent_fasting = Column(Boolean, default=False)  # Интервальное голодание (+10)
    language_study_min = Column(Integer, default=0)  # Минут языка (10 баллов за 30мин)
    room_clean = Column(Boolean, default=False)  # Порядок в комнате (+5)
    
    # Сон (с Huawei Watch)
    sleep_hours = Column(Float, default=0.0)
    sleep_quality = Column(String, default="unknown")  # good/average/bad
    sleep_score = Column(Integer, default=0)  # +15 за качественный сон 7-8ч
    
    # Настроение и состояние
    mood_morning = Column(Integer, default=5)  # 1-10
    mood_evening = Column(Integer, default=5)
    energy_level = Column(Integer, default=5)  # 1-10
    stress_level = Column(Integer, default=5)  # 1-10
    
    # Чекины в течение дня
    checkins = Column(JSON, default=list)  # [{"time": "14:00", "mood": 7, "note": "..."}]
    
    # Срывы и победы
    relapse = Column(Boolean, default=False)
    relapse_reason = Column(Text, default="")
    big_win = Column(Text, default="")  # Описание большой победы дня
    
    # ИИ взаимодействия
    ai_motivation_used = Column(Boolean, default=False)
    ai_crisis_help = Column(Boolean, default=False)
    
    user = relationship("User", back_populates="daily_logs")


class Habit(Base):
    """Трекер привычек с историей"""
    __tablename__ = "habits"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text)
    points = Column(Integer, default=0)  # Сколько баллов дает
    
    # Статистика
    total_completions = Column(Integer, default=0)
    current_streak = Column(Integer, default=0)
    best_streak = Column(Integer, default=0)
    last_completed = Column(DateTime)
    
    # Паттерны
    completion_rate = Column(Float, default=0.0)  # Процент выполнения
    weak_days = Column(JSON, default=list)  # [0, 3, 6] - дни недели когда сложно (Пн, Чт, Вс)
    
    user = relationship("User", back_populates="habits")


class CrisisMoment(Base):
    """Запись кризисных моментов и срывов для анализа паттернов"""
    __tablename__ = "crisis_moments"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Тип кризиса
    crisis_type = Column(String)  # fap_urge, procrastination, anger, sadness, anxiety
    intensity = Column(Integer, default=5)  # 1-10
    
    # Контекст
    trigger = Column(Text)  # Что спровоцировало
    location = Column(String)  # Где был
    time_of_day = Column(String)  # утро/день/вечер/ночь
    day_of_week = Column(Integer)  # 0-6
    days_since_last_relapse = Column(Integer, default=0)
    
    # Предшествующие дни
    previous_mood_avg = Column(Float, default=5.0)
    previous_sleep_avg = Column(Float, default=7.0)
    previous_stress_avg = Column(Float, default=5.0)
    
    # Исход
    outcome = Column(String)  # resisted, relapsed, partially_resisted
    strategy_used = Column(Text)  # Что помогло или не помогло
    
    # ИИ анализ
    ai_analysis = Column(Text)
    pattern_detected = Column(Text)  # "Срывы чаще по выходным после недосыпа"
    
    user = relationship("User", back_populates="crisis_moments")


class AIInteraction(Base):
    """Лог всех обращений к ИИ для контроля лимитов"""
    __tablename__ = "ai_interactions"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Запрос
    prompt = Column(Text, nullable=False)
    prompt_tokens = Column(Integer, default=0)
    
    # Ответ
    response = Column(Text)
    response_tokens = Column(Integer, default=0)
    
    # Тип обращения
    interaction_type = Column(String)  # motivation, crisis_help, analysis, general
    tokens_total = Column(Integer, default=0)
    
    # Лимиты
    daily_count = Column(Integer, default=1)  # Какое по счету сегодня
    weekly_tokens_used = Column(Integer, default=0)
    
    user = relationship("User", back_populates="ai_interactions")


class Goal(Base):
    """Цели пользователя с прогрессом"""
    __tablename__ = "goals"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    name = Column(String, nullable=False)
    description = Column(Text)
    category = Column(String)  # finance, education, health, relationships, spiritual
    
    # Прогресс
    target_value = Column(Float)
    current_value = Column(Float, default=0.0)
    unit = Column(String)  # rubles, hours, kg, etc.
    
    # Дедлайны
    deadline = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Визуализация
    vision_board_url = Column(String)  # Ссылка на картинку цели
    
    # Закон притяжения
    affirmation = Column(Text)  # "Я зарабатываю 500k в месяц легко"
    visualization_active = Column(Boolean, default=True)
    
    is_active = Column(Boolean, default=True)
    completed_at = Column(DateTime)


def init_db():
    """Инициализация базы данных"""
    Base.metadata.create_all(bind=engine)
    print("✅ База данных инициализирована")


def get_session():
    """Получение сессии БД"""
    return SessionLocal()
