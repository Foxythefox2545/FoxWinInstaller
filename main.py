from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.package_inspector import PackageInspector, PackageInspectionError


class FoxWinWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FoxWin Installer — Package Inspector")
        self.resize(900, 620)
        self.inspector = PackageInspector()
        self._build_ui()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        heading = QLabel("FoxWin Installer")
        heading.setStyleSheet("font-size: 28px; font-weight: 700; color: #20c9f3;")
        subtitle = QLabel("Inspect Windows Phone packages and prepare them for porting.")
        subtitle.setStyleSheet("color: #a9bfd0; font-size: 13px;")
        layout.addWidget(heading)
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setStyleSheet("QFrame { background: #142338; border: 1px solid #28435d; border-radius: 12px; }")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(16, 16, 16, 16)

        actions = QHBoxLayout()
        self.open_button = QPushButton("Open package")
        self.open_button.clicked.connect(self.open_package)
        self.open_button.setStyleSheet(
            "QPushButton { background: #19bde8; color: #061521; border: 0; "
            "border-radius: 8px; padding: 10px 18px; font-weight: 700; }"
            "QPushButton:hover { background: #55d8f7; }"
        )
        self.file_label = QLabel("No package selected")
        self.file_label.setStyleSheet("color: #dceaf5;")
        actions.addWidget(self.open_button)
        actions.addWidget(self.file_label, 1)
        panel_layout.addLayout(actions)

        self.summary = QLabel("Choose a .xap, .appx, or .msix file to inspect it.")
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet("color: #dceaf5; padding: 10px 0;")
        panel_layout.addWidget(self.summary)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Property", "Value"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(
            "QTableWidget { background: #0c1726; color: #eaf5ff; gridline-color: #263d55; "
            "border: 0; } QHeaderView::section { background: #203750; color: #eaf5ff; padding: 8px; border: 0; }"
        )
        panel_layout.addWidget(self.table, 1)

        layout.addWidget(panel, 1)
        foot = QLabel("Inspection only • No universal XAP/APPX-to-APK conversion is implied")
        foot.setStyleSheet("color: #7892a8; font-size: 11px;")
        layout.addWidget(foot)
        self.setCentralWidget(root)
        self.setStyleSheet("QMainWindow { background: #091321; }")

    def open_package(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Windows Phone package",
            str(Path.home()),
            "Windows Phone packages (*.xap *.appx *.msix);;All files (*)",
        )
        if not path:
            return

        try:
            result = self.inspector.inspect(path)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Could not inspect package", str(exc))
            return

        self.file_label.setText(Path(path).name)
        self.summary.setText(
            f"{result.package_type} package • {result.file_count} archive entries • "
            f"{result.size_bytes:,} bytes"
        )
        rows = [
            ("Package", result.package_name),
            ("Detected type", result.package_type),
            ("Application name", result.app_name or "Not found in manifest"),
            ("Publisher", result.publisher or "Not found in manifest"),
            ("Version", result.version or "Not found in manifest"),
            ("Product ID", result.product_id or "Not found in manifest"),
            ("Manifest", result.manifest_name or "Not found"),
            ("Entry count", str(result.file_count)),
            ("Porting note", result.porting_note),
        ]
        self.table.setRowCount(len(rows))
        for row, (key, value) in enumerate(rows):
            self.table.setItem(row, 0, QTableWidgetItem(key))
            self.table.setItem(row, 1, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FoxWin Installer")
    window = FoxWinWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
