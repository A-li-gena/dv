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
from keyboards import *
from keyboards_extended import *
from bot_moderation import (
    TaskModerationSystem, ModerationStates, 
    handle_set_customer_price, handle_set_worker_price,
    process_customer_price, process_worker_price
)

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

# Глобальные переменные для пагинации
TASKS_PER_PAGE = 3

# Состояния для FSM
class ReminderStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_date = State()
    waiting_for_time = State()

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

# Инициализация системы модерации
moderation_system = TaskModerationSystem(bot, db_ext)

# Временное хранилище данных пользователей
user_data = {}

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start с улучшенным интерфейсом"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    
    # Добавляем пользователя в БД
    await db.add_user(user_id, username, first_name)
    
    # Получаем тип пользователя для кастомизации интерфейса
    user = await db.get_user(user_id)
    user_type = user[7] if user else 'worker'
    
    welcome_text = f"""
🎉 <b>Добро пожаловать в MoveSPB!</b>

Привет, {first_name}! 👋

Я помогу тебе найти работу грузчика, переезды и другие задания в Санкт-Петербурге.

<b>🔥 Что я умею:</b>
🔍 Показывать актуальные задания
💰 Фильтровать по цене и району  
📱 Отправлять уведомления о новых заказах
📊 Вести статистику твоих откликов
📅 Управлять напоминаниями
💬 Обеспечивать связь с заказчиками

<i>Выберите нужный раздел в меню ниже:</i>
    """
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard_with_admin(user_type),
        parse_mode="HTML"
    )

# ========================= АДМИНИСТРИРОВАНИЕ =========================

@dp.message(F.text == "👑 Панель админа")
async def admin_panel(message: Message):
    """Панель администратора"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user[7] != 'admin':
        await message.answer("❌ У вас нет прав доступа к этому разделу")
        return
    
    # Получаем статистику
    pending_tasks = await db.get_tasks_for_moderation()
    total_users = len(await db_ext.get_users_by_type('worker')) + len(await db_ext.get_users_by_type('customer'))
    verified_workers = await db_ext.get_verified_workers_count()
    
    text = f"""
👑 <b>Панель администратора</b>

📊 <b>Статистика системы:</b>
• 📋 Заданий на модерацию: {len(pending_tasks)}
• 👥 Всего пользователей: {total_users}
• ✅ Проверенных работников: {verified_workers}

<b>🛠️ Доступные функции:</b>
• Модерация заданий с двойными ценами
• Управление пользователями
• Массовая рассылка уведомлений
• Статистика и аналитика

Выберите нужное действие:
    """
    
    await message.answer(
        text,
        reply_markup=get_admin_moderation_keyboard(),
        parse_mode="HTML"
    )

# Обработчики модерации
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
        "📝 <b>Описание задания</b>\n\nОпишите подробно что нужно сделать:"
    )
    await state.set_state(TaskCreationStates.waiting_for_description)

@dp.message(TaskCreationStates.waiting_for_description)  
async def task_description_received(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await message.answer(
        "💰 <b>Стоимость</b>\n\nУкажите предполагаемую стоимость задания (в рублях):"
    )
    await state.set_state(TaskCreationStates.waiting_for_price)

@dp.message(TaskCreationStates.waiting_for_price)
async def task_price_received(message: Message, state: FSMContext):
    try:
        price = int(message.text)
        await state.update_data(price=price)
        await message.answer(
            "📍 <b>Адрес</b>\n\nУкажите адрес выполнения задания:"
        )
        await state.set_state(TaskCreationStates.waiting_for_location)
    except ValueError:
        await message.answer("❌ Некорректная цена. Введите число:")

@dp.message(TaskCreationStates.waiting_for_location)
async def task_location_received(message: Message, state: FSMContext):
    await state.update_data(location=message.text)
    
    categories = [
        "🏠 Переезды", "📦 Грузчики", "🔧 Сборка мебели", 
        "🧽 Уборка", "⚡ Электрика", "🚛 Транспорт", "🔨 Ремонт"
    ]
    
    buttons = []
    for category in categories:
        buttons.append([InlineKeyboardButton(text=category, callback_data=f"category_{category[2:]}")])
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    
    await message.answer(
        "🏷️ <b>Категория</b>\n\nВыберите категорию задания:",
        reply_markup=keyboard,
        parse_mode="HTML"
    )
    await state.set_state(TaskCreationStates.waiting_for_category)

@dp.callback_query(F.data.startswith("category_"))
async def task_category_received(callback_query: CallbackQuery, state: FSMContext):
    category = callback_query.data.split("_", 1)[1]
    await state.update_data(category=category)
    
    await callback_query.message.edit_text(
        "⏰ <b>Продолжительность</b>\n\nВыберите количество часов:",
        reply_markup=get_hours_keyboard(),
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

# ========================= ОРИГИНАЛЬНЫЕ ОБРАБОТЧИКИ =========================

@dp.message(F.text == "🔍 Поиск заданий")
async def show_tasks(message: Message):
    """Показать список заданий"""
    await send_tasks_page(message, page=0)

@dp.message(F.text == "👤 Мой профиль")
async def show_profile(message: Message):
    """Показать профиль пользователя с улучшениями"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if user:
        # Распаковываем расширенные данные пользователя
        user_id, username, first_name, phone, reg_date, notifications, is_active, user_type, is_verified, completed_tasks, rating, vacation_start, vacation_end, roles = user
        
        # Получаем статистику
        responses = await db.get_user_responses(user_id)
        user_roles = await db_ext.get_user_roles(user_id)
        
        # Статус отпуска
        vacation_status = ""
        if vacation_start and vacation_end:
            vacation_status = f"\n🏖️ <b>Отпуск:</b> {vacation_start} - {vacation_end}"
        
        # Статус проверенности 
        if is_verified:
            verified_status = "✅ Проверенный исполнитель"
        elif completed_tasks >= 10:
            # Автоматически обновляем статус
            await db_ext.update_user_verified_status(user_id)
            verified_status = "✅ Проверенный исполнитель"
        else:
            needed = 10 - completed_tasks
            verified_status = f"⏳ До проверенного: {needed} заданий"
        
        # Роли
        roles_display = {
            "loader": "📦 Грузчик",
            "driver": "🚛 Водитель", 
            "rigger": "🏗️ Такелажник",
            "assembler": "🔧 Сборщик мебели"
        }
        
        if user_roles:
            roles_text = "\n<b>🎭 Роли:</b> " + ", ".join([roles_display.get(role, role) for role in user_roles])
        else:
            roles_text = "\n<b>🎭 Роли:</b> не выбраны"
        
        profile_text = f"""
👤 <b>Мой профиль</b>

<b>👨‍💼 Имя:</b> {first_name or 'Не указано'}
<b>📱 Username:</b> @{username or 'Не указан'}
<b>📞 Телефон:</b> {phone or 'Не указан'}
<b>📅 Дата регистрации:</b> {reg_date[:10] if reg_date else 'Неизвестно'}
<b>👤 Тип:</b> {user_type}
<b>⭐ Статус:</b> {verified_status}
<b>⭐ Рейтинг:</b> {rating:.1f}/5.0{vacation_status}{roles_text}

📊 <b>Статистика:</b>
• 📋 Откликов отправлено: {len(responses)}
• ✅ Выполнено заданий: {completed_tasks}
• 🔔 Уведомления: {'✅ Включены' if notifications else '❌ Отключены'}
• 🟢 Статус: {'🟢 Активен' if is_active else '🔴 Неактивен'}
        """
    else:
        profile_text = "❌ Профиль не найден. Попробуйте начать сначала с /start"
    
    await message.answer(
        profile_text,
        reply_markup=get_profile_keyboard(),
        parse_mode="HTML"
    )

@dp.message(F.text == "📋 Мои заказы")
async def show_my_orders(message: Message):
    """Показать заказы пользователя"""
    user_id = message.from_user.id
    responses = await db.get_user_responses(user_id)
    
    if not responses:
        text = """
📋 <b>Мои заказы</b>

📭 У вас пока нет откликов на задания.

Перейдите в раздел "🔍 Поиск заданий" чтобы найти подходящую работу!
        """
    else:
        text = f"📋 <b>Мои заказы</b> ({len(responses)})\n\n"
        
        for i, response in enumerate(responses[:10], 1):  # Показываем последние 10
            response_id, user_id, task_id, response_date, status, worker_notes, is_present, completed, rating_from_customer, rating_from_worker, title, price_worker, location = response
            
            status_emoji = {
                'pending': '⏳',
                'accepted': '✅',
                'rejected': '❌',
                'completed': '🎉'
            }.get(status, '❓')
            
            date_str = response_date[:10] if response_date else 'Неизвестно'
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 {price_worker:,} ₽ | 📍 {location}\n"
            text += f"{status_emoji} Статус: {status}\n"
            text += f"📅 Отклик: {date_str}\n\n"
    
    await message.answer(
        text,
        reply_markup=get_back_keyboard(),
        parse_mode="HTML"
    )

# Остальные обработчики остаются теми же...
@dp.message(F.text == "📅 Напоминания")
async def show_reminders(message: Message):
    """Показать напоминания пользователя (задача 4)"""
    user_id = message.from_user.id
    reminders = await db.get_user_reminders(user_id)
    
    if not reminders:
        text = """
📅 <b>Напоминания</b>

📭 У вас пока нет активных напоминаний.

Создайте напоминание чтобы не забыть о важных делах!
        """
    else:
        text = f"📅 <b>Мои напоминания</b> ({len(reminders)})\n\n"
        
        for i, reminder in enumerate(reminders[:10], 1):
            reminder_id, user_id, title, description, reminder_date, created_date, is_sent = reminder
            
            # Форматируем дату
            try:
                remind_date = datetime.fromisoformat(reminder_date)
                date_str = remind_date.strftime("%d.%m.%Y в %H:%M")
            except:
                date_str = reminder_date
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"⏰ {date_str}\n"
            if description:
                text += f"📝 {description[:50]}{'...' if len(description) > 50 else ''}\n"
            text += f"🆔 ID: {reminder_id}\n\n"
    
    await message.answer(
        text,
        reply_markup=get_reminder_keyboard(),
        parse_mode="HTML"
    )

@dp.message(F.text == "🔔 Уведомления")
async def show_notifications(message: Message):
    """Настройки уведомлений (задача 21)"""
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
    """
    
    keyboard = get_settings_keyboard()
    
    await message.answer(
        text,
        reply_markup=keyboard,
        parse_mode="HTML"
    )

@dp.message(F.text == "⚙️ Настройки")
async def show_settings(message: Message):
    """Показать настройки"""
    text = """
⚙️ <b>Настройки</b>

Настройте бота под свои предпочтения:

🔔 <b>Уведомления</b> - включить/отключить оповещения
🌍 <b>Регион поиска</b> - выберите районы СПб
💰 <b>Фильтр по цене</b> - минимальная стоимость заданий
👤 <b>Тип аккаунта</b> - работник/заказчик/админ
📱 <b>Контакты</b> - управление контактной информацией
    """
    
    await message.answer(
        text,
        reply_markup=get_settings_keyboard(),
        parse_mode="HTML"
    )

@dp.message(F.text == "💬 Поддержка")
async def show_support(message: Message):
    """Информация о поддержке (задача 16)"""
    text = """
💬 <b>Поддержка</b>

Если у вас возникли вопросы или проблемы:

👨‍💼 <b>Администратор:</b> @admin_movespb
📧 <b>Email:</b> support@movespb.ru
📱 <b>Телефон:</b> +7 (812) 123-45-67

⏰ <b>Время работы:</b>
Пн-Пт: 09:00 - 18:00
Сб-Вс: 10:00 - 16:00

<b>❓ Часто задаваемые вопросы:</b>
❓ Как откликнуться на задание?
❓ Как связаться с заказчиком?
❓ Что делать если не приходят уведомления?
❓ Как изменить регион поиска?
❓ Как добавить напоминание?
❓ Как получить статус "проверенный"?

Ответы на эти и другие вопросы вы найдете в нашем FAQ или можете обратиться к администратору.
    """
    
    await message.answer(
        text,
        reply_markup=get_back_keyboard(),
        parse_mode="HTML"
    )

# Остальные обработчики (календарь, задания, навигация) остаются теми же
# ... (включаем все остальные обработчики из оригинального файла)

async def send_tasks_page(message_or_query, page=0, edit=False):
    """Отправить страницу с заданиями"""
    tasks = await db.get_tasks(limit=50)  # Получаем больше для пагинации
    
    if not tasks:
        text = "📭 <b>Заданий пока нет</b>\n\nПопробуйте обновить список позже."
        keyboard = get_back_keyboard()
    else:
        # Пагинация
        start_idx = page * TASKS_PER_PAGE
        end_idx = start_idx + TASKS_PER_PAGE
        page_tasks = tasks[start_idx:end_idx]
        total_pages = (len(tasks) + TASKS_PER_PAGE - 1) // TASKS_PER_PAGE
        
        text = f"🔍 <b>Доступные задания</b> (стр. {page + 1}/{total_pages})\n\n"
        
        for i, task in enumerate(page_tasks, 1):
            # Распаковываем расширенные данные задания
            task_id, title, description, price_customer, price_worker, location, category, created_date, is_active, is_moderated, customer_id, admin_notes, required_roles, required_count, hours, only_verified = task
            
            # Форматируем дату
            try:
                created = datetime.fromisoformat(created_date.replace('Z', '+00:00'))
                date_str = created.strftime("%d.%m в %H:%M")
            except:
                date_str = "Сегодня"
            
            # Показываем цену для работника (если есть)
            display_price = price_worker or price_customer or 0
            
            text += f"<b>{start_idx + i}. {title}</b>\n"
            text += f"💰 <b>{display_price:,} ₽</b>\n"
            text += f"📍 {location}\n"
            text += f"🏷️ {category}"
            
            if only_verified:
                text += " 🔒"
            
            text += f"\n🗓️ {date_str}"
            
            if hours != 8:  # Показываем часы если не стандартные 8
                text += f" • ⏰ {hours}ч"
            
            text += "\n\n"
            
            # Обрезаем описание если слишком длинное
            desc = description[:100] + "..." if len(description) > 100 else description
            text += f"<i>{desc}</i>\n\n"
            text += f"👆 Нажмите /task_{task_id} для подробностей\n\n"
            text += "─" * 30 + "\n\n"
        
        keyboard = get_tasks_navigation(page, total_pages)

    if edit and hasattr(message_or_query, 'edit_text'):
        try:
            await message_or_query.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
        except:
            await message_or_query.answer(text, reply_markup=keyboard, parse_mode="HTML")
    else:
        await message_or_query.answer(text, reply_markup=keyboard, parse_mode="HTML")

# Добавляем недостающие обработчики...
@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback_query: CallbackQuery):
    """Вернуться в главное меню"""
    await callback_query.message.delete()
    user = await db.get_user(callback_query.from_user.id)
    user_type = user[7] if user else 'worker'
    
    await callback_query.message.answer(
        "🏠 <b>Главное меню</b>\n\nВыберите нужный раздел:",
        reply_markup=get_main_keyboard_with_admin(user_type),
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

async def main():
    """Главная функция запуска бота"""
    # Инициализируем базу данных
    await db.init_db()
    
    # Запускаем поллинг
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == '__main__':
    asyncio.run(main())