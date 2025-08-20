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

from database import Database
from keyboards import *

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

class ModerationStates(StatesGroup):
    editing_task = State()
    setting_prices = State()

class TaskCreationStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_price = State()
    waiting_for_location = State()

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
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )

@dp.message(F.text == "🔍 Поиск заданий")
async def show_tasks(message: Message):
    """Показать список заданий"""
    await send_tasks_page(message, page=0)

@dp.message(F.text == "👤 Мой профиль")
async def show_profile(message: Message):
    """Показать профиль пользователя"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if user:
        # Распаковываем расширенные данные пользователя
        user_id, username, first_name, phone, reg_date, notifications, is_active, user_type, is_verified, completed_tasks, rating, vacation_start, vacation_end, roles = user
        
        # Получаем статистику
        responses = await db.get_user_responses(user_id)
        
        # Статус отпуска
        vacation_status = ""
        if vacation_start and vacation_end:
            vacation_status = f"\n🏖️ <b>Отпуск:</b> {vacation_start} - {vacation_end}"
        
        # Статус проверенности
        verified_status = "✅ Проверенный" if is_verified else "⏳ Не проверен"
        
        profile_text = f"""
👤 <b>Мой профиль</b>

<b>👨‍💼 Имя:</b> {first_name or 'Не указано'}
<b>📱 Username:</b> @{username or 'Не указан'}
<b>📞 Телефон:</b> {phone or 'Не указан'}
<b>📅 Дата регистрации:</b> {reg_date[:10] if reg_date else 'Неизвестно'}
<b>👤 Тип:</b> {user_type}
<b>⭐ Статус:</b> {verified_status}
<b>⭐ Рейтинг:</b> {rating:.1f}/5.0{vacation_status}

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

# Обработчики календаря для напоминаний
@dp.callback_query(F.data == "add_reminder")
async def add_reminder_start(callback_query: CallbackQuery, state: FSMContext):
    """Начать создание напоминания"""
    await callback_query.message.edit_text(
        "📝 <b>Создание напоминания</b>\n\nВведите название напоминания:",
        parse_mode="HTML"
    )
    await state.set_state(ReminderStates.waiting_for_title)

@dp.message(ReminderStates.waiting_for_title)
async def reminder_title_received(message: Message, state: FSMContext):
    """Получаем название напоминания"""
    await state.update_data(title=message.text)
    await message.answer(
        "📝 <b>Описание напоминания</b>\n\nВведите описание напоминания (или отправьте /skip чтобы пропустить):",
        parse_mode="HTML"
    )
    await state.set_state(ReminderStates.waiting_for_description)

@dp.message(ReminderStates.waiting_for_description)
async def reminder_description_received(message: Message, state: FSMContext):
    """Получаем описание напоминания"""
    description = None if message.text == "/skip" else message.text
    await state.update_data(description=description)
    
    await message.answer(
        "📅 <b>Выберите дату напоминания:</b>",
        reply_markup=await SimpleCalendar().start_calendar(),
        parse_mode="HTML"
    )
    await state.set_state(ReminderStates.waiting_for_date)

@dp.callback_query(SimpleCalendarCallback.filter())
async def process_calendar_selection(callback_query: CallbackQuery, callback_data: dict, state: FSMContext):
    """Обработка выбора даты в календаре"""
    selected, date = await SimpleCalendar().process_selection(callback_query, callback_data)
    
    if selected:
        await state.update_data(date=date)
        await callback_query.message.edit_text(
            f"📅 Выбрана дата: <b>{date.strftime('%d.%m.%Y')}</b>\n\n⏰ Выберите время напоминания:",
            reply_markup=get_time_selection_keyboard(),
            parse_mode="HTML"
        )
        await state.set_state(ReminderStates.waiting_for_time)

@dp.callback_query(F.data.startswith("time_"))
async def time_selected(callback_query: CallbackQuery, state: FSMContext):
    """Обработка выбора времени"""
    time_str = callback_query.data.split("_")[1]
    
    if time_str == "custom":
        await callback_query.message.edit_text(
            "⏰ <b>Введите время в формате ЧЧ:ММ</b>\n\nНапример: 14:30",
            parse_mode="HTML"
        )
        return
    
    data = await state.get_data()
    selected_date = data['date']
    hour, minute = map(int, time_str.split(':'))
    
    reminder_datetime = datetime.combine(selected_date, datetime.min.time().replace(hour=hour, minute=minute))
    
    # Сохраняем напоминание в БД
    user_id = callback_query.from_user.id
    await db.add_reminder(
        user_id, 
        data['title'], 
        data.get('description', ''), 
        reminder_datetime
    )
    
    await callback_query.message.edit_text(
        f"✅ <b>Напоминание создано!</b>\n\n"
        f"📌 <b>{data['title']}</b>\n"
        f"📅 {reminder_datetime.strftime('%d.%m.%Y в %H:%M')}\n"
        f"📝 {data.get('description', 'Без описания')}",
        reply_markup=get_reminder_keyboard(),
        parse_mode="HTML"
    )
    
    await state.clear()

# Обработчики модерации заданий
@dp.callback_query(F.data == "moderation_queue")
async def show_moderation_queue(callback_query: CallbackQuery):
    """Показать очередь модерации (только для админов)"""
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    
    if not user or user[7] != 'admin':  # user_type field
        await callback_query.answer("❌ Доступ запрещен")
        return
    
    tasks = await db.get_tasks_for_moderation()
    
    if not tasks:
        text = "📋 <b>Очередь модерации</b>\n\n✅ Все задания промодерированы!"
    else:
        text = f"📋 <b>Очередь модерации</b> ({len(tasks)})\n\n"
        
        for i, task in enumerate(tasks[:5], 1):  # Показываем первые 5
            task_id, title, description, price_customer, price_worker, location, category, created_date, is_active, is_moderated, customer_id, admin_notes, required_roles, required_count, hours, only_verified, mod_id = task
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 Цена: {price_customer or 'Не указана'} ₽\n" 
            text += f"📍 {location}\n"
            text += f"🏷️ {category}\n\n"
    
    await callback_query.message.edit_text(
        text,
        reply_markup=get_admin_keyboard(),
        parse_mode="HTML"
    )

# Основные обработчики навигации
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

@dp.callback_query(F.data.startswith("tasks_page_"))
async def navigate_tasks(callback_query: CallbackQuery):
    """Навигация по страницам задач"""
    page = int(callback_query.data.split("_")[-1])
    await send_tasks_page(callback_query, page, edit=True)

@dp.callback_query(F.data == "refresh_tasks")
async def refresh_tasks(callback_query: CallbackQuery):
    """Обновить список задач"""
    await send_tasks_page(callback_query, page=0, edit=True)
    await callback_query.answer("✅ Список обновлен!")

@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback_query: CallbackQuery):
    """Вернуться в главное меню"""
    await callback_query.message.delete()
    await callback_query.message.answer(
        "🏠 <b>Главное меню</b>\n\nВыберите нужный раздел:",
        reply_markup=get_main_keyboard(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "back_to_tasks")
async def back_to_tasks(callback_query: CallbackQuery):
    """Вернуться к списку задач"""
    await send_tasks_page(callback_query, page=0, edit=True)

@dp.callback_query(F.data.startswith("respond_"))
async def respond_to_task(callback_query: CallbackQuery):
    """Откликнуться на задание"""
    task_id = int(callback_query.data.split("_")[1])
    user_id = callback_query.from_user.id
    
    # Добавляем отклик в БД
    await db.add_response(user_id, task_id)
    
    await callback_query.answer("✅ Отклик отправлен! Заказчик свяжется с вами.")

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

# Обработчик команд /task_ID
@dp.message(F.text.startswith("/task_"))
async def show_task_details(message: Message):
    """Показать детали задания"""
    try:
        task_id = int(message.text.split("_")[1])
        task = await db.get_task(task_id)
        
        if not task:
            await message.answer("❌ Задание не найдено")
            return
        
        # Распаковываем расширенные данные задания
        task_id, title, description, price_customer, price_worker, location, category, created_date, is_active, is_moderated, customer_id, admin_notes, required_roles, required_count, hours, only_verified = task
        
        try:
            created = datetime.fromisoformat(created_date.replace('Z', '+00:00'))
            date_str = created.strftime("%d.%m.%Y в %H:%M")
        except:
            date_str = "Неизвестно"
        
        # Определяем какую цену показать
        user_id = message.from_user.id
        user = await db.get_user(user_id)
        user_type = user[7] if user else 'worker'
        
        if user_type == 'customer':
            display_price = price_customer or price_worker or 0
        else:
            display_price = price_worker or price_customer or 0
        
        text = f"""
📋 <b>{title}</b>

💰 <b>Оплата:</b> {display_price:,} ₽
📍 <b>Адрес:</b> {location}
🏷️ <b>Категория:</b> {category}
🗓️ <b>Опубликовано:</b> {date_str}
⏰ <b>Продолжительность:</b> {hours} часов
👥 <b>Требуется:</b> {required_count} человек

📝 <b>Описание:</b>
{description}

💡 <b>Что нужно знать:</b>
• Будьте пунктуальны
• Уточните детали у заказчика
• Возьмите с собой документы
        """
        
        if only_verified:
            text += "\n🔒 <b>Только для проверенных исполнителей</b>"
        
        await message.answer(
            text,
            reply_markup=get_task_keyboard(task_id, user_type),
            parse_mode="HTML"
        )
        
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат команды")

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