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
from keyboards_extended import *
from updated_keyboards import *

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=os.getenv('BOT_TOKEN'))
dp = Dispatcher(storage=MemoryStorage())
db = Database()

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

class NotificationStates(StatesGroup):
    setting_up = State()

# Временное хранилище данных пользователей
user_data = {}

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start"""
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

<b>🔥 Доступные функции:</b>
🔍 Поиск заданий
💬 Система чатов
📅 Напоминания
🔔 Уведомления
⚙️ Настройки

<i>Выберите нужный раздел в меню ниже:</i>
    """
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard_with_admin(user_type),
        parse_mode="HTML"
    )

# ========================= ОСНОВНЫЕ ОБРАБОТЧИКИ СООБЩЕНИЙ =========================

@dp.message(F.text == "🔍 Поиск заданий")
async def show_tasks(message: Message):
    """Показать список заданий"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    # Проверяем статус отпуска
    is_on_vacation = False
    if user and user[11] and user[12]:  # vacation_start and vacation_end
        try:
            from datetime import date
            start_date = datetime.fromisoformat(user[11]).date()
            end_date = datetime.fromisoformat(user[12]).date()
            current_date = date.today()
            is_on_vacation = start_date <= current_date <= end_date
        except:
            pass
    
    if is_on_vacation:
        text = """
🏖️ <b>Вы в отпуске!</b>

Во время отпуска задания не отображаются.

Чтобы увидеть доступные задания, завершите отпуск в настройках профиля.
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏖️ Управление отпуском", callback_data="vacation_settings")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])
        
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
        return
    
    await send_tasks_page(message, page=0)

@dp.message(F.text == "👤 Мой профиль")
async def show_profile(message: Message):
    """Показать профиль пользователя"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if user:
        user_id, username, first_name, phone, reg_date, notifications, is_active, user_type, is_verified, completed_tasks, rating, vacation_start, vacation_end, roles = user
        
        # Статус отпуска
        vacation_status = ""
        if vacation_start and vacation_end:
            vacation_status = f"\n🏖️ <b>Отпуск:</b> {vacation_start} - {vacation_end}"
        
        # Статус проверенности 
        if is_verified:
            verified_status = "✅ Проверенный исполнитель"
        elif completed_tasks >= 10:
            verified_status = "✅ Проверенный исполнитель"
        else:
            needed = 10 - completed_tasks
            verified_status = f"⏳ До проверенного: {needed} заданий"
        
        profile_text = f"""
👤 <b>Мой профиль</b>

<b>👨‍💼 Имя:</b> {first_name or 'Не указано'}
<b>📱 Username:</b> @{username or 'Не указан'}
<b>📞 Телефон:</b> {phone or 'Не указан'}
<b>📅 Дата регистрации:</b> {reg_date[:10] if reg_date else 'Неизвестно'}
<b>👤 Тип:</b> {user_type}
<b>⭐ Статус:</b> {verified_status}
<b>⭐ Рейтинг:</b> {rating:.1f}/5.0{vacation_status}

<b>📊 Статистика:</b>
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
        
        for i, response in enumerate(responses[:10], 1):
            response_id, user_id, task_id, response_date, status, worker_notes, is_present, completed, rating_from_customer, rating_from_worker, title, price_worker, location = response
            
            status_emoji = {
                'pending': '⏳',
                'accepted': '✅',
                'rejected': '❌',
                'completed': '🎉'
            }.get(status, '❓')
            
            date_str = response_date[:10] if response_date else 'Неизвестно'
            price_display = price_worker if price_worker else 0
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 {price_display:,} ₽ | 📍 {location}\n"
            text += f"{status_emoji} Статус: {status}\n"
            text += f"📅 Отклик: {date_str}\n\n"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@dp.message(F.text == "📅 Напоминания")
async def show_reminders(message: Message):
    """Показать напоминания пользователя"""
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
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить напоминание", callback_data="create_reminder")],
        [InlineKeyboardButton(text="📋 Мои напоминания", callback_data="my_reminders")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@dp.message(F.text == "🔔 Уведомления")
async def show_notifications(message: Message):
    """Настройки уведомлений"""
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
    """
    
    await message.answer(text, reply_markup=get_notification_types_keyboard(), parse_mode="HTML")

@dp.message(F.text == "⚙️ Настройки")
async def show_settings(message: Message):
    """Показать настройки"""
    text = """
⚙️ <b>Настройки</b>

Настройте бот под свои предпочтения:

🔔 <b>Уведомления</b> - включить/отключить оповещения
🌍 <b>Регион поиска</b> - выберите районы СПб
💰 <b>Фильтр по цене</b> - минимальная стоимость заданий
👤 <b>Тип аккаунта</b> - работник/заказчик/админ
📱 <b>Контакты</b> - управление контактной информацией
    """
    
    await message.answer(text, reply_markup=get_enhanced_settings_keyboard(), parse_mode="HTML")

@dp.message(F.text == "💬 Поддержка")
async def show_support(message: Message):
    """Информация о поддержке"""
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
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

# ========================= ОБРАБОТЧИКИ CALLBACK QUERY =========================

@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback_query: CallbackQuery):
    """Вернуться в главное меню"""
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    user_type = user[7] if user else 'worker'
    first_name = user[2] if user else callback_query.from_user.first_name
    
    text = f"""
🏠 <b>Главное меню MoveSPB</b>

Привет, {first_name}! 👋

<b>🎯 Выберите нужный раздел:</b>
    """
    
    await callback_query.message.edit_text(
        text,
        reply_markup=get_main_keyboard_with_admin(user_type),
        parse_mode="HTML"
    )

# Обработчики уведомлений
@dp.callback_query(F.data == "toggle_new_tasks")
async def toggle_new_tasks(callback_query: CallbackQuery):
    await callback_query.answer("🆕 Уведомления о новых заданиях переключены")

@dp.callback_query(F.data == "toggle_urgent_tasks")
async def toggle_urgent_tasks(callback_query: CallbackQuery):
    await callback_query.answer("⚡ Уведомления о срочных заданиях переключены")

@dp.callback_query(F.data == "toggle_high_pay")
async def toggle_high_pay(callback_query: CallbackQuery):
    await callback_query.answer("💰 Уведомления о высокооплачиваемых заданиях переключены")

@dp.callback_query(F.data == "toggle_responses")
async def toggle_responses(callback_query: CallbackQuery):
    await callback_query.answer("📞 Уведомления об откликах заказчиков переключены")

@dp.callback_query(F.data == "toggle_reminders")
async def toggle_reminders(callback_query: CallbackQuery):
    await callback_query.answer("📅 Уведомления о напоминаниях переключены")

@dp.callback_query(F.data == "toggle_chat_messages")
async def toggle_chat_messages(callback_query: CallbackQuery):
    await callback_query.answer("💬 Уведомления о сообщениях в чатах переключены")

@dp.callback_query(F.data == "toggle_vacation_end")
async def toggle_vacation_end(callback_query: CallbackQuery):
    await callback_query.answer("🏖️ Уведомления об окончании отпуска переключены")

@dp.callback_query(F.data == "toggle_personal")
async def toggle_personal(callback_query: CallbackQuery):
    await callback_query.answer("🎯 Персональные уведомления переключены")

@dp.callback_query(F.data == "enable_all_notifications")
async def enable_all_notifications(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    await db.update_user_notifications(user_id, True)
    await callback_query.answer("✅ Все уведомления включены!")

@dp.callback_query(F.data == "disable_all_notifications") 
async def disable_all_notifications(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    await db.update_user_notifications(user_id, False)
    await callback_query.answer("❌ Все уведомления отключены!")

@dp.callback_query(F.data == "back_to_settings")
async def back_to_settings(callback_query: CallbackQuery):
    """Вернуться к настройкам"""
    text = """
⚙️ <b>Настройки</b>

Настройте бот под свои предпочтения:

🔔 <b>Уведомления</b> - управление всеми типами уведомлений
🌍 <b>Регион поиска</b> - выберите районы СПб для поиска
💰 <b>Фильтры цен</b> - минимальная стоимость заданий
🎭 <b>Роли</b> - выберите ваши специализации
📱 <b>Контакты</b> - управление контактной информацией
🔒 <b>Приватность</b> - настройки видимости данных
    """
    
    await callback_query.message.edit_text(
        text,
        reply_markup=get_enhanced_settings_keyboard(),
        parse_mode="HTML"
    )

# Напоминания
@dp.callback_query(F.data == "create_reminder")
async def create_reminder(callback_query: CallbackQuery, state: FSMContext):
    """Создать новое напоминание"""
    text = """
➕ <b>Создание напоминания</b>

<b>Шаг 1 из 4:</b> Название

Введите название напоминания:

<i>Например: "Встреча с заказчиком", "Сдача задания", "Покупки"</i>
    """
    
    await callback_query.message.edit_text(text, parse_mode="HTML")
    await state.set_state(ReminderStates.waiting_for_title)

@dp.callback_query(F.data == "my_reminders")
async def show_user_reminders(callback_query: CallbackQuery):
    """Показать все напоминания пользователя"""
    user_id = callback_query.from_user.id
    reminders = await db.get_user_reminders(user_id)
    
    if not reminders:
        text = """
📭 <b>Нет напоминаний</b>

У вас пока нет активных напоминаний.

Создайте первое напоминание чтобы не забыть о важных событиях!
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Создать напоминание", callback_data="create_reminder")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
        ])
    else:
        text = f"📋 <b>Мои напоминания</b> ({len(reminders)})\n\n"
        
        buttons = []
        
        for i, reminder in enumerate(reminders[:10], 1):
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
            
            # Кнопка удаления напоминания
            buttons.append([InlineKeyboardButton(text=f"❌ Удалить #{i}", callback_data=f"delete_reminder_{reminder_id}")])
        
        buttons.extend([
            [InlineKeyboardButton(text="➕ Создать новое", callback_data="create_reminder")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data.startswith("delete_reminder_"))
async def delete_reminder(callback_query: CallbackQuery):
    """Удалить напоминание"""
    reminder_id = int(callback_query.data.split("_")[-1])
    user_id = callback_query.from_user.id
    
    # Удаляем из БД
    await db.delete_reminder(reminder_id, user_id)
    
    await callback_query.answer("✅ Напоминание удалено")
    
    # Обновляем список
    await show_user_reminders(callback_query)

# Обработчики состояний для напоминаний
@dp.message(ReminderStates.waiting_for_title)
async def reminder_title_received(message: Message, state: FSMContext):
    """Обработать название напоминания"""
    title = message.text.strip()
    
    if len(title) < 3:
        await message.answer("❌ Название слишком короткое. Минимум 3 символа.")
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

@dp.message(ReminderStates.waiting_for_description)
async def reminder_description_received(message: Message, state: FSMContext):
    """Обработать описание напоминания"""
    description = message.text.strip()
    
    if len(description) > 500:
        await message.answer("❌ Описание слишком длинное. Максимум 500 символов.")
        return
    
    await state.update_data(description=description)
    await show_date_selection_message(message, state)

@dp.callback_query(F.data == "skip_description")
async def skip_description(callback_query: CallbackQuery, state: FSMContext):
    """Пропустить описание"""
    await state.update_data(description="")
    await show_date_selection_callback(callback_query, state)

async def show_date_selection_message(message: Message, state: FSMContext):
    """Показать выбор даты (для message)"""
    data = await state.get_data()
    title = data.get('title', 'Напоминание')
    
    text = f"""
➕ <b>Создание напоминания</b>

<b>Шаг 3 из 4:</b> Дата и время

✅ <b>Название:</b> {title}

Выберите дату и время напоминания:
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🌅 Сегодня 09:00", callback_data="quick_today_09"),
            InlineKeyboardButton(text="☀️ Сегодня 12:00", callback_data="quick_today_12")
        ],
        [
            InlineKeyboardButton(text="🌆 Сегодня 18:00", callback_data="quick_today_18"),
            InlineKeyboardButton(text="🌙 Сегодня 21:00", callback_data="quick_today_21")
        ],
        [
            InlineKeyboardButton(text="📅 Завтра 09:00", callback_data="quick_tomorrow_09"),
            InlineKeyboardButton(text="📅 Завтра 18:00", callback_data="quick_tomorrow_18")
        ],
        [InlineKeyboardButton(text="🗓️ Выбрать дату и время", callback_data="custom_datetime")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
    ])
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

async def show_date_selection_callback(callback_query: CallbackQuery, state: FSMContext):
    """Показать выбор даты (для callback)"""
    data = await state.get_data()
    title = data.get('title', 'Напоминание')
    
    text = f"""
➕ <b>Создание напоминания</b>

<b>Шаг 3 из 4:</b> Дата и время

✅ <b>Название:</b> {title}

Выберите дату и время напоминания:
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🌅 Сегодня 09:00", callback_data="quick_today_09"),
            InlineKeyboardButton(text="☀️ Сегодня 12:00", callback_data="quick_today_12")
        ],
        [
            InlineKeyboardButton(text="🌆 Сегодня 18:00", callback_data="quick_today_18"),
            InlineKeyboardButton(text="🌙 Сегодня 21:00", callback_data="quick_today_21")
        ],
        [
            InlineKeyboardButton(text="📅 Завтра 09:00", callback_data="quick_tomorrow_09"),
            InlineKeyboardButton(text="📅 Завтра 18:00", callback_data="quick_tomorrow_18")
        ],
        [InlineKeyboardButton(text="🗓️ Выбрать дату и время", callback_data="custom_datetime")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

# Быстрые обработчики дат
@dp.callback_query(F.data.startswith("quick_"))
async def quick_datetime_selection(callback_query: CallbackQuery, state: FSMContext):
    """Обработка быстрого выбора даты и времени"""
    data = callback_query.data.split("_")  # ['quick', 'today'/'tomorrow', '09']
    
    # Определяем дату
    if data[1] == "today":
        selected_date = datetime.now().date()
    else:  # tomorrow
        selected_date = datetime.now().date() + timedelta(days=1)
    
    # Определяем время
    hour = int(data[2])
    selected_datetime = datetime.combine(selected_date, datetime.min.time().replace(hour=hour))
    
    # Проверяем что время не в прошлом
    if selected_datetime < datetime.now():
        await callback_query.answer(
            "❌ Выбранное время уже прошло! Выберите будущее время.",
            show_alert=True
        )
        return
    
    # Сохраняем напоминание
    await save_reminder(callback_query, state, selected_datetime)

async def save_reminder(callback_query: CallbackQuery, state: FSMContext, reminder_datetime: datetime):
    """Сохранить напоминание в БД"""
    data = await state.get_data()
    user_id = callback_query.from_user.id
    
    title = data.get('title')
    description = data.get('description', '')
    
    # Сохраняем в БД
    await db.add_reminder(user_id, title, description, reminder_datetime.isoformat())
    
    text = f"""
🎉 <b>Напоминание создано!</b>

<b>📝 {title}</b>

Сработает {reminder_datetime.strftime('%d.%m.%Y в %H:%M')}

<b>✅ Что дальше:</b>
• В назначенное время получите уведомление
• Все напоминания доступны в меню

<i>До встречи! 😊</i>
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="➕ Создать еще", callback_data="create_reminder"),
            InlineKeyboardButton(text="📋 Мои напоминания", callback_data="my_reminders")
        ],
        [InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    await state.clear()

# Функция отправки заданий с пагинацией
async def send_tasks_page(message_or_query, page=0, edit=False):
    """Отправить страницу с заданиями"""
    tasks = await db.get_tasks(limit=50)
    
    if not tasks:
        text = "📭 <b>Заданий пока нет</b>\n\nПопробуйте обновить список позже."
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])
    else:
        # Пагинация
        start_idx = page * TASKS_PER_PAGE
        end_idx = start_idx + TASKS_PER_PAGE
        page_tasks = tasks[start_idx:end_idx]
        total_pages = (len(tasks) + TASKS_PER_PAGE - 1) // TASKS_PER_PAGE
        
        text = f"🔍 <b>Доступные задания</b> (стр. {page + 1}/{total_pages})\n\n"
        
        for i, task in enumerate(page_tasks, 1):
            task_id, title, description, price_customer, price_worker, location, category = task[0:7]
            
            # Определяем цену для отображения
            display_price = price_worker or price_customer or 0
            
            text += f"<b>{start_idx + i}. {title}</b>\n"
            text += f"💰 <b>{display_price:,} ₽</b>\n"
            text += f"📍 {location}\n"
            text += f"🏷️ {category}\n"
            
            # Краткое описание
            desc = description[:100] + "..." if len(description) > 100 else description
            text += f"<i>{desc}</i>\n\n"
            text += f"👆 /task_{task_id} для подробностей\n\n"
            text += "─" * 30 + "\n\n"
        
        # Кнопки навигации
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"tasks_page_{page-1}"))
        nav_buttons.append(InlineKeyboardButton(text=f"{page+1}/{total_pages}", callback_data="page_info"))
        if page < total_pages - 1:
            nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"tasks_page_{page+1}"))
        
        buttons = [nav_buttons] if nav_buttons else []
        buttons.extend([
            [
                InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks"),
                InlineKeyboardButton(text="🔍 Фильтры", callback_data="task_filters")
            ],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    if edit and hasattr(message_or_query, 'edit_text'):
        try:
            await message_or_query.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
        except:
            await message_or_query.answer(text, reply_markup=keyboard, parse_mode="HTML")
    else:
        await message_or_query.answer(text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data.startswith("tasks_page_"))
async def tasks_page_navigation(callback_query: CallbackQuery):
    """Навигация по страницам заданий"""
    page = int(callback_query.data.split("_")[-1])
    await send_tasks_page(callback_query, page=page, edit=True)

@dp.callback_query(F.data == "refresh_tasks")
async def refresh_tasks(callback_query: CallbackQuery):
    """Обновить список заданий"""
    await send_tasks_page(callback_query, page=0, edit=True)

# Обработчик детального просмотра задания
@dp.message(F.text.startswith("/task_"))
async def show_task_details(message: Message):
    """Показать детали задания"""
    try:
        task_id = int(message.text.split("_")[1])
        task = await db.get_task(task_id)
        
        if not task:
            await message.answer("❌ Задание не найдено")
            return
        
        task_id, title, description, price_customer, price_worker, location, category = task[0:7]
        
        display_price = price_worker or price_customer or 0
        
        text = f"""
📋 <b>{title}</b>

💰 <b>Оплата:</b> {display_price:,} ₽
📍 <b>Адрес:</b> {location}
🏷️ <b>Категория:</b> {category}

📝 <b>Описание:</b>
{description}

💡 <b>Важная информация:</b>
• Будьте пунктуальны
• Возьмите документы
• Уточните детали у заказчика
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Откликнуться", callback_data=f"respond_{task_id}"),
                InlineKeyboardButton(text="💬 Чаты", callback_data=f"task_chats_{task_id}")
            ],
            [
                InlineKeyboardButton(text="📞 Связаться", callback_data=f"contact_{task_id}"),
                InlineKeyboardButton(text="❤️ В избранное", callback_data=f"favorite_{task_id}")
            ],
            [InlineKeyboardButton(text="🔙 К списку", callback_data="refresh_tasks")]
        ])
        
        await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
        
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат команды")

@dp.callback_query(F.data.startswith("respond_"))
async def respond_to_task(callback_query: CallbackQuery):
    """Откликнуться на задание"""
    task_id = int(callback_query.data.split("_")[-1])
    user_id = callback_query.from_user.id
    
    # Добавляем отклик
    await db.add_response(user_id, task_id)
    
    await callback_query.answer("✅ Отклик отправлен! Заказчик получит уведомление.")

# Основная функция запуска бота
async def main():
    """Главная функция запуска бота"""
    await db.init_db()
    logger.info("База данных инициализирована")
    
    logger.info("Бот запускается...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())