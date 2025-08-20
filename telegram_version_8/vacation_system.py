# vacation_system.py - Система отпусков (Задача 11 из ТЗ)

import asyncio
import logging
from datetime import datetime, date, timedelta
from aiogram import Bot, types, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback
import json

logger = logging.getLogger(__name__)

class VacationStates(StatesGroup):
    """Состояния для системы отпусков"""
    selecting_start_date = State()
    selecting_end_date = State()
    confirming_vacation = State()

class VacationSystem:
    def __init__(self, bot: Bot, db):
        self.bot = bot
        self.db = db
        self.calendar = SimpleCalendar()

    async def show_vacation_menu(self, callback_query: CallbackQuery):
        """Показать меню управления отпуском"""
        user_id = callback_query.from_user.id
        user = await self.db.get_user(user_id)
        
        if not user:
            await callback_query.answer("❌ Пользователь не найден")
            return
        
        vacation_start = user[11]  # vacation_start
        vacation_end = user[12]    # vacation_end
        
        # Проверяем текущий статус отпуска
        current_date = date.today()
        is_on_vacation = False
        vacation_text = ""
        
        if vacation_start and vacation_end:
            try:
                start_date = datetime.fromisoformat(vacation_start).date()
                end_date = datetime.fromisoformat(vacation_end).date()
                
                if start_date <= current_date <= end_date:
                    is_on_vacation = True
                    days_left = (end_date - current_date).days
                    vacation_text = f"\n🏖️ <b>Вы в отпуске!</b>\n📅 До окончания: {days_left} дней\n🔚 Окончание: {end_date.strftime('%d.%m.%Y')}"
                elif start_date > current_date:
                    days_until = (start_date - current_date).days
                    vacation_text = f"\n📅 <b>Запланированный отпуск</b>\n🏖️ Начало: {start_date.strftime('%d.%m.%Y')} (через {days_until} дней)\n🔚 Окончание: {end_date.strftime('%d.%m.%Y')}"
            except:
                vacation_start = None
                vacation_end = None
        
        text = f"""
🏖️ <b>Управление отпуском</b>

<b>💼 Текущий статус:</b> {'🏖️ В отпуске' if is_on_vacation else '💼 Работаю'}
{vacation_text}

<b>📋 Возможности:</b>
• Во время отпуска задания не отображаются
• Автоматический выход после окончания периода
• Уведомление за 1 день до окончания

<b>⚡ Выберите действие:</b>
        """
        
        buttons = []
        
        if is_on_vacation:
            buttons.extend([
                [InlineKeyboardButton(text="🔚 Досрочно выйти из отпуска", callback_data="end_vacation_early")],
                [InlineKeyboardButton(text="📝 Изменить даты отпуска", callback_data="modify_vacation")]
            ])
        elif vacation_start and vacation_end:
            # Есть запланированный отпуск
            buttons.extend([
                [InlineKeyboardButton(text="📝 Изменить даты", callback_data="modify_vacation")],
                [InlineKeyboardButton(text="❌ Отменить отпуск", callback_data="cancel_vacation")]
            ])
        else:
            # Нет активного отпуска
            buttons.extend([
                [InlineKeyboardButton(text="🏖️ Запланировать отпуск", callback_data="plan_vacation")]
            ])
        
        buttons.extend([
            [InlineKeyboardButton(text="📅 История отпусков", callback_data="vacation_history")],
            [InlineKeyboardButton(text="🔙 Назад к профилю", callback_data="back_to_profile")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def start_vacation_planning(self, callback_query: CallbackQuery, state: FSMContext):
        """Начать планирование отпуска"""
        text = """
🏖️ <b>Планирование отпуска</b>

Выберите дату НАЧАЛА отпуска:

<i>💡 Минимальный отпуск - 1 день
💡 Максимальный отпуск - 30 дней
💡 Нельзя планировать на прошедшие даты</i>
        """
        
        # Создаем календарь
        calendar_markup = await self.calendar.start_calendar()
        
        await callback_query.message.edit_text(
            text,
            reply_markup=calendar_markup,
            parse_mode="HTML"
        )
        
        await state.set_state(VacationStates.selecting_start_date)

    async def process_start_date(self, callback_query: CallbackQuery, state: FSMContext):
        """Обработать выбор даты начала отпуска"""
        selected, date_selected = await self.calendar.process_selection(callback_query)
        
        if selected:
            # Проверяем что дата не в прошлом
            if date_selected < date.today():
                await callback_query.answer(
                    "❌ Нельзя выбрать дату в прошлом!",
                    show_alert=True
                )
                return
            
            await state.update_data(vacation_start=date_selected.isoformat())
            
            text = f"""
🏖️ <b>Планирование отпуска</b>

✅ <b>Дата начала:</b> {date_selected.strftime('%d.%m.%Y')}

Теперь выберите дату ОКОНЧАНИЯ отпуска:

<i>💡 Отпуск не может длиться более 30 дней</i>
            """
            
            # Создаем календарь для выбора конца
            calendar_markup = await self.calendar.start_calendar(year=date_selected.year, month=date_selected.month)
            
            await callback_query.message.edit_text(
                text,
                reply_markup=calendar_markup,
                parse_mode="HTML"
            )
            
            await state.set_state(VacationStates.selecting_end_date)

    async def process_end_date(self, callback_query: CallbackQuery, state: FSMContext):
        """Обработать выбор даты окончания отпуска"""
        selected, date_selected = await self.calendar.process_selection(callback_query)
        
        if selected:
            data = await state.get_data()
            start_date = datetime.fromisoformat(data['vacation_start']).date()
            
            # Проверяем что конец после начала
            if date_selected <= start_date:
                await callback_query.answer(
                    "❌ Дата окончания должна быть после даты начала!",
                    show_alert=True
                )
                return
            
            # Проверяем продолжительность
            duration = (date_selected - start_date).days
            if duration > 30:
                await callback_query.answer(
                    "❌ Максимальная продолжительность отпуска - 30 дней!",
                    show_alert=True
                )
                return
            
            await state.update_data(vacation_end=date_selected.isoformat())
            
            text = f"""
🏖️ <b>Подтверждение отпуска</b>

<b>📅 Период отпуска:</b>
🏖️ С {start_date.strftime('%d.%m.%Y')} по {date_selected.strftime('%d.%m.%Y')}
📊 Продолжительность: {duration} дней

<b>⚠️ Важно:</b>
• Во время отпуска вы НЕ будете получать задания
• Вернуться к работе можно досрочно
• За день до окончания придет напоминание

<b>✅ Подтвердить отпуск?</b>
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_vacation"),
                    InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_vacation_setup")
                ],
                [InlineKeyboardButton(text="🔙 Изменить даты", callback_data="plan_vacation")]
            ])
            
            await callback_query.message.edit_text(
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
            
            await state.set_state(VacationStates.confirming_vacation)

    async def confirm_vacation(self, callback_query: CallbackQuery, state: FSMContext):
        """Подтвердить и сохранить отпуск"""
        data = await state.get_data()
        user_id = callback_query.from_user.id
        
        start_date = data['vacation_start']
        end_date = data['vacation_end']
        
        # Сохраняем отпуск в БД
        await self.save_vacation(user_id, start_date, end_date)
        
        start_str = datetime.fromisoformat(start_date).strftime('%d.%m.%Y')
        end_str = datetime.fromisoformat(end_date).strftime('%d.%m.%Y')
        
        text = f"""
✅ <b>Отпуск запланирован!</b>

🏖️ <b>Период:</b> {start_str} - {end_str}

<b>🎯 Что дальше:</b>
• Задания перестанут отображаться в указанный период
• За день до окончания придет напоминание
• Можете досрочно выйти через профиль

<b>😊 Хорошего отдыха!</b>
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👤 К профилю", callback_data="back_to_profile")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        await state.clear()

    async def save_vacation(self, user_id: int, start_date: str, end_date: str):
        """Сохранить отпуск в базе данных"""
        async with aiosqlite.connect(self.db.db_path) as db:
            await db.execute("""
                UPDATE users SET vacation_start = ?, vacation_end = ?
                WHERE user_id = ?
            """, (start_date, end_date, user_id))
            await db.commit()

    async def end_vacation_early(self, callback_query: CallbackQuery):
        """Досрочно завершить отпуск"""
        user_id = callback_query.from_user.id
        
        # Убираем отпуск из БД
        async with aiosqlite.connect(self.db.db_path) as db:
            await db.execute("""
                UPDATE users SET vacation_start = NULL, vacation_end = NULL
                WHERE user_id = ?
            """, (user_id,))
            await db.commit()
        
        text = """
✅ <b>Отпуск завершен!</b>

Добро пожаловать обратно на работу! 👋

Теперь вам снова будут показываться все доступные задания.

<b>🎯 Готовы к новым заданиям?</b>
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔍 Поиск заданий", callback_data="search_tasks")],
            [InlineKeyboardButton(text="👤 К профилю", callback_data="back_to_profile")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def cancel_vacation(self, callback_query: CallbackQuery):
        """Отменить запланированный отпуск"""
        user_id = callback_query.from_user.id
        
        # Убираем отпуск из БД
        async with aiosqlite.connect(self.db.db_path) as db:
            await db.execute("""
                UPDATE users SET vacation_start = NULL, vacation_end = NULL
                WHERE user_id = ?
            """, (user_id,))
            await db.commit()
        
        text = """
❌ <b>Отпуск отменен</b>

Ваш запланированный отпуск был отменен.

Задания снова отображаются в полном объеме.
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏖️ Запланировать новый", callback_data="plan_vacation")],
            [InlineKeyboardButton(text="👤 К профилю", callback_data="back_to_profile")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def check_vacation_status(self, user_id: int) -> bool:
        """Проверить находится ли пользователь в отпуске"""
        user = await self.db.get_user(user_id)
        if not user:
            return False
        
        vacation_start = user[11]
        vacation_end = user[12]
        
        if not vacation_start or not vacation_end:
            return False
        
        try:
            start_date = datetime.fromisoformat(vacation_start).date()
            end_date = datetime.fromisoformat(vacation_end).date()
            current_date = date.today()
            
            return start_date <= current_date <= end_date
        except:
            return False

    async def auto_end_expired_vacations(self):
        """Автоматически завершить истекшие отпуска"""
        async with aiosqlite.connect(self.db.db_path) as db:
            current_date = date.today().isoformat()
            
            # Находим пользователей с истекшими отпусками
            cursor = await db.execute("""
                SELECT user_id, first_name FROM users 
                WHERE vacation_end IS NOT NULL AND vacation_end < ?
            """, (current_date,))
            
            expired_users = await cursor.fetchall()
            
            # Завершаем отпуска
            await db.execute("""
                UPDATE users SET vacation_start = NULL, vacation_end = NULL
                WHERE vacation_end < ?
            """, (current_date,))
            
            await db.commit()
            
            # Уведомляем пользователей
            for user_id, first_name in expired_users:
                try:
                    await self.bot.send_message(
                        user_id,
                        f"""
✅ <b>Отпуск завершен!</b>

Привет, {first_name}! 👋

Ваш отпуск завершился. Добро пожаловать обратно на работу!

Теперь вам снова доступны все задания.
                        """,
                        parse_mode="HTML"
                    )
                except Exception as e:
                    logger.error(f"Не удалось уведомить пользователя {user_id} об окончании отпуска: {e}")

import aiosqlite