import http.server
import socketserver
import os

# Проверяем и создаем папку
webapp_dir = 'webapp'
if not os.path.exists(webapp_dir):
    print(f"Папка '{webapp_dir}' не найдена, создаю...")
    os.makedirs(webapp_dir)
    print(f"Создана папка '{webapp_dir}'. Поместите в неё HTML/CSS/JS файлы")
else:
    print(f"Найдена папка '{webapp_dir}'")

# Переходим в папку
os.chdir(webapp_dir)
print(f"Текущая рабочая директория: {os.getcwd()}")

PORT = 8000

Handler = http.server.SimpleHTTPRequestHandler

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Сервер запущен на http://localhost:{PORT}")
    print("Для остановки нажмите Ctrl+C")
    print("Содержимое папки:", os.listdir('.'))
    httpd.serve_forever()