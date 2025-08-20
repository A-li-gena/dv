# database_chat.py - Расширения базы данных для чат-системы

import aiosqlite
import asyncio
from datetime import datetime
import json

class DatabaseChat:
    """Расширения для работы с чатами"""
    
    def __init__(self, db_path="bot.db"):
        self.db_path = db_path
    
    def connection(self):
        """Контекстный менеджер для подключения к БД"""
        return aiosqlite.connect(self.db_path)

    async def init_chat_tables(self):
        """Инициализация таблиц для чат-системы"""
        async with aiosqlite.connect(self.db_path) as db:
            # Обновляем таблицу чатов
            await db.execute("""
                CREATE TABLE IF NOT EXISTS chats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER,
                    chat_type TEXT NOT NULL,
                    participants TEXT NOT NULL,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            """)
            
            # Таблица сообщений чата
            await db.execute("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER,
                    user_id INTEGER,
                    message_text TEXT NOT NULL,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_read BOOLEAN DEFAULT 0,
                    message_type TEXT DEFAULT 'text',
                    reply_to_id INTEGER,
                    FOREIGN KEY (chat_id) REFERENCES chats (id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (reply_to_id) REFERENCES chat_messages (id)
                )
            """)
            
            # Таблица заметок по заданиям
            await db.execute("""
                CREATE TABLE IF NOT EXISTS task_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER,
                    user_id INTEGER,
                    note_text TEXT NOT NULL,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_private BOOLEAN DEFAULT 0,
                    FOREIGN KEY (task_id) REFERENCES tasks (id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            """)
            
            # Таблица уведомлений
            await db.execute("""
                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    notification_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    task_id INTEGER,
                    is_read BOOLEAN DEFAULT 0,
                    created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (task_id) REFERENCES tasks (id)
                )
            """)
            
            # Таблица файлов и документов
            await db.execute("""
                CREATE TABLE IF NOT EXISTS task_documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER,
                    user_id INTEGER,
                    file_name TEXT NOT NULL,
                    file_path TEXT,
                    file_type TEXT,
                    uploaded_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES tasks (id),
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            """)
            
            await db.commit()
    
    async def get_task_participants(self, task_id: int):
        """Получить всех участников задания"""
        async with aiosqlite.connect(self.db_path) as db:
            # Получаем заказчика
            cursor = await db.execute("""
                SELECT customer_id FROM tasks WHERE id = ?
            """, (task_id,))
            result = await cursor.fetchone()
            customer_id = result[0] if result else None
            
            # Получаем исполнителей
            cursor = await db.execute("""
                SELECT user_id FROM responses WHERE task_id = ? AND status = 'accepted'
            """, (task_id,))
            workers = await cursor.fetchall()
            worker_ids = [w[0] for w in workers]
            
            return {
                'customer_id': customer_id,
                'worker_ids': worker_ids,
                'all_ids': [customer_id] + worker_ids if customer_id else worker_ids
            }
    
    async def add_task_note(self, task_id: int, user_id: int, note_text: str, is_private: bool = False):
        """Добавить заметку к заданию"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO task_notes (task_id, user_id, note_text, is_private)
                VALUES (?, ?, ?, ?)
            """, (task_id, user_id, note_text, is_private))
            await db.commit()
    
    async def get_task_notes(self, task_id: int, user_id: int = None):
        """Получить заметки задания"""
        async with aiosqlite.connect(self.db_path) as db:
            if user_id:
                # Показываем только публичные заметки + личные заметки пользователя
                cursor = await db.execute("""
                    SELECT tn.*, u.first_name 
                    FROM task_notes tn
                    JOIN users u ON tn.user_id = u.user_id
                    WHERE tn.task_id = ? AND (tn.is_private = 0 OR tn.user_id = ?)
                    ORDER BY tn.created_date DESC
                """, (task_id, user_id))
            else:
                # Показываем все заметки (для админов)
                cursor = await db.execute("""
                    SELECT tn.*, u.first_name 
                    FROM task_notes tn
                    JOIN users u ON tn.user_id = u.user_id
                    WHERE tn.task_id = ?
                    ORDER BY tn.created_date DESC
                """, (task_id,))
            
            return await cursor.fetchall()
    
    async def create_notification(self, user_id: int, notification_type: str, title: str, 
                                message: str, task_id: int = None):
        """Создать уведомление для пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO notifications (user_id, notification_type, title, message, task_id)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, notification_type, title, message, task_id))
            await db.commit()
    
    async def get_user_notifications(self, user_id: int, unread_only: bool = False):
        """Получить уведомления пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            query = """
                SELECT * FROM notifications WHERE user_id = ?
            """
            params = [user_id]
            
            if unread_only:
                query += " AND is_read = 0"
            
            query += " ORDER BY created_date DESC LIMIT 50"
            
            cursor = await db.execute(query, params)
            return await cursor.fetchall()
    
    async def mark_notification_read(self, notification_id: int, user_id: int):
        """Отметить уведомление как прочитанное"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE notifications SET is_read = 1 
                WHERE id = ? AND user_id = ?
            """, (notification_id, user_id))
            await db.commit()
    
    async def update_worker_presence(self, user_id: int, task_id: int, is_present: bool):
        """Обновить статус присутствия работника"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE responses SET is_present = ?
                WHERE user_id = ? AND task_id = ?
            """, (is_present, user_id, task_id))
            await db.commit()
    
    async def get_task_workers_status(self, task_id: int):
        """Получить статус всех работников задания"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT r.user_id, u.first_name, r.status, r.is_present, r.completed
                FROM responses r
                JOIN users u ON r.user_id = u.user_id
                WHERE r.task_id = ? AND r.status = 'accepted'
            """, (task_id,))
            return await cursor.fetchall()
    
    async def export_chat_history(self, task_id: int, chat_type: str = None):
        """Экспортировать историю чата"""
        async with aiosqlite.connect(self.db_path) as db:
            if chat_type:
                cursor = await db.execute("""
                    SELECT cm.message_text, cm.created_date, u.first_name, c.chat_type
                    FROM chat_messages cm
                    JOIN chats c ON cm.chat_id = c.id
                    JOIN users u ON cm.user_id = u.user_id
                    WHERE c.task_id = ? AND c.chat_type = ?
                    ORDER BY cm.created_date ASC
                """, (task_id, chat_type))
            else:
                cursor = await db.execute("""
                    SELECT cm.message_text, cm.created_date, u.first_name, c.chat_type
                    FROM chat_messages cm
                    JOIN chats c ON cm.chat_id = c.id
                    JOIN users u ON cm.user_id = u.user_id
                    WHERE c.task_id = ?
                    ORDER BY cm.created_date ASC
                """, (task_id,))
            
            return await cursor.fetchall()