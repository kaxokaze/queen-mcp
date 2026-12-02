from __future__ import annotations

import sys


def main() -> int:
    if "--self-test" in sys.argv:
        from queen_mcp.selftest import run_self_test
        return 0 if run_self_test() else 1

    from PySide6.QtWidgets import QApplication
    from queen_mcp.gui import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Queen MCP")
    app.setOrganizationName("kaxokaze")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
