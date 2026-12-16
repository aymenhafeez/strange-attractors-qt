# SPDX-FileCopyrightText: 2026 Aymen Hafeez
# SPDX-License-Identifier: GPL-3.0-only

from pyqtgraph.Qt import QtCore, QtWidgets


class WelcomeDialog(QtWidgets.QDialog):
    system_requested = QtCore.pyqtSignal()
    builder_requested = QtCore.pyqtSignal()
    example_requested = QtCore.pyqtSignal()
    help_requested = QtCore.pyqtSignal()

    def __init__(self, parent, settings):
        super().__init__(parent)
        self.setWindowTitle("Systems analysis")
        self.resize(500, 350)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        grid = QtWidgets.QGridLayout()

        heading = QtWidgets.QLabel("Welcome!")
        font = heading.font()
        font.setPointSize(font.pointSize() + 6)
        font.setBold(True)
        heading.setFont(font)
        heading.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        description = QtWidgets.QLabel(
            "Explore and visualise mathematical systems through a variety of interfaces. "
            "Select one of the modes below or the quick start guide to get started."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        for text, tooltip, signal, row, col in (
            ("Dynamic systems", "Analyse strange attractors and 2 or 3D ODE systems", self.system_requested, 0, 0),
            ("Graphing", "Interactive 2 and 3D plotting", self.builder_requested, 0, 1),
            ("Scripting", "Scripting and plotting interface", self.example_requested, 1, 0),
            ("Quick start", "Show quick start help", self.help_requested, 1, 1),
        ):
            button = QtWidgets.QPushButton(text)
            button.setMinimumHeight(36)
            button.setAutoDefault(False)
            button.setToolTip(tooltip)
            button.clicked.connect(self.accept)
            button.clicked.connect(signal.emit)
            grid.addWidget(button, row, col)

        layout.addLayout(grid)
        hint = QtWidgets.QLabel(
            "You can reopen this screen from <i>File</i> → <i>Welcome</i>."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        show_on_startup = QtWidgets.QCheckBox("Show on startup")
        show_on_startup.setChecked(
            settings.value("startup/show_welcome", True, type=bool)
        )
        show_on_startup.toggled.connect(
            lambda checked: settings.setValue("startup/show_welcome", checked)
        )
        layout.addWidget(show_on_startup)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Close
        )
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
