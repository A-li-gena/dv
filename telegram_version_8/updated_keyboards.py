# updated_keyboards.py - Обновленные клавиатуры с исправлениями

from aiogram.types import (ReplyKeyboardMarkup, KeyboardButton, 
                          InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo)
from aiogram_calendar import SimpleCalendar
from datetime import datetime, date
from text_corrections import get_metro_stations_list, get_corrected_text

def get_main_keyboard():
    """Главная клавиатура с исправленными эмодзи и текстами"""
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
    """Клавиатура профиля с новыми возможностями"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Редактировать профиль", callback_data="edit_profile")
            ],
            [
                InlineKeyboardButton(text="📊 Статистика", callback_data="profile_stats"),
                InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
            ],
            [
                InlineKeyboardButton(text="🎭 Мои роли", callback_data="my_roles")
            ],
            [
                InlineKeyboardButton(text="🔔 Настройки уведомлений", callback_data="notification_settings")
            ],
            [
                InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
            ]
        ]
    )
    return keyboard

def get_enhanced_hours_keyboard():
    """Улучшенная клавиатура выбора часов (задача 18) с кнопками от 4 до 24"""
    buttons = []
    
    # Первый ряд: 4-7 часов
    row1 = []
    for hour in range(4, 8):
        row1.append(InlineKeyboardButton(text=f"{hour}ч", callback_data=f"hours_{hour}"))
    buttons.append(row1)
    
    # Второй ряд: 8-11 часов  
    row2 = []
    for hour in range(8, 12):
        row2.append(InlineKeyboardButton(text=f"{hour}ч", callback_data=f"hours_{hour}"))
    buttons.append(row2)
    
    # Третий ряд: 12-15 часов
    row3 = []
    for hour in range(12, 16):
        row3.append(InlineKeyboardButton(text=f"{hour}ч", callback_data=f"hours_{hour}"))
    buttons.append(row3)
    
    # Четвертый ряд: 16-19 часов
    row4 = []
    for hour in range(16, 20):
        row4.append(InlineKeyboardButton(text=f"{hour}ч", callback_data=f"hours_{hour}"))
    buttons.append(row4)
    
    # Пятый ряд: 20-23 часа
    row5 = []
    for hour in range(20, 24):
        row5.append(InlineKeyboardButton(text=f"{hour}ч", callback_data=f"hours_{hour}"))
    buttons.append(row5)
    
    # Шестой ряд: 24 часа
    buttons.append([InlineKeyboardButton(text="24ч", callback_data="hours_24")])
    
    # Популярные варианты
    buttons.extend([
        [
            InlineKeyboardButton(text="⭐ 4ч (полдня)", callback_data="hours_4"),
            InlineKeyboardButton(text="⭐ 8ч (стандарт)", callback_data="hours_8")
        ],
        [
            InlineKeyboardButton(text="⭐ 12ч (удлиненный)", callback_data="hours_12"),
            InlineKeyboardButton(text="⭐ 24ч (сутки)", callback_data="hours_24")
        ]
    ])
    
    # Кнопка возврата
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_create_task")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_metro_stations_keyboard():
    """Клавиатура выбора станций метро с исправлениями"""
    stations = get_metro_stations_list()
    buttons = []
    
    # Группируем станции по 2 в ряд
    for i in range(0, len(stations), 2):
        row = []
        row.append(InlineKeyboardButton(text=stations[i], callback_data=f"metro_{stations[i]}"))
        
        if i + 1 < len(stations):
            row.append(InlineKeyboardButton(text=stations[i+1], callback_data=f"metro_{stations[i+1]}"))
        
        buttons.append(row)
    
    # Добавляем популярные станции в начало
    popular_stations = [
        "Невский проспект", "Площадь Ленина", "Технологический институт", 
        "Чёрная речка", "Горный институт", "Московская", "Купчино"
    ]
    
    popular_buttons = []
    for station in popular_stations:
        popular_buttons.append([InlineKeyboardButton(
            text=f"⭐ {station}", 
            callback_data=f"metro_{station}"
        )])
    
    # Вставляем популярные в начало
    buttons = popular_buttons + [[InlineKeyboardButton(text="➖ Все станции ➖", callback_data="show_all_stations")]] + buttons
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_location")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_enhanced_navigation_keyboard(current_section="main"):
    """Улучшенная клавиатура навигации с возвратами"""
    base_buttons = []
    
    # Основные разделы всегда доступны
    main_sections = [
        ("🔍 Поиск заданий", "search_tasks"),
        ("👤 Мой профиль", "show_profile"),  
        ("📋 Мои заказы", "show_orders"),
        ("📅 Напоминания", "show_reminders")
    ]
    
    # Добавляем основные разделы если не находимся в главном меню
    if current_section != "main":
        for text, callback in main_sections:
            base_buttons.append([InlineKeyboardButton(text=text, callback_data=callback)])
    
    # Добавляем возврат в зависимости от текущего раздела
    navigation_map = {
        "profile": "🏠 Главное меню",
        "tasks": "🏠 Главное меню", 
        "orders": "🏠 Главное меню",
        "reminders": "🏠 Главное меню",
        "settings": "🏠 Главное меню",
        "task_details": "🔍 К заданиям",
        "chat": "📋 К заданию",
        "vacation": "👤 К профилю",
        "notifications": "⚙️ К настройкам"
    }
    
    back_text = navigation_map.get(current_section, "🏠 Главное меню")
    back_callback = f"back_to_{current_section.replace('_details', '').replace('_', '_')}" if current_section != "main" else "back_to_main"
    
    base_buttons.append([InlineKeyboardButton(text=back_text, callback_data=back_callback)])
    
    return InlineKeyboardMarkup(inline_keyboard=base_buttons)

def get_vacation_calendar_keyboard():
    """Календарь для выбора дат отпуска"""
    # Используем стандартный календарь aiogram-calendar
    calendar = SimpleCalendar()
    return calendar.start_calendar()

def get_reminder_time_keyboard():
    """Клавиатура выбора времени для напоминаний"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🌅 Утром (09:00)", callback_data="time_09:00"),
                InlineKeyboardButton(text="☀️ Днем (12:00)", callback_data="time_12:00")
            ],
            [
                InlineKeyboardButton(text="🌆 Вечером (18:00)", callback_data="time_18:00"),
                InlineKeyboardButton(text="🌙 Ночью (21:00)", callback_data="time_21:00")
            ],
            [
                InlineKeyboardButton(text="⏰ Свое время", callback_data="time_custom")
            ],
            [
                InlineKeyboardButton(text="🔙 Изменить дату", callback_data="change_reminder_date")
            ]
        ]
    )
    return keyboard

def get_categories_keyboard_corrected():
    """Клавиатура категорий с исправленными названиями"""
    categories = [
        ("🏠 Переезды", "category_moving"),
        ("📦 Грузчики", "category_loading"), 
        ("🔧 Сборка мебели", "category_assembly"),
        ("🧽 Уборка", "category_cleaning"),
        ("⚡ Электрика", "category_electrical"),
        ("🚛 Транспорт", "category_transport"),
        ("🔨 Ремонт", "category_repair")
    ]
    
    buttons = []
    for text, callback in categories:
        buttons.append([InlineKeyboardButton(text=text, callback_data=callback)])
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_location")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_enhanced_settings_keyboard():
    """Улучшенная клавиатура настроек с новыми опциями"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔔 Уведомления", callback_data="notification_settings")
            ],
            [
                InlineKeyboardButton(text="🌍 Регион поиска", callback_data="region_settings"),
                InlineKeyboardButton(text="💰 Фильтры цен", callback_data="price_filters")
            ],
            [
                InlineKeyboardButton(text="🎭 Роли и специализации", callback_data="my_roles"),
                InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
            ],
            [
                InlineKeyboardButton(text="📅 Напоминания", callback_data="reminder_settings"),
                InlineKeyboardButton(text="🔒 Приватность", callback_data="privacy_settings")
            ],
            [
                InlineKeyboardButton(text="📱 Контакты", callback_data="contact_settings"),
                InlineKeyboardButton(text="🌐 Язык", callback_data="language_settings")
            ],
            [
                InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
            ]
        ]
    )
    return keyboard

def get_notification_types_keyboard():
    """Клавиатура для настройки типов уведомлений (задача 21)"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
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
                InlineKeyboardButton(text="🔙 К настройкам", callback_data="back_to_settings")
            ]
        ]
    )
    return keyboard

def get_driver_profile_keyboard():
    """Клавиатура для профиля водителя с исправленными единицами измерения"""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🚛 Тип транспорта", callback_data="edit_vehicle_type"),
                InlineKeyboardButton(text="📏 Размеры кузова (м)", callback_data="edit_vehicle_dimensions")
            ],
            [
                InlineKeyboardButton(text="⚖️ Грузоподъемность (кг)", callback_data="edit_vehicle_capacity"),
                InlineKeyboardButton(text="🔢 Гос. номер", callback_data="edit_license_plate")
            ],
            [
                InlineKeyboardButton(text="🆔 Права категории", callback_data="edit_license_category"),
                InlineKeyboardButton(text="📄 Документы", callback_data="manage_documents")
            ],
            [
                InlineKeyboardButton(text="💼 Дополнительные услуги", callback_data="additional_services")
            ],
            [
                InlineKeyboardButton(text="🔙 К профилю", callback_data="back_to_profile")
            ]
        ]
    )
    return keyboard

def get_back_keyboard(destination="main"):
    """Универсальная кнопка возврата"""
    back_texts = {
        "main": "🏠 Главное меню",
        "profile": "👤 К профилю",
        "tasks": "🔍 К заданиям", 
        "settings": "⚙️ К настройкам",
        "reminders": "📅 К напоминаниям",
        "orders": "📋 К заказам",
        "admin": "👑 К админке"
    }
    
    text = back_texts.get(destination, "🔙 Назад")
    callback = f"back_to_{destination}"
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=callback)]
        ]
    )
    return keyboard

# Функции для получения старых клавиатур с обратной совместимостью
def get_hours_keyboard():
    """Обратная совместимость"""
    return get_enhanced_hours_keyboard()

def get_settings_keyboard():
    """Обратная совместимость"""
    return get_enhanced_settings_keyboard()