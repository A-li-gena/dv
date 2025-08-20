import asyncio
import logging
import os
import json
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv
import aiosqlite

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=os.getenv('BOT_TOKEN'))
dp = Dispatcher(storage=MemoryStorage())

# Состояния для FSM
class ReminderStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_description = State()

class NotificationStates(StatesGroup):
    setting_up = State()

# Функции клавиатур
def get_main_keyboard(user_type='worker'):
    """Главная клавиатура"""
    base_buttons = [
        [
            KeyboardButton(text="🔍 Поиск заданий"),
            KeyboardButton(text="👤 Мой профиль")
        ],
        [
            KeyboardButton(text="📋 Мои заказы"),
            KeyboardButton(text="🔔 Уведомления")
        ],
        [
            KeyboardButton(text="📅 Напоминания"),
            KeyboardButton(text="⚙️ Настройки")
        ],
        [
            KeyboardButton(text="💬 Поддержка")
        ]
    ]
    
    if user_type == 'admin':
        base_buttons.insert(-1, [KeyboardButton(text="👑 Панель админа")])
    elif user_type == 'customer':
        base_buttons.insert(1, [KeyboardButton(text="📝 Создать задание")])
    
    return ReplyKeyboardMarkup(
        keyboard=base_buttons,
        resize_keyboard=True,
        one_time_keyboard=False
    )

def get_notification_keyboard():
    """Клавиатура уведомлений"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🆕 Новые задания", callback_data="toggle_new_tasks"),
            InlineKeyboardButton(text="⚡ Срочные задания", callback_data="toggle_urgent_tasks")
        ],
        [
            InlineKeyboardButton(text="💰 Высокооплачиваемые", callback_data="toggle_high_pay"),
            InlineKeyboardButton(text="📞 Отклики заказчиков", callback_data="toggle_responses")
        ],
        [
            InlineKeyboardButton(text="📅 Напоминания", callback_data="toggle_reminders"),
            InlineKeyboardButton(text="💬 Сообщения в чатах", callback_data="toggle_chat_messages")
        ],
        [
            InlineKeyboardButton(text="🏖️ Окончание отпуска", callback_data="toggle_vacation_end"),
            InlineKeyboardButton(text="🎯 Персональные", callback_data="toggle_personal")
        ],
        [
            InlineKeyboardButton(text="✅ Включить все", callback_data="enable_all_notifications"),
            InlineKeyboardButton(text="❌ Отключить все", callback_data="disable_all_notifications")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])

def get_settings_keyboard():
    """Клавиатура настроек"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔔 Уведомления", callback_data="notification_settings")
        ],
        [
            InlineKeyboardButton(text="🌍 Регион поиска", callback_data="region_settings"),
            InlineKeyboardButton(text="💰 Фильтры цен", callback_data="price_filters")
        ],
        [
            InlineKeyboardButton(text="🎭 Роли", callback_data="my_roles"),
            InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
        ],
        [
            InlineKeyboardButton(text="📱 Контакты", callback_data="contact_settings"),
            InlineKeyboardButton(text="🔒 Приватность", callback_data="privacy_settings")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])

def get_reminder_keyboard():
    """Клавиатура напоминаний"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="➕ Создать напоминание", callback_data="create_reminder")
        ],
        [
            InlineKeyboardButton(text="📋 Мои напоминания", callback_data="my_reminders")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])

# Класс базы данных
class Database:
    def __init__(self, db_path="bot.db"):
        self.db_path = db_path

    async def init_db(self):
        async with aiosqlite.connect(self.db_path) as db:
            # Таблица пользователей
            await db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    phone TEXT,
                    registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    notifications BOOLEAN DEFAULT 1,
                    is_active BOOLEAN DEFAULT 1,
                    user_type TEXT DEFAULT 'worker',
                    is_verified BOOLEAN DEFAULT 0,
                    completed_tasks INTEGER DEFAULT 0,
                    rating REAL DEFAULT 5.0,
                    vacation_start DATE,
                    vacation_end DATE,
                    roles TEXT DEFAULT '[]'
                )
            """)
            
            # Таблица заданий
            await db.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT,
                    price_customer INTEGER,
                    price_worker INTEGER,
                    location TEXT,
                    category TEXT,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    is_moderated BOOLEAN DEFAULT 1,
                    customer_id INTEGER,
                    admin_notes TEXT,
                    required_roles TEXT DEFAULT '[]',
                    required_count INTEGER DEFAULT 1,
                    hours INTEGER DEFAULT 8,
                    only_verified BOOLEAN DEFAULT 0
                )
            """)
            
            # Таблица откликов
            await db.execute("""
                CREATE TABLE IF NOT EXISTS responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    task_id INTEGER,
                    response_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending',
                    worker_notes TEXT,
                    is_present BOOLEAN,
                    completed BOOLEAN DEFAULT 0,
                    rating_from_customer INTEGER,
                    rating_from_worker INTEGER,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            """)
            
            # Таблица напоминаний
            await db.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    title TEXT NOT NULL,
                    description TEXT,
                    reminder_date DATETIME NOT NULL,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_sent BOOLEAN DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            """)
            
            await db.commit()
            
            # Добавляем тестовые данные
            await self.add_sample_data()

    async def add_sample_data(self):
        """Добавляем тестовые задания"""
        sample_tasks = [
            ("Переезд 1-комнатной квартиры", "Нужна помощь с переездом из центра в спальный район. Мебель: диван, шкаф, стол, холодильник.", 8000, 7000, "СПб, Центральный → Приморский", "Переезды"),
            ("Грузчики на склад", "Требуются грузчики для разгрузки фуры с товаром. Работа на 4-5 часов.", 2500, 2200, "СПб, Московский район", "Грузчики"),
            ("Сборка мебели IKEA", "Нужно собрать кухонный гарнитур и шкаф-купе. Все инструменты есть.", 4000, 3500, "СПб, Василеостровский", "Сборка мебели"),
            ("Переезд офиса", "Переезд небольшого офиса: столы, стулья, оргтехника. Аккуратность обязательна.", 15000, 13000, "СПб, Невский → Фрунзенский", "Переезды"),
            ("Разгрузка фуры возле метро", "Разгрузка товара с фуры. Работа на 3-4 часа.", 3500, 3000, "СПб, м. Горный институт", "Грузчики"),
            ("Переезд квартиры на Чёрной речке", "Переезд 2-комнатной квартиры. Есть лифт в обоих домах.", 9000, 8000, "СПб, м. Чёрная речка", "Переезды"),
        ]
        
        async with aiosqlite.connect(self.db_path) as db:
            for task in sample_tasks:
                title, description, price_customer, price_worker, location, category = task
                await db.execute("""
                    INSERT OR IGNORE INTO tasks (title, description, price_customer, price_worker, location, category, is_moderated)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                """, (title, description, price_customer, price_worker, location, category))
            await db.commit()

    async def add_user(self, user_id, username=None, first_name=None, user_type='worker'):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO users (user_id, username, first_name, user_type)
                VALUES (?, ?, ?, ?)
            """, (user_id, username, first_name, user_type))
            await db.commit()

    async def get_user(self, user_id):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            return await cursor.fetchone()

    async def update_user_notifications(self, user_id, notifications):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE users SET notifications = ? WHERE user_id = ?", (notifications, user_id))
            await db.commit()

    async def get_tasks(self, limit=10):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM tasks WHERE is_active = 1 AND is_moderated = 1 
                ORDER BY created_date DESC LIMIT ?
            """, (limit,))
            return await cursor.fetchall()

    async def get_task(self, task_id):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            return await cursor.fetchone()

    async def add_response(self, user_id, task_id):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO responses (user_id, task_id)
                VALUES (?, ?)
            """, (user_id, task_id))
            await db.commit()

    async def get_user_responses(self, user_id):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT r.*, t.title, t.price_worker, t.location 
                FROM responses r
                JOIN tasks t ON r.task_id = t.id
                WHERE r.user_id = ?
                ORDER BY r.response_date DESC
            """, (user_id,))
            return await cursor.fetchall()

    async def add_reminder(self, user_id, title, description, reminder_date):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO reminders (user_id, title, description, reminder_date)
                VALUES (?, ?, ?, ?)
            """, (user_id, title, description, reminder_date))
            await db.commit()

    async def get_user_reminders(self, user_id):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM reminders 
                WHERE user_id = ? AND reminder_date > datetime('now')
                ORDER BY reminder_date ASC
            """, (user_id,))
            return await cursor.fetchall()

    async def get_user_roles(self, user_id):
        """Получить роли пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT roles FROM users WHERE user_id = ?", (user_id,))
            result = await cursor.fetchone()
            if result and result[0]:
                import json
                try:
                    return json.loads(result[0])
                except:
                    return []
            return []

    async def add_user_role(self, user_id, role):
        """Добавить роль пользователю"""
        roles = await self.get_user_roles(user_id)
        if role not in roles:
            roles.append(role)
        await self.update_user_roles(user_id, roles)

    async def remove_user_role(self, user_id, role):
        """Удалить роль у пользователя"""
        roles = await self.get_user_roles(user_id)
        if role in roles:
            roles.remove(role)
        await self.update_user_roles(user_id, roles)

    async def update_user_roles(self, user_id, roles):
        """Обновить роли пользователя"""
        import json
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE users SET roles = ? WHERE user_id = ?", (json.dumps(roles), user_id))
            await db.commit()

# Инициализация базы данных
db = Database()

# ========================= ОСНОВНЫЕ ОБРАБОТЧИКИ =========================

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    
    await db.add_user(user_id, username, first_name)
    
    user = await db.get_user(user_id)
    user_type = user[7] if user else 'worker'
    
    welcome_text = f"""
🎉 <b>Добро пожаловать в MoveSPB!</b>

Привет, {first_name}! 👋

Я помогу тебе найти работу грузчика, переезды и другие задания в Санкт-Петербурге.

<b>🔥 Доступные функции:</b>
🔍 Поиск заданий - найти работу
📅 Напоминания - не забыть важные дела  
🔔 Уведомления - получать актуальную информацию
⚙️ Настройки - персонализация бота

<i>Выберите нужный раздел в меню ниже:</i>
    """
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_keyboard(user_type),
        parse_mode="HTML"
    )

@dp.message(F.text == "🔍 Поиск заданий")
async def show_tasks(message: Message):
    """Показать список заданий"""
    tasks = await db.get_tasks(limit=10)
    
    if not tasks:
        text = "📭 <b>Заданий пока нет</b>\n\nПопробуйте обновить список позже."
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])
    else:
        text = f"🔍 <b>Доступные задания</b> ({len(tasks)})\n\n"
        
        for i, task in enumerate(tasks[:5], 1):
            task_id, title, description, price_customer, price_worker, location, category = task[0:7]
            display_price = price_worker or price_customer or 0
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 <b>{display_price:,} ₽</b>\n"
            text += f"📍 {location}\n"
            text += f"🏷️ {category}\n"
            
            desc = description[:80] + "..." if len(description) > 80 else description
            text += f"<i>{desc}</i>\n\n"
            text += f"👆 /task_{task_id} для подробностей\n\n"
            text += "─" * 30 + "\n\n"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])

    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

@dp.message(F.text == "👤 Мой профиль")
async def show_profile(message: Message):
    """Показать профиль пользователя"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    if user:
        user_id, username, first_name, phone, reg_date, notifications, is_active, user_type, is_verified, completed_tasks, rating, vacation_start, vacation_end, roles = user
        
        vacation_status = ""
        if vacation_start and vacation_end:
            vacation_status = f"\n🏖️ <b>Отпуск:</b> {vacation_start} - {vacation_end}"
        
        verified_status = "✅ Проверенный исполнитель" if is_verified else f"⏳ До проверенного: {10 - completed_tasks} заданий"
        
        profile_text = f"""
👤 <b>Мой профиль</b>

<b>👨‍💼 Имя:</b> {first_name or 'Не указано'}
<b>📱 Username:</b> @{username or 'Не указан'}
<b>📞 Телефон:</b> {phone or 'Не указан'}
<b>📅 Регистрация:</b> {reg_date[:10] if reg_date else 'Неизвестно'}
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
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✏️ Редактировать", callback_data="edit_profile"),
            InlineKeyboardButton(text="📊 Статистика", callback_data="profile_stats")
        ],
        [
            InlineKeyboardButton(text="🎭 Роли", callback_data="my_roles"),
            InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])
    
    await message.answer(profile_text, reply_markup=keyboard, parse_mode="HTML")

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
        
        for i, response in enumerate(responses[:5], 1):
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
        
        for i, reminder in enumerate(reminders[:5], 1):
            reminder_id, user_id, title, description, reminder_date, created_date, is_sent = reminder
            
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
    
    await message.answer(text, reply_markup=get_reminder_keyboard(), parse_mode="HTML")

@dp.message(F.text == "🔔 Уведомления") 
async def show_notifications(message: Message):
    """Настройки уведомлений"""
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    
    status = "🔔 <b>Уведомления включены</b>" if user and user[5] else "🔕 <b>Уведомления отключены</b>"
    description = "Вы будете получать уведомления о новых заданиях." if user and user[5] else "Включите уведомления, чтобы не пропустить новые задания!"
    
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
• 🎯 Персональные сообщения
    """
    
    await message.answer(text, reply_markup=get_notification_keyboard(), parse_mode="HTML")

@dp.message(F.text == "⚙️ Настройки")
async def show_settings(message: Message):
    """Показать настройки"""
    text = """
⚙️ <b>Настройки</b>

Настройте бот под свои предпочтения:

🔔 <b>Уведомления</b> - управление всеми типами уведомлений
🌍 <b>Регион поиска</b> - выберите районы СПб для поиска  
💰 <b>Фильтры цен</b> - минимальная стоимость заданий
🎭 <b>Роли</b> - выберите ваши специализации
📱 <b>Контакты</b> - управление контактной информацией
🔒 <b>Приватность</b> - настройки видимости данных

<b>⚡ Выберите раздел:</b>
    """
    
    await message.answer(text, reply_markup=get_settings_keyboard(), parse_mode="HTML")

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

Ответы на эти и другие вопросы вы найдете в нашем FAQ или можете обратиться к администратору.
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

<b>🎯 Быстрый доступ:</b>
• 🔍 Поиск заданий
• 👤 Мой профиль  
• 📋 Мои заказы
• 📅 Напоминания
• 🔔 Уведомления
• ⚙️ Настройки

<i>Используйте меню внизу для навигации</i>
    """
    
    # Используем InlineKeyboardMarkup для edit_text
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🔍 Поиск заданий", callback_data="search_tasks"),
            InlineKeyboardButton(text="👤 Мой профиль", callback_data="show_profile")
        ],
        [
            InlineKeyboardButton(text="📋 Мои заказы", callback_data="show_orders"),
            InlineKeyboardButton(text="📅 Напоминания", callback_data="show_reminders")
        ],
        [
            InlineKeyboardButton(text="🔔 Уведомления", callback_data="show_notifications"),
            InlineKeyboardButton(text="⚙️ Настройки", callback_data="show_settings")
        ]
    ])
    
    await callback_query.message.edit_text(
        text,
        reply_markup=keyboard,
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

# Обработчики inline-кнопок главного меню
@dp.callback_query(F.data == "search_tasks")
async def search_tasks_inline(callback_query: CallbackQuery):
    """Поиск заданий через inline-кнопку"""
    await show_tasks_inline(callback_query)

@dp.callback_query(F.data == "show_profile")
async def show_profile_inline(callback_query: CallbackQuery):
    """Профиль через inline-кнопку"""
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    
    if user:
        user_id, username, first_name, phone, reg_date, notifications, is_active, user_type, is_verified, completed_tasks, rating, vacation_start, vacation_end, roles = user
        
        vacation_status = ""
        if vacation_start and vacation_end:
            vacation_status = f"\n🏖️ <b>Отпуск:</b> {vacation_start} - {vacation_end}"
        
        verified_status = "✅ Проверенный исполнитель" if is_verified else f"⏳ До проверенного: {10 - completed_tasks} заданий"
        
        profile_text = f"""
👤 <b>Мой профиль</b>

<b>👨‍💼 Имя:</b> {first_name or 'Не указано'}
<b>📱 Username:</b> @{username or 'Не указан'}
<b>📞 Телефон:</b> {phone or 'Не указан'}
<b>📅 Регистрация:</b> {reg_date[:10] if reg_date else 'Неизвестно'}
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
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✏️ Редактировать", callback_data="edit_profile"),
            InlineKeyboardButton(text="📊 Статистика", callback_data="profile_stats")
        ],
        [
            InlineKeyboardButton(text="🎭 Роли", callback_data="my_roles"),
            InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
        ],
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
        ]
    ])
    
    await callback_query.message.edit_text(profile_text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data == "show_orders")
async def show_orders_inline(callback_query: CallbackQuery):
    """Мои заказы через inline-кнопку"""
    user_id = callback_query.from_user.id
    responses = await db.get_user_responses(user_id)
    
    if not responses:
        text = """
📋 <b>Мои заказы</b>

📭 У вас пока нет откликов на задания.

Перейдите в раздел "🔍 Поиск заданий" чтобы найти подходящую работу!
        """
    else:
        text = f"📋 <b>Мои заказы</b> ({len(responses)})\n\n"
        
        for i, response in enumerate(responses[:5], 1):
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
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data == "show_reminders")
async def show_reminders_inline(callback_query: CallbackQuery):
    """Напоминания через inline-кнопку"""
    await show_user_reminders(callback_query)

@dp.callback_query(F.data == "show_notifications")
async def show_notifications_inline(callback_query: CallbackQuery):
    """Уведомления через inline-кнопку"""
    await notification_settings(callback_query)

@dp.callback_query(F.data == "show_settings")
async def show_settings_inline(callback_query: CallbackQuery):
    """Настройки через inline-кнопку"""
    text = """
⚙️ <b>Настройки</b>

Настройте бот под свои предпочтения:

🔔 <b>Уведомления</b> - управление всеми типами уведомлений
🌍 <b>Регион поиска</b> - выберите районы СПб для поиска  
💰 <b>Фильтры цен</b> - минимальная стоимость заданий
🎭 <b>Роли</b> - выберите ваши специализации
📱 <b>Контакты</b> - управление контактной информацией
🔒 <b>Приватность</b> - настройки видимости данных

<b>⚡ Выберите раздел:</b>
    """
    
    await callback_query.message.edit_text(text, reply_markup=get_settings_keyboard(), parse_mode="HTML")

async def show_tasks_inline(callback_query: CallbackQuery):
    """Показать задания через inline-кнопку"""
    tasks = await db.get_tasks(limit=10)
    
    if not tasks:
        text = "📭 <b>Заданий пока нет</b>\n\nПопробуйте обновить список позже."
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])
    else:
        text = f"🔍 <b>Доступные задания</b> ({len(tasks)})\n\n"
        
        for i, task in enumerate(tasks[:5], 1):
            task_id, title, description, price_customer, price_worker, location, category = task[0:7]
            display_price = price_worker or price_customer or 0
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 <b>{display_price:,} ₽</b>\n"
            text += f"📍 {location}\n"
            text += f"🏷️ {category}\n"
            
            desc = description[:80] + "..." if len(description) > 80 else description
            text += f"<i>{desc}</i>\n\n"
            text += f"👆 /task_{task_id} для подробностей\n\n"
            text += "─" * 30 + "\n\n"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])

    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
# Обработчики настроек
@dp.callback_query(F.data == "notification_settings")
async def notification_settings(callback_query: CallbackQuery):
    """Настройки уведомлений"""
    user_id = callback_query.from_user.id
    user = await db.get_user(user_id)
    
    status = "🔔 <b>Уведомления включены</b>" if user and user[5] else "🔕 <b>Уведомления отключены</b>"
    
    text = f"""
{status}

<b>🔔 Управление уведомлениями:</b>
Выберите типы уведомлений, которые хотите получать.
    """
    
    await callback_query.message.edit_text(text, reply_markup=get_notification_keyboard(), parse_mode="HTML")

@dp.callback_query(F.data == "region_settings")
async def region_settings(callback_query: CallbackQuery):
    """Настройки региона"""
    text = """
🌍 <b>Настройки региона</b>

<b>Текущий регион:</b> Санкт-Петербург

<b>Доступные районы для поиска заданий:</b>
• Центральный
• Невский
• Московский
• Приморский
• Василеостровский
• Фрунзенский
• Красносельский

<i>Функция выбора районов в разработке</i>
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data == "price_filters")
async def price_filters(callback_query: CallbackQuery):
    """Фильтры цен"""
    text = """
💰 <b>Фильтры по цене</b>

<b>Текущие настройки:</b>
• Минимальная цена: не задана
• Показывать все задания

<b>Рекомендуемые фильтры:</b>
• От 1000 ₽ - базовые задания
• От 3000 ₽ - средние задания  
• От 5000 ₽ - высокооплачиваемые

<i>Настройка фильтров в разработке</i>
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

def get_role_management_keyboard(user_roles=None):
    """Клавиатура управления ролями пользователя"""
    if user_roles is None:
        user_roles = []
    
    available_roles = [
        ("loader", "📦 Грузчик"),
        ("driver", "🚛 Водитель"), 
        ("rigger", "🏗️ Такелажник"),
        ("assembler", "🔧 Сборщик мебели"),
        ("cleaner", "🧽 Уборщик"),
        ("electrician", "⚡ Электрик")
    ]
    
    buttons = []
    for role_code, role_name in available_roles:
        if role_code in user_roles:
            # Роль уже выбрана - кнопка для удаления
            button_text = f"✅ {role_name}"
            callback_data = f"remove_role_{role_code}"
        else:
            # Роль не выбрана - кнопка для добавления
            button_text = f"⬜ {role_name}"
            callback_data = f"add_role_{role_code}"
        
        buttons.append([InlineKeyboardButton(text=button_text, callback_data=callback_data)])
    
    # Кнопки управления
    buttons.extend([
        [InlineKeyboardButton(text="💾 Сохранить изменения", callback_data="save_roles")],
        [InlineKeyboardButton(text="🔙 Назад к профилю", callback_data="show_profile")]
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# Обработчики ролей
@dp.callback_query(F.data == "my_roles")
async def show_my_roles(callback_query: CallbackQuery):
    """Показать и управлять ролями пользователя"""
    user_id = callback_query.from_user.id
    user_roles = await db.get_user_roles(user_id)
    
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
    
    await db.add_user_role(user_id, role)
    await callback_query.answer(f"✅ Роль добавлена")
    
    # Обновляем клавиатуру
    user_roles = await db.get_user_roles(user_id)
    await callback_query.message.edit_reply_markup(
        reply_markup=get_role_management_keyboard(user_roles)
    )

@dp.callback_query(F.data.startswith("remove_role_"))
async def remove_user_role(callback_query: CallbackQuery):
    """Удалить роль у пользователя"""
    role = callback_query.data.split("_", 2)[2]
    user_id = callback_query.from_user.id
    
    await db.remove_user_role(user_id, role)
    await callback_query.answer(f"❌ Роль удалена")
    
    # Обновляем клавиатуру
    user_roles = await db.get_user_roles(user_id)
    await callback_query.message.edit_reply_markup(
        reply_markup=get_role_management_keyboard(user_roles)
    )

@dp.callback_query(F.data == "save_roles")
async def save_roles(callback_query: CallbackQuery):
    """Сохранить изменения ролей"""
    await callback_query.answer("✅ Роли сохранены!")
    # Возвращаемся к профилю
    await show_profile_inline(callback_query)

@dp.callback_query(F.data == "vacation_settings")
async def vacation_settings(callback_query: CallbackQuery):
    """Настройки отпуска"""
    text = """
🏖️ <b>Настройки отпуска</b>

<b>Текущий статус:</b> Активен

<b>Что делает режим отпуска:</b>
• Скрывает новые задания
• Останавливает уведомления
• Сохраняет ваш профиль
• Можно включить/выключить в любое время

<i>Управление отпуском в разработке</i>
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data == "contact_settings")
async def contact_settings(callback_query: CallbackQuery):
    """Настройки контактов"""
    text = """
📱 <b>Настройки контактов</b>

<b>Ваши контакты:</b>
• Telegram: активен
• Телефон: не указан
• Email: не указан

<b>Настройки видимости:</b>
• Показывать заказчикам: да
• Показывать в профиле: да

<i>Управление контактами в разработке</i>
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data == "privacy_settings")
async def privacy_settings(callback_query: CallbackQuery):
    """Настройки приватности"""
    text = """
🔒 <b>Настройки приватности</b>

<b>Видимость профиля:</b>
• Показывать имя: да
• Показывать рейтинг: да
• Показывать статистику: да

<b>Безопасность:</b>
• Двухфакторная аутентификация: отключена
• История входов: доступна

<i>Настройки приватности в разработке</i>
    """
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

# Заглушки для остальных функций профиля
@dp.callback_query(F.data == "edit_profile")
async def edit_profile(callback_query: CallbackQuery):
    await callback_query.answer("✏️ Редактирование профиля - в разработке")

@dp.callback_query(F.data == "profile_stats")
async def profile_stats(callback_query: CallbackQuery):
    await callback_query.answer("📊 Детальная статистика - в разработке")

# Обработчики напоминаний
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
    
    await db.delete_reminder(reminder_id, user_id)
    await callback_query.answer("✅ Напоминание удалено")
    
    # Обновляем список
    await show_user_reminders(callback_query)

@dp.callback_query(F.data == "refresh_tasks")
async def refresh_tasks(callback_query: CallbackQuery):
    """Обновить список заданий"""
    tasks = await db.get_tasks(limit=10)
    
    if not tasks:
        text = "📭 <b>Заданий пока нет</b>\n\nПопробуйте обновить список позже."
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])
    else:
        text = f"🔍 <b>Доступные задания</b> ({len(tasks)})\n\n"
        
        for i, task in enumerate(tasks[:5], 1):
            task_id, title, description, price_customer, price_worker, location, category = task[0:7]
            display_price = price_worker or price_customer or 0
            
            text += f"<b>{i}. {title}</b>\n"
            text += f"💰 <b>{display_price:,} ₽</b>\n"
            text += f"📍 {location}\n"
            text += f"🏷️ {category}\n"
            
            desc = description[:80] + "..." if len(description) > 80 else description
            text += f"<i>{desc}</i>\n\n"
            text += f"👆 /task_{task_id} для подробностей\n\n"
            text += "─" * 30 + "\n\n"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ])

    # Проверяем, изменилось ли содержимое перед обновлением
    try:
        await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    except Exception as e:
        # Если не удается отредактировать, просто отправляем новое сообщение
        await callback_query.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    
    await callback_query.answer("🔄 Список обновлен!")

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
    await show_quick_datetime_selection(message, state)

@dp.callback_query(F.data == "skip_description")
async def skip_description(callback_query: CallbackQuery, state: FSMContext):
    """Пропустить описание"""
    await state.update_data(description="")
    await show_quick_datetime_selection_callback(callback_query, state)

async def show_quick_datetime_selection(message: Message, state: FSMContext):
    """Показать быстрый выбор даты и времени"""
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
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
    ])
    
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")

async def show_quick_datetime_selection_callback(callback_query: CallbackQuery, state: FSMContext):
    """Показать быстрый выбор даты и времени (callback версия)"""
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
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
    ])
    
    await callback_query.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")

# Быстрые обработчики дат
@dp.callback_query(F.data.startswith("quick_"))
async def quick_datetime_selection(callback_query: CallbackQuery, state: FSMContext):
    """Обработка быстрого выбора даты и времени"""
    data = callback_query.data.split("_")
    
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
    
    await db.add_response(user_id, task_id)
    await callback_query.answer("✅ Отклик отправлен! Заказчик получит уведомление.")

@dp.callback_query(F.data.startswith("task_chats_"))
async def task_chats(callback_query: CallbackQuery):
    await callback_query.answer("💬 Чаты - в разработке")

@dp.callback_query(F.data.startswith("contact_"))
async def contact_customer(callback_query: CallbackQuery):
    await callback_query.answer("📞 Связь с заказчиком - в разработке")

@dp.callback_query(F.data.startswith("favorite_"))
async def add_to_favorites(callback_query: CallbackQuery):
    await callback_query.answer("❤️ Добавлено в избранное")

# Основная функция запуска бота
async def main():
    """Главная функция запуска бота"""
    await db.init_db()
    logger.info("База данных инициализирована")
    
    logger.info("Бот запускается...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())