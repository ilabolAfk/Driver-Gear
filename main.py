import sys
import subprocess
import json
import os
import logging
import webbrowser
import threading
import ctypes
from datetime import datetime
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

# ==================== ПРОВЕРКА ПРАВ АДМИНИСТРАТОРА ====================
def is_admin():
    """Проверка, запущена ли программа от имени администратора"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def request_admin():
    """Запрос прав администратора при запуске"""
    if not is_admin():
        # Перезапускаем программу с правами администратора
        script = os.path.abspath(sys.argv[0])
        params = ' '.join([f'"{arg}"' for arg in sys.argv[1:]])
        try:
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, f'"{script}" {params}', None, 1
            )
            sys.exit()
        except Exception as e:
            # Если пользователь отказал - выводим предупреждение
            QMessageBox.critical(
                None, 
                "Ошибка прав", 
                "Для работы программы требуются права администратора!\n"
                "Перезапустите программу от имени администратора."
            )
            sys.exit(1)

# ==================== НАСТРОЙКА ЛОГИРОВАНИЯ ====================
LOG_FILE = "drivergear.log"

def setup_logging():
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

# ==================== КОНФИГУРАЦИЯ ====================
CONFIG_FILE = "config.json"

def load_config():
    default_config = {
        "show_disabled": True,
        "show_problem": True,
        "theme": "light",
        "sdi_path": None
    }
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                default_config.update(config)
            logger.info("Конфиг загружен")
        except Exception as e:
            logger.error(f"Ошибка загрузки конфига: {e}")
    
    return default_config

def save_config(config):
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        logger.info("Конфиг сохранен")
    except Exception as e:
        logger.error(f"Ошибка сохранения конфига: {e}")

# ==================== ПОИСК SDI.exe ====================
def find_sdi():
    """Автоматический поиск SDI.exe в папке программы"""
    program_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Список возможных имен файлов SDI
    sdi_files = ['SDI_x64_R2601.exe', 'SDI_R2601.exe', 'SDI.exe', 'SDI_x64.exe']
    
    # Проверяем в папке программы
    for filename in sdi_files:
        full_path = os.path.join(program_dir, filename)
        if os.path.exists(full_path):
            logger.info(f"Найден SDI: {full_path}")
            return full_path
    
    # Проверяем в подпапках
    for root, dirs, files in os.walk(program_dir):
        for filename in files:
            if filename.lower().startswith('sdi') and filename.endswith('.exe'):
                full_path = os.path.join(root, filename)
                logger.info(f"Найден SDI в подпапке: {full_path}")
                return full_path
    
    logger.warning("SDI.exe не найден")
    return None

def check_drivers_folder():
    """Проверка наличия папки с драйверами"""
    program_dir = os.path.dirname(os.path.abspath(__file__))
    drivers_path = os.path.join(program_dir, 'drivers')
    
    if os.path.exists(drivers_path) and os.path.isdir(drivers_path):
        if len(os.listdir(drivers_path)) > 0:
            logger.info(f"Папка с драйверами найдена: {drivers_path}")
            return True
    
    for root, dirs, files in os.walk(program_dir):
        if 'drivers' in dirs:
            drivers_path = os.path.join(root, 'drivers')
            if len(os.listdir(drivers_path)) > 0:
                logger.info(f"Папка с драйверами найдена: {drivers_path}")
                return True
    
    logger.warning("Папка с драйверами не найдена")
    return False

# ==================== ПОТОК ДЛЯ ПОИСКА ДРАЙВЕРОВ ====================
class DriverScanner(QThread):
    device_found = pyqtSignal(dict)
    scan_finished = pyqtSignal()
    status_update = pyqtSignal(str)
    
    def __init__(self, config):
        super().__init__()
        self.config = config
        logger.info("Создан поток сканирования")
    
    def run(self):
        self.status_update.emit("Сканирование оборудования...")
        logger.info("Начало сканирования")
        
        if sys.platform == 'win32':
            cmd = '''
            [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
            Get-PnpDevice | ConvertTo-Json -Depth 3
            '''
            
            try:
                result = subprocess.run(
                    ["powershell", "-Command", cmd],
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='ignore'
                )
                
                output = result.stdout
                
                if not output.strip():
                    self.status_update.emit("Нет данных от PowerShell")
                    logger.warning("Нет данных от PowerShell")
                    self.scan_finished.emit()
                    return
                
                json_start = -1
                for i, char in enumerate(output):
                    if char in '{[':
                        json_start = i
                        break
                
                if json_start != -1:
                    output = output[json_start:]
                
                data = json.loads(output)
                
                if isinstance(data, dict):
                    data = [data]
                
                logger.info(f"Всего устройств в JSON: {len(data)}")
                
                count = 0
                for device in data:
                    instance_id = device.get('InstanceId', '')
                    
                    if not instance_id:
                        continue
                    
                    status = device.get('Status', 'Unknown')
                    problem = device.get('Problem', 0)
                    
                    if status == 'Disabled' and not self.config.get('show_disabled', True):
                        continue
                    
                    if problem and problem != 0 and not self.config.get('show_problem', True):
                        continue
                    
                    self.device_found.emit(device)
                    count += 1
                    self.msleep(10)
                
                logger.info(f"Отправлено устройств после фильтрации: {count}")
                self.status_update.emit(f"Найдено устройств: {count}")
                
            except json.JSONDecodeError as e:
                logger.error(f"Ошибка парсинга JSON: {e}")
                self.status_update.emit("Ошибка парсинга данных")
            except Exception as e:
                logger.error(f"Ошибка: {e}")
                self.status_update.emit(f"Ошибка: {str(e)}")
        
        self.scan_finished.emit()
        logger.info("Сканирование завершено")

# ==================== ПОТОК ДЛЯ УСТАНОВКИ ДРАЙВЕРОВ ====================
class DriverInstaller(QThread):
    progress_update = pyqtSignal(str)
    install_finished = pyqtSignal(int)
    status_update = pyqtSignal(str)
    
    def __init__(self, config, device_name, instance_id):
        super().__init__()
        self.config = config
        self.device_name = device_name
        self.instance_id = instance_id
        self.process = None
        logger.info(f"Создан поток установки для: {device_name}")
    
    def run(self):
        self.status_update.emit(f"Установка драйвера для: {self.device_name}")
        logger.info(f"Начало установки драйвера для: {self.device_name}")
        
        # Проверяем права администратора
        if not is_admin():
            self.progress_update.emit("❌ Требуются права администратора!")
            self.progress_update.emit("🔄 Перезапустите программу от имени администратора")
            self.progress_update.emit("ℹ️ Или нажмите правой кнопкой -> 'Запуск от имени администратора'")
            self.install_finished.emit(1)
            return
        
        self.progress_update.emit("✅ Программа запущена с правами администратора")
        
        # Находим SDI
        sdi_path = self.config.get('sdi_path')
        if not sdi_path or not os.path.exists(sdi_path):
            sdi_path = find_sdi()
            
        if not sdi_path:
            self.progress_update.emit("❌ SDI.exe не найден!")
            self.progress_update.emit("📥 Скачайте Snappy Driver Installer с официального сайта:")
            self.progress_update.emit("https://sdi-tool.org/")
            self.progress_update.emit("📁 И поместите в папку с программой")
            self.install_finished.emit(1)
            return
        
        self.progress_update.emit(f"✅ Найден SDI: {os.path.basename(sdi_path)}")
        
        # Проверяем наличие папки с драйверами
        drivers_ok = check_drivers_folder()
        if drivers_ok:
            self.progress_update.emit("✅ Локальная база драйверов найдена (офлайн-режим)")
        else:
            self.progress_update.emit("ℹ️ Будет использован онлайн-режим (требуется интернет)")
        
        # Определяем разрядность Windows
        is_64bit = sys.maxsize > 2**32
        self.progress_update.emit(f"ℹ️ Система: {'64-битная' if is_64bit else '32-битная'}")
        
        # Формируем команду для SDI
        cmd = [
            sdi_path,
            "-autoinstall",  # Автоматическая установка
            "-nogui",        # Без интерфейса
        ]
        
        self.progress_update.emit("⚙️ Запуск Snappy Driver Installer...")
        self.progress_update.emit("⏳ Это может занять несколько минут...")
        self.progress_update.emit("-" * 50)
        
        try:
            # Запускаем SDI с повышенными правами (они уже есть у DriverGear)
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='ignore',
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
            )
            
            # Читаем вывод в реальном времени
            while True:
                output = self.process.stdout.readline()
                if output == '' and self.process.poll() is not None:
                    break
                if output:
                    if len(output) > 200:
                        output = output[:200] + "..."
                    self.progress_update.emit(f"📋 {output.strip()}")
                    logger.debug(f"SDI вывод: {output.strip()}")
            
            # Проверяем код возврата
            return_code = self.process.poll()
            
            if return_code == 0:
                self.progress_update.emit("✅ Драйвер успешно установлен!")
                self.progress_update.emit("🔄 Рекомендуется перезагрузить компьютер.")
                logger.info(f"Драйвер установлен для: {self.device_name}")
                self.install_finished.emit(0)
            else:
                self.progress_update.emit(f"⚠️ Установка завершена с кодом: {return_code}")
                logger.warning(f"Установка завершена с кодом: {return_code}")
                self.install_finished.emit(1)
                
        except Exception as e:
            self.progress_update.emit(f"❌ Ошибка: {str(e)}")
            logger.error(f"Ошибка установки: {e}")
            self.install_finished.emit(1)

# ==================== ГЛАВНОЕ ОКНО ====================
class DriverGearWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.scanner = None
        self.installer = None
        self.sdi_path = find_sdi()
        self.drivers_ok = check_drivers_folder()
        
        # Проверяем права при запуске
        if not is_admin():
            self.admin_mode = False
        else:
            self.admin_mode = True
        
        self.init_ui()
        self.apply_theme()
        self.check_sdi()
        self.show_admin_warning()
        
    def show_admin_warning(self):
        """Показывает предупреждение, если программа запущена без прав администратора"""
        if not self.admin_mode:
            self.install_log.append("⚠️ ВНИМАНИЕ: Программа запущена без прав администратора!")
            self.install_log.append("❌ Установка драйверов будет недоступна!")
            self.install_log.append("ℹ️ Для установки драйверов перезапустите программу от имени администратора.")
            self.install_log.append("🔄 Нажмите правой кнопкой на программу -> 'Запуск от имени администратора'")
            self.install_log.append("-" * 50)
        
    def init_ui(self):
        self.setWindowTitle("DriverGear v1.0")
        self.setGeometry(100, 100, 1300, 800)
        self.setWindowIcon(QIcon())
        
        QApplication.setStyle('Fusion')
        
        # ----- Меню -----
        menubar = self.menuBar()
        menubar.setStyleSheet("""
            QMenuBar {
                background-color: #2c3e50;
                color: white;
                padding: 5px;
            }
            QMenuBar::item {
                background-color: transparent;
                padding: 5px 15px;
            }
            QMenuBar::item:selected {
                background-color: #34495e;
            }
            QMenu {
                background-color: #2c3e50;
                color: white;
                border: 1px solid #34495e;
            }
            QMenu::item:selected {
                background-color: #3498db;
            }
        """)
        
        # Меню "Файл"
        file_menu = menubar.addMenu("Файл")
        
        scan_action = QAction("Сканировать", self)
        scan_action.setShortcut("Ctrl+S")
        scan_action.triggered.connect(self.start_scan)
        file_menu.addAction(scan_action)
        
        file_menu.addSeparator()
        
        export_action = QAction("Экспорт в JSON", self)
        export_action.setShortcut("Ctrl+E")
        export_action.triggered.connect(self.export_json)
        file_menu.addAction(export_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("Выход", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Меню "Настройки"
        settings_menu = menubar.addMenu("Настройки")
        
        filter_menu = settings_menu.addMenu("Фильтры")
        
        self.show_disabled_action = QAction("Показывать отключенные", self)
        self.show_disabled_action.setCheckable(True)
        self.show_disabled_action.setChecked(self.config.get('show_disabled', True))
        self.show_disabled_action.triggered.connect(self.toggle_filter)
        filter_menu.addAction(self.show_disabled_action)
        
        self.show_problem_action = QAction("Показывать с проблемами", self)
        self.show_problem_action.setCheckable(True)
        self.show_problem_action.setChecked(self.config.get('show_problem', True))
        self.show_problem_action.triggered.connect(self.toggle_filter)
        filter_menu.addAction(self.show_problem_action)
        
        settings_menu.addSeparator()
        
        theme_action = QAction("Тёмная тема", self)
        theme_action.setCheckable(True)
        theme_action.setChecked(self.config.get('theme', 'light') == 'dark')
        theme_action.triggered.connect(self.toggle_theme)
        settings_menu.addAction(theme_action)
        
        settings_menu.addSeparator()
        
        sdi_action = QAction("Найти SDI заново", self)
        sdi_action.triggered.connect(self.rescan_sdi)
        settings_menu.addAction(sdi_action)
        
        settings_menu.addSeparator()
        
        log_action = QAction("Открыть лог-файл", self)
        log_action.triggered.connect(self.open_log_file)
        settings_menu.addAction(log_action)
        
        # Меню "Помощь"
        help_menu = menubar.addMenu("Помощь")
        
        about_action = QAction("О программе", self)
        about_action.setShortcut("F1")
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
        
        # ----- Основной виджет с вкладками -----
        self.tabs = QTabWidget()
        
        # Вкладка "Устройства"
        devices_tab = QWidget()
        devices_layout = QVBoxLayout(devices_tab)
        
        # ----- Таблица -----
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Устройство", "Класс", "Instance ID", "Статус", "Проблема"])
        
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {
                gridline-color: #bdc3c7;
                selection-background-color: #3498db;
            }
            QTableWidget::item:alternate {
                background-color: #f8f9fa;
            }
            QHeaderView::section {
                background-color: #34495e;
                color: white;
                padding: 8px;
                border: none;
            }
        """)
        self.table.itemSelectionChanged.connect(self.show_device_info)
        
        devices_layout.addWidget(self.table)
        
        # Панель кнопок над таблицей
        button_panel = QHBoxLayout()
        
        scan_btn = QPushButton("Сканировать")
        scan_btn.clicked.connect(self.start_scan)
        scan_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                padding: 8px 15px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        button_panel.addWidget(scan_btn)
        
        clear_btn = QPushButton("Очистить")
        clear_btn.clicked.connect(self.clear_table)
        clear_btn.setStyleSheet("""
            QPushButton {
                background-color: #95a5a6;
                color: white;
                padding: 8px 15px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #7f8c8d;
            }
        """)
        button_panel.addWidget(clear_btn)
        
        button_panel.addStretch()
        
        devices_layout.addLayout(button_panel)
        
        self.tabs.addTab(devices_tab, "Устройства")
        
        # Вкладка "Установка драйверов"
        install_tab = QWidget()
        install_layout = QVBoxLayout(install_tab)
        
        # Статус SDI
        sdi_status_group = QGroupBox("Статус Snappy Driver Installer")
        sdi_status_layout = QVBoxLayout(sdi_status_group)
        
        self.sdi_status_label = QLabel("Поиск SDI...")
        self.sdi_status_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        sdi_status_layout.addWidget(self.sdi_status_label)
        
        self.sdi_mode_label = QLabel("Режим работы: -")
        self.sdi_mode_label.setStyleSheet("color: #7f8c8d;")
        sdi_status_layout.addWidget(self.sdi_mode_label)
        
        install_layout.addWidget(sdi_status_group)
        
        # Информация о выбранном устройстве
        install_info_group = QGroupBox("Выбранное устройство")
        install_info_layout = QVBoxLayout(install_info_group)
        
        self.install_device_name = QLabel("Устройство не выбрано")
        self.install_device_name.setStyleSheet("font-weight: bold; font-size: 14px;")
        install_info_layout.addWidget(self.install_device_name)
        
        self.install_device_id = QLabel("Instance ID: -")
        self.install_device_id.setStyleSheet("font-size: 12px; color: #7f8c8d;")
        install_info_layout.addWidget(self.install_device_id)
        
        install_layout.addWidget(install_info_group)
        
        # Кнопки установки
        install_buttons = QHBoxLayout()
        
        self.install_driver_btn = QPushButton("Установить драйвер (через SDI)")
        self.install_driver_btn.clicked.connect(self.install_driver)
        self.install_driver_btn.setEnabled(False)
        self.install_driver_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                padding: 12px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #2ecc71;
            }
            QPushButton:disabled {
                background-color: #95a5a6;
            }
        """)
        install_buttons.addWidget(self.install_driver_btn)
        
        # Кнопка обновить SDI
        update_sdi_btn = QPushButton("Обновить базу SDI")
        update_sdi_btn.clicked.connect(self.update_sdi_database)
        update_sdi_btn.setStyleSheet("""
            QPushButton {
                background-color: #f39c12;
                color: white;
                padding: 12px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #e67e22;
            }
        """)
        install_buttons.addWidget(update_sdi_btn)
        
        install_buttons.addStretch()
        
        install_layout.addLayout(install_buttons)
        
        # Лог установки
        install_log_group = QGroupBox("Лог установки")
        install_log_layout = QVBoxLayout(install_log_group)
        
        self.install_log = QTextEdit()
        self.install_log.setReadOnly(True)
        self.install_log.setMaximumHeight(300)
        self.install_log.setStyleSheet("""
            QTextEdit {
                background-color: #2c3e50;
                color: #ecf0f1;
                font-family: 'Consolas', monospace;
                font-size: 12px;
            }
        """)
        install_log_layout.addWidget(self.install_log)
        
        install_layout.addWidget(install_log_group)
        
        # Кнопка очистки лога
        clear_log_btn = QPushButton("Очистить лог")
        clear_log_btn.clicked.connect(lambda: self.install_log.clear())
        clear_log_btn.setStyleSheet("""
            QPushButton {
                background-color: #95a5a6;
                color: white;
                padding: 5px 15px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #7f8c8d;
            }
        """)
        install_layout.addWidget(clear_log_btn)
        
        self.tabs.addTab(install_tab, "Установка")
        
        # ----- Статусбар -----
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)
        
        self.status_label = QLabel("Готов к работе")
        self.status_bar.addWidget(self.status_label)
        
        # Индикатор прав администратора
        if self.admin_mode:
            admin_status = QLabel("🔑 Администратор")
            admin_status.setStyleSheet("color: #27ae60;")
        else:
            admin_status = QLabel("⚠️ Нет прав администратора")
            admin_status.setStyleSheet("color: #e74c3c;")
        self.status_bar.addPermanentWidget(admin_status)
        
        # Индикатор SDI
        self.sdi_status_icon = QLabel("🔴 SDI не найден")
        self.sdi_status_icon.setStyleSheet("color: #e74c3c;")
        self.status_bar.addPermanentWidget(self.sdi_status_icon)
        
        # ----- Боковая панель -----
        self.dock = QDockWidget("Информация об устройстве", self)
        self.dock.setAllowedAreas(Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea)
        
        self.info_widget = QWidget()
        self.info_layout = QVBoxLayout(self.info_widget)
        
        self.device_name_label = QLabel("Выберите устройство из таблицы")
        self.device_name_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.info_layout.addWidget(self.device_name_label)
        
        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setMaximumHeight(200)
        self.info_layout.addWidget(self.info_text)
        
        # Кнопка копирования ID
        copy_btn = QPushButton("Копировать Instance ID")
        copy_btn.clicked.connect(self.copy_instance_id)
        copy_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                padding: 8px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        self.info_layout.addWidget(copy_btn)
        
        self.search_driver_btn = QPushButton("Поискать драйвер в интернете")
        self.search_driver_btn.clicked.connect(self.search_driver)
        self.search_driver_btn.setStyleSheet("""
            QPushButton {
                background-color: #f39c12;
                color: white;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #e67e22;
            }
        """)
        self.info_layout.addWidget(self.search_driver_btn)
        
        self.dock.setWidget(self.info_widget)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock)
        
        self.setCentralWidget(self.tabs)
        
        self.start_scan()
    
    # ==================== МЕТОДЫ ====================
    
    def check_sdi(self):
        """Проверка наличия SDI.exe"""
        if self.sdi_path:
            self.sdi_status_label.setText(f"✅ SDI найден: {os.path.basename(self.sdi_path)}")
            self.sdi_status_icon.setText("🟢 SDI готов")
            self.sdi_status_icon.setStyleSheet("color: #27ae60;")
            
            if self.drivers_ok:
                self.sdi_mode_label.setText("Режим: офлайн (база драйверов найдена)")
            else:
                self.sdi_mode_label.setText("Режим: онлайн (требуется интернет)")
            
            logger.info(f"SDI найден: {self.sdi_path}")
        else:
            self.sdi_status_label.setText("❌ SDI не найден!")
            self.sdi_status_icon.setText("🔴 SDI не найден")
            self.sdi_status_icon.setStyleSheet("color: #e74c3c;")
            self.sdi_mode_label.setText("Скачайте SDI с сайта: https://sdi-tool.org/")
            self.install_log.append("❌ SDI.exe не найден!")
            self.install_log.append("📥 Скачайте Snappy Driver Installer с официального сайта:")
            self.install_log.append("https://sdi-tool.org/")
            logger.warning("SDI не найден")
    
    def rescan_sdi(self):
        """Пересканирование папки в поисках SDI"""
        self.sdi_path = find_sdi()
        self.drivers_ok = check_drivers_folder()
        self.check_sdi()
        self.status_label.setText("Поиск SDI завершен")
    
    def update_sdi_database(self):
        """Обновление базы драйверов SDI"""
        if not self.sdi_path:
            QMessageBox.warning(self, "Ошибка", "SDI не найден!")
            return
        
        self.install_log.append("📥 Обновление базы драйверов SDI...")
        self.install_log.append("⏳ Это может занять много времени...")
        
        try:
            cmd = [self.sdi_path, "-update", "-nogui"]
            subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            self.install_log.append("✅ Запущено обновление базы драйверов")
            self.install_log.append("ℹ️ SDI работает в фоновом режиме")
        except Exception as e:
            self.install_log.append(f"❌ Ошибка: {str(e)}")
            logger.error(f"Ошибка обновления SDI: {e}")
    
    def start_scan(self):
        if self.scanner and self.scanner.isRunning():
            return
            
        self.clear_table()
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.status_label.setText("Сканирование...")
        self.install_log.append("🔄 Начало сканирования...")
        
        self.scanner = DriverScanner(self.config)
        self.scanner.device_found.connect(self.add_device_to_table)
        self.scanner.scan_finished.connect(self.on_scan_finished)
        self.scanner.status_update.connect(self.update_status)
        self.scanner.start()
        
    def add_device_to_table(self, device):
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        name = device.get('FriendlyName', 'Неизвестно')
        if not name or name.strip() == '':
            name = 'Без имени'
            
        class_name = device.get('Class', 'Неизвестно')
        if not class_name or class_name.strip() == '':
            class_name = 'Неизвестно'
            
        instance_id = device.get('InstanceId', 'Нет ID')
        status = device.get('Status', 'Неизвестно')
        problem = device.get('Problem', 'Нет')
        
        self.table.setItem(row, 0, QTableWidgetItem(name))
        self.table.setItem(row, 1, QTableWidgetItem(class_name))
        
        id_item = QTableWidgetItem(instance_id)
        id_item.setToolTip(instance_id)
        self.table.setItem(row, 2, id_item)
        
        status_item = QTableWidgetItem(status)
        if status == 'OK':
            status_item.setBackground(QColor('#d4edda'))
        elif status == 'Disabled':
            status_item.setBackground(QColor('#fff3cd'))
        else:
            status_item.setBackground(QColor('#f8d7da'))
        self.table.setItem(row, 3, status_item)
        
        problem_text = str(problem) if problem and problem != 0 else 'Нет'
        self.table.setItem(row, 4, QTableWidgetItem(problem_text))
        
        self.table.setRowHeight(row, 30)
        
    def on_scan_finished(self):
        self.progress_bar.setVisible(False)
        count = self.table.rowCount()
        self.status_label.setText(f"Найдено устройств: {count}")
        self.install_log.append(f"✅ Сканирование завершено. Найдено устройств: {count}")
        logger.info(f"Всего найдено устройств: {count}")
        
    def update_status(self, message):
        self.status_label.setText(message)
        logger.info(f"Статус: {message}")
        
    def clear_table(self):
        self.table.setRowCount(0)
        self.device_name_label.setText("Выберите устройство из таблицы")
        self.info_text.clear()
        self.install_device_name.setText("Устройство не выбрано")
        self.install_device_id.setText("Instance ID: -")
        self.install_driver_btn.setEnabled(False)
        logger.debug("Таблица очищена")
        
    def show_device_info(self):
        selected = self.table.selectedItems()
        if not selected:
            return
            
        row = selected[0].row()
        name = self.table.item(row, 0).text()
        class_name = self.table.item(row, 1).text()
        instance_id = self.table.item(row, 2).text()
        status = self.table.item(row, 3).text()
        problem = self.table.item(row, 4).text()
        
        self.device_name_label.setText(f"Устройство: {name}")
        self.install_device_name.setText(f"Устройство: {name}")
        self.install_device_id.setText(f"Instance ID: {instance_id}")
        self.install_driver_btn.setEnabled(True)
        
        info = f"""
        <b>Устройство:</b> {name}
        <b>Класс:</b> {class_name}
        <b>Instance ID:</b> 
        <code style="font-size: 12px; word-wrap: break-word;">{instance_id}</code>
        <b>Статус:</b> {status}
        <b>Проблема:</b> {problem}
        """
        self.info_text.setHtml(info)
        
    def copy_instance_id(self):
        selected = self.table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Сначала выберите устройство!")
            return
            
        row = selected[0].row()
        instance_id = self.table.item(row, 2).text()
        
        clipboard = QApplication.clipboard()
        clipboard.setText(instance_id)
        self.status_label.setText("Instance ID скопирован в буфер обмена")
        self.install_log.append(f"📋 Скопирован ID: {instance_id[:50]}...")
        logger.info(f"Скопирован ID: {instance_id[:50]}...")
        
    def search_driver(self):
        selected = self.table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Сначала выберите устройство!")
            return
            
        row = selected[0].row()
        instance_id = self.table.item(row, 2).text()
        device_name = self.table.item(row, 0).text()
        
        query = f"{instance_id} {device_name} драйвер"
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        webbrowser.open(url)
        
        self.status_label.setText(f"Поиск драйвера для: {device_name}")
        self.install_log.append(f"🌐 Открыт поиск в интернете для: {device_name}")
        logger.info(f"Поиск драйвера для: {instance_id[:50]}...")
    
    def install_driver(self):
        """Установка драйвера через SDI"""
        # Проверяем права администратора
        if not self.admin_mode:
            QMessageBox.warning(
                self, 
                "Ошибка прав", 
                "Для установки драйверов требуются права администратора!\n\n"
                "Перезапустите программу от имени администратора:\n"
                "1. Закройте программу\n"
                "2. Нажмите правой кнопкой на файл программы\n"
                "3. Выберите 'Запуск от имени администратора'"
            )
            return
        
        selected = self.table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Сначала выберите устройство!")
            return
            
        row = selected[0].row()
        device_name = self.table.item(row, 0).text()
        instance_id = self.table.item(row, 2).text()
        
        if not self.sdi_path:
            QMessageBox.warning(
                self, 
                "Ошибка", 
                "SDI.exe не найден!\n\n"
                "Скачайте Snappy Driver Installer с официального сайта:\n"
                "https://sdi-tool.org/\n\n"
                "И поместите в папку с программой."
            )
            return
        
        if self.installer and self.installer.isRunning():
            QMessageBox.warning(self, "Предупреждение", "Установка уже запущена!")
            return
        
        reply = QMessageBox.question(
            self, 
            "Подтверждение установки",
            f"Установить драйвер для:\n\n{device_name}\n\n"
            f"Instance ID: {instance_id[:50]}...\n\n"
            f"Это может занять несколько минут.",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.No:
            return
        
        self.install_log.append(f"🚀 Запуск установки драйвера для: {device_name}")
        self.install_log.append(f"📌 Instance ID: {instance_id}")
        self.install_log.append("⏳ Ожидание завершения...")
        self.install_log.append("-" * 50)
        
        self.install_driver_btn.setEnabled(False)
        self.install_driver_btn.setText("⏳ Установка...")
        
        self.installer = DriverInstaller(self.config, device_name, instance_id)
        self.installer.progress_update.connect(self.update_install_log)
        self.installer.status_update.connect(self.update_status)
        self.installer.install_finished.connect(self.on_install_finished)
        self.installer.start()
    
    def update_install_log(self, message):
        self.install_log.append(message)
        cursor = self.install_log.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.install_log.setTextCursor(cursor)
    
    def on_install_finished(self, result):
        self.install_driver_btn.setEnabled(True)
        self.install_driver_btn.setText("Установить драйвер (через SDI)")
        
        if result == 0:
            self.install_log.append("✅ Установка успешно завершена!")
            self.install_log.append("🔄 Рекомендуется перезагрузить компьютер.")
            QMessageBox.information(
                self, 
                "Успех", 
                "Драйвер успешно установлен!\n\nРекомендуется перезагрузить компьютер."
            )
        else:
            self.install_log.append("❌ Установка завершена с ошибкой")
            self.install_log.append("📋 Проверьте лог выше для деталей.")
            QMessageBox.warning(
                self, 
                "Ошибка", 
                "Не удалось установить драйвер.\n\n"
                "Проверьте лог установки.\n"
                "Убедитесь, что программа запущена от имени администратора."
            )
        
        self.install_log.append("-" * 50)
        logger.info(f"Установка завершена с кодом: {result}")
        
    def export_json(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "Предупреждение", "Нет данных для экспорта!")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить JSON", "", "JSON Files (*.json)"
        )
        
        if file_path:
            devices = []
            for row in range(self.table.rowCount()):
                device = {
                    "name": self.table.item(row, 0).text(),
                    "class": self.table.item(row, 1).text(),
                    "instance_id": self.table.item(row, 2).text(),
                    "status": self.table.item(row, 3).text(),
                    "problem": self.table.item(row, 4).text()
                }
                devices.append(device)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(devices, f, ensure_ascii=False, indent=2)
            
            self.status_label.setText(f"Экспортировано в: {file_path}")
            self.install_log.append(f"💾 Экспортировано в: {file_path}")
            logger.info(f"Экспортировано в: {file_path}")
    
    def open_log_file(self):
        if os.path.exists(LOG_FILE):
            webbrowser.open(LOG_FILE)
            logger.info("Открыт лог-файл")
        else:
            QMessageBox.warning(self, "Предупреждение", "Лог-файл не найден!")
    
    def toggle_filter(self):
        self.config['show_disabled'] = self.show_disabled_action.isChecked()
        self.config['show_problem'] = self.show_problem_action.isChecked()
        save_config(self.config)
        logger.info(f"Фильтры: disabled={self.config['show_disabled']}, problem={self.config['show_problem']}")
        self.start_scan()
            
    def toggle_theme(self, checked):
        self.config['theme'] = 'dark' if checked else 'light'
        save_config(self.config)
        self.apply_theme()
        logger.info(f"Тема: {self.config['theme']}")
        
    def apply_theme(self):
        if self.config.get('theme', 'light') == 'dark':
            self.setStyleSheet("""
                QMainWindow { background-color: #2b2b2b; }
                QTableWidget { background-color: #3c3c3c; color: #ffffff; }
                QTableWidget::item:alternate { background-color: #4a4a4a; }
                QHeaderView::section { background-color: #1e1e1e; color: #ffffff; }
                QLabel { color: #ffffff; }
                QTextEdit { background-color: #3c3c3c; color: #ffffff; }
                QDockWidget { color: #ffffff; }
                QStatusBar { color: #ffffff; }
            """)
        else:
            self.setStyleSheet("")
            
    def show_about(self):
        QMessageBox.about(
            self,
            "О программе DriverGear",
            """
            <h2>DriverGear v1.0</h2>
            <p>Приложение для сканирования оборудования и установки драйверов.</p>
            <p><b>Разработчик:</b> ilabolAfk</p>
            <p><b>Лицензия:</b> MIT</p>
            <p><b>Движок установки:</b> Snappy Driver Installer</p>
            <p><b>Сайт SDI:</b> https://sdi-tool.org/</p>
            <p><b>Логирование:</b> drivergear.log</p>
            """
        )

# ==================== ЗАПУСК ====================
if __name__ == "__main__":
    logger.info("=== ЗАПУСК ПРОГРАММЫ ===")
    logger.info(f"Python: {sys.version}")
    logger.info(f"Платформа: {sys.platform}")
    logger.info(f"Папка: {os.getcwd()}")
    
    # Запрашиваем права администратора при запуске
    request_admin()
    
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = DriverGearWindow()
    window.show()
    
    logger.info("Программа запущена")
    sys.exit(app.exec_())