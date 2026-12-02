from __future__ import annotations

import sys
from PySide6.QtWidgets import QApplication

from queen_mcp.gui import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Queen MCP")
    app.setOrganizationName("kaxokaze")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
