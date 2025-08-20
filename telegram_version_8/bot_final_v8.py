"""
MoveSPB Telegram Bot - Версия 8 (Фаза 2)
========================================

🎉 НОВЫЕ ВОЗМОЖНОСТИ ФАЗЫ 2:
✅ Система отпусков с календарем
✅ Улучшенные напоминания с календарем  
✅ Усовершенствованная навигация и возвраты
✅ Исправления текстовых ошибок
✅ Добавлена станция "Горный институт"
✅ Исправлена станция "Чёрная речка"
✅ Размеры кузова водителя в метрах (было в см)
✅ Планировщик для автоматических задач

СОХРАНЕННЫЕ ВОЗМОЖНОСТИ ФАЗЫ 1:
✅ Система модерации заданий с двойными ценами
✅ Полноценная чат-система (общие чаты, поддержка, споры)
✅ Статус "проверенный" исполнитель  
✅ Управление ролями (6 ролей)
✅ Эмодзи в кнопках и навигация
"""

import asyncio
import logging
import os
import json
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback

# Импорты наших модулей
from database import Database
from database_extended import DatabaseExtensions
from database_chat import DatabaseChat
from keyboards import *
from keyboards_extended import *
from updated_keyboards import *
from text_corrections import *
from bot_moderation import (
    TaskModerationSystem, ModerationStates, 
    handle_set_customer_price, handle_set_worker_price,
    process_customer_price, process_worker_price
)
from chat_system import ChatSystem, ChatStates, AdminChatManagement

# Новые системы Фазы 2
from vacation_system import VacationSystem, VacationStates
from reminder_system import ReminderSystem, ReminderStates
from navigation_system import NavigationSystem

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=os.getenv('BOT_TOKEN'))
dp = Dispatcher(storage=MemoryStorage())
db = Database()
db_ext = DatabaseExtensions()
db_chat = DatabaseChat()

# Глобальные переменные для пагинации
TASKS_PER_PAGE = 3

# Состояния для FSM (расширенные)
class TaskCreationStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_price = State()
    waiting_for_location = State()
    waiting_for_category = State()
    waiting_for_hours = State()
    waiting_for_roles = State()
    waiting_for_count = State()

class ProfileStates(StatesGroup):
    waiting_for_phone = State()
    waiting_for_name = State()
    editing_field = State()

class NotesStates(StatesGroup):
    waiting_for_note = State()

# Инициализация систем
moderation_system = TaskModerationSystem(bot, db_ext)
chat_system = ChatSystem(bot, db_chat)
admin_chat = AdminChatManagement(bot, db_chat)

# Новые системы Фазы 2
vacation_system = VacationSystem(bot, db)
reminder_system = ReminderSystem(bot, db)
navigation_system = NavigationSystem(bot, db)

# Временное хранилище данных пользователей
user_data = {}

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start с улучшениями Фазы 2"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    
    # Добавляем пользователя в БД
    await db.add_user(user_id, username, first_name)
    
    # Получаем тип пользователя для кастомизации интерфейса
    user = await db.get_user(user_id)
    user_type = user[7] if user else 'worker'
    
    welcome_text = f"""
🎉 <b>Добро пожаловать в MoveSPB v8!</b>

Привет, {first_name}! 👋

Я помогу тебе найти работу грузчика, переезды и другие задания в Санкт-Петербурге.

<b>🔥 Новинки версии 8:</b>
🏖️ Система отпусков с календарем
📅 Улучшенные напоминания с календарем
🔄 Усовершенствованная навигация
✅ Исправлены все текстовые ошибки
🚇 Добавлено метро "Горный институт"
📏 Размеры кузова теперь в метрах

<b>💪 Проверенные возможности:</b>
💬 Продвинутая чат-система
🔍 Модерация заданий с двойными ценами
✅ Статус "проверенный" исполнитель
🎭 Управление ролями (6 специализаций)
🔔 Умные уведомления

<b>⚡ Готовы начать?</b>
<i>Выберите нужный раздел в меню:</i>
    """
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard_with_admin(user_type),
        parse_mode="HTML"
    )

# ========================= НАВИГАЦИЯ И ВОЗВРАТЫ (ФАЗА 2) =========================

@dp.callback_query(F.data.startswith("back_to_"))
async def handle_navigation(callback_query: CallbackQuery, state: FSMContext):
    """Универсальный обработчик навигации и возвратов"""
    await navigation_system.handle_back_navigation(callback_query, state)

@dp.callback_query(F.data == "show_profile")
async def show_profile_callback(callback_query: CallbackQuery):
    """Показать профиль через callback"""
    await navigation_system.show_profile(callback_query)

@dp.callback_query(F.data == "search_tasks")
async def search_tasks_callback(callback_query: CallbackQuery):
    """Поиск заданий через callback"""
    await navigation_system.show_tasks_list(callback_query, page=0)

@dp.callback_query(F.data.startswith("tasks_page_"))
async def tasks_page_navigation(callback_query: CallbackQuery):
    """Навигация по страницам заданий"""
    page = int(callback_query.data.split("_")[-1])
    await navigation_system.show_tasks_list(callback_query, page=page)

@dp.callback_query(F.data == "refresh_tasks")
async def refresh_tasks(callback_query: CallbackQuery):
    """Обновить список заданий"""
    await navigation_system.show_tasks_list(callback_query, page=0)

@dp.callback_query(F.data == "show_help")
async def show_help_callback(callback_query: CallbackQuery):
    """Показать помощь"""
    await navigation_system.show_help(callback_query)

# ========================= СИСТЕМА ОТПУСКОВ (ФАЗА 2) =========================

@dp.callback_query(F.data == "vacation_settings")
async def show_vacation_settings(callback_query: CallbackQuery):
    """Показать настройки отпуска"""
    await vacation_system.show_vacation_menu(callback_query)

@dp.callback_query(F.data == "plan_vacation")
async def plan_vacation(callback_query: CallbackQuery, state: FSMContext):
    """Запланировать отпуск"""
    await vacation_system.start_vacation_planning(callback_query, state)

@dp.callback_query(F.data == "end_vacation_early")
async def end_vacation_early(callback_query: CallbackQuery):
    """Досрочно завершить отпуск"""
    await vacation_system.end_vacation_early(callback_query)

@dp.callback_query(F.data == "cancel_vacation")
async def cancel_vacation(callback_query: CallbackQuery):
    """Отменить запланированный отпуск"""
    await vacation_system.cancel_vacation(callback_query)

@dp.callback_query(F.data == "confirm_vacation")
async def confirm_vacation(callback_query: CallbackQuery, state: FSMContext):
    """Подтвердить отпуск"""
    await vacation_system.confirm_vacation(callback_query, state)

# Обработка календаря для отпусков
@dp.callback_query(SimpleCalendarCallback.filter(), VacationStates.selecting_start_date)
async def vacation_start_date_selected(callback_query: CallbackQuery, state: FSMContext):
    """Обработка выбора даты начала отпуска"""
    await vacation_system.process_start_date(callback_query, state)

@dp.callback_query(SimpleCalendarCallback.filter(), VacationStates.selecting_end_date)
async def vacation_end_date_selected(callback_query: CallbackQuery, state: FSMContext):
    """Обработка выбора даты окончания отпуска"""
    await vacation_system.process_end_date(callback_query, state)

# ========================= СИСТЕМА НАПОМИНАНИЙ (ФАЗА 2) =========================

@dp.message(F.text == "📅 Напоминания")
async def show_reminders_message(message: Message):
    """Показать напоминания через текстовое сообщение"""
    class FakeCallback:
        def __init__(self, message):
            self.message = message
            self.from_user = message.from_user
    
    fake_callback = FakeCallback(message)
    await reminder_system.show_reminders_menu(fake_callback)

@dp.callback_query(F.data == "show_reminders")
async def show_reminders_callback(callback_query: CallbackQuery):
    """Показать меню напоминаний"""
    await reminder_system.show_reminders_menu(callback_query)

@dp.callback_query(F.data == "create_reminder")
async def create_reminder(callback_query: CallbackQuery, state: FSMContext):
    """Создать напоминание"""
    await reminder_system.create_reminder_start(callback_query, state)

@dp.callback_query(F.data == "my_reminders")
async def my_reminders(callback_query: CallbackQuery):
    """Мои напоминания"""
    await reminder_system.show_user_reminders(callback_query)

@dp.callback_query(F.data.startswith("delete_reminder_"))
async def delete_reminder(callback_query: CallbackQuery):
    """Удалить напоминание"""
    await reminder_system.delete_reminder(callback_query)

@dp.callback_query(F.data == "skip_description")
async def skip_reminder_description(callback_query: CallbackQuery, state: FSMContext):
    """Пропустить описание напоминания"""
    await reminder_system.skip_description(callback_query, state)

@dp.callback_query(F.data.startswith("time_"))
async def process_reminder_time(callback_query: CallbackQuery, state: FSMContext):
    """Обработать выбор времени напоминания"""
    await reminder_system.process_reminder_time(callback_query, state)

@dp.callback_query(F.data == "confirm_reminder")
async def confirm_reminder(callback_query: CallbackQuery, state: FSMContext):
    """Подтвердить создание напоминания"""
    await reminder_system.confirm_reminder(callback_query, state)

# Состояния для напоминаний
@dp.message(ReminderStates.waiting_for_title)
async def reminder_title_received(message: Message, state: FSMContext):
    """Обработка названия напоминания"""
    await reminder_system.process_reminder_title(message, state)

@dp.message(ReminderStates.waiting_for_description)
async def reminder_description_received(message: Message, state: FSMContext):
    """Обработка описания напоминания"""
    await reminder_system.process_reminder_description(message, state)

# Обработка календаря для напоминаний
@dp.callback_query(SimpleCalendarCallback.filter(), ReminderStates.selecting_date)
async def reminder_date_selected(callback_query: CallbackQuery, state: FSMContext):
    """Обработка выбора даты напоминания"""
    await reminder_system.process_reminder_date(callback_query, state)

# ========================= АДМИНИСТРИРОВАНИЕ =========================

@dp.message(F.text == "👑 Панель админа")
async def admin_panel(message: Message):
    """Панель администратора с улучшенной статистикой"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user[7] != 'admin':
        await message.answer("❌ У вас нет прав доступа к этому разделу")
        return
    
    # Получаем статистику
    pending_tasks = await db.get_tasks_for_moderation()
    total_users = len(await db_ext.get_users_by_type('worker')) + len(await db_ext.get_users_by_type('customer'))
    verified_workers = await db_ext.get_verified_workers_count()
    active_chats = 0  # TODO: реализовать подсчет активных чатов
    
    text = f"""
👑 <b>Панель администратора v8</b>

📊 <b>Статистика системы:</b>
• 📋 Заданий на модерацию: {len(pending_tasks)}
• 👥 Всего пользователей: {total_users}
• ✅ Проверенных работников: {verified_workers}
• 💬 Активных чатов: {active_chats}

<b>🔥 Новые возможности v8:</b>
• 🏖️ Управление отпусками пользователей
• 📅 Система напоминаний
• 🔄 Улучшенная навигация
• 📝 Исправления текстов и станций метро

<b>🛠️ Доступные функции:</b>
• Модерация заданий с двойными ценами  
• Управление чатами и спорами
• Массовая рассылка уведомлений
• Статистика и аналитика
• Экспорт данных

<b>🎯 Выберите действие:</b>
    """
    
    await message.answer(
        text,
        reply_markup=get_admin_moderation_keyboard(),
        parse_mode="HTML"
    )

# ========================= МОДЕРАЦИЯ =========================

@dp.callback_query(F.data == "moderation_queue")
async def show_moderation_queue(callback_query: CallbackQuery):
    await moderation_system.show_moderation_queue(callback_query)

@dp.callback_query(F.data.startswith("moderate_task_"))
async def start_task_moderation(callback_query: CallbackQuery):
    await moderation_system.start_task_moderation(callback_query)

@dp.callback_query(F.data.startswith("approve_task_"))
async def approve_task(callback_query: CallbackQuery):
    await moderation_system.approve_task(callback_query)

@dp.callback_query(F.data.startswith("reject_task_"))
async def reject_task(callback_query: CallbackQuery):
    await moderation_system.reject_task(callback_query)

@dp.callback_query(F.data.startswith("set_customer_price_"))
async def set_customer_price(callback_query: CallbackQuery, state: FSMContext):
    await handle_set_customer_price(callback_query, state)

@dp.callback_query(F.data.startswith("set_worker_price_"))
async def set_worker_price(callback_query: CallbackQuery, state: FSMContext):
    await handle_set_worker_price(callback_query, state)

@dp.message(ModerationStates.setting_price_customer)
async def customer_price_input(message: Message, state: FSMContext):
    await process_customer_price(message, state, db_ext)

@dp.message(ModerationStates.setting_price_worker)
async def worker_price_input(message: Message, state: FSMContext):
    await process_worker_price(message, state, db_ext)

# ========================= ЧАТЫ И ОБЩЕНИЕ =========================

@dp.callback_query(F.data.startswith("task_chats_"))
async def show_task_chats(callback_query: CallbackQuery):
    await chat_system.show_task_chats(callback_query)

@dp.callback_query(F.data.startswith("open_chat_"))
async def open_chat(callback_query: CallbackQuery):
    await chat_system.open_chat(callback_query)

@dp.callback_query(F.data.startswith("write_message_"))
async def write_message_start(callback_query: CallbackQuery, state: FSMContext):
    await chat_system.write_message_start(callback_query, state)

@dp.message(ChatStates.writing_message)
async def process_chat_message(message: Message, state: FSMContext):
    await chat_system.process_message(message, state)

@dp.callback_query(F.data.startswith("mark_present_"))
async def mark_worker_present(callback_query: CallbackQuery):
    await chat_system.mark_worker_present(callback_query)

@dp.callback_query(F.data.startswith("mark_absent_"))
async def mark_worker_absent(callback_query: CallbackQuery):
    await chat_system.mark_worker_absent(callback_query)

@dp.callback_query(F.data.startswith("urgent_respond_"))
async def urgent_task_respond(callback_query: CallbackQuery):
    """Срочный отклик на задание"""
    task_id = int(callback_query.data.split("_")[-1])
    user_id = callback_query.from_user.id
    
    # Проверяем что пользователь не в отпуске
    if await vacation_system.check_vacation_status(user_id):
        await callback_query.answer(
            "❌ Нельзя откликаться на задания во время отпуска!",
            show_alert=True
        )
        return
    
    # Добавляем отклик
    await db.add_response(user_id, task_id)
    
    await callback_query.answer("⚡ Срочный отклик отправлен! Заказчик сразу получит уведомление.")
    
    # Уведомляем заказчика о срочном отклике
    task = await db.get_task(task_id)
    if task and task[10]:  # customer_id
        user = await db.get_user(user_id)
        worker_name = user[2] if user else f"Пользователь {user_id}"
        
        notification = f"""
⚡ <b>СРОЧНЫЙ ОТКЛИК!</b>

<b>📋 {task[1]}</b>
<b>👤 Исполнитель:</b> {worker_name}

Исполнитель готов взяться за задание СРОЧНО!
        """
        
        try:
            await bot.send_message(task[10], notification, parse_mode="HTML")
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление о срочном отклике: {e}")

# Админские функции для чатов
@dp.callback_query(F.data.startswith("admin_all_chats_"))
async def show_admin_all_chats(callback_query: CallbackQuery):
    await admin_chat.show_all_task_chats(callback_query)

@dp.callback_query(F.data.startswith("task_notes_"))
async def show_task_notes(callback_query: CallbackQuery):
    """Показать заметки по заданию"""
    task_id = int(callback_query.data.split("_")[-1])
    user_id = callback_query.from_user.id
    
    # Получаем заметки
    notes = await db_chat.get_task_notes(task_id, user_id)
    
    task = await db.get_task(task_id)
    title = task[1] if task else "Задание"
    
    if not notes:
        text = f"""
📝 <b>Заметки по заданию</b>

<b>📋 {title}</b>

📭 Заметок пока нет.

Добавьте заметку чтобы не забыть важную информацию!
        """
    else:
        text = f"""
📝 <b>Заметки по заданию</b>

<b>📋 {title}</b>

        """
        
        for i, note in enumerate(notes[:10], 1):
            note_id, task_id, author_id, note_text, created_date, is_private, author_name = note
            
            privacy = "🔒" if is_private else "📖"
            try:
                date_obj = datetime.fromisoformat(created_date)
                date_str = date_obj.strftime("%d.%m %H:%M")
            except:
                date_str = "недавно"
            
            text += f"{privacy} <b>{author_name}</b> [{date_str}]:\n{note_text}\n\n"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить заметку", callback_data=f"add_note_{task_id}")],
        [InlineKeyboardButton(text="🔙 К чатам", callback_data=f"task_chats_{task_id}")]
    ])
    
    await callback_query.message.edit_text(
        text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("add_note_"))
async def add_task_note(callback_query: CallbackQuery, state: FSMContext):
    """Начать добавление заметки"""
    task_id = int(callback_query.data.split("_")[-1])
    await state.update_data(task_id=task_id)
    
    await callback_query.message.edit_text(
        "📝 <b>Добавить заметку</b>\n\nВведите текст заметки:",
        parse_mode="HTML"
    )
    
    await state.set_state(NotesStates.waiting_for_note)

@dp.message(NotesStates.waiting_for_note)
async def process_task_note(message: Message, state: FSMContext):
    """Обработать добавление заметки"""
    data = await state.get_data()
    task_id = data['task_id']
    user_id = message.from_user.id
    
    # Сохраняем заметку
    await db_chat.add_task_note(task_id, user_id, message.text, is_private=False)
    
    await message.answer(
        "✅ Заметка добавлена!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📝 Показать заметки", callback_data=f"task_notes_{task_id}")]
        ])
    )
    
    await state.clear()

# ========================= СОЗДАНИЕ ЗАДАНИЙ =========================

@dp.message(F.text == "📝 Создать задание")
async def create_task_start(message: Message, state: FSMContext):
    """Начать создание задания (для заказчиков)"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user[7] not in ['customer', 'admin']:
        await message.answer("❌ Только заказчики могут создавать задания")
        return
    
    await message.answer(
        "📝 <b>Создание нового задания</b>\n\nВведите название задания:",
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_title)

@dp.message(TaskCreationStates.waiting_for_title)
async def task_title_received(message: Message, state: FSMContext):
    await state.update_data(title=message.text)
    await message.answer(
        "📝 <b>Описание задания</b>\n\nОпишите подробно что нужно сделать:",
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_description)

@dp.message(TaskCreationStates.waiting_for_description)  
async def task_description_received(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer(
        "💰 <b>Стоимость</b>\n\nУкажите предполагаемую стоимость задания (в рублях):",
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_price)

@dp.message(TaskCreationStates.waiting_for_price)
async def task_price_received(message: Message, state: FSMContext):
    try:
        price = int(message.text)
        await state.update_data(price=price)
        await message.answer(
            "📍 <b>Адрес</b>\n\nУкажите адрес выполнения задания:\n\n<i>💡 Например: СПб, м. Горный институт, ул. Примерная 1</i>",
            parse_mode="HTML"
        )
        await state.set_state(TaskCreationStates.waiting_for_location)
    except ValueError:
        await message.answer("❌ Некорректная цена. Введите число:")

@dp.message(TaskCreationStates.waiting_for_location)
async def task_location_received(message: Message, state: FSMContext):
    # Проверяем и исправляем названия станций метро
    location = message.text
    location = format_metro_station(location)  # Применяем исправления
    
    await state.update_data(location=location)
    
    await message.answer(
        "🏷️ <b>Категория</b>\n\nВыберите категорию задания:",
        reply_markup=get_categories_keyboard_corrected(),
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_category)

@dp.callback_query(F.data.startswith("category_"))
async def task_category_received(callback_query: CallbackQuery, state: FSMContext):
    category = callback_query.data.split("_", 1)[1]
    await state.update_data(category=category)
    
    await callback_query.message.edit_text(
        "⏰ <b>Продолжительность</b>\n\nВыберите количество часов (от 4 до 24):",
        reply_markup=get_enhanced_hours_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_hours)

@dp.callback_query(F.data.startswith("hours_"))
async def task_hours_received(callback_query: CallbackQuery, state: FSMContext):
    hours = int(callback_query.data.split("_")[1])
    await state.update_data(hours=hours)
    
    await callback_query.message.edit_text(
        "👥 <b>Количество исполнителей</b>\n\nСколько человек нужно?",
        reply_markup=get_workers_count_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_count)

@dp.callback_query(F.data.startswith("workers_count_"))
async def task_count_received(callback_query: CallbackQuery, state: FSMContext):
    count_str = callback_query.data.split("_")[-1]
    
    if count_str == "custom":
        await callback_query.message.edit_text("👥 Введите количество исполнителей:")
        return
    
    count = int(count_str)
    await state.update_data(required_count=count)
    
    verified_count = await db_ext.get_verified_workers_count()
    warning = ""
    
    if verified_count < 10:
        warning = f"\n⚠️ <b>Внимание:</b> В системе только {verified_count} проверенных исполнителей. Если выберете 'только проверенные', количество откликов может быть ограничено."
    
    await callback_query.message.edit_text(
        f"🔒 <b>Ограничения</b>\n\nКому показывать задание?{warning}",
        reply_markup=get_verified_only_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("verified_only_"))
async def task_verified_received(callback_query: CallbackQuery, state: FSMContext):
    only_verified = callback_query.data.split("_")[-1] == "yes"
    await state.update_data(only_verified=only_verified)
    
    # Создаем задание
    data = await state.get_data()
    user_id = callback_query.from_user.id
    
    task_id = await db_ext.create_task_with_moderation(
        customer_id=user_id,
        title=data['title'],
        description=data['description'],
        price=data['price'],
        location=data['location'],
        category=data['category'],
        hours=data.get('hours', 8),
        required_count=data.get('required_count', 1),
        only_verified=only_verified
    )
    
    # Отправляем на модерацию
    await moderation_system.send_task_for_moderation(task_id)
    
    await callback_query.message.edit_text(
        f"""
✅ <b>Задание создано!</b>

<b>📋 {data['title']}</b>
💰 {data['price']:,} ₽ • ⏰ {data.get('hours', 8)}ч • 👥 {data.get('required_count', 1)} чел.
📍 {data['location']}

🔄 <b>Задание отправлено на модерацию</b>

Администраторы проверят ваше задание и установят финальную стоимость. После этого вы получите уведомление с предложением подтвердить публикацию.

⏱️ Обычно модерация занимает до 2 часов.
        """,
        parse_mode="HTML"
    )
    
    await state.clear()

# ========================= УПРАВЛЕНИЕ РОЛЯМИ =========================

@dp.callback_query(F.data == "my_roles")
async def show_my_roles(callback_query: CallbackQuery):
    """Показать и управлять ролями пользователя"""
    user_id = callback_query.from_user.id
    user_roles = await db_ext.get_user_roles(user_id)
    
    roles_display = {
        "loader": "📦 Грузчик",
        "driver": "🚛 Водитель", 
        "rigger": "🏗️ Такелажник",
        "assembler": "🔧 Сборщик мебели",
        "cleaner": "🧽 Уборщик",
        "electrician": "⚡ Электрик"
    }
    
    if user_roles:
        current_roles = "\n".join([f"• {roles_display.get(role, role)}" for role in user_roles])
    else:
        current_roles = "Роли не выбраны"
    
    text = f"""
🎭 <b>Мои роли</b>

<b>Текущие роли:</b>
{current_roles}

<b>💡 Зачем нужны роли?</b>
• Вы будете получать только подходящие задания
• Заказчики смогут найти специалистов нужного профиля
• Повышается качество подбора исполнителей

<b>🔥 Особенности v8:</b>
• Улучшенная система фильтрации
• Интеграция с системой отпусков
• Персонализированные уведомления

Выберите роли ниже:
    """
    
    await callback_query.message.edit_text(
        text,
        reply_markup=get_role_management_keyboard(user_roles),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("add_role_"))
async def add_user_role(callback_query: CallbackQuery):
    """Добавить роль пользователю"""
    role = callback_query.data.split("_", 2)[2]
    user_id = callback_query.from_user.id
    
    await db_ext.add_user_role(user_id, role)
    await callback_query.answer(f"✅ Роль добавлена")
    
    # Обновляем клавиатуру
    user_roles = await db_ext.get_user_roles(user_id)
    await callback_query.message.edit_reply_markup(
        reply_markup=get_role_management_keyboard(user_roles)
    )

@dp.callback_query(F.data.startswith("remove_role_"))
async def remove_user_role(callback_query: CallbackQuery):
    """Удалить роль у пользователя"""
    role = callback_query.data.split("_", 2)[2]
    user_id = callback_query.from_user.id
    
    await db_ext.remove_user_role(user_id, role)
    await callback_query.answer(f"❌ Роль удалена")
    
    # Обновляем клавиатуру
    user_roles = await db_ext.get_user_roles(user_id)
    await callback_query.message.edit_reply_markup(
        reply_markup=get_role_management_keyboard(user_roles)
    )

# ========================= ОСНОВНЫЕ ФУНКЦИИ (ОБНОВЛЕННЫЕ) =========================

@dp.message(F.text == "🔍 Поиск заданий")
async def show_tasks(message: Message):
    """Показать список заданий через навигационную систему"""
    class FakeCallback:
        def __init__(self, message):
            self.message = message
            self.from_user = message.from_user
    
    fake_callback = FakeCallback(message)
    await navigation_system.show_tasks_list(fake_callback, page=0)

@dp.message(F.text == "👤 Мой профиль")
async def show_profile(message: Message):
    """Показать профиль через навигационную систему"""
    class FakeCallback:
        def __init__(self, message):
            self.message = message
            self.from_user = message.from_user
    
    fake_callback = FakeCallback(message)
    await navigation_system.show_profile(fake_callback)

@dp.message(F.text == "📋 Мои заказы")
async def show_my_orders(message: Message):
    """Показать заказы пользователя с проверкой отпуска"""
    user_id = message.from_user.id
    responses = await db.get_user_responses(user_id)
    
    if not responses:
        text = """
📋 <b>Мои заказы</b>

📭 У вас пока нет откликов на задания.

Перейдите в раздел "🔍 Поиск заданий" чтобы найти подходящую работу!

<b>💡 Новинки v8:</b>
• Система отпусков - можете временно скрыть задания
• Улучшенные напоминания о важных заданиях
• Исправленные адреса и станции метро
        """
    else:
        text = f"📋 <b>Мои заказы</b> ({len(responses)})\n\n"
        
        for i, response in enumerate(responses[:10], 1):
            response_id, user_id, task_id, response_date, status, worker_notes, is_present, completed, rating_from_customer, rating_from_worker, title, price_worker, location = response
            
            status_emoji = {
                'pending': '⏳',
                'accepted': '✅',
                'rejected': '❌',
                'completed': '🎉'
            }.get(status, '❓')
            
            date_str = response_date[:10] if response_date else 'Неизвестно'
            
            # Применяем исправления к локации
            location_corrected = format_metro_station(location)
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 {price_worker:,} ₽ | 📍 {location_corrected}\n"
            text += f"{status_emoji} Статус: {status}\n"
            text += f"📅 Отклик: {date_str}\n"
            
            # Добавляем кнопку чата если отклик принят
            if status == 'accepted':
                text += f"💬 /chat_{task_id} - открыть чат\n"
            
            text += "\n"
    
    await message.answer(
        text,
        reply_markup=get_back_keyboard(),
        parse_mode="HTML"
    )

# Обработчик команды открытия чата
@dp.message(F.text.startswith("/chat_"))
async def open_task_chat_direct(message: Message):
    """Прямое открытие чата задания"""
    try:
        task_id = int(message.text.split("_")[1])
        user_id = message.from_user.id
        
        # Создаем фейковый callback_query для использования существующей функции
        class FakeCallbackQuery:
            def __init__(self, user_id, task_id, message):
                self.from_user = types.User(id=user_id, is_bot=False, first_name="User")
                self.data = f"task_chats_{task_id}"
                self.message = message
        
        fake_callback = FakeCallbackQuery(user_id, task_id, message)
        
        # Показываем чаты задания
        await chat_system.show_task_chats(fake_callback)
        
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат команды")

@dp.message(F.text.startswith("/task_"))
async def show_task_details_command(message: Message):
    """Показать детали задания по команде"""
    try:
        task_id = int(message.text.split("_")[1])
        
        class FakeCallback:
            def __init__(self, message):
                self.message = message
                self.from_user = message.from_user
        
        fake_callback = FakeCallback(message)
        await navigation_system.show_task_details(fake_callback, task_id)
        
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат команды")

@dp.message(F.text == "🔔 Уведомления")
async def show_notifications_message(message: Message):
    """Настройки уведомлений (задача 21) с улучшениями v8"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if user and user[5]:  # notifications field
        status = "🔔 <b>Уведомления включены</b>"
        description = "Вы будете получать уведомления о новых заданиях, подходящих вашим критериям."
    else:
        status = "🔕 <b>Уведомления отключены</b>"
        description = "Включите уведомления, чтобы не пропустить новые задания!"
    
    text = f"""
{status}

{description}

<b>🔔 Типы уведомлений:</b>
• 🆕 Новые задания в вашем районе
• 💰 Задания с высокой оплатой
• ⚡ Срочные задания
• 📞 Ответы заказчиков на ваши отклики
• 📅 Напоминания о событиях
• 🏖️ Окончание отпуска
• 💬 Новые сообщения в чатах

<b>🔥 Новинки v8:</b>
• 🚇 Уведомления с исправленными названиями станций
• 📏 Корректные единицы измерения
• 🎯 Персонализированные уведомления на основе ролей
• ⏰ Интеграция с системой напоминаний
    """
    
    keyboard = get_notification_types_keyboard()
    
    await message.answer(
        text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )

@dp.message(F.text == "⚙️ Настройки")
async def show_settings_message(message: Message):
    """Показать настройки через навигационную систему"""
    class FakeCallback:
        def __init__(self, message):
            self.message = message
            self.from_user = message.from_user
    
    fake_callback = FakeCallback(message)
    await navigation_system.show_settings(fake_callback)

@dp.message(F.text == "💬 Поддержка")
async def show_support(message: Message):
    """Информация о поддержке (задача 16) с обновлениями v8"""
    text = f"""
💬 <b>Поддержка MoveSPB v8</b>

Если у вас возникли вопросы или проблемы:

👨‍💼 <b>Администратор:</b> @admin_movespb
📧 <b>Email:</b> support@movespb.ru
📱 <b>Телефон:</b> +7 (812) 123-45-67

⏰ <b>Время работы:</b>
Пн-Пт: 09:00 - 18:00
Сб-Вс: 10:00 - 16:00

<b>🔥 Обновления v8:</b>
{chr(10).join(get_changelog())}

<b>❓ Часто задаваемые вопросы:</b>
• Как откликнуться на задание?
• Как связаться с заказчиком?
• Что делать если не приходят уведомления?
• Как изменить регион поиска?
• Как добавить напоминание?
• Как получить статус "проверенный"?
• Как использовать систему отпусков?
• Как найти станцию "Горный институт"?
• Почему размеры кузова теперь в метрах?

Ответы на эти и другие вопросы вы найдете в нашем FAQ или можете обратиться к администратору.
    """
    
    await message.answer(
        text,
        reply_markup=get_back_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "toggle_notifications")
async def toggle_notifications(callback_query: CallbackQuery):
    """Переключить уведомления"""
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    
    if user:
        new_status = not user[5]  # Инвертируем статус уведомлений
        await db.update_user_notifications(user_id, new_status)
        
        status_text = "включены" if new_status else "отключены"
        await callback_query.answer(f"🔔 Уведомления {status_text}")
    else:
        await callback_query.answer("❌ Ошибка при изменении настроек")

# ========================= ПЛАНИРОВЩИК ЗАДАЧ =========================

async def scheduler():
    """Планировщик для автоматических задач"""
    while True:
        try:
            logger.info("🔄 Запуск планировщика...")
            
            # Проверяем и отправляем напоминания
            await reminder_system.check_and_send_reminders()
            
            # Автоматически завершаем истекшие отпуска
            await vacation_system.auto_end_expired_vacations()
            
            logger.info("✅ Планировщик выполнен успешно")
            
            # Ожидаем 5 минут до следующей проверки
            await asyncio.sleep(300)  # 5 минут
            
        except Exception as e:
            logger.error(f"❌ Ошибка в планировщике: {e}")
            await asyncio.sleep(60)  # Ждем минуту при ошибке

async def main():
    """Главная функция запуска бота"""
    # Инициализируем базы данных
    await db.init_db()
    await db_chat.init_chat_tables()
    
    logger.info("✅ База данных инициализирована")
    logger.info("🚀 Запуск MoveSPB Bot - Версия 8 (Фаза 2)...")
    logger.info("🔥 Новые возможности:")
    logger.info("   🏖️ Система отпусков с календарем")
    logger.info("   📅 Улучшенные напоминания с календарем")
    logger.info("   🔄 Усовершенствованная навигация и возвраты")
    logger.info("   ✅ Исправления текстовых ошибок")
    logger.info("   🚇 Добавлена станция 'Горный институт'")
    logger.info("   📝 Исправлена станция 'Чёрная речка'")
    logger.info("   📏 Размеры кузова в метрах (было в см)")
    logger.info("   ⏰ Планировщик автоматических задач")
    
    # Запускаем планировщик в фоне
    scheduler_task = asyncio.create_task(scheduler())
    
    # Запускаем поллинг
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        scheduler_task.cancel()
        logger.info("🔴 Бот остановлен")

if __name__ == '__main__':
    print("🎉 MoveSPB Telegram Bot - Версия 8")
    print("=" * 50)
    print("🔥 Новые возможности Фазы 2:")
    print("✅ Система отпусков с календарем") 
    print("✅ Улучшенные напоминания с календарем")
    print("✅ Усовершенствованная навигация")
    print("✅ Исправления текстовых ошибок")
    print("✅ Планировщик автоматических задач")
    print("=" * 50)
    
    asyncio.run(main())