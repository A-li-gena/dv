import aiosqlite
import asyncio
from datetime import datetime, timedelta
import uuid

class Database:
    def __init__(self, db_path="bot.db"):
        self.db_path = db_path

    async def init_db(self):
        async with aiosqlite.connect(self.db_path) as db:
            # Таблица пользователей (расширена)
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
            
            # Таблица заданий (расширена)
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
                    is_moderated BOOLEAN DEFAULT 0,
                    customer_id INTEGER,
                    admin_notes TEXT,
                    required_roles TEXT DEFAULT '[]',
                    required_count INTEGER DEFAULT 1,
                    hours INTEGER DEFAULT 8,
                    only_verified BOOLEAN DEFAULT 0,
                    FOREIGN KEY (customer_id) REFERENCES users (user_id)
                )
            """)
            
            # Таблица откликов (расширена)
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
            
            # Таблица напоминаний (новая)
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
            
            # Таблица чатов (новая)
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
            
            # Таблица модерации (новая)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS moderation_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER,
                    moderator_id INTEGER,
                    status TEXT DEFAULT 'pending',
                    changes_made TEXT,
                    moderated_date TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES tasks (id),
                    FOREIGN KEY (moderator_id) REFERENCES users (user_id)
                )
            """)
            
            await db.commit()
            
            # Добавляем тестовые задания
            await self.add_sample_tasks()

    async def add_user(self, user_id, username=None, first_name=None, user_type='worker'):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT OR REPLACE INTO users (user_id, username, first_name, user_type)
                VALUES (?, ?, ?, ?)
            """, (user_id, username, first_name, user_type))
            await db.commit()

    async def get_user(self, user_id):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM users WHERE user_id = ?
            """, (user_id,))
            return await cursor.fetchone()

    async def update_user_notifications(self, user_id, notifications):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE users SET notifications = ? WHERE user_id = ?
            """, (notifications, user_id))
            await db.commit()

    async def get_tasks(self, limit=10, only_moderated=True):
        async with aiosqlite.connect(self.db_path) as db:
            query = """
                SELECT * FROM tasks WHERE is_active = 1 
            """
            if only_moderated:
                query += " AND is_moderated = 1 "
            query += " ORDER BY created_date DESC LIMIT ?"
            
            cursor = await db.execute(query, (limit,))
            return await cursor.fetchall()

    async def get_task(self, task_id):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM tasks WHERE id = ?
            """, (task_id,))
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

    # Новые методы для напоминаний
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

    async def delete_reminder(self, reminder_id, user_id):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                DELETE FROM reminders WHERE id = ? AND user_id = ?
            """, (reminder_id, user_id))
            await db.commit()

    # Методы для модерации
    async def add_task_to_moderation(self, task_id):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO moderation_queue (task_id) VALUES (?)
            """, (task_id,))
            await db.commit()

    async def get_tasks_for_moderation(self):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT t.*, m.id as mod_id FROM tasks t
                JOIN moderation_queue m ON t.id = m.task_id
                WHERE m.status = 'pending' AND t.is_active = 1
                ORDER BY t.created_date ASC
            """)
            return await cursor.fetchall()

    async def moderate_task(self, task_id, moderator_id, price_customer, price_worker, changes_made):
        async with aiosqlite.connect(self.db_path) as db:
            # Обновляем задание
            await db.execute("""
                UPDATE tasks SET 
                price_customer = ?, price_worker = ?, is_moderated = 1
                WHERE id = ?
            """, (price_customer, price_worker, task_id))
            
            # Обновляем статус модерации
            await db.execute("""
                UPDATE moderation_queue SET 
                status = 'completed', moderator_id = ?, 
                changes_made = ?, moderated_date = datetime('now')
                WHERE task_id = ?
            """, (moderator_id, changes_made, task_id))
            
            await db.commit()

    async def add_sample_tasks(self):
        """Добавляем тестовые задания с исправлениями из задач 19, 20"""
        sample_tasks = [
            ("Переезд 1-комнатной квартиры", "Нужна помощь с переездом из центра в спальный район. Мебель: диван, шкаф, стол, холодильник.", 8000, 7000, "СПб, Центральный → Приморский", "Переезды"),
            ("Грузчики на склад", "Требуются грузчики для разгрузки фуры с товаром. Работа на 4-5 часов.", 2500, 2200, "СПб, Московский район", "Грузчики"),
            ("Сборка мебели IKEA", "Нужно собрать кухонный гарнитур и шкаф-купе. Все инструменты есть.", 4000, 3500, "СПб, Василеостровский", "Сборка мебели"),
            ("Переезд офиса", "Переезд небольшого офиса: столы, стулья, оргтехника. Аккуратность обязательна.", 15000, 13000, "СПб, Невский → Фрунзенский", "Переезды"),
            ("Погрузка стройматериалов", "Погрузка кирпича и блоков в грузовик. Тяжелая физическая работа.", 3000, 2500, "СПб, Красносельский", "Грузчики"),
            # Задание с новой станцией метро "Горный институт" (задача 19)
            ("Разгрузка фуры возле метро", "Разгрузка товара с фуры. Работа на 3-4 часа.", 3500, 3000, "СПб, м. Горный институт", "Грузчики"),
            # Задание возле исправленной станции "Чёрная речка" (задача 20)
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

    # Новые методы для расширенной функциональности
    async def get_users_by_type(self, user_type='admin'):
        """Получить пользователей по типу"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT * FROM users WHERE user_type = ?
            """, (user_type,))
            return await cursor.fetchall()

    async def update_task_price_customer(self, task_id: int, price: int):
        """Обновить цену для заказчика"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE tasks SET price_customer = ? WHERE id = ?
            """, (price, task_id))
            await db.commit()

    async def update_task_price_worker(self, task_id: int, price: int):
        """Обновить цену для работника"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                UPDATE tasks SET price_worker = ? WHERE id = ?
            """, (price, task_id))
            await db.commit()

    async def reject_task(self, task_id: int, moderator_id: int):
        """Отклонить задание"""
        async with aiosqlite.connect(self.db_path) as db:
            # Помечаем задание как неактивное
            await db.execute("""
                UPDATE tasks SET is_active = 0 WHERE id = ?
            """, (task_id,))
            
            # Обновляем статус в очереди модерации
            await db.execute("""
                UPDATE moderation_queue SET 
                status = 'rejected', moderator_id = ?, 
                moderated_date = datetime('now')
                WHERE task_id = ?
            """, (moderator_id, task_id))
            
            await db.commit()