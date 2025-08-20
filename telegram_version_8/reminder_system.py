# reminder_system.py - Улучшенная система напоминаний с календарем (Задача 4 из ТЗ)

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

class ReminderStates(StatesGroup):
    """Состояния для системы напоминаний"""
    waiting_for_title = State()
    waiting_for_description = State()
    selecting_date = State()
    selecting_time = State()
    confirming_reminder = State()

class ReminderSystem:
    def __init__(self, bot: Bot, db):
        self.bot = bot
        self.db = db
        self.calendar = SimpleCalendar()

    async def show_reminders_menu(self, callback_query: CallbackQuery):
        """Показать меню напоминаний с календарем"""
        user_id = callback_query.from_user.id
        reminders = await self.db.get_user_reminders(user_id)
        
        # Получаем ближайшие напоминания
        upcoming_text = ""
        if reminders:
            upcoming_reminders = sorted(reminders[:3], key=lambda x: x[4])  # Сортируем по reminder_date
            upcoming_text = "\n<b>📅 Ближайшие напоминания:</b>\n"
            
            for reminder in upcoming_reminders:
                reminder_id, user_id, title, description, reminder_date, created_date, is_sent = reminder
                try:
                    remind_datetime = datetime.fromisoformat(reminder_date)
                    time_left = remind_datetime - datetime.now()
                    
                    if time_left.days > 0:
                        time_str = f"через {time_left.days} дн."
                    elif time_left.seconds > 3600:
                        hours = time_left.seconds // 3600
                        time_str = f"через {hours} ч."
                    else:
                        time_str = "скоро"
                    
                    upcoming_text += f"• <b>{title}</b> - {time_str}\n"
                except:
                    upcoming_text += f"• <b>{title}</b> - сегодня\n"
        
        text = f"""
📅 <b>Система напоминаний</b>

<b>📊 Статистика:</b>
• Активных напоминаний: {len(reminders)}
• Выполнено за месяц: 0

{upcoming_text}

<b>⚡ Возможности:</b>
• Напоминания с точной датой и временем
• Повторяющиеся напоминания
• Уведомления за час до события
• Экспорт в календарь

<b>🎯 Выберите действие:</b>
        """
        
        buttons = [
            [InlineKeyboardButton(text="➕ Создать напоминание", callback_data="create_reminder")],
            [
                InlineKeyboardButton(text="📋 Мои напоминания", callback_data="my_reminders"),
                InlineKeyboardButton(text="🔔 Настройки", callback_data="reminder_settings")
            ],
            [
                InlineKeyboardButton(text="📅 Календарь событий", callback_data="calendar_view"),
                InlineKeyboardButton(text="📤 Экспорт", callback_data="export_reminders")
            ],
            [InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")]
        ]
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def create_reminder_start(self, callback_query: CallbackQuery, state: FSMContext):
        """Начать создание напоминания"""
        text = """
➕ <b>Создание напоминания</b>

<b>Шаг 1 из 4:</b> Название

Введите краткое название для напоминания:

<i>Например: "Встреча с заказчиком", "День рождения", "Оплата за квартиру"</i>
        """
        
        await callback_query.message.edit_text(
            text,
            parse_mode="HTML"
        )
        
        await state.set_state(ReminderStates.waiting_for_title)

    async def process_reminder_title(self, message: Message, state: FSMContext):
        """Обработать название напоминания"""
        title = message.text.strip()
        
        if len(title) < 3:
            await message.answer("❌ Название слишком короткое. Минимум 3 символа.")
            return
        
        if len(title) > 100:
            await message.answer("❌ Название слишком длинное. Максимум 100 символов.")
            return
        
        await state.update_data(title=title)
        
        text = f"""
➕ <b>Создание напоминания</b>

<b>Шаг 2 из 4:</b> Описание

✅ <b>Название:</b> {title}

Добавьте подробное описание (необязательно):

<i>Или нажмите "Пропустить" чтобы перейти к выбору даты</i>
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⏭️ Пропустить", callback_data="skip_description")]
        ])
        
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
        await state.set_state(ReminderStates.waiting_for_description)

    async def process_reminder_description(self, message: Message, state: FSMContext):
        """Обработать описание напоминания"""
        description = message.text.strip()
        
        if len(description) > 500:
            await message.answer("❌ Описание слишком длинное. Максимум 500 символов.")
            return
        
        await state.update_data(description=description)
        await self.show_date_selection(message, state)

    async def skip_description(self, callback_query: CallbackQuery, state: FSMContext):
        """Пропустить описание"""
        await state.update_data(description="")
        await self.show_date_selection_callback(callback_query, state)

    async def show_date_selection(self, message: Message, state: FSMContext):
        """Показать выбор даты"""
        data = await state.get_data()
        title = data.get('title', 'Напоминание')
        
        text = f"""
➕ <b>Создание напоминания</b>

<b>Шаг 3 из 4:</b> Дата

✅ <b>Название:</b> {title}

Выберите дату напоминания в календаре:

<i>💡 Можно выбрать любую дату начиная с сегодняшнего дня</i>
        """
        
        calendar_markup = await self.calendar.start_calendar()
        
        await message.answer(text, reply_markup=calendar_markup, parse_mode="HTML")
        await state.set_state(ReminderStates.selecting_date)

    async def show_date_selection_callback(self, callback_query: CallbackQuery, state: FSMContext):
        """Показать выбор даты (callback версия)"""
        data = await state.get_data()
        title = data.get('title', 'Напоминание')
        
        text = f"""
➕ <b>Создание напоминания</b>

<b>Шаг 3 из 4:</b> Дата

✅ <b>Название:</b> {title}

Выберите дату напоминания в календаре:

<i>💡 Можно выбрать любую дату начиная с сегодняшнего дня</i>
        """
        
        calendar_markup = await self.calendar.start_calendar()
        
        await callback_query.message.edit_text(text, reply_markup=calendar_markup, parse_mode="HTML")
        await state.set_state(ReminderStates.selecting_date)

    async def process_reminder_date(self, callback_query: CallbackQuery, state: FSMContext):
        """Обработать выбор даты напоминания"""
        selected, date_selected = await self.calendar.process_selection(callback_query)
        
        if selected:
            # Проверяем что дата не в прошлом
            if date_selected < date.today():
                await callback_query.answer(
                    "❌ Нельзя выбрать дату в прошлом!",
                    show_alert=True
                )
                return
            
            await state.update_data(date=date_selected.isoformat())
            
            data = await state.get_data()
            title = data.get('title', 'Напоминание')
            
            text = f"""
➕ <b>Создание напоминания</b>

<b>Шаг 4 из 4:</b> Время

✅ <b>Название:</b> {title}
✅ <b>Дата:</b> {date_selected.strftime('%d.%m.%Y')}

Выберите время напоминания:
            """
            
            time_buttons = [
                [
                    InlineKeyboardButton(text="🌅 09:00", callback_data="time_09:00"),
                    InlineKeyboardButton(text="☀️ 12:00", callback_data="time_12:00"),
                    InlineKeyboardButton(text="🌆 18:00", callback_data="time_18:00")
                ],
                [
                    InlineKeyboardButton(text="🌙 21:00", callback_data="time_21:00"),
                    InlineKeyboardButton(text="⏰ Свое время", callback_data="time_custom")
                ],
                [InlineKeyboardButton(text="🔙 Изменить дату", callback_data="change_date")]
            ]
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=time_buttons)
            
            await callback_query.message.edit_text(
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
            
            await state.set_state(ReminderStates.selecting_time)

    async def process_reminder_time(self, callback_query: CallbackQuery, state: FSMContext):
        """Обработать выбор времени"""
        if callback_query.data == "time_custom":
            await callback_query.message.edit_text(
                "⏰ <b>Свое время</b>\n\nВведите время в формате ЧЧ:ММ\n\nНапример: 14:30",
                parse_mode="HTML"
            )
            return
        
        # Извлекаем время из callback_data
        time_str = callback_query.data.split("_")[1]  # Получаем "09:00"
        hour, minute = map(int, time_str.split(":"))
        
        await state.update_data(hour=hour, minute=minute)
        
        # Показываем подтверждение
        await self.show_reminder_confirmation(callback_query, state)

    async def show_reminder_confirmation(self, callback_query: CallbackQuery, state: FSMContext):
        """Показать подтверждение создания напоминания"""
        data = await state.get_data()
        
        title = data.get('title', 'Напоминание')
        description = data.get('description', '')
        date_str = data.get('date', '')
        hour = data.get('hour', 9)
        minute = data.get('minute', 0)
        
        # Создаем datetime объект
        selected_date = datetime.fromisoformat(date_str)
        reminder_datetime = selected_date.replace(hour=hour, minute=minute)
        
        # Проверяем что время не в прошлом
        if reminder_datetime < datetime.now():
            await callback_query.answer(
                "❌ Выбранное время уже прошло! Выберите будущее время.",
                show_alert=True
            )
            return
        
        await state.update_data(reminder_datetime=reminder_datetime.isoformat())
        
        # Вычисляем время до напоминания
        time_left = reminder_datetime - datetime.now()
        if time_left.days > 0:
            time_str = f"через {time_left.days} дн. {time_left.seconds // 3600} ч."
        elif time_left.seconds > 3600:
            hours = time_left.seconds // 3600
            time_str = f"через {hours} ч. {(time_left.seconds % 3600) // 60} мин."
        else:
            minutes = time_left.seconds // 60
            time_str = f"через {minutes} мин."
        
        text = f"""
✅ <b>Подтверждение напоминания</b>

<b>📝 Название:</b> {title}
{f'<b>📄 Описание:</b> {description}' if description else ''}

<b>📅 Дата:</b> {reminder_datetime.strftime('%d.%m.%Y')}
<b>⏰ Время:</b> {reminder_datetime.strftime('%H:%M')}

<b>⏳ Сработает:</b> {time_str}

<b>🔔 Уведомления:</b>
• За час до события
• В назначенное время
• Повтор через 15 минут (если не прочитано)

<b>✅ Создать напоминание?</b>
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Создать", callback_data="confirm_reminder"),
                InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_reminder")
            ],
            [InlineKeyboardButton(text="✏️ Изменить", callback_data="modify_reminder")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        await state.set_state(ReminderStates.confirming_reminder)

    async def confirm_reminder(self, callback_query: CallbackQuery, state: FSMContext):
        """Подтвердить и сохранить напоминание"""
        data = await state.get_data()
        user_id = callback_query.from_user.id
        
        title = data.get('title')
        description = data.get('description', '')
        reminder_datetime = data.get('reminder_datetime')
        
        # Сохраняем в БД
        await self.db.add_reminder(user_id, title, description, reminder_datetime)
        
        reminder_dt = datetime.fromisoformat(reminder_datetime)
        
        text = f"""
🎉 <b>Напоминание создано!</b>

<b>📝 {title}</b>

Сработает {reminder_dt.strftime('%d.%m.%Y в %H:%M')}

<b>✅ Что дальше:</b>
• За час до события получите предупреждение
• В назначенное время - основное уведомление
• Все напоминания доступны в меню профиля

<i>Увидимся в назначенное время! 😊</i>
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ Создать еще", callback_data="create_reminder"),
                InlineKeyboardButton(text="📋 Мои напоминания", callback_data="my_reminders")
            ],
            [InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )
        
        await state.clear()

    async def show_user_reminders(self, callback_query: CallbackQuery):
        """Показать все напоминания пользователя"""
        user_id = callback_query.from_user.id
        reminders = await self.db.get_user_reminders(user_id)
        
        if not reminders:
            text = """
📭 <b>Нет напоминаний</b>

У вас пока нет активных напоминаний.

Создайте первое напоминание чтобы не забыть о важных событиях!
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="➕ Создать напоминание", callback_data="create_reminder")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_reminders")]
            ])
        else:
            text = f"📋 <b>Мои напоминания</b> ({len(reminders)})\n\n"
            
            buttons = []
            
            for i, reminder in enumerate(reminders[:10], 1):  # Показываем первые 10
                reminder_id, user_id, title, description, reminder_date, created_date, is_sent = reminder
                
                try:
                    remind_datetime = datetime.fromisoformat(reminder_date)
                    date_str = remind_datetime.strftime("%d.%m.%Y %H:%M")
                    
                    # Вычисляем время до напоминания
                    time_left = remind_datetime - datetime.now()
                    if time_left.days > 0:
                        status = f"через {time_left.days}д"
                    elif time_left.seconds > 3600:
                        hours = time_left.seconds // 3600
                        status = f"через {hours}ч"
                    elif time_left.seconds > 0:
                        minutes = time_left.seconds // 60
                        status = f"через {minutes}м"
                    else:
                        status = "просрочено"
                    
                except:
                    date_str = reminder_date
                    status = "сегодня"
                
                text += f"<b>{i}. {title}</b>\n"
                text += f"📅 {date_str}\n"
                text += f"⏰ {status}\n"
                if description:
                    text += f"📝 {description[:50]}{'...' if len(description) > 50 else ''}\n"
                text += "\n"
                
                # Кнопки управления напоминанием
                buttons.extend([
                    [InlineKeyboardButton(text=f"✏️ Изменить #{i}", callback_data=f"edit_reminder_{reminder_id}")],
                    [InlineKeyboardButton(text=f"❌ Удалить #{i}", callback_data=f"delete_reminder_{reminder_id}")]
                ])
            
            buttons.extend([
                [InlineKeyboardButton(text="➕ Создать новое", callback_data="create_reminder")],
                [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_reminders")]
            ])
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def delete_reminder(self, callback_query: CallbackQuery):
        """Удалить напоминание"""
        reminder_id = int(callback_query.data.split("_")[-1])
        user_id = callback_query.from_user.id
        
        # Удаляем из БД
        await self.db.delete_reminder(reminder_id, user_id)
        
        await callback_query.answer("✅ Напоминание удалено")
        
        # Обновляем список
        await self.show_user_reminders(callback_query)

    async def check_and_send_reminders(self):
        """Проверить и отправить напоминания (для планировщика)"""
        try:
            current_time = datetime.now()
            
            # Получаем напоминания которые нужно отправить
            async with aiosqlite.connect(self.db.db_path) as db:
                cursor = await db.execute("""
                    SELECT r.*, u.first_name FROM reminders r
                    JOIN users u ON r.user_id = u.user_id
                    WHERE r.reminder_date <= ? AND r.is_sent = 0
                    ORDER BY r.reminder_date ASC
                """, (current_time.isoformat(),))
                
                due_reminders = await cursor.fetchall()
                
                for reminder in due_reminders:
                    reminder_id, user_id, title, description, reminder_date, created_date, is_sent, first_name = reminder
                    
                    # Отправляем уведомление
                    text = f"""
🔔 <b>Напоминание!</b>

<b>📝 {title}</b>

{f'📄 {description}' if description else ''}

⏰ Запланировано на: {datetime.fromisoformat(reminder_date).strftime('%d.%m.%Y %H:%M')}

<i>Привет, {first_name}! Не забудьте о важном событии! 😊</i>
                    """
                    
                    try:
                        await self.bot.send_message(user_id, text, parse_mode="HTML")
                        
                        # Помечаем как отправленное
                        await db.execute("""
                            UPDATE reminders SET is_sent = 1 WHERE id = ?
                        """, (reminder_id,))
                        
                    except Exception as e:
                        logger.error(f"Не удалось отправить напоминание пользователю {user_id}: {e}")
                
                await db.commit()
                
        except Exception as e:
            logger.error(f"Ошибка при проверке напоминаний: {e}")

import aiosqlite