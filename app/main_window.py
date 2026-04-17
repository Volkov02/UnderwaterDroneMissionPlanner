"""
Main application window.
Home screen, saved missions, settings, and data transfer.
"""

import os
import json
import shutil
from datetime import datetime

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStackedWidget, QListWidget, QListWidgetItem,
    QFrame, QMessageBox, QSizePolicy, QSpacerItem, QDialog,
    QFormLayout, QSpinBox, QComboBox, QLineEdit, QGroupBox,
    QDoubleSpinBox, QFileDialog, QTextEdit, QProgressBar
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QColor, QIcon

from app.mission_planner import MissionPlanner
from app.mission_manager import list_missions, load_mission, delete_mission
from app.settings_manager import load_settings, save_settings


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Планировщик миссий подводного аппарата")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 850)

        self.setStyleSheet("QMainWindow { background: #181825; }")

        self.settings = load_settings()

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        # Pages
        self.home_page = self._create_home_page()
        self.stack.addWidget(self.home_page)

        self.missions_page = self._create_missions_page()
        self.stack.addWidget(self.missions_page)

        self.settings_page = self._create_settings_page()
        self.stack.addWidget(self.settings_page)

        self.transfer_page = self._create_transfer_page()
        self.stack.addWidget(self.transfer_page)

        self.planner_page = None

    # ─── Home Page ──────────────────────────────────────────

    def _create_home_page(self):
        page = QWidget()
        page.setStyleSheet("background: #181825;")
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(20)

        title = QLabel("Планировщик миссий\nподводного аппарата")
        title.setFont(QFont("Segoe UI", 32, QFont.Bold))
        title.setStyleSheet("color: #cdd6f4;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Планирование автономных маршрутов для донного ровера")
        subtitle.setFont(QFont("Segoe UI", 13))
        subtitle.setStyleSheet("color: #6c7086; margin-bottom: 20px;")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        btn_style = """
            QPushButton {{
                background: {bg};
                color: #cdd6f4;
                border: 2px solid {border};
                border-radius: 12px;
                padding: 20px 40px;
                font-size: 16px;
                font-weight: bold;
                min-width: 280px;
            }}
            QPushButton:hover {{
                background: {hover};
                border-color: {border_h};
            }}
        """

        btn_new = QPushButton("Новая миссия")
        btn_new.setStyleSheet(btn_style.format(
            bg="#1e66f5", border="#1e66f5", hover="#2979ff", border_h="#2979ff"))
        btn_new.setCursor(Qt.PointingHandCursor)
        btn_new.clicked.connect(self._new_mission)

        btn_saved = QPushButton("Сохранённые миссии")
        btn_saved.setStyleSheet(btn_style.format(
            bg="#313244", border="#45475a", hover="#3a3a5a", border_h="#585b70"))
        btn_saved.setCursor(Qt.PointingHandCursor)
        btn_saved.clicked.connect(self._show_missions)

        btn_transfer = QPushButton("Передача данных")
        btn_transfer.setStyleSheet(btn_style.format(
            bg="#313244", border="#45475a", hover="#3a3a5a", border_h="#585b70"))
        btn_transfer.setCursor(Qt.PointingHandCursor)
        btn_transfer.clicked.connect(self._show_transfer)

        btn_settings = QPushButton("Настройки")
        btn_settings.setStyleSheet(btn_style.format(
            bg="#313244", border="#45475a", hover="#3a3a5a", border_h="#585b70"))
        btn_settings.setCursor(Qt.PointingHandCursor)
        btn_settings.clicked.connect(self._show_settings)

        layout.addSpacerItem(QSpacerItem(0, 20))
        layout.addWidget(btn_new, alignment=Qt.AlignCenter)
        layout.addWidget(btn_saved, alignment=Qt.AlignCenter)
        layout.addWidget(btn_transfer, alignment=Qt.AlignCenter)
        layout.addWidget(btn_settings, alignment=Qt.AlignCenter)
        layout.addSpacerItem(QSpacerItem(0, 40))

        ver = QLabel("v1.1.0")
        ver.setStyleSheet("color: #45475a; font-size: 11px;")
        ver.setAlignment(Qt.AlignCenter)
        layout.addWidget(ver)

        return page

    # ─── Saved Missions Page ────────────────────────────────

    def _create_missions_page(self):
        page = QWidget()
        page.setStyleSheet("background: #181825;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 20, 40, 20)

        header = QHBoxLayout()
        btn_back = QPushButton("< Главная")
        btn_back.setStyleSheet(self._small_btn_style("#45475a", "#585b70"))
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        title = QLabel("Сохранённые миссии")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setStyleSheet("color: #cdd6f4;")
        header.addWidget(btn_back)
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        self.mission_list = QListWidget()
        self.mission_list.setStyleSheet("""
            QListWidget {
                background: #1e1e2e; color: #cdd6f4;
                border: 1px solid #45475a; border-radius: 8px;
                font-size: 14px; padding: 4px;
            }
            QListWidget::item { padding: 12px; border-bottom: 1px solid #313244; border-radius: 4px; }
            QListWidget::item:selected { background: #313244; }
            QListWidget::item:hover { background: #2a2a3e; }
        """)
        layout.addWidget(self.mission_list, 1)

        btn_row = QHBoxLayout()
        btn_open = QPushButton("Открыть")
        btn_open.setStyleSheet(self._small_btn_style("#1e66f5", "#2979ff"))
        btn_open.clicked.connect(self._open_selected_mission)

        btn_delete = QPushButton("Удалить")
        btn_delete.setStyleSheet(self._small_btn_style("#c62828", "#e53935"))
        btn_delete.clicked.connect(self._delete_selected_mission)

        btn_row.addStretch()
        btn_row.addWidget(btn_open)
        btn_row.addWidget(btn_delete)
        layout.addLayout(btn_row)

        return page

    # ─── Settings Page ──────────────────────────────────────

    def _create_settings_page(self):
        page = QWidget()
        page.setStyleSheet("background: #181825;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 20, 40, 20)

        header = QHBoxLayout()
        btn_back = QPushButton("< Главная")
        btn_back.setStyleSheet(self._small_btn_style("#45475a", "#585b70"))
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        title = QLabel("Настройки")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setStyleSheet("color: #cdd6f4;")
        header.addWidget(btn_back)
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        group_style = """
            QGroupBox {
                color: #cdd6f4; border: 1px solid #45475a;
                border-radius: 8px; margin-top: 16px;
                padding-top: 20px; font-size: 14px; font-weight: bold;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 8px; }
        """
        label_style = "color: #a6adc8; font-size: 13px;"
        input_style = """
            background: #1e1e2e; color: #cdd6f4;
            border: 1px solid #45475a; border-radius: 4px;
            padding: 6px; font-size: 13px;
        """

        # ─ Rover parameters ─
        grp_vehicle = QGroupBox("Параметры аппарата")
        grp_vehicle.setStyleSheet(group_style)
        form1 = QFormLayout(grp_vehicle)

        lbl1 = QLabel("Макс. скорость (м/с):")
        lbl1.setStyleSheet(label_style)
        lbl1.setToolTip("Ограничивает скорость при задании параметров точки.\nИспользуется для расчёта времени миссии.")
        self.spn_speed = QDoubleSpinBox()
        self.spn_speed.setRange(0.1, 20)
        self.spn_speed.setDecimals(1)
        self.spn_speed.setValue(self.settings.get("max_speed", 3.0))
        self.spn_speed.setStyleSheet(input_style)

        lbl_def_speed = QLabel("Скорость по умолч. (м/с):")
        lbl_def_speed.setStyleSheet(label_style)
        lbl_def_speed.setToolTip("Скорость, которая автоматически задаётся новым точкам.")
        self.spn_def_speed = QDoubleSpinBox()
        self.spn_def_speed.setRange(0.1, 20)
        self.spn_def_speed.setDecimals(1)
        self.spn_def_speed.setValue(self.settings.get("default_speed", 1.0))
        self.spn_def_speed.setStyleSheet(input_style)

        lbl2 = QLabel("Макс. глубина (м):")
        lbl2.setStyleSheet(label_style)
        lbl2.setToolTip("Ограничивает глубину при задании параметров точки.\nИспользуется для валидации миссии.")
        self.spn_depth = QSpinBox()
        self.spn_depth.setRange(1, 500)
        self.spn_depth.setValue(self.settings.get("max_depth", 50))
        self.spn_depth.setStyleSheet(input_style)

        lbl_def_pause = QLabel("Пауза по умолч. (сек):")
        lbl_def_pause.setStyleSheet(label_style)
        lbl_def_pause.setToolTip("Время паузы для новых точек типа 'Пауза'.")
        self.spn_def_pause = QSpinBox()
        self.spn_def_pause.setRange(1, 3600)
        self.spn_def_pause.setValue(self.settings.get("default_pause_time", 10))
        self.spn_def_pause.setStyleSheet(input_style)

        form1.addRow(lbl1, self.spn_speed)
        form1.addRow(lbl_def_speed, self.spn_def_speed)
        form1.addRow(lbl2, self.spn_depth)
        form1.addRow(lbl_def_pause, self.spn_def_pause)
        layout.addWidget(grp_vehicle)

        # ─ Transfer path ─
        grp_transfer = QGroupBox("Путь передачи данных")
        grp_transfer.setStyleSheet(group_style)
        form2 = QFormLayout(grp_transfer)

        lbl_path = QLabel("Папка ровера (USB/SD):")
        lbl_path.setStyleSheet(label_style)
        lbl_path.setToolTip("Путь к SD-карте или USB-диску ровера.\nМиссии экспортируются сюда,\nлоги импортируются отсюда.")

        path_row = QHBoxLayout()
        self.txt_transfer_path = QLineEdit(self.settings.get("transfer_path", ""))
        self.txt_transfer_path.setPlaceholderText("Например: E:\\rover или /media/rover_sd")
        self.txt_transfer_path.setStyleSheet(input_style)
        btn_browse = QPushButton("Обзор")
        btn_browse.setStyleSheet(self._small_btn_style("#45475a", "#585b70"))
        btn_browse.clicked.connect(self._browse_transfer_path)
        path_row.addWidget(self.txt_transfer_path, 1)
        path_row.addWidget(btn_browse)

        form2.addRow(lbl_path, path_row)
        layout.addWidget(grp_transfer)

        # Save button
        btn_save_settings = QPushButton("Сохранить настройки")
        btn_save_settings.setStyleSheet(self._small_btn_style("#1e66f5", "#2979ff"))
        btn_save_settings.clicked.connect(self._save_settings)
        layout.addWidget(btn_save_settings, alignment=Qt.AlignRight)

        layout.addStretch()
        return page

    # ─── Data Transfer Page ─────────────────────────────────

    def _create_transfer_page(self):
        page = QWidget()
        page.setStyleSheet("background: #181825;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 20, 40, 20)

        header = QHBoxLayout()
        btn_back = QPushButton("< Главная")
        btn_back.setStyleSheet(self._small_btn_style("#45475a", "#585b70"))
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        title = QLabel("Передача данных")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setStyleSheet("color: #cdd6f4;")
        header.addWidget(btn_back)
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        # Explanation
        info = QLabel(
            "Донный аппарат работает автономно — под водой связи нет.\n"
            "Миссия загружается перед запуском, данные выгружаются после возврата.\n\n"
            "Рабочий процесс:\n"
            "1. Спланировать маршрут в планировщике\n"
            "2. Загрузить миссию на SD-карту / USB ровера\n"
            "3. Запустить аппарат — он выполняет миссию автономно\n"
            "4. После возврата — выгрузить логи, фото и данные"
        )
        info.setStyleSheet("color: #a6adc8; font-size: 13px; line-height: 1.6;")
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addSpacerItem(QSpacerItem(0, 20))

        group_style = """
            QGroupBox {
                color: #cdd6f4; border: 1px solid #45475a;
                border-radius: 8px; margin-top: 16px;
                padding-top: 20px; font-size: 14px; font-weight: bold;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 8px; }
        """

        # Upload mission to rover
        grp_upload = QGroupBox("Загрузка миссии на ровер")
        grp_upload.setStyleSheet(group_style)
        upload_layout = QVBoxLayout(grp_upload)

        upload_desc = QLabel("Выберите сохранённую миссию и экспортируйте на носитель ровера.")
        upload_desc.setStyleSheet("color: #888; font-size: 12px;")
        upload_layout.addWidget(upload_desc)

        upload_btn_row = QHBoxLayout()
        btn_upload = QPushButton("Загрузить миссию на ровер")
        btn_upload.setStyleSheet(self._small_btn_style("#1e66f5", "#2979ff"))
        btn_upload.clicked.connect(self._upload_to_rover)
        upload_btn_row.addStretch()
        upload_btn_row.addWidget(btn_upload)
        upload_layout.addLayout(upload_btn_row)

        layout.addWidget(grp_upload)

        # Download data from rover
        grp_download = QGroupBox("Выгрузка данных с ровера")
        grp_download.setStyleSheet(group_style)
        download_layout = QVBoxLayout(grp_download)

        download_desc = QLabel(
            "После завершения миссии подключите носитель ровера и импортируйте:\n"
            "— Логи навигации (путь, курс, одометрия)\n"
            "— Фото и видео с метаданными (время, координаты точки)\n"
            "— Данные датчиков (глубина, температура и т.д.)"
        )
        download_desc.setStyleSheet("color: #888; font-size: 12px;")
        download_desc.setWordWrap(True)
        download_layout.addWidget(download_desc)

        download_btn_row = QHBoxLayout()
        btn_download = QPushButton("Импортировать данные с ровера")
        btn_download.setStyleSheet(self._small_btn_style("#00897b", "#00a08a"))
        btn_download.clicked.connect(self._download_from_rover)
        download_btn_row.addStretch()
        download_btn_row.addWidget(btn_download)
        download_layout.addLayout(download_btn_row)

        layout.addWidget(grp_download)

        # Transfer log
        self.transfer_log = QTextEdit()
        self.transfer_log.setReadOnly(True)
        self.transfer_log.setMaximumHeight(150)
        self.transfer_log.setStyleSheet("""
            QTextEdit {
                background: #1e1e2e; color: #a6adc8;
                border: 1px solid #45475a; border-radius: 6px;
                font-family: 'Consolas', monospace; font-size: 12px;
                padding: 8px;
            }
        """)
        self.transfer_log.setPlaceholderText("Лог операций...")
        layout.addWidget(self.transfer_log)

        layout.addStretch()
        return page

    # ─── Actions ────────────────────────────────────────────

    def _new_mission(self):
        self._open_planner()

    def _open_planner(self, name=None, waypoints=None):
        if self.planner_page is not None:
            self.stack.removeWidget(self.planner_page)
            self.planner_page.deleteLater()

        self.planner_page = MissionPlanner()
        self.planner_page.back_requested.connect(lambda: self.stack.setCurrentIndex(0))
        self.stack.addWidget(self.planner_page)

        if name and waypoints:
            self.planner_page.load_mission_data(name, waypoints)

        self.stack.setCurrentWidget(self.planner_page)

    def _show_missions(self):
        self._refresh_mission_list()
        self.stack.setCurrentIndex(1)

    def _show_settings(self):
        self.stack.setCurrentIndex(2)

    def _show_transfer(self):
        self.stack.setCurrentIndex(3)

    def _refresh_mission_list(self):
        self.mission_list.clear()
        missions = list_missions()
        for m in missions:
            text = f'{m["name"]}   |   {m["waypoint_count"]} точек   |   {m["created"][:16]}'
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, m["filepath"])
            self.mission_list.addItem(item)

        if not missions:
            item = QListWidgetItem("Нет сохранённых миссий")
            item.setFlags(Qt.NoItemFlags)
            self.mission_list.addItem(item)

    def _open_selected_mission(self):
        item = self.mission_list.currentItem()
        if not item or not item.data(Qt.UserRole):
            return
        filepath = item.data(Qt.UserRole)
        try:
            data = load_mission(filepath)
            self._open_planner(data["name"], data["waypoints"])
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось загрузить миссию:\n{e}")

    def _delete_selected_mission(self):
        item = self.mission_list.currentItem()
        if not item or not item.data(Qt.UserRole):
            return
        reply = QMessageBox.question(self, "Удаление", "Удалить эту миссию?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            delete_mission(item.data(Qt.UserRole))
            self._refresh_mission_list()

    # ─── Settings ───────────────────────────────────────────

    def _save_settings(self):
        self.settings["max_speed"] = self.spn_speed.value()
        self.settings["default_speed"] = self.spn_def_speed.value()
        self.settings["max_depth"] = self.spn_depth.value()
        self.settings["default_pause_time"] = self.spn_def_pause.value()
        self.settings["transfer_path"] = self.txt_transfer_path.text().strip()

        save_settings(self.settings)
        QMessageBox.information(self, "Сохранено",
                                "Настройки сохранены.\n\n"
                                "Макс. скорость и глубина ограничивают параметры точек.\n"
                                "Скорость по умолчанию задаётся новым точкам автоматически.\n"
                                "Путь передачи используется для экспорта/импорта данных.")

    def _browse_transfer_path(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите папку ровера")
        if path:
            self.txt_transfer_path.setText(path)

    # ─── Data Transfer ──────────────────────────────────────

    def _log_transfer(self, msg):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.transfer_log.append(f"[{timestamp}] {msg}")

    def _get_transfer_path(self):
        path = self.settings.get("transfer_path", "").strip()
        if not path:
            path = QFileDialog.getExistingDirectory(self, "Выберите папку ровера (USB/SD)")
            if path:
                self.settings["transfer_path"] = path
                self.txt_transfer_path.setText(path)
                save_settings(self.settings)
        if not path:
            QMessageBox.warning(self, "Внимание", "Укажите путь к носителю ровера в настройках.")
            return None
        if not os.path.exists(path):
            QMessageBox.warning(self, "Ошибка", f"Путь не найден:\n{path}\n\nПодключите носитель ровера.")
            return None
        return path

    def _upload_to_rover(self):
        transfer_path = self._get_transfer_path()
        if not transfer_path:
            return

        missions = list_missions()
        if not missions:
            QMessageBox.warning(self, "Внимание", "Нет сохранённых миссий для загрузки.")
            return

        # Pick mission to upload
        from PyQt5.QtWidgets import QInputDialog
        names = [m["name"] for m in missions]
        name, ok = QInputDialog.getItem(self, "Выбор миссии",
                                        "Миссия для загрузки на ровер:", names, 0, False)
        if not ok:
            return

        # Find and load mission
        mission_data = None
        for m in missions:
            if m["name"] == name:
                mission_data = load_mission(m["filepath"])
                break

        if not mission_data:
            return

        # Create rover mission dir
        rover_missions_dir = os.path.join(transfer_path, "missions")
        os.makedirs(rover_missions_dir, exist_ok=True)

        # Export
        export_path = os.path.join(rover_missions_dir, f"{name}.json")
        with open(export_path, "w", encoding="utf-8") as f:
            json.dump(mission_data, f, indent=2, ensure_ascii=False)

        self._log_transfer(f"Миссия '{name}' загружена на ровер: {export_path}")
        QMessageBox.information(self, "Загружено",
                                f"Миссия '{name}' загружена на ровер.\n\n"
                                f"Файл: {export_path}\n\n"
                                f"Можно отключать носитель и запускать аппарат.")

    def _download_from_rover(self):
        transfer_path = self._get_transfer_path()
        if not transfer_path:
            return

        # Look for rover data directories
        rover_logs = os.path.join(transfer_path, "logs")
        rover_photos = os.path.join(transfer_path, "photos")
        rover_data = os.path.join(transfer_path, "data")

        found = []
        for name, path in [("Логи", rover_logs), ("Фото", rover_photos), ("Данные", rover_data)]:
            if os.path.exists(path):
                count = len(os.listdir(path))
                if count > 0:
                    found.append(f"{name}: {count} файлов")

        if not found:
            QMessageBox.information(self, "Нет данных",
                                    f"На носителе ровера нет данных для импорта.\n\n"
                                    f"Ожидаемая структура:\n"
                                    f"  {transfer_path}/logs/   — навигационные логи\n"
                                    f"  {transfer_path}/photos/ — фото и видео\n"
                                    f"  {transfer_path}/data/   — данные датчиков")
            return

        # Import to local project
        import_base = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "imported_data",
            datetime.now().strftime("%Y%m%d_%H%M%S")
        )
        os.makedirs(import_base, exist_ok=True)

        total_files = 0
        for src_name, src_path in [("logs", rover_logs), ("photos", rover_photos), ("data", rover_data)]:
            if os.path.exists(src_path) and os.listdir(src_path):
                dst = os.path.join(import_base, src_name)
                shutil.copytree(src_path, dst)
                count = len(os.listdir(dst))
                total_files += count
                self._log_transfer(f"Импортировано {src_name}: {count} файлов -> {dst}")

        self._log_transfer(f"Импорт завершён. Всего: {total_files} файлов в {import_base}")
        QMessageBox.information(self, "Импорт завершён",
                                f"Данные импортированы с ровера.\n\n"
                                f"{''.join(f'  {f}' + chr(10) for f in found)}\n"
                                f"Сохранено в:\n{import_base}")

    @staticmethod
    def _small_btn_style(bg, hover):
        return f"""
            QPushButton {{
                background: {bg};
                color: #cdd6f4;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background: {hover}; }}
        """
