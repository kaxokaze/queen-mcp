from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QObject, QStandardPaths
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QRadioButton, QButtonGroup, QLineEdit, QTextEdit, QMessageBox,
    QFrame, QApplication,
)

from .runtime import ServerRuntime


class Signals(QObject):
    log = Signal(str)
    state = Signal(str)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Queen MCP")
        self.setMinimumSize(760, 620)
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #101319; color: #edf0f5; font-family: Segoe UI; font-size: 10pt; }
            QFrame#panel { background: #191f29; border: 1px solid #2b3442; border-radius: 12px; }
            QLabel#muted { color: #9aa6b6; }
            QPushButton { background: #293445; border: 1px solid #3b4a60; border-radius: 8px; padding: 9px 14px; }
            QPushButton:hover { background: #35445a; }
            QPushButton#primary { background: #6958e8; border: none; font-weight: 600; }
            QPushButton#danger { background: #a83f4d; border: none; }
            QLineEdit, QTextEdit { background: #0c1016; border: 1px solid #303a49; border-radius: 7px; padding: 8px; selection-background-color: #6958e8; }
            QRadioButton { spacing: 8px; }
        """)
        self.signals = Signals()
        self.signals.log.connect(self.append_log)
        self.signals.state.connect(self.set_state)
        self.runtime = ServerRuntime(self.signals.log.emit, self.signals.state.emit)
        self.project_path: Path | None = None
        self.settings_path = Path(QStandardPaths.writableLocation(
            QStandardPaths.AppDataLocation
        )) / "settings.json"
        self._build_ui()
        self._load_settings()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Queen MCP")
        title.setStyleSheet("font-size: 25pt; font-weight: 700;")
        subtitle = QLabel("Give your AI assistant controlled access to a local project")
        subtitle.setObjectName("muted")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.status = QLabel("● STOPPED")
        self.status.setStyleSheet("color: #9aa6b6; font-weight: 700;")
        header.addWidget(self.status, alignment=Qt.AlignTop)
        layout.addLayout(header)

        folder_panel = self._panel(layout, "1  PROJECT FOLDER")
        folder_row = QHBoxLayout()
        self.folder_edit = QLineEdit()
        self.folder_edit.setReadOnly(True)
        self.folder_edit.setPlaceholderText("Choose a folder to expose over MCP...")
        browse = QPushButton("Browse")
        browse.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(browse)
        folder_panel.addLayout(folder_row)

        access_panel = self._panel(layout, "2  ACCESS LEVEL")
        self.restricted_radio = QRadioButton("Restricted")
        self.unrestricted_radio = QRadioButton("Unrestricted")
        self.restricted_radio.setChecked(True)
        self.access_group = QButtonGroup(self)
        self.access_group.addButton(self.restricted_radio)
        self.access_group.addButton(self.unrestricted_radio)
        access_panel.addWidget(self.restricted_radio)
        desc1 = QLabel("Project-only file access. Terminal execution is disabled.")
        desc1.setObjectName("muted")
        access_panel.addWidget(desc1)
        access_panel.addWidget(self.unrestricted_radio)
        desc2 = QLabel("Arbitrary commands as your Windows user. Can access files outside the selected folder.")
        desc2.setObjectName("muted")
        access_panel.addWidget(desc2)

        tunnel_panel = self._panel(layout, "3  CLOUDFLARE QUICK TUNNEL")
        tunnel_row = QHBoxLayout()
        self.cloudflared_edit = QLineEdit()
        self.cloudflared_edit.setPlaceholderText("cloudflared.exe path (optional if on PATH)")
        tunnel_browse = QPushButton("Locate")
        tunnel_browse.clicked.connect(self.choose_cloudflared)
        tunnel_row.addWidget(self.cloudflared_edit, 1)
        tunnel_row.addWidget(tunnel_browse)
        tunnel_panel.addLayout(tunnel_row)

        endpoint_panel = self._panel(layout, "4  CONNECTION")
        self.endpoint_edit = QLineEdit()
        self.endpoint_edit.setReadOnly(True)
        self.endpoint_edit.setPlaceholderText("MCP endpoint appears here after the tunnel starts")
        self.token_edit = QLineEdit()
        self.token_edit.setReadOnly(True)
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.token_edit.setPlaceholderText("Session token")
        endpoint_panel.addWidget(QLabel("MCP endpoint"))
        endpoint_panel.addWidget(self.endpoint_edit)
        endpoint_panel.addWidget(QLabel("Bearer token"))
        endpoint_row = QHBoxLayout()
        endpoint_row.addWidget(self.token_edit, 1)
        self.show_token_btn = QPushButton("Show")
        self.show_token_btn.clicked.connect(self.toggle_token)
        copy_token = QPushButton("Copy token")
        copy_token.clicked.connect(lambda: QApplication.clipboard().setText(self.token_edit.text()))
        endpoint_row.addWidget(self.show_token_btn)
        endpoint_row.addWidget(copy_token)
        endpoint_panel.addLayout(endpoint_row)
        copy_endpoint = QPushButton("Copy MCP endpoint")
        copy_endpoint.clicked.connect(lambda: QApplication.clipboard().setText(self.endpoint_edit.text()))
        endpoint_panel.addWidget(copy_endpoint)

        actions = QHBoxLayout()
        self.start_btn = QPushButton("Start Server + Tunnel")
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.start_server)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("danger")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_server)
        actions.addWidget(self.start_btn, 1)
        actions.addWidget(self.stop_btn)
        layout.addLayout(actions)

        log_panel = self._panel(layout, "ACTIVITY LOG")
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(125)
        log_panel.addWidget(self.log_box)

        warning = QLabel("Keep your bearer token private. Unrestricted mode can execute destructive commands.")
        warning.setObjectName("muted")
        layout.addWidget(warning)

    def _panel(self, parent_layout, heading):
        panel = QFrame()
        panel.setObjectName("panel")
        box = QVBoxLayout(panel)
        box.setContentsMargins(16, 12, 16, 14)
        label = QLabel(heading)
        label.setStyleSheet("color: #9ba9bb; font-size: 9pt; font-weight: 700; letter-spacing: 1px;")
        box.addWidget(label)
        parent_layout.addWidget(panel)
        return box

    def _load_settings(self):
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
            folder = data.get("project_folder")
            if folder and Path(folder).is_dir():
                self.project_path = Path(folder)
                self.folder_edit.setText(folder)
            self.cloudflared_edit.setText(data.get("cloudflared_path", ""))
            if data.get("access_mode") == "unrestricted":
                self.unrestricted_radio.setChecked(True)
        except (OSError, ValueError, TypeError):
            pass

    def _save_settings(self):
        data = {
            "project_folder": str(self.project_path) if self.project_path else "",
            "cloudflared_path": self.cloudflared_edit.text().strip(),
            "access_mode": "unrestricted" if self.unrestricted_radio.isChecked() else "restricted",
        }
        try:
            self.settings_path.parent.mkdir(parents=True, exist_ok=True)
            self.settings_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            self.append_log("Could not save settings: " + str(exc))

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select project folder")
        if folder:
            self.project_path = Path(folder)
            self.folder_edit.setText(folder)
            self._save_settings()

    def choose_cloudflared(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select cloudflared.exe", "", "Executable (*.exe);;All files (*)")
        if path:
            self.cloudflared_edit.setText(path)
            self._save_settings()

    def start_server(self):
        if not self.project_path:
            QMessageBox.warning(self, "Project folder required", "Choose a project folder first.")
            return
        if self.unrestricted_radio.isChecked():
            answer = QMessageBox.warning(
                self, "Enable unrestricted access?",
                "Unrestricted mode allows arbitrary commands as your Windows user and may access or modify files outside the selected folder. The public tunnel makes this capability remotely reachable by whoever has the bearer token. Continue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self._save_settings()
        self.start_btn.setEnabled(False)
        try:
            token = self.runtime.start(self.project_path, self.restricted_radio.isChecked(),
                                       self.cloudflared_edit.text().strip() or None)
            self.token_edit.setText(token)
            self.append_log("Local MCP server started on 127.0.0.1:8765")
            self.append_log("Starting Cloudflare Quick Tunnel...")
        except Exception as exc:
            self.start_btn.setEnabled(True)
            QMessageBox.critical(self, "Unable to start", str(exc))
            self.append_log("ERROR: " + str(exc))

    def stop_server(self):
        self.runtime.stop()
        self.endpoint_edit.clear()
        self.token_edit.clear()
        self.start_btn.setEnabled(True)
        self.append_log("Server and tunnel stopped")

    def append_log(self, line):
        self.log_box.append(line)

    def set_state(self, state):
        labels = {
            "starting": ("● STARTING", "#e4b34f"),
            "running": ("● RUNNING", "#54cc91"),
            "stopped": ("● STOPPED", "#9aa6b6"),
            "error": ("● ERROR", "#e66b78"),
        }
        label, color = labels.get(state, ("● UNKNOWN", "#9aa6b6"))
        self.status.setText(label)
        self.status.setStyleSheet(f"color: {color}; font-weight: 700;")
        if state == "running":
            self.endpoint_edit.setText(self.runtime.endpoint or "")
        if state in {"running", "error", "stopped"}:
            self.start_btn.setEnabled(state != "running")
            self.stop_btn.setEnabled(state == "running" or state == "error")

    def toggle_token(self):
        visible = self.token_edit.echoMode() == QLineEdit.Password
        self.token_edit.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password)
        self.show_token_btn.setText("Hide" if visible else "Show")

    def closeEvent(self, event):
        self.runtime.stop()
        event.accept()
