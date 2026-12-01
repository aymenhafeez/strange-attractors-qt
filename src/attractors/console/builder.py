# SPDX-FileCopyrightText: 2026 Aymen Hafeez
# SPDX-License-Identifier: GPL-3.0-only

import functools
import json
import math
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

from ..core.expression_parser import CONSTANTS, FUNCTIONS, ParseError, compile_function
from ..presets import preset_filename
from ..ui.style import SIDE_PANEL, plot_colours
from .explorer import PLOT_MODE_OVERLAY
from .script_browser import default_scripts_dir

COLOUR_MAPS = pg.colormap.listMaps(source="matplotlib")


def builds_dir():
    return default_scripts_dir().parent / "builds"


@dataclass(frozen=True)
class Kind:
    label: str
    view: str
    expressions: dict[str, str]
    ranges: dict[str, tuple[float, float]]
    samples: int


KINDS = {
    "function": Kind(
        "Function y = f(x)", "plot", {"y": "a * sin(b * x)"}, {"x": (-10.0, 10.0)}, 1000
    ),
    "parametric": Kind(
        "Parametric curve",
        "plot",
        {"x": "cos(a * t)", "y": "sin(b * t)"},
        {"t": (0.0, 2 * math.pi)},
        1000,
    ),
    "points": Kind(
        "Points",
        "plot",
        {"x": "cos(a * t)", "y": "sin(b * t)"},
        {"t": (0.0, 2 * math.pi)},
        60,
    ),
    "heatmap": Kind(
        "Heatmap z = f(x, y)",
        "plot",
        {"z": "sin(a * x) * cos(b * y)"},
        {"x": (-5.0, 5.0), "y": (-5.0, 5.0)},
        200,
    ),
    "curve3d": Kind(
        "3D curve",
        "view3d",
        {"x": "cos(a * t)", "y": "sin(b * t)", "z": "t / 10"},
        {"t": (0.0, 8 * math.pi)},
        2000,
    ),
    "points3d": Kind(
        "3D points",
        "view3d",
        {"x": "cos(a * t)", "y": "sin(b * t)", "z": "t / 10"},
        {"t": (0.0, 8 * math.pi)},
        200,
    ),
    "surface": Kind(
        "Surface z = f(x, y)",
        "view3d",
        {"z": "sin(a * x) * cos(b * y)"},
        {"x": (-5.0, 5.0), "y": (-5.0, 5.0)},
        100,
    ),
}


@dataclass
class SliderItem:
    name: str
    value: float = 1.0
    start: float = -10.0
    end: float = 10.0
    step: float = 0.01


@dataclass
class TraceItem:
    kind: str
    name: str
    expressions: dict[str, str]
    ranges: dict[str, tuple[float, float]]
    samples: int
    # colour or cmap name
    style: str


def new_trace_item(kind, name, colour_index=0):
    spec = KINDS[kind]
    if kind == "heatmap":
        style = COLOUR_MAPS[0]
    else:
        pens = plot_colours()["plot_auto_pens"]
        style = pg.mkColor(pens[colour_index % len(pens)]).name()

    return TraceItem(
        kind, name, dict(spec.expressions), dict(spec.ranges), spec.samples, style
    )


def evaluate(explorer, func, params, domain):
    values = explorer.params()
    for name in params:
        if name not in values:
            raise ValueError(f"No slider named {name!r}")

    # numpy scalars give inf/nan rather than raising so allow the plot checks to report them
    with np.errstate(all="ignore"):
        result = func(**domain, **{name: np.float64(values[name]) for name in params})

    return np.broadcast_to(result, next(iter(domain.values())).shape)


def apply_slider(explorer, item):
    if not item.name.isidentifier():
        raise ValueError("Slider names must be a single word to use in expressions")
    if item.end <= item.start:
        raise ValueError("Slider maximum must be greater than its minimum")

    explorer.slider(item.name, item.value, item.start, item.end, item.step)
    explorer.refresh()


def apply_trace(explorer, item):
    variables = tuple(item.ranges)
    compiled = {
        output: compile_function(expr, variables)
        for output, expr in item.expressions.items()
    }

    existing = set(explorer.slider_names())
    names = [name for _func, params in compiled.values() for name in params]
    sliders = [
        SliderItem(name) for name in dict.fromkeys(names) if name not in existing
    ]
    for slider in sliders:
        explorer.slider(
            slider.name, slider.value, slider.start, slider.end, slider.step
        )

    axes = [np.linspace(lo, hi, item.samples) for lo, hi in item.ranges.values()]
    domain = dict(zip(variables, np.meshgrid(*axes), strict=True))
    f = {
        output: functools.partial(evaluate, explorer, func, params, domain)
        for output, (func, params) in compiled.items()
    }

    name = item.name
    mode = PLOT_MODE_OVERLAY
    match item.kind:
        case "function":
            explorer.curve(name, domain["x"], f["y"], mode=mode, pen=item.style)
        case "parametric":
            explorer.curve(name, f["x"], f["y"], mode=mode, pen=item.style)
        case "points":
            explorer.scatter(
                name,
                f["x"],
                f["y"],
                mode=mode,
                pen=None,
                symbol_size=6,
                symbolBrush=item.style,
                symbolPen=None,
            )
        case "heatmap":
            (x0, x1), (y0, y1) = item.ranges.values()
            explorer.image(
                name, f["z"], extent=(x0, x1, y0, y1), cmap=item.style, mode=mode
            )
        case "curve3d":
            explorer.line3d(
                name, f["x"], f["y"], f["z"], mode=mode, colour=item.style, width=2
            )
        case "points3d":
            explorer.scatter3d(
                name, f["x"], f["y"], f["z"], mode=mode, colour=item.style, size=6
            )
        case "surface":
            explorer.surface3d(
                name, domain["x"], domain["y"], f["z"], mode=mode, colour=item.style
            )

    return sliders


def item_key(item):
    return ("slider" if isinstance(item, SliderItem) else "trace", item.name)


class ColourButton(QtWidgets.QPushButton):
    def __init__(self, colour, parent=None):
        super().__init__(parent)
        self.setFixedWidth(60)
        self.clicked.connect(self._choose)
        self.colour = colour
        self.setStyleSheet(f"ColourButton {{background-color: {colour}}};")

    def _choose(self):
        dialog = QtWidgets.QColorDialog()
        colour = dialog.getColor(pg.mkColor(self.colour), self, "Choose colour")
        if colour.isValid():
            self.colour = colour.name()


def spin_box(value, *, decimals=4, minimum=-1e6):
    spin = QtWidgets.QDoubleSpinBox()
    spin.setRange(minimum, 1e6)
    spin.setDecimals(decimals)
    spin.setValue(value)

    return spin


class ItemEditor(QtWidgets.QWidget):
    apply_requested = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.form = QtWidgets.QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setFieldGrowthPolicy(
            QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
        )
        self._item = None
        self._fields = {}

    def load(self, item):
        while self.form.rowCount():
            self.form.removeRow(0)

        self._item = item
        self._fields = {}
        if item is None:
            return

        self._add_line("Name", "name", item.name)
        if isinstance(item, SliderItem):
            for label, attr in (
                ("Value", "value"),
                ("Minimum", "start"),
                ("Maximum", "end"),
            ):
                self._add_field(label, attr, spin_box(getattr(item, attr)))
            self._add_field("Step", "step", spin_box(item.step, minimum=1e-4))

            return

        for output, expr in item.expressions.items():
            self._add_line(f"{output} =", ("expr", output), expr)

        for variable, (lo, hi) in item.ranges.items():
            self._add_field(f"{variable} from", ("range", variable, "lo"), spin_box(lo))
            self._add_field(f"{variable} to", ("range", variable, "hi"), spin_box(hi))

        samples = QtWidgets.QSpinBox()
        samples.setRange(2, 1_000_000)
        samples.setValue(item.samples)
        per_axis = " per axis" if len(item.ranges) > 1 else ""
        self._add_field(f"Samples{per_axis}", "samples", samples)

        if item.kind == "heatmap":
            combo = QtWidgets.QComboBox()
            combo.addItems(COLOUR_MAPS)
            combo.setCurrentText(item.style)
            combo.setMaxVisibleItems(12)
            combo.setStyleSheet("QComboBox { combobox-popup: 0; }")
            self._add_field("Colour map", "style", combo)
        else:
            self._add_field("Colour", "style", ColourButton(item.style))

    def _add_field(self, label, key, widget):
        self._fields[key] = widget
        self.form.addRow(label, widget)

    def _add_line(self, label, key, text):
        edit = QtWidgets.QLineEdit(text)
        edit.returnPressed.connect(self.apply_requested)
        self._add_field(label, key, edit)

    def item(self):
        """The loaded item with the form's current values"""
        fields = self._fields
        name = fields["name"].text().strip()
        if isinstance(self._item, SliderItem):
            return SliderItem(
                name,
                fields["value"].value(),
                fields["start"].value(),
                fields["end"].value(),
                fields["step"].value(),
            )

        style = fields["style"]
        return TraceItem(
            self._item.kind,
            name,
            {
                output: fields[("expr", output)].text()
                for output in self._item.expressions
            },
            {
                variable: (
                    fields[("range", variable, "lo")].value(),
                    fields[("range", variable, "hi")].value(),
                )
                for variable in self._item.ranges
            },
            fields["samples"].value(),
            style.currentText()
            if isinstance(style, QtWidgets.QComboBox)
            else style.colour,
        )


class BuilderPanel(QtWidgets.QWidget):
    def __init__(self, console_panel, parent=None):
        super().__init__(parent)
        self._console_panel = console_panel
        self._explorer = None
        # build items per explorer and get key with item_key()
        self._items = {}
        self._notes = {}
        self.setObjectName("builderPanel")
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(SIDE_PANEL)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        self.target_label = QtWidgets.QLabel()
        layout.addWidget(self.target_label)

        buttons = QtWidgets.QHBoxLayout()
        self.add_button = QtWidgets.QToolButton()
        self.add_button.setText("Add")
        self.add_button.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.add_menu = QtWidgets.QMenu(self.add_button)
        self.add_menu.triggered.connect(lambda action: self.add(action.data()))
        self.add_button.setMenu(self.add_menu)
        self.remove_button = QtWidgets.QPushButton("Remove")
        self.remove_button.clicked.connect(self.remove_selected)
        save_button = QtWidgets.QPushButton("Save")
        save_button.clicked.connect(self.save_build)
        load_button = QtWidgets.QToolButton()
        load_button.setText("Load")
        load_button.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.load_menu = QtWidgets.QMenu(load_button)
        self.load_menu.aboutToShow.connect(self._fill_load_menu)
        self.load_menu.triggered.connect(lambda action: self.load_build(action.data()))
        load_button.setMenu(self.load_menu)
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.remove_button)
        buttons.addStretch(1)
        buttons.addWidget(save_button)
        buttons.addWidget(load_button)
        layout.addLayout(buttons)

        self.item_list = QtWidgets.QListWidget()
        self.item_list.currentItemChanged.connect(self._load_selected)

        edit_host = QtWidgets.QWidget()
        edit_host.setObjectName("builderEdit")
        edit_layout = QtWidgets.QVBoxLayout(edit_host)
        edit_layout.setContentsMargins(0, 4, 0, 0)

        self.editor = ItemEditor()
        self.editor.apply_requested.connect(self.apply_edit)
        edit_layout.addWidget(self.editor)

        self.apply_button = QtWidgets.QPushButton("Apply")
        self.apply_button.clicked.connect(self.apply_edit)
        edit_layout.addWidget(self.apply_button)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #ff6b6b; font-weight: bold;")
        self.error_label.hide()
        edit_layout.addWidget(self.error_label)

        help_label = QtWidgets.QLabel(
            "Write expressions with +, -, *, /, ** and "
            f"{', '.join(FUNCTIONS)}. Constants: {', '.join(CONSTANTS)}. "
            "Any other name becomes a slider."
        )
        # help_label.setStyleSheet("background: palette(base);")
        help_label.setWordWrap(True)
        help_label.setEnabled(False)
        edit_layout.addWidget(help_label)

        self.notes = QtWidgets.QPlainTextEdit()
        self.notes.setObjectName("builderNotes")
        self.notes.setStyleSheet(SIDE_PANEL)
        self.notes.setPlaceholderText("Notes")
        edit_layout.addWidget(self.notes)
        # edit_layout.addStretch(1)

        edit_scroll = QtWidgets.QScrollArea()
        edit_scroll.setWidgetResizable(True)
        edit_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        edit_scroll.setWidget(edit_host)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.item_list)
        splitter.addWidget(edit_scroll)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        console_panel.active_view_changed.connect(self.sync)
        for manager in (console_panel.plots, console_panel.views3d):
            manager.current_changed.connect(lambda _name: self.sync())
            manager.views_changed.connect(self.sync)
            manager.view_removed.connect(self._forget_view)
        self.sync()

    def _forget_view(self, _name, view):
        self._items.pop(view.explore, None)
        self._notes.pop(view.explore, None)

    def items(self):
        return self._items.setdefault(self._explorer, {})

    def sync(self):
        explorer = self._console_panel.active_explorer()
        if explorer is not self._explorer:
            if self._explorer is not None:
                self._explorer.changed.disconnect(self._prune)
                self._notes[self._explorer] = self.notes.toPlainText()
            self._explorer = explorer
            explorer.changed.connect(self._prune)
            self.notes.setPlainText(self._notes.get(explorer, ""))

        kind, name = self._console_panel.active_view_key()
        self.target_label.setText(
            f"Adding to: {'3D view' if kind == 'view3d' else 'plot'} {name!r}"
        )

        self.add_menu.clear()
        self.add_menu.addAction("Slider").setData("slider")
        self.add_menu.addSeparator()
        for key, spec in KINDS.items():
            if spec.view == kind:
                self.add_menu.addAction(spec.label).setData(key)

        self._prune()

    def save_build(self):
        name, accepted = QtWidgets.QInputDialog.getText(self, "Save build", "Name:")
        if not accepted:
            return

        kind, _name = self._console_panel.active_view_key()
        values = self._explorer.params()
        items = self.items().values()
        data = {
            "view": kind,
            "notes": self.notes.toPlainText(),
            "sliders": [
                asdict(replace(item, value=values[item.name]))
                for item in items
                if isinstance(item, SliderItem)
            ],
            "traces": [asdict(item) for item in items if isinstance(item, TraceItem)],
        }

        try:
            path = builds_dir() / preset_filename(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except (OSError, ValueError) as exc:
            self._show_error(f"Could not save build: {exc}")

    def _fill_load_menu(self):
        self.load_menu.clear()
        for path in sorted(builds_dir().glob("*.json")):
            self.load_menu.addAction(path.stem).setData(str(path))

        if self.load_menu.isEmpty():
            self.load_menu.addAction("No saved builds").setEnabled(False)

    def load_build(self, path):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            sliders = [SliderItem(**slider) for slider in data["sliders"]]
            traces = [TraceItem(**trace) for trace in data["traces"]]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self._show_error(f"Could not load build: {exc}")
            return

        kind, _name = self._console_panel.active_view_key()
        if data["view"] != kind:
            self._show_error(
                f"This build is for a {data['view']} view, not a {kind} view"
            )
            return

        self._explorer.clear()
        for item in sliders + traces:
            self._apply(item)

        self.notes.setPlainText(data["notes"])

    def add(self, kind):
        explorer = self._explorer
        if kind == "slider":
            item = SliderItem(self._unique_name("s", explorer.slider_names(), sep=""))
        else:
            traces = sum(isinstance(item, TraceItem) for item in self.items().values())
            item = new_trace_item(
                kind, self._unique_name(kind, explorer.trace_names(), sep=" "), traces
            )

        if self._apply(item):
            self._select(item)

    def apply_edit(self):
        key = self._selected_key()
        if key is None:
            return

        old = self.items()[key]
        item = self.editor.item()
        if not item.name:
            self._show_error("Name can't be empty")
            return

        if not self._apply(item):
            return

        if item.name != old.name:
            self.remove(old)
        self._select(item)

    def remove_selected(self):
        key = self._selected_key()
        if key is not None:
            self.remove(self.items()[key])

    def remove(self, item):
        if isinstance(item, SliderItem):
            self._explorer.remove_slider(item.name)
        else:
            self._explorer.remove_trace(item.name)

    def _apply(self, item):
        items = self.items()
        try:
            if isinstance(item, SliderItem):
                apply_slider(self._explorer, item)
                created = []
            else:
                created = apply_trace(self._explorer, item)
        except (ParseError, ValueError, TypeError, ArithmeticError) as exc:
            self._show_error(f"{item.name}: {exc}")
            return False

        for slider in created:
            items[item_key(slider)] = slider
        items[item_key(item)] = item
        self._show_error("")
        self._refresh_list()

        return True

    def _prune(self):
        explorer = self._explorer
        live = {("slider", name) for name in explorer.slider_names()} | {
            ("trace", name) for name in explorer.trace_names()
        }
        items = self.items()
        for key in [key for key in items if key not in live]:
            del items[key]

        self._refresh_list()

    def _selected_key(self):
        current = self.item_list.currentItem()
        return (
            None if current is None else current.data(QtCore.Qt.ItemDataRole.UserRole)
        )

    def _refresh_list(self):
        selected = self._selected_key()

        with QtCore.QSignalBlocker(self.item_list):
            self.item_list.clear()
            for key, item in self.items().items():
                kind = "slider" if key[0] == "slider" else KINDS[item.kind].label
                entry = QtWidgets.QListWidgetItem(f"{item.name}  ({kind})")
                entry.setData(QtCore.Qt.ItemDataRole.UserRole, key)
                self.item_list.addItem(entry)
                if key == selected:
                    self.item_list.setCurrentItem(entry)

        # only reload on selection change so unapplied edits stay after refreshing
        if self._selected_key() != selected:
            self._load_selected()

    def _select(self, item):
        key = item_key(item)
        for row in range(self.item_list.count()):
            if self.item_list.item(row).data(QtCore.Qt.ItemDataRole.UserRole) == key:
                self.item_list.setCurrentRow(row)
                return

    def _load_selected(self, *_args):
        key = self._selected_key()
        item = None if key is None else self.items()[key]
        self.editor.load(item)
        self.remove_button.setEnabled(item is not None)
        self.apply_button.setEnabled(item is not None)

    def _show_error(self, message):
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))

    @staticmethod
    def _unique_name(prefix, taken, *, sep):
        index = 1
        while f"{prefix}{sep}{index}" in taken:
            index += 1

        return f"{prefix}{sep}{index}"
