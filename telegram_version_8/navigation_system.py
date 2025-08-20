# navigation_system.py - Улучшенная система навигации и возвратов (Задача 3 из ТЗ)

import logging
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

logger = logging.getLogger(__name__)

class NavigationSystem:
    """Система улучшенной навигации с возвратами для всех разделов"""
    
    def __init__(self, bot, db):
        self.bot = bot
        self.db = db
    
    async def handle_back_navigation(self, callback_query: CallbackQuery, state: FSMContext = None):
        """Универсальный обработчик возвратов"""
        callback_data = callback_query.data
        user_id = callback_query.from_user.id
        
        # Очищаем состояние если нужно
        if state:
            await state.clear()
        
        # Определяем куда возвращаться
        if callback_data == "back_to_main":
            await self.show_main_menu(callback_query)
        elif callback_data == "back_to_profile":
            await self.show_profile(callback_query)
        elif callback_data == "back_to_tasks":
            await self.show_tasks_list(callback_query)
        elif callback_data == "back_to_reminders":
            await self.show_reminders_menu(callback_query)
        elif callback_data == "back_to_settings":
            await self.show_settings(callback_query)
        elif callback_data.startswith("back_to_task_"):
            task_id = int(callback_data.split("_")[-1])
            await self.show_task_details(callback_query, task_id)
        elif callback_data == "back_to_orders":
            await self.show_my_orders(callback_query)
        elif callback_data == "back_to_notifications":
            await self.show_notifications(callback_query)
        elif callback_data == "back_to_admin":
            await self.show_admin_panel(callback_query)
        else:
            # По умолчанию возвращаемся в главное меню
            await self.show_main_menu(callback_query)

    async def show_main_menu(self, callback_query: CallbackQuery):
        """Показать главное меню с улучшенным интерфейсом"""
        user_id = callback_query.from_user.id
        user = await self.db.get_user(user_id)
        user_type = user[7] if user else 'worker'
        first_name = user[2] if user else callback_query.from_user.first_name
        
        # Получаем актуальную статистику
        unread_notifications = 0
        active_reminders = len(await self.db.get_user_reminders(user_id)) if hasattr(self.db, 'get_user_reminders') else 0
        
        # Проверяем статус отпуска
        vacation_status = ""
        if user and user[11] and user[12]:  # vacation_start and vacation_end
            try:
                from datetime import datetime, date
                start_date = datetime.fromisoformat(user[11]).date()
                end_date = datetime.fromisoformat(user[12]).date()
                current_date = date.today()
                
                if start_date <= current_date <= end_date:
                    vacation_status = "\n🏖️ <i>Вы в отпуске</i>"
            except:
                pass
        
        text = f"""
🏠 <b>Главное меню MoveSPB</b>

Привет, {first_name}! 👋

<b>📊 Ваша статистика:</b>
• 📅 Напоминаний: {active_reminders}
• 🔔 Новых уведомлений: {unread_notifications}
• 👤 Тип аккаунта: {user_type}{vacation_status}

<b>🎯 Быстрый доступ:</b>
        """
        
        # Создаем адаптивную клавиатуру
        buttons = []
        
        # Основные разделы для всех
        buttons.extend([
            [
                InlineKeyboardButton(text="🔍 Поиск заданий", callback_data="search_tasks"),
                InlineKeyboardButton(text="👤 Мой профиль", callback_data="show_profile")
            ],
            [
                InlineKeyboardButton(text="📋 Мои заказы", callback_data="show_orders"),
                InlineKeyboardButton(text="📅 Напоминания", callback_data="show_reminders")
            ]
        ])
        
        # Дополнительные кнопки для заказчиков
        if user_type == 'customer':
            buttons.insert(-1, [
                InlineKeyboardButton(text="📝 Создать задание", callback_data="create_task")
            ])
        
        # Дополнительные кнопки для админов
        elif user_type == 'admin':
            buttons.insert(-1, [
                InlineKeyboardButton(text="👑 Панель админа", callback_data="admin_panel")
            ])
        
        # Общие разделы
        buttons.extend([
            [
                InlineKeyboardButton(text="🔔 Уведомления", callback_data="show_notifications"),
                InlineKeyboardButton(text="⚙️ Настройки", callback_data="show_settings")
            ],
            [
                InlineKeyboardButton(text="💬 Поддержка", callback_data="show_support"),
                InlineKeyboardButton(text="❓ Помощь", callback_data="show_help")
            ]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        try:
            await callback_query.message.edit_text(
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Ошибка при показе главного меню: {e}")
            await callback_query.message.answer(
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )

    async def show_profile(self, callback_query: CallbackQuery):
        """Показать профиль пользователя с улучшенной навигацией"""
        user_id = callback_query.from_user.id
        user = await self.db.get_user(user_id)
        
        if not user:
            await callback_query.answer("❌ Профиль не найден")
            return
        
        # Распаковываем данные пользователя
        user_id, username, first_name, phone, reg_date, notifications, is_active, user_type, is_verified, completed_tasks, rating, vacation_start, vacation_end, roles = user
        
        # Статус проверенности
        if is_verified:
            verified_status = "✅ Проверенный исполнитель"
        elif completed_tasks >= 10:
            # Автоматически обновляем статус
            verified_status = "✅ Проверенный исполнитель"
        else:
            needed = 10 - completed_tasks
            verified_status = f"⏳ До проверенного: {needed} заданий"
        
        # Статус отпуска
        vacation_status = ""
        if vacation_start and vacation_end:
            try:
                from datetime import datetime, date
                start_date = datetime.fromisoformat(vacation_start).date()
                end_date = datetime.fromisoformat(vacation_end).date()
                current_date = date.today()
                
                if start_date <= current_date <= end_date:
                    days_left = (end_date - current_date).days
                    vacation_status = f"\n🏖️ <b>В отпуске:</b> {days_left} дней до окончания"
                elif start_date > current_date:
                    days_until = (start_date - current_date).days
                    vacation_status = f"\n📅 <b>Отпуск запланирован:</b> через {days_until} дней"
            except:
                pass
        
        text = f"""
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

<b>🎯 Управление профилем:</b>
        """
        
        buttons = [
            [
                InlineKeyboardButton(text="✏️ Редактировать", callback_data="edit_profile"),
                InlineKeyboardButton(text="📊 Статистика", callback_data="profile_stats")
            ],
            [
                InlineKeyboardButton(text="🎭 Мои роли", callback_data="my_roles"),
                InlineKeyboardButton(text="🏖️ Отпуск", callback_data="vacation_settings")
            ],
            [
                InlineKeyboardButton(text="🔔 Настройки уведомлений", callback_data="notification_settings"),
                InlineKeyboardButton(text="🔒 Приватность", callback_data="privacy_settings")
            ],
            [
                InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
            ]
        ]
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def show_tasks_list(self, callback_query: CallbackQuery, page: int = 0):
        """Показать список заданий с навигацией"""
        user_id = callback_query.from_user.id
        user = await self.db.get_user(user_id)
        
        # Проверяем статус отпуска
        is_on_vacation = False
        if user and user[11] and user[12]:  # vacation_start and vacation_end
            try:
                from datetime import datetime, date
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

<b>😊 Хорошего отдыха!</b>
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏖️ Управление отпуском", callback_data="vacation_settings")],
                [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
            ])
            
            await callback_query.message.edit_text(
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
            return
        
        # Получаем задания с пагинацией
        TASKS_PER_PAGE = 3
        tasks = await self.db.get_tasks(limit=50)
        
        if not tasks:
            text = """
📭 <b>Заданий пока нет</b>

Сейчас нет доступных заданий. Попробуйте обновить список позже.

<b>💡 Что можно делать:</b>
• Настроить уведомления о новых заданиях
• Проверить фильтры поиска
• Обратиться в поддержку
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_tasks")],
                [InlineKeyboardButton(text="🔔 Настройки уведомлений", callback_data="notification_settings")],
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
                hours = task[14] if len(task) > 14 else 8
                only_verified = task[15] if len(task) > 15 else False
                
                # Определяем какую цену показать
                user_type = user[7] if user else 'worker'
                display_price = price_worker if user_type == 'worker' and price_worker else price_customer
                
                text += f"<b>{start_idx + i}. {title}</b>\n"
                text += f"💰 <b>{display_price:,} ₽</b>"
                if hours != 8:
                    text += f" • ⏰ {hours}ч"
                if only_verified:
                    text += " • 🔒 Только проверенные"
                text += f"\n📍 {location}\n"
                text += f"🏷️ {category}\n"
                
                # Краткое описание
                short_desc = description[:80] + "..." if len(description) > 80 else description
                text += f"<i>{short_desc}</i>\n"
                text += f"👆 /task_{task_id} - подробнее\n\n"
            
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
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def show_task_details(self, callback_query: CallbackQuery, task_id: int):
        """Показать детали задания с улучшенной навигацией"""
        task = await self.db.get_task(task_id)
        
        if not task:
            await callback_query.answer("❌ Задание не найдено")
            return
        
        user_id = callback_query.from_user.id
        user = await self.db.get_user(user_id)
        user_type = user[7] if user else 'worker'
        
        # Подробная информация о задании
        task_id, title, description, price_customer, price_worker, location, category, created_date, is_active, is_moderated, customer_id, admin_notes, required_roles, required_count, hours, only_verified = task
        
        # Определяем какую цену показать
        display_price = price_worker if user_type == 'worker' and price_worker else price_customer or price_customer
        
        text = f"""
📋 <b>{title}</b>

💰 <b>Оплата:</b> {display_price:,} ₽
📍 <b>Адрес:</b> {location}
🏷️ <b>Категория:</b> {category}
⏰ <b>Продолжительность:</b> {hours} часов
👥 <b>Требуется:</b> {required_count} человек

📝 <b>Описание:</b>
{description}

💡 <b>Важная информация:</b>
• Будьте пунктуальны
• Возьмите документы
• Уточните детали у заказчика
        """
        
        if only_verified:
            text += "\n🔒 <b>Только для проверенных исполнителей</b>"
        
        # Кнопки в зависимости от типа пользователя
        buttons = []
        
        if user_type == 'worker':
            buttons.extend([
                [
                    InlineKeyboardButton(text="✅ Откликнуться", callback_data=f"respond_{task_id}"),
                    InlineKeyboardButton(text="💬 Чаты", callback_data=f"task_chats_{task_id}")
                ],
                [
                    InlineKeyboardButton(text="📞 Связаться", callback_data=f"contact_{task_id}"),
                    InlineKeyboardButton(text="❤️ В избранное", callback_data=f"favorite_{task_id}")
                ]
            ])
        elif user_type == 'customer':
            buttons.extend([
                [
                    InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_task_{task_id}"),
                    InlineKeyboardButton(text="👥 Отклики", callback_data=f"task_responses_{task_id}")
                ],
                [InlineKeyboardButton(text="💬 Чаты задания", callback_data=f"task_chats_{task_id}")]
            ])
        elif user_type == 'admin':
            buttons.extend([
                [
                    InlineKeyboardButton(text="✅ Модерировать", callback_data=f"moderate_task_{task_id}"),
                    InlineKeyboardButton(text="👥 Участники", callback_data=f"task_participants_{task_id}")
                ],
                [InlineKeyboardButton(text="💬 Все чаты", callback_data=f"admin_all_chats_{task_id}")]
            ])
        
        buttons.extend([
            [
                InlineKeyboardButton(text="🔙 К списку", callback_data="back_to_tasks"),
                InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")
            ]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    # Дополнительные методы навигации...
    async def show_reminders_menu(self, callback_query: CallbackQuery):
        """Перенаправление к системе напоминаний"""
        # Будет использоваться ReminderSystem
        pass

    async def show_settings(self, callback_query: CallbackQuery):
        """Показать настройки с возвратами"""
        text = """
⚙️ <b>Настройки</b>

Настройте бот под свои предпочтения:

<b>🔔 Уведомления</b> - управление всеми типами уведомлений
<b>🌍 Регион поиска</b> - выберите районы СПб для поиска
<b>💰 Фильтр по цене</b> - минимальная стоимость заданий
<b>🎭 Роли</b> - выберите ваши специализации
<b>📱 Контакты</b> - управление контактной информацией
<b>🔒 Приватность</b> - настройки видимости данных

<b>⚡ Выберите раздел:</b>
        """
        
        buttons = [
            [
                InlineKeyboardButton(text="🔔 Уведомления", callback_data="notification_settings"),
                InlineKeyboardButton(text="🌍 Регион", callback_data="region_settings")
            ],
            [
                InlineKeyboardButton(text="💰 Фильтры цен", callback_data="price_filters"),
                InlineKeyboardButton(text="🎭 Роли", callback_data="my_roles")
            ],
            [
                InlineKeyboardButton(text="📱 Контакты", callback_data="contact_settings"),
                InlineKeyboardButton(text="🔒 Приватность", callback_data="privacy_settings")
            ],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ]
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def show_help(self, callback_query: CallbackQuery):
        """Показать помощь с навигацией"""
        text = """
❓ <b>Помощь MoveSPB</b>

<b>🎯 Быстрый старт:</b>
1. Заполните профиль и выберите роли
2. Включите уведомления о новых заданиях
3. Просматривайте задания и откликайтесь
4. Общайтесь с заказчиками через чаты
5. Выполняйте задания и получайте рейтинг

<b>📋 Основные функции:</b>
• <b>🔍 Поиск заданий</b> - найти подходящую работу
• <b>💬 Чаты</b> - общение с заказчиками
• <b>📅 Напоминания</b> - не забыть важные события
• <b>🏖️ Отпуск</b> - временно скрыть задания
• <b>⚙️ Настройки</b> - персонализация бота

<b>🆘 Нужна помощь?</b>
        """
        
        buttons = [
            [
                InlineKeyboardButton(text="📖 Подробное руководство", callback_data="detailed_guide"),
                InlineKeyboardButton(text="❓ FAQ", callback_data="show_faq")
            ],
            [
                InlineKeyboardButton(text="💬 Связаться с поддержкой", callback_data="show_support"),
                InlineKeyboardButton(text="🐛 Сообщить об ошибке", callback_data="report_bug")
            ],
            [InlineKeyboardButton(text="🏠 Главное меню", callback_data="back_to_main")]
        ]
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    # Заглушки для остальных методов (будут реализованы по мере необходимости)
    async def show_my_orders(self, callback_query: CallbackQuery):
        """Показать мои заказы"""
        pass
    
    async def show_notifications(self, callback_query: CallbackQuery):
        """Показать уведомления"""
        pass
    
    async def show_admin_panel(self, callback_query: CallbackQuery):
        """Показать панель админа"""
        pass