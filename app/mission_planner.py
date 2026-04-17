"""
Mission planner widget.
Contains the map and waypoint list for creating/editing missions.
Supports entry point, local coordinate conversion, waypoint properties,
and rover command export.
"""

import json
import os

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QComboBox, QHeaderView,
    QSplitter, QMessageBox, QDoubleSpinBox, QLineEdit, QSpinBox,
    QFrame, QSizePolicy, QFileDialog, QTabWidget, QGroupBox,
    QFormLayout, QTextEdit
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QColor

from app.map.map_widget import MapWidget
from app.mission_manager import save_mission
from app.settings_manager import load_settings
from app.coordinate_utils import (
    gps_to_local, calc_bearing, calc_distance, generate_rover_commands
)


WAYPOINT_TYPES = ["entry", "waypoint", "pause", "action", "end"]
TYPE_LABELS = {
    "entry": "Точка входа",
    "waypoint": "Маршрутная точка",
    "pause": "Пауза",
    "action": "Действие",
    "end": "Конец"
}
TYPE_COLORS = {
    "entry": "#00e676",
    "waypoint": "#2979ff",
    "pause": "#ffab00",
    "action": "#e040fb",
    "end": "#ff1744"
}
ACTION_OPTIONS = {
    "нет": "none",
    "Запись видео": "record_video",
    "Фото": "take_photo",
    "Сбор проб": "collect_sample",
    "Замер глубины": "measure_depth",
    "Сканирование": "scan",
}
ACTION_LABELS = {v: k for k, v in ACTION_OPTIONS.items()}


class MissionPlanner(QWidget):
    """Main mission planning widget with map and waypoint controls."""

    back_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.waypoints = []
        self.mission_name = "Новая миссия"
        self.settings = load_settings()
        self._setup_ui()
        QTimer.singleShot(1000, self._connect_map_signals)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Toolbar
        toolbar = QFrame()
        toolbar.setStyleSheet("""
            QFrame {
                background: #1e1e2e;
                border-bottom: 1px solid #333;
                padding: 4px;
            }
        """)
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(8, 4, 8, 4)

        btn_back = QPushButton("< Назад")
        btn_back.setStyleSheet(self._btn_style("#555", "#666"))
        btn_back.setFixedWidth(80)
        btn_back.clicked.connect(self.back_requested.emit)

        self.edit_mission = QLineEdit(self.mission_name)
        self.edit_mission.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.edit_mission.setStyleSheet("""
            QLineEdit {
                color: #eee;
                background: transparent;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 2px 8px;
            }
            QLineEdit:hover { border-color: #555; }
            QLineEdit:focus { background: #2a2a3a; border-color: #2979ff; }
        """)
        self.edit_mission.setMinimumWidth(200)
        self.edit_mission.setMaximumWidth(400)
        self.edit_mission.editingFinished.connect(self._on_name_edited)

        btn_export = QPushButton("Экспорт для ровера")
        btn_export.setStyleSheet(self._btn_style("#7c4dff", "#9c6fff"))
        btn_export.setFixedWidth(150)
        btn_export.clicked.connect(self._export_rover)

        btn_simulate = QPushButton("Симуляция")
        btn_simulate.setStyleSheet(self._btn_style("#00897b", "#00a08a"))
        btn_simulate.setFixedWidth(100)
        btn_simulate.clicked.connect(self._toggle_simulation)
        self.btn_simulate = btn_simulate

        btn_save = QPushButton("Сохранить")
        btn_save.setStyleSheet(self._btn_style("#2979ff", "#3a8aff"))
        btn_save.setFixedWidth(100)
        btn_save.clicked.connect(self._save_mission)

        tb_layout.addWidget(btn_back)
        tb_layout.addWidget(self.edit_mission)
        tb_layout.addStretch()
        tb_layout.addWidget(btn_simulate)
        tb_layout.addWidget(btn_export)
        tb_layout.addWidget(btn_save)
        layout.addWidget(toolbar)

        # Main content: map + side panel
        splitter = QSplitter(Qt.Horizontal)

        # Map
        self.map_widget = MapWidget()
        splitter.addWidget(self.map_widget)

        # Side panel
        panel = QFrame()
        panel.setStyleSheet("QFrame { background: #1e1e2e; }")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(8, 8, 8, 8)
        panel_layout.setSpacing(6)

        # Waypoint type selector
        type_frame = QFrame()
        type_layout = QHBoxLayout(type_frame)
        type_layout.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel("Тип точки:")
        lbl.setStyleSheet("color: #aaa; font-size: 12px;")
        self.cmb_type = QComboBox()
        self.cmb_type.addItems([TYPE_LABELS[t] for t in WAYPOINT_TYPES])
        self.cmb_type.setCurrentIndex(0)
        self.cmb_type.setStyleSheet(self._combo_style())
        type_layout.addWidget(lbl)
        type_layout.addWidget(self.cmb_type, 1)
        panel_layout.addWidget(type_frame)

        # Manual coordinate entry
        coord_frame = QFrame()
        coord_frame.setStyleSheet("QFrame { background: #252535; border-radius: 6px; padding: 4px; }")
        coord_layout = QHBoxLayout(coord_frame)
        coord_layout.setContentsMargins(8, 4, 8, 4)

        self.spin_lat = QDoubleSpinBox()
        self.spin_lat.setRange(-90, 90)
        self.spin_lat.setDecimals(6)
        self.spin_lat.setPrefix("Шир: ")
        self.spin_lat.setStyleSheet(self._spin_style())

        self.spin_lng = QDoubleSpinBox()
        self.spin_lng.setRange(-180, 180)
        self.spin_lng.setDecimals(6)
        self.spin_lng.setPrefix("Дол: ")
        self.spin_lng.setStyleSheet(self._spin_style())

        btn_add_manual = QPushButton("Добавить")
        btn_add_manual.setStyleSheet(self._btn_style("#2979ff", "#3a8aff"))
        btn_add_manual.setFixedWidth(80)
        btn_add_manual.clicked.connect(self._add_manual_waypoint)

        coord_layout.addWidget(self.spin_lat, 1)
        coord_layout.addWidget(self.spin_lng, 1)
        coord_layout.addWidget(btn_add_manual)
        panel_layout.addWidget(coord_frame)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(self._tab_style())

        # Tab 1: GPS waypoints table
        tab_gps = QWidget()
        tab_gps_layout = QVBoxLayout(tab_gps)
        tab_gps_layout.setContentsMargins(0, 4, 0, 0)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["#", "Тип", "Широта", "Долгота", "Локальные (X, Y)"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 28)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setStyleSheet(self._table_style())
        self.table.currentCellChanged.connect(self._on_table_selection)
        tab_gps_layout.addWidget(self.table)
        self.tabs.addTab(tab_gps, "GPS-точки")

        # Tab 2: Rover commands table
        tab_cmd = QWidget()
        tab_cmd_layout = QVBoxLayout(tab_cmd)
        tab_cmd_layout.setContentsMargins(0, 4, 0, 0)

        self.cmd_table = QTableWidget(0, 6)
        self.cmd_table.setHorizontalHeaderLabels(
            ["Уч.", "Курс", "Расст.", "Цель (X,Y)", "Тип", "Действие"]
        )
        self.cmd_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.cmd_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.cmd_table.setColumnWidth(0, 32)
        self.cmd_table.verticalHeader().setVisible(False)
        self.cmd_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.cmd_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.cmd_table.setStyleSheet(self._table_style())
        tab_cmd_layout.addWidget(self.cmd_table)
        self.tabs.addTab(tab_cmd, "Команды ровера")

        panel_layout.addWidget(self.tabs, 1)

        # ─── Waypoint properties panel ──────────────────────────
        self.props_frame = QFrame()
        self.props_frame.setStyleSheet("""
            QFrame { background: #252535; border-radius: 6px; }
        """)
        props_layout = QVBoxLayout(self.props_frame)
        props_layout.setContentsMargins(8, 6, 8, 6)
        props_layout.setSpacing(4)

        self.props_title = QLabel("Свойства точки")
        self.props_title.setStyleSheet("color: #ccc; font-size: 12px; font-weight: bold;")
        props_layout.addWidget(self.props_title)

        form = QFormLayout()
        form.setSpacing(4)
        form.setLabelAlignment(Qt.AlignRight)
        lbl_style = "color: #aaa; font-size: 11px;"

        # Speed
        lbl_speed = QLabel("Скорость (м/с):")
        lbl_speed.setStyleSheet(lbl_style)
        self.prop_speed = QDoubleSpinBox()
        self.prop_speed.setRange(0.1, self.settings.get("max_speed", 10))
        self.prop_speed.setDecimals(1)
        self.prop_speed.setSingleStep(0.1)
        self.prop_speed.setValue(self.settings.get("default_speed", 1.0))
        self.prop_speed.setSuffix(f"  (макс: {self.settings.get('max_speed', 3.0)})")
        self.prop_speed.setStyleSheet(self._spin_style())
        self.prop_speed.valueChanged.connect(self._on_prop_changed)
        form.addRow(lbl_speed, self.prop_speed)

        # Pause time (shown for pause type)
        lbl_pause = QLabel("Пауза (сек):")
        lbl_pause.setStyleSheet(lbl_style)
        self.prop_pause = QSpinBox()
        self.prop_pause.setRange(0, 3600)
        self.prop_pause.setValue(self.settings.get("default_pause_time", 10))
        self.prop_pause.setSuffix(" с")
        self.prop_pause.setStyleSheet(self._spin_style())
        self.prop_pause.valueChanged.connect(self._on_prop_changed)
        self.lbl_pause = lbl_pause
        form.addRow(lbl_pause, self.prop_pause)

        # Action (shown for action type)
        lbl_action = QLabel("Действие:")
        lbl_action.setStyleSheet(lbl_style)
        self.prop_action = QComboBox()
        self.prop_action.addItems(list(ACTION_OPTIONS.keys()))
        self.prop_action.setStyleSheet(self._combo_style())
        self.prop_action.currentIndexChanged.connect(self._on_prop_changed)
        self.lbl_action = lbl_action
        form.addRow(lbl_action, self.prop_action)

        # Depth
        lbl_depth = QLabel("Глубина (м):")
        lbl_depth.setStyleSheet(lbl_style)
        self.prop_depth = QDoubleSpinBox()
        self.prop_depth.setRange(0, self.settings.get("max_depth", 500))
        self.prop_depth.setDecimals(1)
        self.prop_depth.setSingleStep(0.5)
        self.prop_depth.setValue(0)
        self.prop_depth.setSuffix(f"  (макс: {self.settings.get('max_depth', 50)})")
        self.prop_depth.setStyleSheet(self._spin_style())
        self.prop_depth.valueChanged.connect(self._on_prop_changed)
        self.lbl_depth = lbl_depth
        form.addRow(lbl_depth, self.prop_depth)

        # Note
        lbl_note = QLabel("Заметка:")
        lbl_note.setStyleSheet(lbl_style)
        self.prop_note = QLineEdit()
        self.prop_note.setPlaceholderText("Необязательно...")
        self.prop_note.setStyleSheet("""
            QLineEdit {
                background: #2a2a3a; color: #eee; border: 1px solid #555;
                border-radius: 4px; padding: 3px 6px; font-size: 11px;
            }
        """)
        self.prop_note.editingFinished.connect(self._on_prop_changed)
        form.addRow(lbl_note, self.prop_note)

        props_layout.addLayout(form)
        self.props_frame.setVisible(False)
        panel_layout.addWidget(self.props_frame)

        # Action buttons
        btn_frame = QFrame()
        btn_layout = QHBoxLayout(btn_frame)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setSpacing(4)

        for text, slot, bg in [
            ("Вверх", self._move_up, "#555"),
            ("Вниз", self._move_down, "#555"),
            ("Удалить", self._delete_selected, "#c62828"),
            ("Очистить", self._clear_all, "#555"),
        ]:
            btn = QPushButton(text)
            btn.setStyleSheet(self._btn_style(bg, "#666" if bg == "#555" else "#e53935"))
            btn.clicked.connect(slot)
            btn_layout.addWidget(btn)
        panel_layout.addWidget(btn_frame)

        # Mission info
        self.lbl_info = QLabel("Точек: 0 | Расстояние: -- м | Время: --")
        self.lbl_info.setStyleSheet("color: #888; font-size: 11px; padding: 4px 0;")
        self.lbl_info.setWordWrap(True)
        panel_layout.addWidget(self.lbl_info)

        splitter.addWidget(panel)
        splitter.setSizes([700, 340])
        layout.addWidget(splitter, 1)

        self._sim_running = False
        self._updating_props = False

    def _connect_map_signals(self):
        self.map_widget.waypoint_added.connect(self._on_map_click)
        self.map_widget.waypoint_moved.connect(self._on_marker_moved)
        self.map_widget.waypoint_removed.connect(self._on_marker_removed)

    # ─── Entry point helpers ────────────────────────────────

    def _get_entry_point(self):
        for wp in self.waypoints:
            if wp["type"] == "entry":
                return wp
        return None

    def _has_entry_point(self):
        return any(wp["type"] == "entry" for wp in self.waypoints)

    # ─── Properties panel ───────────────────────────────────

    def _on_table_selection(self, row, col, prev_row, prev_col):
        if 0 <= row < len(self.waypoints):
            self._show_props(row)
        else:
            self.props_frame.setVisible(False)

    def _show_props(self, row):
        self._updating_props = True
        wp = self.waypoints[row]
        wp_type = wp["type"]

        self.props_title.setText(f"Свойства: #{row + 1} — {TYPE_LABELS.get(wp_type, wp_type)}")
        self.props_frame.setVisible(True)

        # Speed — relevant for all movement points
        self.prop_speed.setValue(wp.get("speed", self.settings.get("default_speed", 1.0)))

        # Pause — only for pause type
        is_pause = wp_type == "pause"
        self.prop_pause.setVisible(is_pause)
        self.lbl_pause.setVisible(is_pause)
        if is_pause:
            self.prop_pause.setValue(wp.get("pause_time", self.settings.get("default_pause_time", 10)))

        # Action — only for action type
        is_action = wp_type == "action"
        self.prop_action.setVisible(is_action)
        self.lbl_action.setVisible(is_action)
        if is_action:
            action_key = wp.get("action", "none")
            label = ACTION_LABELS.get(action_key, "нет")
            idx = list(ACTION_OPTIONS.keys()).index(label) if label in ACTION_OPTIONS else 0
            self.prop_action.setCurrentIndex(idx)

        # Depth — for underwater points (not entry, not end on surface)
        show_depth = wp_type not in ("entry",)
        self.prop_depth.setVisible(show_depth)
        self.lbl_depth.setVisible(show_depth)
        if show_depth:
            self.prop_depth.setValue(wp.get("depth", 0))

        # Note
        self.prop_note.setText(wp.get("note", ""))

        self._updating_props = False

    def _on_prop_changed(self):
        if self._updating_props:
            return
        row = self.table.currentRow()
        if row < 0 or row >= len(self.waypoints):
            return

        wp = self.waypoints[row]
        wp["speed"] = self.prop_speed.value()

        if wp["type"] == "pause":
            wp["pause_time"] = self.prop_pause.value()

        if wp["type"] == "action":
            action_label = self.prop_action.currentText()
            wp["action"] = ACTION_OPTIONS.get(action_label, "none")

        if wp["type"] != "entry":
            wp["depth"] = self.prop_depth.value()

        wp["note"] = self.prop_note.text().strip()

        self._refresh_cmd_table()
        self._update_info()

    # ─── Map event handlers ─────────────────────────────────

    def _on_map_click(self, lat, lng):
        wp_type = WAYPOINT_TYPES[self.cmb_type.currentIndex()]
        label = TYPE_LABELS[wp_type]

        if wp_type == "entry" and self._has_entry_point():
            reply = QMessageBox.question(
                self, "Замена точки входа",
                "Точка входа уже существует. Заменить её?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                for i, wp in enumerate(self.waypoints):
                    if wp["type"] == "entry":
                        self.waypoints.pop(i)
                        break
            else:
                return

        new_wp = {
            "lat": round(lat, 6),
            "lng": round(lng, 6),
            "type": wp_type,
            "label": label,
            "speed": self.settings.get("default_speed", 1.0),
            "depth": 0,
            "note": "",
        }

        if wp_type == "pause":
            new_wp["pause_time"] = self.settings.get("default_pause_time", 10)
        if wp_type == "action":
            new_wp["action"] = "none"

        self.waypoints.append(new_wp)

        self._refresh_map()
        self._refresh_table()
        self._refresh_cmd_table()
        self._update_info()

        if wp_type == "entry":
            self.cmb_type.setCurrentIndex(1)

    def _on_marker_moved(self, index, lat, lng):
        if 0 <= index < len(self.waypoints):
            self.waypoints[index]["lat"] = round(lat, 6)
            self.waypoints[index]["lng"] = round(lng, 6)
            self._refresh_table()
            self._refresh_cmd_table()
            self._update_info()
            self._refresh_map()

    def _on_marker_removed(self, index):
        if 0 <= index < len(self.waypoints):
            self.waypoints.pop(index)
            self._refresh_map()
            self._refresh_table()
            self._refresh_cmd_table()
            self._update_info()
            self.props_frame.setVisible(False)

    def _add_manual_waypoint(self):
        lat = self.spin_lat.value()
        lng = self.spin_lng.value()
        self._on_map_click(lat, lng)
        self.map_widget.set_center(lat, lng, 15)

    # ─── Table refresh ──────────────────────────────────────

    def _refresh_table(self):
        entry = self._get_entry_point()
        self.table.setRowCount(len(self.waypoints))

        for i, wp in enumerate(self.waypoints):
            color = TYPE_COLORS.get(wp["type"], "#2979ff")

            item_num = QTableWidgetItem(str(i + 1))
            item_num.setTextAlignment(Qt.AlignCenter)

            # Build type label with extra info
            type_text = TYPE_LABELS.get(wp["type"], wp["type"])
            if wp["type"] == "action" and wp.get("action", "none") != "none":
                type_text += f" ({ACTION_LABELS.get(wp['action'], '')})"
            if wp["type"] == "pause" and wp.get("pause_time", 0) > 0:
                type_text += f" ({wp['pause_time']}с)"

            item_type = QTableWidgetItem(type_text)
            item_type.setForeground(QColor(color))
            item_type.setFont(QFont("Segoe UI", 10, QFont.Bold))

            item_lat = QTableWidgetItem(f'{wp["lat"]:.6f}')
            item_lat.setTextAlignment(Qt.AlignCenter)

            item_lng = QTableWidgetItem(f'{wp["lng"]:.6f}')
            item_lng.setTextAlignment(Qt.AlignCenter)

            if entry and wp["type"] != "entry":
                x, y = gps_to_local(entry["lat"], entry["lng"], wp["lat"], wp["lng"])
                local_text = f"X:{x:.1f}  Y:{y:.1f}"
            elif wp["type"] == "entry":
                local_text = "X:0  Y:0 (начало)"
            else:
                local_text = "-- (нет точки входа)"

            item_local = QTableWidgetItem(local_text)
            item_local.setTextAlignment(Qt.AlignCenter)
            item_local.setForeground(QColor("#8cf"))

            self.table.setItem(i, 0, item_num)
            self.table.setItem(i, 1, item_type)
            self.table.setItem(i, 2, item_lat)
            self.table.setItem(i, 3, item_lng)
            self.table.setItem(i, 4, item_local)

    def _refresh_cmd_table(self):
        entry = self._get_entry_point()

        if not entry or len(self.waypoints) < 2:
            self.cmd_table.setRowCount(0)
            return

        commands = generate_rover_commands(entry, self.waypoints)
        self.cmd_table.setRowCount(len(commands))

        for i, cmd in enumerate(commands):
            item_seg = QTableWidgetItem(str(i + 1))
            item_seg.setTextAlignment(Qt.AlignCenter)

            item_bearing = QTableWidgetItem(f'{cmd["bearing"]:.1f}\u00b0')
            item_bearing.setTextAlignment(Qt.AlignCenter)
            item_bearing.setForeground(QColor("#8cf"))

            dist = cmd["distance"]
            dist_str = f'{dist:.1f} м' if dist < 1000 else f'{dist / 1000:.2f} км'
            item_dist = QTableWidgetItem(dist_str)
            item_dist.setTextAlignment(Qt.AlignCenter)

            item_target = QTableWidgetItem(f'({cmd["local_x"]:.1f}, {cmd["local_y"]:.1f})')
            item_target.setTextAlignment(Qt.AlignCenter)
            item_target.setForeground(QColor("#adf"))

            color = TYPE_COLORS.get(cmd["type"], "#2979ff")
            item_type = QTableWidgetItem(TYPE_LABELS.get(cmd["type"], cmd["type"]))
            item_type.setForeground(QColor(color))
            item_type.setFont(QFont("Segoe UI", 10, QFont.Bold))

            # Action / details column
            details = []
            if cmd.get("action", "none") != "none":
                details.append(ACTION_LABELS.get(cmd["action"], cmd["action"]))
            if cmd.get("pause_time", 0) > 0:
                details.append(f'Пауза {cmd["pause_time"]}с')
            if cmd.get("depth", 0) > 0:
                details.append(f'{cmd["depth"]:.1f}м')
            detail_text = ", ".join(details) if details else "—"
            item_detail = QTableWidgetItem(detail_text)
            item_detail.setTextAlignment(Qt.AlignCenter)
            item_detail.setForeground(QColor("#bbb"))

            self.cmd_table.setItem(i, 0, item_seg)
            self.cmd_table.setItem(i, 1, item_bearing)
            self.cmd_table.setItem(i, 2, item_dist)
            self.cmd_table.setItem(i, 3, item_target)
            self.cmd_table.setItem(i, 4, item_type)
            self.cmd_table.setItem(i, 5, item_detail)

    def _refresh_map(self):
        wp_data = [
            {"lat": wp["lat"], "lng": wp["lng"], "type": wp["type"],
             "label": TYPE_LABELS.get(wp["type"], wp["type"])}
            for wp in self.waypoints
        ]
        self.map_widget.refresh_markers(wp_data)

    def _update_info(self):
        count = len(self.waypoints)
        entry = self._get_entry_point()
        max_speed = self.settings.get("max_speed", 3.0)

        def on_dist(dist):
            if dist:
                dist_str = f'{dist:.0f} м' if dist < 1000 else f'{dist / 1000:.2f} км'
                # Calculate time based on per-waypoint speeds
                total_time = self._calc_total_time()
                if total_time > 0:
                    if total_time < 60:
                        time_str = f'{total_time:.0f} сек'
                    elif total_time < 3600:
                        time_str = f'{total_time / 60:.0f} мин'
                    else:
                        time_str = f'{total_time / 3600:.1f} ч'
                else:
                    time_str = f'{dist / max_speed / 60:.0f} мин'
                entry_str = "Вход: ЗАДАН" if entry else "Вход: НЕ ЗАДАН"
                self.lbl_info.setText(
                    f"Точек: {count} | Расст: {dist_str} | ~{time_str} | {entry_str}"
                )
            else:
                entry_str = "Вход: ЗАДАН" if entry else "Вход: НЕ ЗАДАН"
                self.lbl_info.setText(f"Точек: {count} | Расст: -- | {entry_str}")

        self.map_widget.get_total_distance(on_dist)

    def _calc_total_time(self):
        """Calculate estimated mission time based on waypoint speeds and pauses."""
        total = 0.0
        for i in range(1, len(self.waypoints)):
            p1 = self.waypoints[i - 1]
            p2 = self.waypoints[i]
            dist = calc_distance(p1["lat"], p1["lng"], p2["lat"], p2["lng"])
            speed = p2.get("speed", self.settings.get("default_speed", 1.0))
            if speed > 0:
                total += dist / speed
            total += p2.get("pause_time", 0)
        return total

    # ─── Waypoint manipulation ──────────────────────────────

    def _move_up(self):
        row = self.table.currentRow()
        if row > 0:
            self.waypoints[row], self.waypoints[row - 1] = self.waypoints[row - 1], self.waypoints[row]
            self._refresh_map()
            self._refresh_table()
            self._refresh_cmd_table()
            self.table.setCurrentCell(row - 1, 0)

    def _move_down(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.waypoints) - 1:
            self.waypoints[row], self.waypoints[row + 1] = self.waypoints[row + 1], self.waypoints[row]
            self._refresh_map()
            self._refresh_table()
            self._refresh_cmd_table()
            self.table.setCurrentCell(row + 1, 0)

    def _delete_selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.waypoints):
            self.waypoints.pop(row)
            self._refresh_map()
            self._refresh_table()
            self._refresh_cmd_table()
            self._update_info()
            self.props_frame.setVisible(False)

    def _clear_all(self):
        if not self.waypoints:
            return
        reply = QMessageBox.question(self, "Очистка", "Удалить все точки маршрута?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.waypoints.clear()
            self.map_widget.clear_markers()
            self._refresh_table()
            self._refresh_cmd_table()
            self._update_info()
            self.props_frame.setVisible(False)

    # ─── Save / Export ──────────────────────────────────────

    def _save_mission(self):
        if not self.waypoints:
            QMessageBox.warning(self, "Внимание", "Добавьте хотя бы одну точку перед сохранением.")
            return
        filepath = save_mission(self.mission_name, self.waypoints)
        QMessageBox.information(self, "Сохранено", f"Миссия сохранена:\n{filepath}")

    def _export_rover(self):
        entry = self._get_entry_point()
        if not entry:
            QMessageBox.warning(self, "Внимание",
                                "Сначала задайте точку входа!\nЭто начало локальной системы координат.")
            return
        if len(self.waypoints) < 2:
            QMessageBox.warning(self, "Внимание", "Добавьте хотя бы 2 точки для экспорта.")
            return

        commands = generate_rover_commands(entry, self.waypoints)
        total_time = self._calc_total_time()

        export = {
            "mission_name": self.mission_name,
            "entry_point": {
                "lat": entry["lat"],
                "lng": entry["lng"],
                "description": "GPS-начало координат, локально (0, 0)"
            },
            "rover_parameters": {
                "max_speed_ms": self.settings.get("max_speed", 3.0),
                "max_depth_m": self.settings.get("max_depth", 50),
            },
            "coordinate_system": "local_meters_from_entry",
            "commands": commands,
            "total_distance_m": sum(c["distance"] for c in commands),
            "estimated_time_s": round(total_time, 1),
            "segment_count": len(commands)
        }

        # Default to transfer path if set
        default_dir = self.settings.get("transfer_path", "")
        default_path = os.path.join(default_dir, f"{self.mission_name}_rover.json") if default_dir else f"{self.mission_name}_rover.json"

        filepath, _ = QFileDialog.getSaveFileName(
            self, "Экспорт команд ровера",
            default_path,
            "JSON (*.json);;YAML (*.yaml);;Все файлы (*)"
        )
        if filepath:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(export, f, indent=2, ensure_ascii=False)

            time_str = f'{total_time / 60:.0f} мин' if total_time < 3600 else f'{total_time / 3600:.1f} ч'
            QMessageBox.information(self, "Экспортировано",
                                    f"Команды ровера экспортированы:\n{filepath}\n\n"
                                    f"Участков: {len(commands)}\n"
                                    f"Общая дистанция: {export['total_distance_m']:.1f} м\n"
                                    f"Расчётное время: ~{time_str}")

    def _on_name_edited(self):
        name = self.edit_mission.text().strip()
        if name:
            self.mission_name = name
        else:
            self.edit_mission.setText(self.mission_name)

    def _toggle_simulation(self):
        if self._sim_running:
            self.map_widget.stop_simulation()
            self.btn_simulate.setText("Симуляция")
            self.btn_simulate.setStyleSheet(self._btn_style("#00897b", "#00a08a"))
            self._sim_running = False
        else:
            if len(self.waypoints) < 2:
                QMessageBox.warning(self, "Внимание", "Добавьте хотя бы 2 точки для симуляции.")
                return
            self.map_widget.start_simulation(5)
            self.btn_simulate.setText("Стоп")
            self.btn_simulate.setStyleSheet(self._btn_style("#c62828", "#e53935"))
            self._sim_running = True

    def load_mission_data(self, name, waypoints):
        self.mission_name = name
        self.edit_mission.setText(name)
        self.waypoints = waypoints
        QTimer.singleShot(1500, self._after_load)

    def _after_load(self):
        self._refresh_map()
        self._refresh_table()
        self._refresh_cmd_table()
        self._update_info()
        if self.waypoints:
            self.map_widget.set_center(
                self.waypoints[0]["lat"], self.waypoints[0]["lng"], 14
            )

    # ─── Styles ─────────────────────────────────────────────

    @staticmethod
    def _btn_style(bg, hover):
        return f"""
            QPushButton {{
                background: {bg};
                color: #eee;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background: {hover}; }}
            QPushButton:pressed {{ background: {bg}; }}
        """

    @staticmethod
    def _spin_style():
        return """
            QDoubleSpinBox, QSpinBox {
                background: #2a2a3a;
                color: #eee;
                border: 1px solid #555;
                border-radius: 4px;
                padding: 4px;
                font-size: 12px;
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
            QSpinBox::up-button, QSpinBox::down-button {
                background: #3a3a4a;
                border: none;
                width: 16px;
            }
        """

    @staticmethod
    def _combo_style():
        return """
            QComboBox {
                background: #2a2a3a;
                color: #eee;
                border: 1px solid #555;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 13px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background: #2a2a3a;
                color: #eee;
                selection-background-color: #3a6dd4;
            }
        """

    @staticmethod
    def _table_style():
        return """
            QTableWidget {
                background: #252535;
                color: #eee;
                border: none;
                gridline-color: #333;
                font-size: 11px;
            }
            QHeaderView::section {
                background: #1e1e2e;
                color: #aaa;
                border: none;
                border-bottom: 1px solid #444;
                padding: 4px;
                font-size: 10px;
            }
            QTableWidget::item:selected {
                background: #3a6dd4;
            }
        """

    @staticmethod
    def _tab_style():
        return """
            QTabWidget::pane {
                border: 1px solid #444;
                border-radius: 4px;
                background: #252535;
            }
            QTabBar::tab {
                background: #1e1e2e;
                color: #aaa;
                border: 1px solid #444;
                border-bottom: none;
                padding: 6px 14px;
                font-size: 11px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: #252535;
                color: #eee;
            }
        """
