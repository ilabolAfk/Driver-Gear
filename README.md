# 🔧 DriverGear


**DriverGear** — это десктопное приложение для сканирования оборудования и установки драйверов через Snappy Driver Installer (SDI).

---

## ✨ Возможности

- 🔍 **Сканирование оборудования** — показывает все устройства в системе
- 📋 **Просмотр Instance ID** — главный идентификатор устройства
- 🚀 **Установка драйверов** — через Snappy Driver Installer (SDI)
- 🌐 **Поиск драйверов в интернете** — быстрый переход к Google
- 📁 **Экспорт в JSON** — сохрани список устройств
- 🎨 **Тёмная тема** — для работы ночью
- 📝 **Логирование** — все действия сохраняются в `drivergear.log`
- 🔑 **Права администратора** — автоматический запрос при запуске

---

## 📸 Скриншоты
<img width="1302" height="839" alt="image" src="https://github.com/user-attachments/assets/99327c86-2be9-46e0-bca5-c1320a4fa637" />
<img width="1302" height="839" alt="image" src="https://github.com/user-attachments/assets/18e3285c-bb53-4b27-a9c8-7051608db7bb" />
<img width="1302" height="839" alt="image" src="https://github.com/user-attachments/assets/a661f44c-43de-4270-8cfa-48829dd450a1" />
<img width="1302" height="839" alt="image" src="https://github.com/user-attachments/assets/c9978885-64dd-4932-b683-0700f690dd33" />
<img width="502" height="351" alt="image" src="https://github.com/user-attachments/assets/c8baa6f0-0e18-4099-8f84-60874256ffdd" />



---

## 🛠️ Установка

### 1️⃣ Установи Python зависимости

```bash
pip install PyQt5
```

### 2️⃣ Скачай SDI Lite

Перейди на официальный сайт и скачай **Snappy Driver Installer**:

🔗 https://sdi-tool.org/

Скачай `SDI_x64_R2601.exe` (для 64-битной Windows) и положи в папку с `main.py`.

### 3️⃣ Запусти программу

```bash
python main.py
```

**Важно:** Программа требует прав администратора для установки драйверов!

---

## 🏗️ Сборка EXE

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name=DriverGear main.py
```

Готовый файл появится в папке `dist\DriverGear.exe`.

---

## 📁 Структура проекта

```
DriverGear/
├── main.py                 # Исходный код
├── SDI_x64_R2601.exe       # SDI Lite (скачать отдельно)
├── config.json             # Настройки (создаётся автоматически)
├── drivergear.log          # Лог программы (создаётся)
├── debug_output.txt        # Отладочный вывод (если ошибка)
├── requirements.txt        # Зависимости Python
├── .gitignore              # Игнорируемые файлы
├── LICENSE                 # Лицензия MIT
├── README.md               # Этот файл
└── HOW-TO.md               # Подробная инструкция
```

---

## ⚙️ Конфигурация

Файл `config.json` создаётся автоматически при первом запуске:

```json
{
  "show_disabled": true,
  "show_problem": true,
  "theme": "light"
}
```

---

## 🐛 Устранение проблем

| Проблема | Решение |
|----------|---------|
| **SDI.exe не найден** | Скачай SDI с https://sdi-tool.org/ и положи в папку с программой |
| **Требуются права администратора** | Запусти программу от имени администратора |
| **Не устанавливается драйвер** | Проверь интернет-соединение (для SDI Lite) |
| **Программа не видит устройства** | Запусти от имени администратора |

---

## 🔧 Используемые технологии

- **Python 3.10+** — язык программирования
- **PyQt5** — графический интерфейс
- **Snappy Driver Installer** — движок установки драйверов
- **PowerShell** — сканирование оборудования

---

## 📦 Зависимости

```
PyQt5==5.15.9
```

---

## 📝 Лицензия

MIT License — свободное использование, модификация и распространение.

---

## 👨‍💻 Автор

**ilabolAfk**

- GitHub: [@ilabolAfk](https://github.com/ilabolAfk)

---

## 🙏 Благодарности

- [Snappy Driver Installer](https://sdi-tool.org/) — мощный инструмент для установки драйверов
- [PyQt5](https://riverbankcomputing.com/software/pyqt/) — фреймворк для GUI

---

## ⭐ Поддержка

Если тебе понравился проект — поставь звезду на GitHub ⭐

**Приятного использования! 🚀**
