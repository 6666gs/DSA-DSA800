"""DSA 频谱分析仪控制程序入口"""

import sys

from PyQt5.QtWidgets import QApplication

from src.ui import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    win = MainWindow()
    win.resize(900, 600)
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
