from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, Signal, QObject
from PySide6.QtGui import QCloseEvent, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .runtime import ServerRuntime


class AppSignals(QObject):
    log_line = Signal(str)
    state_changed = Signal(str)
    endpoint_ready = Signal(str)


class StartWorker(QThread):
    started_with_token = Signal(str)
    failed = Signal(str)

    def __init__(self, runtime: ServerRuntime, folder: str, mode: str, cloudflared: str) -> None:
        super().__init__()
        self.runtime = runtime
        self.folder = folder
        self.mode = mode
        self.cloudflared = cloudflared

    def run(self) -> None:
        try:
            token = self.runtime.start(
                self.folder,
                self.mode,
                self.cloudflared.strip() or None,
            )
            self.started_with_token.emit(token)
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Queen MCP")
        self.setMinimumSize(820, 720)
        self.resize(900, 780)
        self.settings = QSettings("kaxokaze", "QueenMCP")
        self.signals = AppSignals()
        self.signals.log_line.connect(self._append_log)
        self.signals.state_changed.connect(self._set_state)
        self.signals.endpoint_ready.connect(self._set_endpoint)

        self.runtime = ServerRuntime(
            on_log=self.signals.log_line.emit,
            on_state=self.signals.state_changed.emit,
            on_endpoint=self.signals.endpoint_ready.emit,
        )
        self.worker: StartWorker | None = None
        self._build_ui()
        self._restore_settings()

    def _build_ui(self) -> None:
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background: #10141b;
                color: #e8edf5;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QFrame#card {
                background: #181f2a;
                border: 1px solid #2a3545;
                border-radius: 13px;
            }
            QLabel#muted { color: #9aa8bb; }
            QLabel#eyebrow {
                color: #94a3b8;
                font-size: 8pt;
                font-weight: 700;
                letter-spacing: 1.2px;
            }
            QPushButton {
                background: #263347;
                border: 1px solid #3a4a62;
                border-radius: 8px;
                padding: 9px 15px;
                min-height: 18px;
            }
            QPushButton:hover { background: #33445d; }
            QPushButton:disabled { color: #738096; background: #202936; }
            QPushButton#primary {
                color: white;
                background: #6756e8;
                border: 0;
                font-weight: 700;
                padding: 12px 18px;
            }
            QPushButton#primary:hover { background: #7869f0; }
            QPushButton#stop {
                color: white;
                background: #a43e4d;
                border: 0;
                font-weight: 600;
            }
            QLineEdit, QTextEdit {
                background: #0d1219;
                border: 1px solid #303d50;
                border-radius: 7px;
                padding: 9px;
                selection-background-color: #6756e8;
            }
            QRadioButton { spacing: 9px; }
            QRadioButton::indicator { width: 15px; height: 15px; }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        page = QVBoxLayout(central)
        page.setContentsMargins(27, 24, 27, 22)
        page.setSpacing(13)

        header = QHBoxLayout()
        brand = QVBoxLayout()
        title = QLabel("Queen MCP")
        title.setFont(QFont("Segoe UI", 24, QFont.Bold))
        subtitle = QLabel("Connect an AI assistant to a folder on this computer.")
        subtitle.setObjectName("muted")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand)
        header.addStretch()
        self.status_label = QLabel("● STOPPED")
        self.status_label.setStyleSheet("color: #93a1b5; font-weight: 700;")
        header.addWidget(self.status_label, alignment=Qt.AlignTop)
        page.addLayout(header)

        folder_card, folder_layout = self._card("01  PROJECT FOLDER")
        folder_row = QHBoxLayout()
        self.folder_input = QLineEdit()
        self.folder_input.setReadOnly(True)
        self.folder_input.setPlaceholderText("Choose the folder you want the AI to work in")
        browse_button = QPushButton("Browse…")
        browse_button.clicked.connect(self._choose_folder)
        folder_row.addWidget(self.folder_input, 1)
        folder_row.addWidget(browse_button)
        folder_layout.addLayout(folder_row)
        hint = QLabel("Restricted mode keeps file operations inside this folder.")
        hint.setObjectName("muted")
        folder_layout.addWidget(hint)
        page.addWidget(folder_card)

        mode_card, mode_layout = self._card("02  ACCESS LEVEL")
        self.restricted_radio = QRadioButton("Restricted")
        self.restricted_radio.setChecked(True)
        self.unrestricted_radio = QRadioButton("Unrestricted")
        self.restricted_radio.toggled.connect(self._save_settings)
        self.unrestricted_radio.toggled.connect(self._save_settings)
        mode_layout.addWidget(self.restricted_radio)
        restricted_hint = QLabel("Read, create, edit, move and delete project files. No shell or access outside the folder.")
        restricted_hint.setObjectName("muted")
        restricted_hint.setWordWrap(True)
        mode_layout.addWidget(restricted_hint)
        mode_layout.addSpacing(5)
        mode_layout.addWidget(self.unrestricted_radio)
        unrestricted_hint = QLabel("Adds arbitrary shell commands and paths outside the project, as your normal Windows account.")
        unrestricted_hint.setObjectName("muted")
        unrestricted_hint.setWordWrap(True)
        mode_layout.addWidget(unrestricted_hint)
        page.addWidget(mode_card)

        tunnel_card, tunnel_layout = self._card("03  CLOUDFLARE TUNNEL")
        tunnel_row = QHBoxLayout()
        self.cloudflared_input = QLineEdit()
        self.cloudflared_input.setPlaceholderText("Bundled cloudflared is used automatically")
        locate_button = QPushButton("Locate…")
        locate_button.clicked.connect(self._choose_cloudflared)
        tunnel_row.addWidget(self.cloudflared_input, 1)
        tunnel_row.addWidget(locate_button)
        tunnel_layout.addLayout(tunnel_row)
        tunnel_hint = QLabel("Quick Tunnel creates a temporary HTTPS address. No router port-forwarding is needed.")
        tunnel_hint.setObjectName("muted")
        tunnel_hint.setWordWrap(True)
        tunnel_layout.addWidget(tunnel_hint)
        page.addWidget(tunnel_card)

        connection_card, connection_layout = self._card("04  MCP CONNECTION")
        connection_layout.addWidget(QLabel("Public MCP endpoint"))
        endpoint_row = QHBoxLayout()
        self.endpoint_input = QLineEdit()
        self.endpoint_input.setReadOnly(True)
        self.endpoint_input.setPlaceholderText("https://…trycloudflare.com/mcp")
        endpoint_copy = QPushButton("Copy URL")
        endpoint_copy.clicked.connect(lambda: self._copy(self.endpoint_input.text(), "Endpoint"))
        endpoint_row.addWidget(self.endpoint_input, 1)
        endpoint_row.addWidget(endpoint_copy)
        connection_layout.addLayout(endpoint_row)

        connection_layout.addWidget(QLabel("Session bearer token"))
        token_row = QHBoxLayout()
        self.token_input = QLineEdit()
        self.token_input.setReadOnly(True)
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setPlaceholderText("A new token is generated each time you start")
        self.token_show_button = QPushButton("Show")
        self.token_show_button.clicked.connect(self._toggle_token)
        token_copy = QPushButton("Copy token")
        token_copy.clicked.connect(lambda: self._copy(self.token_input.text(), "Token"))
        token_row.addWidget(self.token_input, 1)
        token_row.addWidget(self.token_show_button)
        token_row.addWidget(token_copy)
        connection_layout.addLayout(token_row)
        page.addWidget(connection_card)

        actions = QHBoxLayout()
        self.start_button = QPushButton("Start MCP + Tunnel")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(self._start)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self._stop)
        actions.addWidget(self.start_button, 1)
        actions.addWidget(self.stop_button)
        page.addLayout(actions)

        log_card, log_layout = self._card("ACTIVITY")
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(95)
        self.log_view.setMaximumHeight(125)
        log_layout.addWidget(self.log_view)
        page.addWidget(log_card)

        footer = QLabel(
            "Keep the bearer token private. Unrestricted mode gives remote callers powerful access "
            "to everything your Windows account can access."
        )
        footer.setObjectName("muted")
        footer.setWordWrap(True)
        page.addWidget(footer)

    def _card(self, heading: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 13, 16, 15)
        layout.setSpacing(9)
        label = QLabel(heading)
        label.setObjectName("eyebrow")
        layout.addWidget(label)
        return frame, layout

    def _restore_settings(self) -> None:
        folder = self.settings.value("project_folder", "", str)
        if folder and Path(folder).is_dir():
            self.folder_input.setText(folder)
        self.cloudflared_input.setText(self.settings.value("cloudflared_path", "", str))
        if self.settings.value("access_level", "restricted", str) == "unrestricted":
            self.unrestricted_radio.setChecked(True)

    def _save_settings(self, *_args) -> None:
        self.settings.setValue("project_folder", self.folder_input.text())
        self.settings.setValue("cloudflared_path", self.cloudflared_input.text())
        self.settings.setValue(
            "access_level",
            "unrestricted" if self.unrestricted_radio.isChecked() else "restricted",
        )

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select project folder")
        if folder:
            self.folder_input.setText(folder)
            self._save_settings()

    def _choose_cloudflared(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select cloudflared executable", "", "cloudflared executable (*.exe);;All files (*)"
        )
        if path:
            self.cloudflared_input.setText(path)
            self._save_settings()

    def _start(self) -> None:
        folder = self.folder_input.text().strip()
        if not folder or not Path(folder).is_dir():
            QMessageBox.warning(self, "Choose a project folder", "Select an existing project folder first.")
            return

        mode = "unrestricted" if self.unrestricted_radio.isChecked() else "restricted"
        if mode == "unrestricted":
            answer = QMessageBox.warning(
                self,
                "Confirm unrestricted access",
                "This mode enables arbitrary shell commands and file access beyond the selected folder "
                "as your Windows user. Anyone who obtains the public endpoint and bearer token can use "
                "those tools. This does not create a separate sandbox or Administrator account. Continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        self._save_settings()
        self.start_button.setEnabled(False)
        self.status_label.setText("● STARTING")
        self.status_label.setStyleSheet("color: #e7bd61; font-weight: 700;")
        self._append_log(f"Starting in {mode} mode…")

        self.worker = StartWorker(
            self.runtime,
            folder,
            mode,
            self.cloudflared_input.text(),
        )
        self.worker.started_with_token.connect(self._server_started)
        self.worker.failed.connect(self._start_failed)
        self.worker.start()

    def _server_started(self, token: str) -> None:
        self.token_input.setText(token)
        self.stop_button.setEnabled(True)
        self._append_log("Local MCP server is running. Waiting for the Cloudflare public URL…")

    def _start_failed(self, message: str) -> None:
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.status_label.setText("● ERROR")
        self.status_label.setStyleSheet("color: #ef7784; font-weight: 700;")
        self._append_log("ERROR: " + message)
        QMessageBox.critical(self, "Could not start Queen MCP", message)

    def _stop(self) -> None:
        self.runtime.stop()
        self.endpoint_input.clear()
        self.token_input.clear()
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def _set_endpoint(self, endpoint: str) -> None:
        self.endpoint_input.setText(endpoint)
        self._append_log("Public MCP endpoint is ready.")

    def _set_state(self, state: str) -> None:
        styles = {
            "starting": ("● STARTING", "#e7bd61"),
            "running": ("● RUNNING", "#54d39b"),
            "stopped": ("● STOPPED", "#93a1b5"),
            "error": ("● ERROR", "#ef7784"),
        }
        label, color = styles.get(state, ("● UNKNOWN", "#93a1b5"))
        self.status_label.setText(label)
        self.status_label.setStyleSheet(f"color: {color}; font-weight: 700;")
        if state == "running":
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
        elif state in {"stopped", "error"}:
            self.start_button.setEnabled(True)
            self.stop_button.setEnabled(False)
            if state == "error":
                self.token_input.clear()
                self.endpoint_input.clear()

    def _append_log(self, message: str) -> None:
        self.log_view.append(message)

    def _toggle_token(self) -> None:
        show = self.token_input.echoMode() == QLineEdit.Password
        self.token_input.setEchoMode(QLineEdit.Normal if show else QLineEdit.Password)
        self.token_show_button.setText("Hide" if show else "Show")

    def _copy(self, value: str, label: str) -> None:
        if not value:
            return
        QApplication.clipboard().setText(value)
        self._append_log(f"{label} copied to clipboard.")

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker and self.worker.isRunning():
            QMessageBox.information(
                self,
                "Queen MCP is still starting",
                "Wait for startup to finish, then stop the server before closing the app.",
            )
            event.ignore()
            return
        self.runtime.stop()
        event.accept()
