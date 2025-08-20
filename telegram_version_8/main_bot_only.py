# main_bot_only.py - запуск только бота без веб-приложения
import asyncio
from bot import main

if __name__ == '__main__':
    print("🤖 Запуск Telegram бота MoveSPB...")
    print("📞 Поддержка: @admin_movespb")
    print("🔄 Для остановки нажмите Ctrl+C")
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n✅ Бот остановлен пользователем")
    except Exception as e:
        print(f"❌ Ошибка: {e}")