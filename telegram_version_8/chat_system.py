# chat_system.py - Система чатов (Задача 6 из ТЗ - самая важная)

import asyncio
import logging
from datetime import datetime
from aiogram import Bot, types, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import json

logger = logging.getLogger(__name__)

class ChatStates(StatesGroup):
    """Состояния для чат-системы"""
    writing_message = State()
    adding_participants = State()
    creating_dispute = State()
    adding_note = State()

class ChatSystem:
    def __init__(self, bot: Bot, db):
        self.bot = bot
        self.db = db

    async def create_task_chat(self, task_id: int, chat_type: str = 'general'):
        """Создать чат для задания"""
        async with self.db.connection() as db:
            await db.execute("""
                INSERT INTO chats (task_id, chat_type, participants, created_date)
                VALUES (?, ?, ?, datetime('now'))
            """, (task_id, chat_type, json.dumps([])))
            await db.commit()

    async def add_participant_to_chat(self, task_id: int, user_id: int, chat_type: str = 'general'):
        """Добавить участника в чат"""
        async with self.db.connection() as db:
            # Получаем текущих участников
            cursor = await db.execute("""
                SELECT id, participants FROM chats 
                WHERE task_id = ? AND chat_type = ?
            """, (task_id, chat_type))
            result = await cursor.fetchone()
            
            if result:
                chat_id, participants_json = result
                participants = json.loads(participants_json or '[]')
                
                if user_id not in participants:
                    participants.append(user_id)
                    await db.execute("""
                        UPDATE chats SET participants = ? WHERE id = ?
                    """, (json.dumps(participants), chat_id))
                    await db.commit()
            else:
                # Создаем новый чат
                await db.execute("""
                    INSERT INTO chats (task_id, chat_type, participants)
                    VALUES (?, ?, ?)
                """, (task_id, chat_type, json.dumps([user_id])))
                await db.commit()

    async def show_task_chats(self, callback_query: CallbackQuery):
        """Показать доступные чаты для задания"""
        task_id = int(callback_query.data.split("_")[-1])
        user_id = callback_query.from_user.id
        
        # Получаем информацию о задании
        task = await self.db.get_task(task_id)
        if not task:
            await callback_query.answer("❌ Задание не найдено")
            return
        
        # Получаем информацию о пользователе
        user = await self.db.get_user(user_id)
        user_type = user[7] if user else 'worker'
        
        title = task[1]
        
        text = f"""
💬 <b>Чаты задания</b>

<b>📋 {title}</b>

<b>🗨️ Доступные чаты:</b>
        """
        
        buttons = []
        
        # Общий чат задания
        buttons.append([InlineKeyboardButton(
            text="👥 Общий чат исполнителей", 
            callback_data=f"open_chat_general_{task_id}"
        )])
        
        # Чат поддержки (для всех)
        buttons.append([InlineKeyboardButton(
            text="🛠️ Чат с поддержкой", 
            callback_data=f"open_chat_support_{task_id}"
        )])
        
        # Чат споров (если есть активные споры или права для создания)
        if user_type in ['customer', 'admin']:
            buttons.append([InlineKeyboardButton(
                text="⚖️ Споры и претензии", 
                callback_data=f"open_chat_dispute_{task_id}"
            )])
        
        # Дополнительные возможности для заказчика
        if user_type == 'customer':
            buttons.extend([
                [InlineKeyboardButton(
                    text="👥 Управление исполнителями", 
                    callback_data=f"manage_workers_{task_id}"
                )],
                [InlineKeyboardButton(
                    text="📝 Заметки по заданию", 
                    callback_data=f"task_notes_{task_id}"
                )]
            ])
        
        # Дополнительные возможности для исполнителя
        elif user_type == 'worker':
            buttons.extend([
                [InlineKeyboardButton(
                    text="✅ Отметиться на месте", 
                    callback_data=f"mark_present_{task_id}"
                )],
                [InlineKeyboardButton(
                    text="❌ Не выйду на задание", 
                    callback_data=f"mark_absent_{task_id}"
                )]
            ])
        
        # Дополнительные возможности для админа
        elif user_type == 'admin':
            buttons.extend([
                [InlineKeyboardButton(
                    text="🔍 Все чаты задания", 
                    callback_data=f"admin_all_chats_{task_id}"
                )],
                [InlineKeyboardButton(
                    text="👥 Участники задания", 
                    callback_data=f"task_participants_{task_id}"
                )],
                [InlineKeyboardButton(
                    text="📋 Отчеты и документы", 
                    callback_data=f"task_reports_{task_id}"
                )]
            ])
        
        buttons.append([InlineKeyboardButton(text="🔙 Назад к заданию", callback_data=f"back_to_task_{task_id}")])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def open_chat(self, callback_query: CallbackQuery):
        """Открыть конкретный чат"""
        data_parts = callback_query.data.split("_")
        chat_type = data_parts[2]
        task_id = int(data_parts[3])
        user_id = callback_query.from_user.id
        
        # Добавляем пользователя в чат
        await self.add_participant_to_chat(task_id, user_id, chat_type)
        
        # Получаем историю сообщений
        messages = await self.get_chat_messages(task_id, chat_type)
        
        # Получаем информацию о задании
        task = await self.db.get_task(task_id)
        title = task[1] if task else "Задание"
        
        chat_names = {
            'general': '👥 Общий чат исполнителей',
            'support': '🛠️ Чат с поддержкой',
            'dispute': '⚖️ Споры и претензии'
        }
        
        chat_name = chat_names.get(chat_type, 'Чат')
        
        if not messages:
            text = f"""
{chat_name}
<b>📋 {title}</b>

📭 <b>Пока нет сообщений</b>

Напишите первое сообщение чтобы начать общение!

<i>Введите ваше сообщение:</i>
            """
        else:
            text = f"""
{chat_name}
<b>📋 {title}</b>

<b>📬 История сообщений:</b>

            """
            
            for message in messages[-10:]:  # Последние 10 сообщений
                msg_id, sender_id, msg_text, timestamp = message
                
                # Получаем информацию об отправителе
                sender = await self.db.get_user(sender_id)
                sender_name = sender[2] if sender else f"Пользователь {sender_id}"
                
                try:
                    msg_time = datetime.fromisoformat(timestamp)
                    time_str = msg_time.strftime("%H:%M")
                except:
                    time_str = "??:??"
                
                text += f"<b>{sender_name}</b> [{time_str}]:\n{msg_text}\n\n"
            
            text += "<i>Введите ваше сообщение:</i>"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="💬 Написать сообщение", callback_data=f"write_message_{chat_type}_{task_id}"),
                InlineKeyboardButton(text="🔄 Обновить", callback_data=f"open_chat_{chat_type}_{task_id}")
            ],
            [InlineKeyboardButton(text="🔙 К чатам", callback_data=f"task_chats_{task_id}")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def get_chat_messages(self, task_id: int, chat_type: str, limit: int = 50):
        """Получить сообщения чата"""
        async with self.db.connection() as db:
            cursor = await db.execute("""
                SELECT cm.id, cm.user_id, cm.message_text, cm.created_date
                FROM chat_messages cm
                JOIN chats c ON cm.chat_id = c.id
                WHERE c.task_id = ? AND c.chat_type = ?
                ORDER BY cm.created_date ASC
                LIMIT ?
            """, (task_id, chat_type, limit))
            return await cursor.fetchall()

    async def write_message_start(self, callback_query: CallbackQuery, state: FSMContext):
        """Начать написание сообщения"""
        data_parts = callback_query.data.split("_")
        chat_type = data_parts[2]
        task_id = int(data_parts[3])
        
        await state.update_data(chat_type=chat_type, task_id=task_id)
        
        await callback_query.message.edit_text(
            f"✍️ <b>Написать сообщение</b>\n\nВведите ваше сообщение:",
            parse_mode="HTML"
        )
        
        await state.set_state(ChatStates.writing_message)

    async def process_message(self, message: Message, state: FSMContext):
        """Обработать отправленное сообщение"""
        data = await state.get_data()
        chat_type = data['chat_type']
        task_id = data['task_id']
        user_id = message.from_user.id
        
        # Сохраняем сообщение в БД
        await self.save_message(task_id, chat_type, user_id, message.text)
        
        # Уведомляем других участников
        await self.notify_chat_participants(task_id, chat_type, user_id, message.text)
        
        await message.answer(
            "✅ Сообщение отправлено!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="💬 Открыть чат", callback_data=f"open_chat_{chat_type}_{task_id}")]
            ])
        )
        
        await state.clear()

    async def save_message(self, task_id: int, chat_type: str, user_id: int, message_text: str):
        """Сохранить сообщение в базе данных"""
        async with self.db.connection() as db:
            # Получаем ID чата
            cursor = await db.execute("""
                SELECT id FROM chats WHERE task_id = ? AND chat_type = ?
            """, (task_id, chat_type))
            result = await cursor.fetchone()
            
            if result:
                chat_id = result[0]
                
                # Создаем таблицу сообщений если не существует
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS chat_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        chat_id INTEGER,
                        user_id INTEGER,
                        message_text TEXT NOT NULL,
                        created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        is_read BOOLEAN DEFAULT 0,
                        FOREIGN KEY (chat_id) REFERENCES chats (id),
                        FOREIGN KEY (user_id) REFERENCES users (user_id)
                    )
                """)
                
                await db.execute("""
                    INSERT INTO chat_messages (chat_id, user_id, message_text)
                    VALUES (?, ?, ?)
                """, (chat_id, user_id, message_text))
                
                await db.commit()

    async def notify_chat_participants(self, task_id: int, chat_type: str, sender_id: int, message_text: str):
        """Уведомить участников чата о новом сообщении"""
        async with self.db.connection() as db:
            # Получаем участников чата
            cursor = await db.execute("""
                SELECT participants FROM chats WHERE task_id = ? AND chat_type = ?
            """, (task_id, chat_type))
            result = await cursor.fetchone()
            
            if result:
                participants = json.loads(result[0] or '[]')
                
                # Получаем информацию об отправителе
                sender = await self.db.get_user(sender_id)
                sender_name = sender[2] if sender else f"Пользователь {sender_id}"
                
                # Получаем информацию о задании
                task = await self.db.get_task(task_id)
                task_title = task[1] if task else "Задание"
                
                notification_text = f"""
💬 <b>Новое сообщение в чате</b>

<b>📋 Задание:</b> {task_title}
<b>👤 От:</b> {sender_name}

<b>💌 Сообщение:</b>
{message_text[:200]}{'...' if len(message_text) > 200 else ''}
                """
                
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="💬 Открыть чат", callback_data=f"open_chat_{chat_type}_{task_id}")]
                ])
                
                # Отправляем уведомления всем участникам кроме отправителя
                for participant_id in participants:
                    if participant_id != sender_id:
                        try:
                            await self.bot.send_message(
                                participant_id,
                                notification_text,
                                reply_markup=keyboard,
                                parse_mode="HTML"
                            )
                        except Exception as e:
                            logger.error(f"Не удалось отправить уведомление пользователю {participant_id}: {e}")

    async def mark_worker_present(self, callback_query: CallbackQuery):
        """Отметить исполнителя как прибывшего"""
        task_id = int(callback_query.data.split("_")[-1])
        user_id = callback_query.from_user.id
        
        # Обновляем статус в базе данных
        async with self.db.connection() as db:
            await db.execute("""
                UPDATE responses SET is_present = 1 
                WHERE user_id = ? AND task_id = ?
            """, (user_id, task_id))
            await db.commit()
        
        # Уведомляем заказчика и админов
        await self.notify_worker_status_change(task_id, user_id, True)
        
        await callback_query.answer("✅ Вы отмечены как прибывший!")
        
        # Обновляем интерфейс
        await self.show_task_chats(callback_query)

    async def mark_worker_absent(self, callback_query: CallbackQuery):
        """Отметить исполнителя как не явившегося"""
        task_id = int(callback_query.data.split("_")[-1])
        user_id = callback_query.from_user.id
        
        # Обновляем статус в базе данных
        async with self.db.connection() as db:
            await db.execute("""
                UPDATE responses SET is_present = 0 
                WHERE user_id = ? AND task_id = ?
            """, (user_id, task_id))
            await db.commit()
        
        # Создаем срочное задание для поиска замены
        await self.create_urgent_replacement(task_id)
        
        # Уведомляем заказчика и админов
        await self.notify_worker_status_change(task_id, user_id, False)
        
        await callback_query.answer("❌ Отмечено. Ищем замену...")
        
        # Обновляем интерфейс
        await self.show_task_chats(callback_query)

    async def notify_worker_status_change(self, task_id: int, worker_id: int, is_present: bool):
        """Уведомить о смене статуса работника"""
        # Получаем информацию о задании и работнике
        task = await self.db.get_task(task_id)
        worker = await self.db.get_user(worker_id)
        
        if not task or not worker:
            return
        
        customer_id = task[10]  # customer_id
        task_title = task[1]
        worker_name = worker[2]
        
        status_text = "прибыл на место" if is_present else "не выйдет на задание"
        emoji = "✅" if is_present else "❌"
        
        notification = f"""
{emoji} <b>Обновление по заданию</b>

<b>📋 {task_title}</b>
<b>👤 Исполнитель:</b> {worker_name}

<b>📍 Статус:</b> {status_text}
        """
        
        # Уведомляем заказчика
        if customer_id:
            try:
                await self.bot.send_message(customer_id, notification, parse_mode="HTML")
            except Exception as e:
                logger.error(f"Не удалось отправить уведомление заказчику {customer_id}: {e}")
        
        # Уведомляем всех админов
        admins = await self.db.get_users_by_type('admin')
        for admin in admins:
            try:
                await self.bot.send_message(admin[0], notification, parse_mode="HTML")
            except Exception as e:
                logger.error(f"Не удалось отправить уведомление админу {admin[0]}: {e}")

    async def create_urgent_replacement(self, task_id: int):
        """Создать срочное задание для поиска замены"""
        task = await self.db.get_task(task_id)
        if not task:
            return
        
        # Обновляем задание, добавляя срочность
        title = f"🚨 СРОЧНО! {task[1]}"
        
        async with self.db.connection() as db:
            await db.execute("""
                UPDATE tasks SET 
                title = ?,
                admin_notes = 'Срочная замена - исполнитель не вышел'
                WHERE id = ?
            """, (title, task_id))
            await db.commit()
        
        # Уведомляем всех подходящих работников
        await self.notify_urgent_task(task_id)

    async def notify_urgent_task(self, task_id: int):
        """Уведомить работников о срочном задании"""
        task = await self.db.get_task(task_id)
        if not task:
            return
        
        # Получаем всех активных работников
        workers = await self.db.get_users_by_type('worker')
        
        notification = f"""
🚨 <b>СРОЧНОЕ ЗАДАНИЕ!</b>

<b>📋 {task[1]}</b>
💰 <b>{task[4] or task[3]:,} ₽</b>
📍 <b>{task[5]}</b>

⏰ Нужен исполнитель СРОЧНО!
Один из исполнителей не вышел на задание.
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Откликнуться СРОЧНО", callback_data=f"urgent_respond_{task_id}")]
        ])
        
        for worker in workers:
            worker_id = worker[0]
            # Проверяем что работник не в отпуске и активен
            if worker[6] and worker[11] is None:  # is_active and vacation_start is None
                try:
                    await self.bot.send_message(
                        worker_id,
                        notification,
                        reply_markup=keyboard,
                        parse_mode="HTML"
                    )
                    await asyncio.sleep(0.1)  # Небольшая задержка между отправками
                except Exception as e:
                    logger.error(f"Не удалось отправить срочное уведомление работнику {worker_id}: {e}")

# Дополнительные функции для админов

class AdminChatManagement:
    def __init__(self, bot: Bot, db):
        self.bot = bot
        self.db = db
    
    async def show_all_task_chats(self, callback_query: CallbackQuery):
        """Показать все чаты задания (для админов)"""
        task_id = int(callback_query.data.split("_")[-1])
        
        # Получаем все чаты задания
        async with self.db.connection() as db:
            cursor = await db.execute("""
                SELECT chat_type, COUNT(cm.id) as message_count
                FROM chats c
                LEFT JOIN chat_messages cm ON c.id = cm.chat_id
                WHERE c.task_id = ?
                GROUP BY c.chat_type
            """, (task_id,))
            chats = await cursor.fetchall()
        
        task = await self.db.get_task(task_id)
        title = task[1] if task else "Задание"
        
        text = f"""
🔍 <b>Все чаты задания (АДМИН)</b>

<b>📋 {title}</b>

<b>💬 Активные чаты:</b>
        """
        
        buttons = []
        
        for chat_type, msg_count in chats:
            chat_names = {
                'general': f'👥 Общий чат ({msg_count} сообщений)',
                'support': f'🛠️ Поддержка ({msg_count} сообщений)',
                'dispute': f'⚖️ Споры ({msg_count} сообщений)'
            }
            
            button_text = chat_names.get(chat_type, f'{chat_type} ({msg_count} сообщений)')
            buttons.append([InlineKeyboardButton(
                text=button_text,
                callback_data=f"admin_view_chat_{chat_type}_{task_id}"
            )])
        
        buttons.extend([
            [InlineKeyboardButton(text="📋 Экспорт переписки", callback_data=f"export_chats_{task_id}")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data=f"task_chats_{task_id}")]
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )