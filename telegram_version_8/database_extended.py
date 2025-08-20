# database_extended.py - Расширения базы данных для модерации

import aiosqlite
from datetime import datetime

class DatabaseExtensions:
    """Расширения базы данных для новых функций"""
    
    def __init__(self, db_path="bot.db"):
        self.db_path = db_path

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

    async def create_task_with_moderation(self, customer_id: int, title: str, description: str, 
                                        price: int, location: str, category: str, **kwargs):
        """Создать задание и отправить на модерацию"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                INSERT INTO tasks (
                    title, description, price_customer, location, category, 
                    customer_id, is_active, is_moderated, hours, required_count, 
                    required_roles, only_verified
                )
                VALUES (?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?)
            """, (
                title, description, price, location, category, customer_id,
                kwargs.get('hours', 8),
                kwargs.get('required_count', 1),
                kwargs.get('required_roles', '[]'),
                kwargs.get('only_verified', False)
            ))
            
            task_id = cursor.lastrowid
            
            # Добавляем в очередь модерации
            await db.execute("""
                INSERT INTO moderation_queue (task_id) VALUES (?)
            """, (task_id,))
            
            await db.commit()
            return task_id

    async def get_verified_workers_count(self):
        """Получить количество проверенных работников"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT COUNT(*) FROM users 
                WHERE user_type = 'worker' AND is_verified = 1
            """)
            result = await cursor.fetchone()
            return result[0] if result else 0

    async def update_user_verified_status(self, user_id: int):
        """Обновить статус проверенности пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            # Проверяем количество выполненных заданий
            cursor = await db.execute("""
                SELECT completed_tasks FROM users WHERE user_id = ?
            """, (user_id,))
            result = await cursor.fetchone()
            
            if result and result[0] >= 10:
                await db.execute("""
                    UPDATE users SET is_verified = 1 WHERE user_id = ?
                """, (user_id,))
                await db.commit()
                return True
            return False

    async def add_user_role(self, user_id: int, role: str):
        """Добавить роль пользователю"""
        async with aiosqlite.connect(self.db_path) as db:
            # Получаем текущие роли
            cursor = await db.execute("""
                SELECT roles FROM users WHERE user_id = ?
            """, (user_id,))
            result = await cursor.fetchone()
            
            if result:
                import json
                try:
                    roles = json.loads(result[0] or '[]')
                except:
                    roles = []
                
                if role not in roles:
                    roles.append(role)
                    
                await db.execute("""
                    UPDATE users SET roles = ? WHERE user_id = ?
                """, (json.dumps(roles), user_id))
                await db.commit()

    async def remove_user_role(self, user_id: int, role: str):
        """Удалить роль у пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT roles FROM users WHERE user_id = ?
            """, (user_id,))
            result = await cursor.fetchone()
            
            if result:
                import json
                try:
                    roles = json.loads(result[0] or '[]')
                except:
                    roles = []
                
                if role in roles:
                    roles.remove(role)
                    
                await db.execute("""
                    UPDATE users SET roles = ? WHERE user_id = ?
                """, (json.dumps(roles), user_id))
                await db.commit()

    async def get_user_roles(self, user_id: int):
        """Получить роли пользователя"""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                SELECT roles FROM users WHERE user_id = ?
            """, (user_id,))
            result = await cursor.fetchone()
            
            if result:
                import json
                try:
                    return json.loads(result[0] or '[]')
                except:
                    return []
            return []