"""Application entry point (used by `flute-coach`, `python -m flute_coach` and main.py)."""
from __future__ import annotations

import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .ui.main_window import MainWindow

    from .ui.theme import apply_theme

    app = QApplication(sys.argv)
    apply_theme(app)
    win = MainWindow()
    win.resize(1260, 840)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
