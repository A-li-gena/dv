from aiogram.types import (ReplyKeyboardMarkup, KeyboardButton, 
                          InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo)
from aiogram_calendar import SimpleCalendar
from datetime import datetime, date

def get_main_keyboard():
    """Главная клавиатура с эмодзи (задача 15) и улучшенной навигацией (задача 3)"""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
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
        ],
        resize_keyboard=True,
        one_time_keyboard=False
    )
    return keyboard

def get_profile_keyboard():
    """Клавиатура профиля с эмодзи и возвратами"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📝 Редактировать профиль", callback_data="edit_profile")
            ],
            [
                InlineKeyboardButton(text="📊 Статистика", callback_data="statistics"),
                InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
            ],
            [
                InlineKeyboardButton(text="🎭 Мои роли", callback_data="my_roles")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")
            ]
        ]
    )
    return keyboard

def get_task_keyboard(task_id, user_type='worker'):
    """Клавиатура для задания в зависимости от типа пользователя"""
    buttons = []
    
    if user_type == 'worker':
        buttons.extend([
            [InlineKeyboardButton(text="✅ Откликнуться", callback_data=f"respond_{task_id}")],
            [
                InlineKeyboardButton(text="📞 Связаться", callback_data=f"contact_{task_id}"),
                InlineKeyboardButton(text="❤️ В избранное", callback_data=f"favorite_{task_id}")
            ]
        ])
    elif user_type == 'customer':
        buttons.extend([
            [InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_task_{task_id}")],
            [
                InlineKeyboardButton(text="👥 Отклики", callback_data=f"task_responses_{task_id}"),
                InlineKeyboardButton(text="💬 Чаты", callback_data=f"task_chats_{task_id}")
            ]
        ])
    elif user_type == 'admin':
        buttons.extend([
            [InlineKeyboardButton(text="✅ Модерировать", callback_data=f"moderate_{task_id}")],
            [
                InlineKeyboardButton(text="👥 Участники", callback_data=f"task_participants_{task_id}"),
                InlineKeyboardButton(text="💬 Все чаты", callback_data=f"admin_chats_{task_id}")
            ]
        ])
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад к списку", callback_data="back_to_tasks")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_tasks_navigation(page=0, total_pages=1):
    """Навигация по заданиям с улучшенными возвратами"""
    buttons = []
    
    # Кнопки навигации
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"tasks_page_{page-1}"))
    
    nav_buttons.append(InlineKeyboardButton(text=f"📄 {page+1}/{total_pages}", callback_data="current_page"))
    
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(text="Вперед ➡️", callback_data=f"tasks_page_{page+1}"))
    
    if nav_buttons:
        buttons.append(nav_buttons)
    
    # Функциональные кнопки
    buttons.extend([
        [
            InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks"),
            InlineKeyboardButton(text="🔍 Фильтр", callback_data="filter_tasks")
        ],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_settings_keyboard():
    """Клавиатура настроек с новыми опциями"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔔 Уведомления", callback_data="toggle_notifications")
            ],
            [
                InlineKeyboardButton(text="🌍 Регион поиска", callback_data="change_region")
            ],
            [
                InlineKeyboardButton(text="💰 Фильтр по цене", callback_data="price_filter")
            ],
            [
                InlineKeyboardButton(text="👤 Тип аккаунта", callback_data="account_type")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")
            ]
        ]
    )
    return keyboard

def get_reminder_keyboard():
    """Клавиатура для управления напоминаниями"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ Добавить напоминание", callback_data="add_reminder")
            ],
            [
                InlineKeyboardButton(text="📋 Мои напоминания", callback_data="my_reminders")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")
            ]
        ]
    )
    return keyboard

def get_calendar_keyboard():
    """Календарь для выбора даты напоминания (задача 4)"""
    return SimpleCalendar().start_calendar()

def get_time_selection_keyboard():
    """Клавиатура выбора времени"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🌅 Утром (9:00)", callback_data="time_09:00"),
                InlineKeyboardButton(text="🌞 Днем (14:00)", callback_data="time_14:00")
            ],
            [
                InlineKeyboardButton(text="🌆 Вечером (18:00)", callback_data="time_18:00"),
                InlineKeyboardButton(text="🌙 Ночью (21:00)", callback_data="time_21:00")
            ],
            [
                InlineKeyboardButton(text="⏰ Свое время", callback_data="time_custom")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="add_reminder")
            ]
        ]
    )
    return keyboard

def get_moderation_keyboard(task_id):
    """Клавиатура для модерации заданий"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve_task_{task_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_task_{task_id}")
            ],
            [
                InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_moderation_{task_id}")
            ],
            [
                InlineKeyboardButton(text="🔙 К списку", callback_data="moderation_queue")
            ]
        ]
    )
    return keyboard

def get_hours_keyboard():
    """Клавиатура выбора количества часов (задача 18)"""
    buttons = []
    hours_row = []
    
    for hour in range(4, 25):  # От 4 до 24 часов
        hours_row.append(InlineKeyboardButton(text=f"{hour}ч", callback_data=f"hours_{hour}"))
        
        # Добавляем по 4 кнопки в ряд
        if len(hours_row) == 4:
            buttons.append(hours_row)
            hours_row = []
    
    # Добавляем оставшиеся кнопки
    if hours_row:
        buttons.append(hours_row)
    
    # Кнопка возврата
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_create_task")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_roles_keyboard():
    """Клавиатура выбора ролей"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📦 Грузчик", callback_data="role_loader"),
                InlineKeyboardButton(text="🚛 Водитель", callback_data="role_driver")
            ],
            [
                InlineKeyboardButton(text="🏗️ Такелажник", callback_data="role_rigger"),
                InlineKeyboardButton(text="🔧 Сборщик мебели", callback_data="role_assembler")
            ],
            [
                InlineKeyboardButton(text="✅ Сохранить", callback_data="save_roles")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_profile")
            ]
        ]
    )
    return keyboard

def get_back_keyboard():
    """Простая кнопка назад с эмодзи"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")]
        ]
    )
    return keyboard

def get_admin_keyboard():
    """Клавиатура для администраторов"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📋 Очередь модерации", callback_data="moderation_queue"),
                InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")
            ],
            [
                InlineKeyboardButton(text="👥 Пользователи", callback_data="manage_users"),
                InlineKeyboardButton(text="📢 Рассылка", callback_data="broadcast")
            ],
            [
                InlineKeyboardButton(text="⚙️ Настройки системы", callback_data="system_settings")
            ],
            [
                InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")
            ]
        ]
    )
    return keyboard

def get_vacation_keyboard():
    """Клавиатура для управления отпуском (задача 11)"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🏖️ Уйти в отпуск", callback_data="start_vacation")
            ],
            [
                InlineKeyboardButton(text="🔚 Выйти из отпуска", callback_data="end_vacation")
            ],
            [
                InlineKeyboardButton(text="📅 Мои отпуска", callback_data="my_vacations")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_profile")
            ]
        ]
    )
    return keyboard

def get_confirmation_keyboard(action, item_id=None):
    """Универсальная клавиатура подтверждения"""
    callback_yes = f"confirm_{action}_{item_id}" if item_id else f"confirm_{action}"
    callback_no = f"cancel_{action}_{item_id}" if item_id else f"cancel_{action}"
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да", callback_data=callback_yes),
                InlineKeyboardButton(text="❌ Нет", callback_data=callback_no)
            ]
        ]
    )
    return keyboard