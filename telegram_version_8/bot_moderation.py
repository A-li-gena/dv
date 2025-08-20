# bot_moderation.py - Система модерации заданий (Задача 1 из ТЗ)

import asyncio
import logging
from datetime import datetime
from aiogram import Bot, types, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

logger = logging.getLogger(__name__)

class ModerationStates(StatesGroup):
    """Состояния для процесса модерации"""
    editing_task = State()
    setting_price_customer = State()
    setting_price_worker = State()
    setting_notes = State()

class TaskModerationSystem:
    def __init__(self, bot: Bot, db):
        self.bot = bot
        self.db = db

    async def send_task_for_moderation(self, task_id: int):
        """Отправляет задание в очередь модерации"""
        await self.db.add_task_to_moderation(task_id)
        
        # Уведомляем админов о новом задании
        admins = await self.db.get_users_by_type('admin')
        for admin in admins:
            await self._notify_admin_new_task(admin[0], task_id)
    
    async def _notify_admin_new_task(self, admin_id: int, task_id: int):
        """Уведомляет админа о новом задании для модерации"""
        task = await self.db.get_task(task_id)
        if not task:
            return
            
        title, description, price_customer, price_worker, location, category = task[1:7]
        
        text = f"""
🆕 <b>Новое задание на модерацию</b>

<b>📋 {title}</b>
💰 Цена: {price_customer or 'не указана'} ₽
📍 {location}
🏷️ {category}

📝 Описание: {description[:100]}{'...' if len(description) > 100 else ''}

🎯 <b>Требуется модерация</b>
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Очередь модерации", callback_data="moderation_queue")]
        ])
        
        try:
            await self.bot.send_message(
                admin_id, 
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление админу {admin_id}: {e}")

    async def show_moderation_queue(self, callback_query: CallbackQuery):
        """Показать очередь модерации (только для админов)"""
        user_id = callback_query.from_user.id
        user = await self.db.get_user(user_id)
        
        if not user or user[7] != 'admin':
            await callback_query.answer("❌ Доступ запрещен")
            return
        
        tasks = await self.db.get_tasks_for_moderation()
        
        if not tasks:
            text = """
📋 <b>Очередь модерации</b>

✅ Все задания промодерированы!
            """
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")]
            ])
        else:
            text = f"📋 <b>Очередь модерации</b> ({len(tasks)})\n\n"
            buttons = []
            
            for i, task in enumerate(tasks[:5], 1):  # Показываем первые 5
                task_id, title, description, price_customer, price_worker, location, category = task[0:7]
                
                text += f"<b>{i}. {title}</b>\n"
                text += f"💰 Цена: {price_customer or 'Не указана'} ₽\n" 
                text += f"📍 {location}\n"
                text += f"🏷️ {category}\n\n"
                
                buttons.append([
                    InlineKeyboardButton(
                        text=f"✏️ Модерировать №{i}", 
                        callback_data=f"moderate_task_{task_id}"
                    )
                ])
            
            buttons.extend([
                [InlineKeyboardButton(text="🔄 Обновить", callback_data="moderation_queue")],
                [InlineKeyboardButton(text="🔙 Главное меню", callback_data="back_to_main")]
            ])
            keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def start_task_moderation(self, callback_query: CallbackQuery):
        """Начать модерацию конкретного задания"""
        task_id = int(callback_query.data.split("_")[-1])
        task = await self.db.get_task(task_id)
        
        if not task:
            await callback_query.answer("❌ Задание не найдено")
            return
        
        # Данные задания
        title, description, price_customer, price_worker, location, category = task[1:7]
        
        text = f"""
✏️ <b>Модерация задания</b>

<b>📋 {title}</b>

💰 <b>Текущая цена:</b> {price_customer or 'не указана'} ₽
📍 <b>Адрес:</b> {location}
🏷️ <b>Категория:</b> {category}

📝 <b>Описание:</b>
{description}

<b>🎯 Что нужно установить:</b>
• 💵 Цена для заказчика
• 💰 Цена для исполнителя
• 📝 Комментарии (опционально)
        """
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="💵 Цена для заказчика", callback_data=f"set_customer_price_{task_id}"),
                InlineKeyboardButton(text="💰 Цена для работника", callback_data=f"set_worker_price_{task_id}")
            ],
            [
                InlineKeyboardButton(text="✅ Одобрить задание", callback_data=f"approve_task_{task_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_task_{task_id}")
            ],
            [InlineKeyboardButton(text="🔙 К очереди", callback_data="moderation_queue")]
        ])
        
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard,
            parse_mode="HTML"
        )

    async def approve_task(self, callback_query: CallbackQuery):
        """Одобрить задание после модерации"""
        task_id = int(callback_query.data.split("_")[-1])
        task = await self.db.get_task(task_id)
        
        if not task:
            await callback_query.answer("❌ Задание не найдено")
            return
        
        # Проверяем есть ли установленные цены
        price_customer, price_worker = task[3], task[4]
        
        if not price_customer or not price_worker:
            await callback_query.answer(
                "⚠️ Сначала установите цены для заказчика и работника!",
                show_alert=True
            )
            return
        
        # Одобряем задание
        await self.db.moderate_task(
            task_id, 
            callback_query.from_user.id, 
            price_customer, 
            price_worker, 
            "Задание одобрено администратором"
        )
        
        # Уведомляем заказчика
        await self._notify_customer_moderation_result(task_id, True)
        
        await callback_query.answer("✅ Задание одобрено и опубликовано!")
        
        # Возвращаемся к очереди модерации
        await self.show_moderation_queue(callback_query)

    async def reject_task(self, callback_query: CallbackQuery):
        """Отклонить задание"""
        task_id = int(callback_query.data.split("_")[-1])
        
        # Помечаем задание как неактивное
        await self.db.reject_task(task_id, callback_query.from_user.id)
        
        # Уведомляем заказчика
        await self._notify_customer_moderation_result(task_id, False)
        
        await callback_query.answer("❌ Задание отклонено")
        
        # Возвращаемся к очереди модерации
        await self.show_moderation_queue(callback_query)

    async def _notify_customer_moderation_result(self, task_id: int, approved: bool):
        """Уведомляет заказчика о результатах модерации"""
        task = await self.db.get_task(task_id)
        if not task:
            return
        
        customer_id = task[10]  # customer_id field
        if not customer_id:
            return
        
        title = task[1]
        price_customer = task[3]
        
        if approved:
            text = f"""
✅ <b>Задание одобрено!</b>

<b>📋 {title}</b>
💰 <b>Стоимость:</b> {price_customer:,} ₽

Ваше задание прошло модерацию и опубликовано. Исполнители уже могут откликнуться!

<b>🤝 Согласны с условиями?</b>
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Да, согласен", callback_data=f"accept_moderation_{task_id}"),
                    InlineKeyboardButton(text="❌ Нет, отменить", callback_data=f"cancel_moderation_{task_id}")
                ]
            ])
        else:
            text = f"""
❌ <b>Задание отклонено</b>

<b>📋 {title}</b>

К сожалению, ваше задание не прошло модерацию. Возможные причины:
• Неполная или неточная информация
• Несоответствие условиям сервиса
• Неадекватная стоимость

Вы можете создать новое задание с учетом замечаний.
            """
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="📝 Создать новое", callback_data="create_new_task")]
            ])
        
        try:
            await self.bot.send_message(
                customer_id,
                text,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление заказчику {customer_id}: {e}")

# Функции для установки цен через FSM
async def handle_set_customer_price(callback_query: CallbackQuery, state: FSMContext):
    """Начать ввод цены для заказчика"""
    task_id = int(callback_query.data.split("_")[-1])
    await state.update_data(task_id=task_id, setting_type='customer')
    
    await callback_query.message.edit_text(
        "💵 <b>Цена для заказчика</b>\n\nВведите стоимость задания для заказчика (в рублях):",
        parse_mode="HTML"
    )
    await state.set_state(ModerationStates.setting_price_customer)

async def handle_set_worker_price(callback_query: CallbackQuery, state: FSMContext):
    """Начать ввод цены для работника"""
    task_id = int(callback_query.data.split("_")[-1])
    await state.update_data(task_id=task_id, setting_type='worker')
    
    await callback_query.message.edit_text(
        "💰 <b>Цена для работника</b>\n\nВведите стоимость задания для исполнителя (в рублях):",
        parse_mode="HTML"
    )
    await state.set_state(ModerationStates.setting_price_worker)

async def process_customer_price(message: Message, state: FSMContext, db):
    """Обработка ввода цены для заказчика"""
    try:
        price = int(message.text)
        data = await state.get_data()
        task_id = data['task_id']
        
        await db.update_task_price_customer(task_id, price)
        
        await message.answer(
            f"✅ Цена для заказчика установлена: {price:,} ₽",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 К модерации", callback_data=f"moderate_task_{task_id}")]
            ])
        )
        
        await state.clear()
        
    except ValueError:
        await message.answer(
            "❌ Некорректная цена. Введите число:",
            parse_mode="HTML"
        )

async def process_worker_price(message: Message, state: FSMContext, db):
    """Обработка ввода цены для работника"""
    try:
        price = int(message.text)
        data = await state.get_data()
        task_id = data['task_id']
        
        await db.update_task_price_worker(task_id, price)
        
        await message.answer(
            f"✅ Цена для исполнителя установлена: {price:,} ₽",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 К модерации", callback_data=f"moderate_task_{task_id}")]
            ])
        )
        
        await state.clear()
        
    except ValueError:
        await message.answer(
            "❌ Некорректная цена. Введите число:",
            parse_mode="HTML"
        )