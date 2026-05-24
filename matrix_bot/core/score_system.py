"""
Система 100 баллов - ядро мотивации
Расчет, отслеживание, визуализация прогресса
"""

from datetime import datetime, timedelta
from typing import Dict, List
from sqlalchemy import and_
from core.database import get_session, DailyLog, User, Habit


class ScoreSystem:
    """
    Система 100 баллов в день
    
    Баллы начисляются за:
    - Без мастурбации: +40
    - Подъем без телефона: +5
    - Тренировка: +20
    - Подтягивания: 0.5 * количество
    - Учеба ЕГЭ: 10 баллов/час
    - Интервальное голодание: +10
    - Язык (30 мин): +10
    - Порядок: +5
    - Качественный сон (7-8ч): +15
    """
    
    POINTS = {
        "no_fap": 40,
        "no_phone_morning": 5,
        "workout": 20,
        "pullup_per_unit": 0.5,
        "study_per_hour": 10,
        "fasting": 10,
        "language_per_30min": 10,
        "room_clean": 5,
        "good_sleep": 15,
    }
    
    MAX_SCORE = 100
    
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.session = get_session()
    
    def calculate_daily_score(self, log: DailyLog) -> int:
        """Рассчитать баллы за день"""
        score = 0
        
        # Без мастурбации
        if log.no_fap:
            score += self.POINTS["no_fap"]
        
        # Подъем без телефона
        if log.no_phone_morning:
            score += self.POINTS["no_phone_morning"]
        
        # Тренировка
        if log.workout_done:
            score += self.POINTS["workout"]
        
        # Подтягивания
        if log.pullups_count > 0:
            score += int(log.pullups_count * self.POINTS["pullup_per_unit"])
        
        # Учеба
        if log.study_hours > 0:
            score += int(log.study_hours * self.POINTS["study_per_hour"])
        
        # Голодание
        if log.intermittent_fasting:
            score += self.POINTS["fasting"]
        
        # Язык
        if log.language_study_min >= 30:
            score += self.POINTS["language_per_30min"] * (log.language_study_min // 30)
        
        # Порядок
        if log.room_clean:
            score += self.POINTS["room_clean"]
        
        # Сон
        if 7 <= log.sleep_hours <= 8 and log.sleep_quality == "good":
            score += self.POINTS["good_sleep"]
        
        return min(score, self.MAX_SCORE)  # Не больше 100
    
    def get_today_log(self) -> DailyLog:
        """Получить или создать запись за сегодня"""
        today = datetime.utcnow().date()
        
        user = self.session.query(User).filter_by(telegram_id=str(self.user_id)).first()
        if not user:
            raise Exception("Пользователь не найден")
        
        log = self.session.query(DailyLog).filter(
            and_(
                DailyLog.user_id == user.id,
                DailyLog.date >= datetime.combine(today, datetime.min.time())
            )
        ).first()
        
        if not log:
            log = DailyLog(user_id=user.id, date=datetime.utcnow())
            self.session.add(log)
            self.session.commit()
        
        return log
    
    def update_score(self, field: str, value: any) -> Dict:
        """
        Обновить поле и пересчитать баллы
        
        Возвращает: {score, message, progress}
        """
        log = self.get_today_log()
        
        # Обновляем поле
        setattr(log, field, value)
        
        # Пересчитываем
        new_score = self.calculate_daily_score(log)
        old_score = log.daily_score
        
        log.daily_score = new_score
        self.session.commit()
        
        # Сообщение
        diff = new_score - old_score
        if diff > 0:
            message = f"🔥 +{diff} баллов! Отлично!"
        elif diff < 0:
            message = f"⚠️-{abs(diff)} баллов. Не сдавайся!"
        else:
            message = "✅ Обновлено"
        
        return {
            "score": new_score,
            "max_score": self.MAX_SCORE,
            "message": message,
            "progress": new_score / self.MAX_SCORE * 100,
            "remaining": self.MAX_SCORE - new_score
        }
    
    def get_progress_bar(self, score: int = None) -> str:
        """Визуализация прогресса в виде полосы"""
        if score is None:
            log = self.get_today_log()
            score = log.daily_score
        
        filled = int(score / self.MAX_SCORE * 20)
        bar = "█" * filled + "░" * (20 - filled)
        
        emoji = "🔥" if score >= 80 else "💪" if score >= 50 else "🌱"
        
        return f"{emoji} [{bar}] {score}/{self.MAX_SCORE} ({score}%)"
    
    def get_weekly_stats(self) -> Dict:
        """Статистика за неделю"""
        week_ago = datetime.utcnow() - timedelta(days=7)
        
        user = self.session.query(User).filter_by(telegram_id=str(self.user_id)).first()
        if not user:
            return {}
        
        logs = self.session.query(DailyLog).filter(
            and_(
                DailyLog.user_id == user.id,
                DailyLog.date >= week_ago
            )
        ).all()
        
        if not logs:
            return {"message": "Нет данных за неделю"}
        
        total_score = sum(l.daily_score for l in logs)
        avg_score = total_score / len(logs)
        days_over_80 = sum(1 for l in logs if l.daily_score >= 80)
        no_fap_days = sum(1 for l in logs if l.no_fap)
        
        return {
            "days_tracked": len(logs),
            "total_score": total_score,
            "average_score": round(avg_score, 1),
            "days_excellent": days_over_80,
            "no_fap_days": no_fap_days,
            "best_day": max(l.daily_score for l in logs),
            "completion_rate": round(len(logs) / 7 * 100, 1)
        }
    
    def get_streak_info(self) -> Dict:
        """Информация о сериях (стриках)"""
        user = self.session.query(User).filter_by(telegram_id=str(self.user_id)).first()
        if not user:
            return {}
        
        # Получаем все логи по датам
        logs = self.session.query(DailyLog).filter_by(user_id=user.id)\
            .order_by(DailyLog.date.desc()).all()
        
        current_streak = 0
        best_streak = user.best_streak
        
        # Считаем текущую серию дней с 80+ баллами
        for log in logs:
            if log.daily_score >= 80:
                current_streak += 1
            else:
                break
        
        # Обновляем лучшую серию
        if current_streak > best_streak:
            user.best_streak = current_streak
            user.current_streak = current_streak
            self.session.commit()
            return {
                "current": current_streak,
                "best": current_streak,
                "is_new_record": True
            }
        
        user.current_streak = current_streak
        self.session.commit()
        
        return {
            "current": current_streak,
            "best": best_streak,
            "is_new_record": False
        }
    
    def generate_daily_report(self) -> str:
        """Генерация ежедневного отчета"""
        log = self.get_today_log()
        stats = self.get_weekly_stats()
        streak = self.get_streak_info()
        
        report = f"""📊 ОТЧЕТ ЗА СЕГОДНЯ

{self.get_progress_bar(log.daily_score)}

✅ Выполнено:
• Без срыва: {'✅' if log.no_fap else '❌'}
• Утро без телефона: {'✅' if log.no_phone_morning else '❌'}
• Тренировка: {'✅' if log.workout_done else '❌'}
• Подтягивания: {log.pullups_count} раз
• Учеба: {log.study_hours} ч
• Голодание: {'✅' if log.intermittent_fasting else '❌'}
• Язык: {log.language_study_min} мин
• Порядок: {'✅' if log.room_clean else '❌'}
• Сон: {log.sleep_hours}ч ({log.sleep_quality})

📈 ЗА НЕДЕЛЮ:
• Средний счет: {stats.get('average_score', 0)}/100
• Дней 80+: {stats.get('days_excellent', 0)}
• Дней без срыва: {stats.get('no_fap_days', 0)}

🔥 СЕРИЯ: {streak.get('current', 0)} дней (рекорд: {streak.get('best', 0)})
"""
        
        if streak.get('is_new_record'):
            report += "\n🎉 НОВЫЙ РЕКОРД! Ты мощь!"
        
        return report
