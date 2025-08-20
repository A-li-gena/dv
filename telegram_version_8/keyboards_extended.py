# keyboards_extended.py - Расширенные клавиатуры для новых функций

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
import json

def get_admin_moderation_keyboard():
    """Клавиатура администратора для модерации"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📋 Очередь модерации", callback_data="moderation_queue"),
                InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")
            ],
            [
                InlineKeyboardButton(text="👥 Управление пользователями", callback_data="manage_users"),
                InlineKeyboardButton(text="📢 Рассылка", callback_data="broadcast_message")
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

def get_task_moderation_keyboard(task_id: int):
    """Клавиатура для модерации конкретного задания"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="💵 Цена для заказчика", callback_data=f"set_customer_price_{task_id}"),
                InlineKeyboardButton(text="💰 Цена для работника", callback_data=f"set_worker_price_{task_id}")
            ],
            [
                InlineKeyboardButton(text="✏️ Редактировать описание", callback_data=f"edit_description_{task_id}"),
                InlineKeyboardButton(text="🏷️ Изменить категорию", callback_data=f"change_category_{task_id}")
            ],
            [
                InlineKeyboardButton(text="✅ Одобрить задание", callback_data=f"approve_task_{task_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_task_{task_id}")
            ],
            [
                InlineKeyboardButton(text="📝 Добавить заметки", callback_data=f"add_notes_{task_id}")
            ],
            [
                InlineKeyboardButton(text="🔙 К очереди", callback_data="moderation_queue")
            ]
        ]
    )
    return keyboard

def get_customer_confirmation_keyboard(task_id: int):
    """Клавиатура подтверждения для заказчика"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, согласен", callback_data=f"accept_moderation_{task_id}"),
                InlineKeyboardButton(text="❌ Нет, отменить", callback_data=f"cancel_moderation_{task_id}")
            ],
            [
                InlineKeyboardButton(text="📝 Изменить задание", callback_data=f"edit_task_{task_id}")
            ]
        ]
    )
    return keyboard

def get_role_management_keyboard(user_roles: list = None):
    """Клавиатура управления ролями пользователя"""
    available_roles = [
        ("loader", "📦 Грузчик"),
        ("driver", "🚛 Водитель"), 
        ("rigger", "🏗️ Такелажник"),
        ("assembler", "🔧 Сборщик мебели"),
        ("cleaner", "🧽 Уборщик"),
        ("electrician", "⚡ Электрик")
    ]
    
    if user_roles is None:
        user_roles = []
    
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
        [InlineKeyboardButton(text="🔙 Назад к профилю", callback_data="back_to_profile")]
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_task_creation_roles_keyboard():
    """Клавиатура выбора ролей при создании задания"""
    available_roles = [
        ("loader", "📦 Грузчики"),
        ("driver", "🚛 Водители"), 
        ("rigger", "🏗️ Такелажники"),
        ("assembler", "🔧 Сборщики мебели"),
        ("cleaner", "🧽 Уборщики"),
        ("any", "👥 Любые исполнители")
    ]
    
    buttons = []
    for role_code, role_name in available_roles:
        buttons.append([InlineKeyboardButton(
            text=role_name, 
            callback_data=f"select_task_role_{role_code}"
        )])
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_create_task")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_workers_count_keyboard():
    """Клавиатура выбора количества работников"""
    buttons = []
    
    # Кнопки для количества от 1 до 10
    for i in range(1, 11):
        if i <= 5:
            if i == 1:
                row_buttons = [InlineKeyboardButton(text=f"{i} человек", callback_data=f"workers_count_{i}")]
            else:
                row_buttons.append(InlineKeyboardButton(text=f"{i}", callback_data=f"workers_count_{i}"))
                
            if i == 5:
                buttons.append(row_buttons)
                row_buttons = []
        else:
            if i == 6:
                row_buttons = [InlineKeyboardButton(text=f"{i}", callback_data=f"workers_count_{i}")]
            else:
                row_buttons.append(InlineKeyboardButton(text=f"{i}", callback_data=f"workers_count_{i}"))
                
            if i == 10:
                buttons.append(row_buttons)
    
    # Специальные варианты
    buttons.extend([
        [
            InlineKeyboardButton(text="15 человек", callback_data="workers_count_15"),
            InlineKeyboardButton(text="20 человек", callback_data="workers_count_20")
        ],
        [InlineKeyboardButton(text="✏️ Свое количество", callback_data="workers_count_custom")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_create_task")]
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_verified_only_keyboard():
    """Клавиатура выбора 'только проверенные'"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Только проверенные", callback_data="verified_only_yes"),
                InlineKeyboardButton(text="👥 Все исполнители", callback_data="verified_only_no")
            ],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_create_task")]
        ]
    )
    return keyboard

def get_main_keyboard_with_admin(user_type='worker'):
    """Главная клавиатура с учетом типа пользователя"""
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
    
    # Добавляем специальные кнопки для разных типов пользователей
    if user_type == 'admin':
        base_buttons.insert(-1, [KeyboardButton(text="👑 Панель админа")])
    elif user_type == 'customer':
        base_buttons.insert(1, [KeyboardButton(text="📝 Создать задание")])
    
    keyboard = ReplyKeyboardMarkup(
        keyboard=base_buttons,
        resize_keyboard=True,
        one_time_keyboard=False
    )
    return keyboard