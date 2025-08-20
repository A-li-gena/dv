// Инициализация Telegram WebApp
let tg = window.Telegram?.WebApp;

if (tg) {
    tg.ready();
    tg.expand();
}

// Получаем параметры из URL
const urlParams = new URLSearchParams(window.location.search);
const taskId = urlParams.get('task');
const page = urlParams.get('page');

// Данные пользователя
let userData = {
    id: tg?.initDataUnsafe?.user?.id || 123456,
    first_name: tg?.initDataUnsafe?.user?.first_name || 'Тестовый пользователь',
    username: tg?.initDataUnsafe?.user?.username || 'testuser'
};

// Инициализация при загрузке
document.addEventListener('DOMContentLoaded', function() {
    // Если передан параметр task, показываем конкретное задание
    if (taskId) {
        showSpecificTask(taskId);
    }
    // Если передан параметр page, показываем соответствующую страницу
    else if (page === 'settings') {
        showSettings();
    } else if (page === 'tasks') {
        showTasks();
    } else if (page === 'profile') {
        showProfile();
    } else {
        showMainMenu();
    }
    
    // Настройка фильтров
    const metroFilter = document.getElementById('metro-filter');
    const priceFilter = document.getElementById('price-filter');
    
    if (metroFilter) {
        metroFilter.addEventListener('change', filterTasks);
    }
    
    if (priceFilter) {
        priceFilter.addEventListener('change', filterTasks);
    }
});

// Функция для отображения конкретного задания
function showSpecificTask(taskId) {
    hideAllSections();
    const task = sampleTasks.find(t => t.id == taskId);
    
    if (task) {
        // Создаем секцию для конкретного задания
        const taskSection = document.createElement('div');
        taskSection.className = 'container';
        taskSection.id = 'specific-task';
        
        taskSection.innerHTML = `
            <div class="header">
                <button class="back-button" onclick="showMainMenu()">← Назад</button>
                <h2>📋 ${task.title}</h2>
            </div>
            
            <div class="task-card">
                <div class="task-header">
                    <div class="task-price">${task.price.toLocaleString()}₽</div>
                </div>
                
                <div class="task-info">
                    <div class="task-info-item">
                        <span>📍</span>
                        <span>${task.location}</span>
                    </div>
                    <div class="task-info-item">
                        <span>🏷️</span>
                        <span>${task.category}</span>
                    </div>
                    <div class="task-info-item">
                        <span>🗓️</span>
                        <span>${task.date}</span>
                    </div>
                </div>
                
                <div class="task-description">
                    ${task.description}
                </div>
                
                <div class="task-actions">
                    <button class="action-button" onclick="respondToTask(${task.id})">
                        ✅ Откликнуться
                    </button>
                    <button class="action-button secondary" onclick="favoriteTask(${task.id})">
                        ❤️ В избранное
                    </button>
                </div>
            </div>
        `;
        
        document.getElementById('app').appendChild(taskSection);
    } else {
        showMainMenu();
    }
}

// Добавляем функцию для избранного
function favoriteTask(taskId) {
    const task = sampleTasks.find(t => t.id === taskId);
    if (task) {
        if (tg) {
            tg.showAlert(`❤️ Задание "${task.title}" добавлено в избранное!`);
        } else {
            alert(`❤️ Задание "${task.title}" добавлено в избранное!`);
        }
    }
}

// Загрузка профиля
function loadProfile() {
    document.getElementById('user-name').textContent = userData.first_name;
    document.getElementById('user-role').textContent = 'Грузчик';
}

// Обработка откликов на задания
function respondToTask(taskId) {
    const task = sampleTasks.find(t => t.id === taskId);
    if (task) {
        if (tg) {
            tg.showAlert(`✅ Отклик на задание "${task.title}" отправлен!\n\nЗаказчик свяжется с вами в ближайшее время.`);
        } else {
            alert(`✅ Отклик на задание "${task.title}" отправлен!\n\nЗаказчик свяжется с вами в ближайшее время.`);
        }
    }
}

function showTaskDetails(taskId) {
    const task = sampleTasks.find(t => t.id === taskId);
    if (task) {
        if (tg) {
            tg.showAlert(`📋 Подробности задания:\n\n${task.title}\n\n💰 ${task.price.toLocaleString()}₽\n📍 ${task.location}\n🗓️ ${task.date}\n\n${task.description}`);
        } else {
            alert(`📋 Подробности задания:\n\n${task.title}\n\n💰 ${task.price.toLocaleString()}₽\n📍 ${task.location}\n🗓️ ${task.date}\n\n${task.description}`);
        }
    }
}

// Переход в бота
function switchToBot() {
    if (tg) {
        tg.close();
    } else {
        alert('🤖 Для перехода в бота откройте это приложение через Telegram');
    }
}

// Редактирование профиля
function editProfile() {
    if (tg) {
        tg.showAlert('✏️ Редактирование профиля будет добавлено в следующем обновлении');
    } else {
        alert('✏️ Редактирование профиля будет добавлено в следующем обновлении');
    }
}

function showStatistics() {
    if (tg) {
        tg.showAlert('📈 Подробная статистика:\n\n🎯 Выполнено заданий: 12\n⭐ Средний рейтинг: 4.8\n💰 Заработано: 48,500₽\n📅 В системе: 2 месяца');
    } else {
        alert('📈 Подробная статистика:\n\n🎯 Выполнено заданий: 12\n⭐ Средний рейтинг: 4.8\n💰 Заработано: 48,500₽\n📅 В системе: 2 месяца');
    }
}

// Фильтрация заданий
document.addEventListener('DOMContentLoaded', function() {
    const metroFilter = document.getElementById('metro-filter');
    const priceFilter = document.getElementById('price-filter');
    
    if (metroFilter) {
        metroFilter.addEventListener('change', filterTasks);
    }
    
    if (priceFilter) {
        priceFilter.addEventListener('change', filterTasks);
    }
});

function filterTasks() {
    const metroFilter = document.getElementById('metro-filter').value;
    const priceFilter = parseInt(document.getElementById('price-filter').value) || 0;
    
    const filteredTasks = sampleTasks.filter(task => {
        const metroMatch = !metroFilter || task.metro === metroFilter;
        const priceMatch = !priceFilter || task.price >= priceFilter;
        return metroMatch && priceMatch;
    });
    
    const tasksList = document.getElementById('tasks-list');
    tasksList.innerHTML = '';
    
    if (filteredTasks.length === 0) {
        tasksList.innerHTML = '<div style="text-align: center; padding: 40px; color: #666;">📭 Заданий по выбранным фильтрам не найдено</div>';
        return;
    }
    
    filteredTasks.forEach(task => {
        const taskElement = createTaskElement(task);
        tasksList.appendChild(taskElement);
    });
}

// Инициализация
showMainMenu();
