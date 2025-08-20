# main_with_webapp.py - запуск бота с веб-приложением
import asyncio
import threading
import http.server
import socketserver
import os
from bot import main

def start_web_server():
    """Запуск веб-сервера в отдельном потоке"""
    webapp_dir = 'webapp'
    if not os.path.exists(webapp_dir):
        print(f"Папка '{webapp_dir}' не найдена, создаю...")
        os.makedirs(webapp_dir)
        print(f"Создана папка '{webapp_dir}'. Поместите в неё HTML/CSS/JS файлы")
    else:
        print(f"✅ Найдена папка '{webapp_dir}'")

    # Переходим в папку
    original_cwd = os.getcwd()
    os.chdir(webapp_dir)
    print(f"📁 Веб-сервер запущен в: {os.getcwd()}")

    PORT = 8000
    Handler = http.server.SimpleHTTPRequestHandler

    try:
        with socketserver.TCPServer(("", PORT), Handler) as httpd:
            print(f"🌐 Веб-сервер доступен на http://localhost:{PORT}")
            print("📄 Содержимое папки:", os.listdir('.'))
            httpd.serve_forever()
    except Exception as e:
        print(f"❌ Ошибка веб-сервера: {e}")
    finally:
        os.chdir(original_cwd)

if __name__ == '__main__':
    print("🚀 Запуск Telegram бота MoveSPB с веб-приложением...")
    print("📞 Поддержка: @admin_movespb")
    
    # Запускаем веб-сервер в отдельном потоке
    web_thread = threading.Thread(target=start_web_server, daemon=True)
    web_thread.start()
    
    # Запускаем бота в основном потоке
    try:
        print("🤖 Запуск Telegram бота...")
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n✅ Сервисы остановлены пользователем")
    except Exception as e:
        print(f"❌ Ошибка: {e}")