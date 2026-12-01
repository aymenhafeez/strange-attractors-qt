# SPDX-FileCopyrightText: 2026 Aymen Hafeez
# SPDX-License-Identifier: GPL-3.0-only

from pyqtgraph.Qt import QtCore, QtGui, QtWidgets

DARK_TRAJECTORY_PALETTE = (
    QtGui.QColor("#3b82f6"),
    QtGui.QColor("#f97316"),
    QtGui.QColor("#10b981"),
    QtGui.QColor("#ef4444"),
    QtGui.QColor("#8b5cf6"),
    QtGui.QColor("#06b6d4"),
    QtGui.QColor("#ec4899"),
    QtGui.QColor("#eab308"),
)

LIGHT_TRAJECTORY_PALETTE = (
    QtGui.QColor("#2563eb"),
    QtGui.QColor("#c2410c"),
    QtGui.QColor("#047857"),
    QtGui.QColor("#b91c1c"),
    QtGui.QColor("#7c3aed"),
    QtGui.QColor("#0891b2"),
    QtGui.QColor("#be185d"),
    QtGui.QColor("#a16207"),
)


def system_dark_mode():
    app = QtWidgets.QApplication.instance()
    scheme = app.styleHints().colorScheme()
    if scheme != QtCore.Qt.ColorScheme.Unknown:
        return scheme == QtCore.Qt.ColorScheme.Dark

    palette = app.palette()
    window = palette.color(QtGui.QPalette.ColorRole.Window)
    text = palette.color(QtGui.QPalette.ColorRole.WindowText)
    return window.lightness() < text.lightness()


def is_dark_mode():
    app = QtWidgets.QApplication.instance()
    if app is None:
        return False

    override = app.property("appTheme")
    if override in {"dark", "light"}:
        return override == "dark"
    return system_dark_mode()


def plot_colours():
    if is_dark_mode():
        return {
            "is_dark": True,
            "plot_background": "#000000",
            "gl_background": (0, 0, 0, 255),
            "gl_grid_face": (0.0, 0.0, 0.0, 1.0),
            "gl_grid_line": (0.3, 0.3, 0.3, 1.0),
            "gl_axis_label": (0.86, 0.86, 0.86, 1.0),
            "trajectory": (1.0, 1.0, 1.0),
            "plot_grid_alpha": 0.25,
            "plot_pen": "blue",
            "alternate_pen": "#ff6a00",
            "cursor_pen": "#ff0000",
            "scatter_brush": "white",
            "scatter_size": 1,
            "plot_auto_pens": ("b", "r", "g", "w", "c", "m", "y"),
            "trajectory_palette": DARK_TRAJECTORY_PALETTE,
            "cmap": "CMRmap",
            "console_theme": "linux",
            "crosshair": "yellow",
            "label_text": "yellow",
            "colourbar_text": "white",
            "legend_brush": (18, 22, 28, 220),
            "legend_pen": (210, 220, 230, 180),
            "legend_text": (245, 248, 252),
        }

    return {
        "is_dark": False,
        "plot_background": "#ffffff",
        "gl_background": (255, 255, 255, 255),
        "gl_grid_face": (1.0, 1.0, 1.0, 1.0),
        "gl_grid_line": (0.65, 0.65, 0.65, 1.0),
        "gl_axis_label": (0.0, 0.0, 0.0, 1.0),
        "trajectory": (0.24, 0.25, 0.57),
        "plot_grid_alpha": 0.35,
        "plot_pen": "blue",
        "alternate_pen": "#cb5500",
        "cursor_pen": "#ff0000",
        "scatter_brush": "#0e275b",
        "scatter_size": 2,
        "plot_auto_pens": ("b", "r", "g", "k", "c", "m", "y"),
        "trajectory_palette": LIGHT_TRAJECTORY_PALETTE,
        "cmap": "CMRmap_r",
        "console_theme": "lightbg",
        "crosshair": "#c87b00",
        "label_text": "white",
        "colourbar_text": "black",
        "legend_brush": (230, 230, 230, 220),
        "legend_pen": (18, 22, 28, 220),
        "legend_text": (18, 22, 28),
    }


def equation_label():
    colour = "#ddd" if is_dark_mode() else "#000"
    return f"""
        color: {colour};
        font-size: 13px;
        padding: 2px 6px;
        border: 0px;
        border-radius: 0px;
    """


ACTIVE = {
    "light": ("#f1f3f4", "#eef0f1", "#e9ebec", "#e4e6e8", "#dadbdd"),
    "dark": ("#383c42", "#32363b", "#2c3034", "#262a2e", "#202326"),
}
INACTIVE = {
    "light": ("#f5f6f7", "#f3f4f5", "#f0f1f2", "#eceeef", "#e8eaec"),
    "dark": ("#34373b", "#323539", "#303337", "#2e3135", "#2c2f33"),
}


def gradient(c):
    return f"""qlineargradient(
                x1: 0, y1: 0, x2: 0, y2: 1,
                stop: 0 {c[0]},
                stop: 0.2 {c[1]},
                stop: 0.3 {c[2]},
                stop: 0.5 {c[3]},
                stop: 1 {c[4]}
            )"""


def dock_widget_style():
    theme = "dark" if system_dark_mode() else "light"
    active = ACTIVE[theme]
    inactive = INACTIVE[theme]
    border = "#3d424a" if theme == "dark" else "#c6c8ca"

    return f"""
        QDockWidget[activeDock="true"] {{
            border: 1px solid palette(accent);
        }}
        QDockWidget {{
            border: 1px solid {border};
        }}
        QDockWidget::title {{
            background: {gradient(inactive)};
            border: 1px solid {border};
            border-right: 0px;
            text-align: center;
            padding: 2px 2px;
        }}
        QDockWidget[activeDock="true"] {{
            border: 1px solid palette(accent);

        }}
        QDockWidget[activeDock="true"]::title {{
            background: {gradient(active)};
            border: 1px solid palette(accent);
            border-bottom: 1px solid {border};
            border-right: 0px;
        }}
    """


MAIN_WINDOW = """
    QMainWindow::separator {
        width: 5px;
    }

    QMainWindow::separator:hover {
        background: palette(accent);
    }
"""

TAB_WIDGET = """
    border-right: 0px;
    border-left: 0px;
    border-top: 0px;
"""

SCENE_TOOLBAR = """
    QToolBar#sceneToolbar {
        padding: 5px 5px;
        spacing: 6px;
        border: 0px;
    }
"""

MENUBAR = """
    QMenuBar {
        border: 0px;
    }
"""

PANEL_INPUTS = """
    QWidget#builderPanel QListWidget,
    QWidget#builderPanel QLineEdit,
    QWidget#builderPanel QPlainTextEdit,
    QWidget#builderPanel QAbstractSpinBox,
    QWidget#builderPanel QComboBox,
    QWidget#panelSurface QTextEdit,
    QWidget#panelSurface QAbstractSpinBox,
    QWidget#controlPanelSliders QLineEdit,
    QWidget#controlPanelSliders QTextEdit,
    QWidget#controlPanelSliders QAbstractSpinBox {
        background: palette(window);
        color: palette(window-text);
    }
    QWidget#panelSurface QLineEdit {
        border: 1px solid palette(mid);
    }
    QWidget#panelSurface QTextEdit{
        border: 1px solid palette(mid);
    }
    QWidget#builderNotes:hover,
    QWidget#panelSurface QLineEdit:hover {
        border: 1px solid palette(accent);
    }
    QWidget#panelSurface QTextEdit:hover {
        border: 1px solid palette(accent);
    }
    QWidget#panelSurface QAbstractSpinBox {
        min-width: 3.2em;
        max-width: 3.2em;
    }
"""

SIDE_PANEL = (
    """
    QWidget#controlPanel {
        background: palette(window);
        border: 0px;
    }
    QWidget#controlPanel QListWidget {
        background: palette(window);
        border: 0px;
    }

    QWidget#builderNotes {
        background: palette(window);
    }
    QWidget#builderNotes:hover {
        border: 1px solid palette(accent);
    }

    QWidget#builderPanel,
    QWidget#builderEdit,
    QWidget#controlPanelSliders {
        background: palette(base);
        border: 0px;
    }

    QWidget#sidePanelControlsScroll {
        border: 0px;
    }
    QWidget#sidePanelControlsScroll,
    QWidget#sidePanelAnimationScroll {
        border: 0px;
    }

    QWidget#sidePanelControlsScroll QLabel {
        min-width: 2.6em;
    }
    QWidget#sidePanelAnimationScroll QLabel {
        min-width: 5.5em;
    }
    QWidget#controlPanelSliders QAbstractSpinBox {
        min-width: 3.8em;
        max-width: 3.8em;
    }
"""
    + PANEL_INPUTS
)

RIGHT_PANEL = """
    QTextEdit, QDoubleSpinBox {
        background: palette(window);
        border: 0px;
        padding: 2px 4px;
    }
"""

PANEL_SURFACE = (
    """
    QWidget#panelSurface,
    QWidget#bifurcationPanel {
        background: palette(base);
        border: 0px;
    }
"""
    + PANEL_INPUTS
)

SIGNAL_PANEL = (
    """
    QWidget#panelSurface {
        background: palette(base);
        border: 0px;
    }
    QSplitter::handle {
        background: palette(base);
    }
    QSplitter::handle:hover {
        background: palette(accent);
    }
    QWidget#panelSurface QComboBox {
        min-width: 4em;
        max-width: 6em;
    }
"""
    + PANEL_INPUTS
)

SIGNAL_PLOTS = """
    QFrame#panelSurface {
        background: palette(base);
        border: 0px;
    }
"""

SCRIPT_PANEL = """
    QWidget#scriptPanel {
        border: 0px;
    }

    QWidget#scriptPanel QLineEdit,
    QWidget#scriptPanel QTextEdit,
    QWidget#scriptPanel QAbstractSpinBox {
        background: palette(window);
        border: 0px;
        padding: 2px 4px;
    }
"""

FILE_TREE = """
    QWidget#fileTree {
        border: 0px;
    }

    QWidget#fileTree QLineEdit,
    QWidget#fileTree QTextEdit,
    QWidget#fileTree QAbstractSpinBox {
        background: palette(window);
        border: 0px;
        padding: 2px 4px;
    }
"""

FILE_SEARCH = """
    QLineEdit {
        background: palette(base);
        border: 1px solid palette(mid);
    }
    QLineEdit:hover {
        border: 1px solid palette(accent);
    }
"""

TABLE_VIEW = """
    QWidget#dataViewPanel {
        background: palette(base);
        border: 0px;
    }

    QTableView {
        background: palette(base);
        border: 0px;
    }

    QTabWidget::pane {
        border: 0px;
        background: palette(base);
    }
"""

VIEWPORT_TOOLBAR = """
    QToolBar#viewportToolbar {
        background: palette(base);
        border: 0px;
        border-bottom: 1px solid palette(mid);
        padding: 1px 4px;
        spacing: 1px;
    }
    QToolBar#viewportToolbar QToolButton {
        padding: 2px;
    }
"""

MODE_TOOLBAR = """
    QToolBar#modeToolbar {
        border: 0px;
        padding: 4px 3px;
        spacing: 2px;
    }
    QToolBar#modeToolbar::separator {
        height: 1px;
        background: palette(mid);
        margin: 5px 4px;
    }
    QToolBar#modeToolbar QToolButton {
        border: 1px solid transparent;
        border-radius: 3px;
        padding: 4px;
    }
    QToolBar#modeToolbar QToolButton:hover {
        border: 1px solid palette(mid);
    }
    QToolBar#modeToolbar QToolButton:checked {
        background: palette(button);
        border: 1px solid palette(mid);
        border-left: 2px solid palette(accent);
    }
    QToolButton#modeMenuButton::menu-indicator {
        image: none;
    }
"""
