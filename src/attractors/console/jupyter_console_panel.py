# SPDX-FileCopyrightText: 2026 Aymen Hafeez
# SPDX-License-Identifier: GPL-3.0-only

import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets
from qtconsole import inprocess

from ..ui.style import PANEL_SURFACE, plot_colours
from .builder import BuilderPanel
from .density import check_extent, check_image
from .docked_views import DockedViewManager
from .explorer import PLOT_MODE_REPLACE, PlotExplorer, parse_mode
from .script_browser import ScriptBrowser
from .script_panel import ScriptPanel
from .table import ConsoleTable, ConsoleTableManager
from .variable_panel import VariablePanel
from .view3d import ConsoleView3D, ConsoleView3DManager

LEGEND_OFFSET = (-30, -30)
LEGEND_TEXT_SIZE = "9pt"


def _build_console_plot_widget():
    plot_widget = pg.PlotWidget()
    plot_widget.setObjectName("ConsolePlotWidget")
    # plot_widget.setStyleSheet(CONSOLE_PLOT_WIDGET)
    plot_widget.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
    plot_widget.setBackground(plot_colours()["plot_background"])
    plot_widget.showGrid(x=True, y=True, alpha=plot_colours()["plot_grid_alpha"])
    plot_widget.setLabel("bottom", "x")
    plot_widget.setLabel("left", "y")

    return plot_widget


# Adapted from the Rich Jupyter Console pyqtgraph example
class _RichJupyterConsole(inprocess.QtInProcessRichJupyterWidget):
    def __init__(self, namespace, script_dir=None, parent=None):
        super().__init__(parent)
        self.kernel_manager = inprocess.QtInProcessKernelManager()
        self.kernel_manager.start_kernel()
        self.kernel_client = self.kernel_manager.client()
        self.kernel_manager.kernel.shell.banner2 = (
            "Use system.help() to see available system commands\n"
            "Use workspace.help() to see available workspace commands"
        )
        self.kernel_client.start_channels()
        self.kernel_manager.kernel.shell.push(namespace)

        if script_dir is not None:
            self.kernel_manager.kernel.shell.run_line_magic("cd", str(script_dir))

        self.set_default_style(plot_colours()["console_theme"])

    def shutdown_kernel(self):
        self.kernel_client.stop_channels()
        self.kernel_manager.shutdown_kernel()

    def push_namespace(self, namespace):
        self.kernel_manager.kernel.shell.push(namespace)


class ConsolePlot:
    def __init__(self, plot_widget):
        self._plot_widget = plot_widget

        self._manager = None
        self._legend = None
        self._zoom = None
        self._table_manager = None

        self._colour_bar = None
        self._colour_bar_item = None

        self.host = QtWidgets.QWidget()
        self.host.setObjectName("panelSurface")
        self.host.setAttribute(QtCore.Qt.WidgetAttribute.WA_StyledBackground, True)
        self.host.setStyleSheet(PANEL_SURFACE)

        self._crosshair = ConsolePlotCrossHair(self._plot_widget, parent=self.host)

        self.layout = QtWidgets.QVBoxLayout(self.host)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        self.layout.addWidget(self._plot_widget)

        self.param_widget = QtWidgets.QFrame()
        self.param_widget.setObjectName("ConsolePlotParams")
        self.param_layout = QtWidgets.QVBoxLayout(self.param_widget)
        self.param_layout.setContentsMargins(6, 5, 6, 6)
        self.param_layout.setSpacing(4)
        self.param_widget.setVisible(False)

        # header = QtWidgets.QWidget()
        # header_layout = QtWidgets.QHBoxLayout(header)
        # header_layout.setContentsMargins(0, 0, 0, 2)
        # header_layout.setSpacing(4)

        # self.param_title = QtWidgets.QLabel("Explore")
        # self.param_title.setObjectName("ConsolePlotParamTitle")

        self.trace_menu = QtWidgets.QMenu(self.param_widget)
        # self.param_title = QtWidgets.QLabel("Parameters")
        # self.param_title.setObjectName("ConsolePlotParamTitle")

        # header_layout.addWidget(self.param_title)
        # header_layout.addStretch(1)

        self.param_controls = QtWidgets.QFrame()
        self.param_controls.setObjectName("ConsolePlotParamControls")
        self.param_controls_layout = QtWidgets.QVBoxLayout(self.param_controls)
        self.param_controls_layout.setContentsMargins(5, 5, 5, 5)
        self.param_controls_layout.setSpacing(3)

        # self.param_layout.addWidget(header)
        self.param_layout.addWidget(self.param_controls)

        self.layout.addWidget(self.param_widget)

        self.explore = PlotExplorer(
            self,
            self.param_widget,
            self.param_controls_layout,
            self.trace_menu,
            parent=self.host,
        )

    def __repr__(self):
        return "ConsolePlot()"

    def __call__(self, x, y, **kwargs):
        return self.line(x, y, **kwargs)

    def clear(self):
        self._plot_widget.clear()
        self.release_colour_bar()
        self.explore.clear_traces()

        if self._zoom is not None:
            self._zoom.clear()
            self._plot_widget.addItem(self._zoom.region, ignoreBounds=True)

        self._legend = None

    def zoom_region(self, enabled=True):
        if enabled and self._zoom is None:
            self.layout.removeWidget(self._plot_widget)
            self._zoom = ConsolePlotZoom(self._plot_widget)

            for item in self._plot_widget.listDataItems():
                self._zoom.add_item(item)

            self.layout.addWidget(self._zoom)

        elif not enabled and self._zoom is not None:
            self.layout.removeWidget(self._zoom)
            self._zoom.setParent(None)
            self._zoom = None
            self.layout.addWidget(self._plot_widget)

        return self.host

    def auto_range(self):
        if self._zoom is not None:
            self._zoom.auto_range()
        else:
            self._plot_widget.autoRange()

    def set_labels(self, *, bottom=None, left=None):
        if bottom is not None:
            self._plot_widget.setLabel("bottom", bottom)
        if left is not None:
            self._plot_widget.setLabel("left", left)
        if self._zoom is not None:
            self._zoom.set_labels(bottom=bottom, left=left)

    def grid_visible(self):
        plot_item = self._plot_widget.getPlotItem()
        return (
            plot_item.ctrl.xGridCheck.isChecked()
            and plot_item.ctrl.yGridCheck.isChecked()
        )

    def set_grid_visible(self, visible):
        self._plot_widget.showGrid(
            x=visible, y=visible, alpha=plot_colours()["plot_grid_alpha"]
        )

    def crosshair_visible(self):
        return self._crosshair.visible()

    def set_crosshair_visible(self, visible):
        self._crosshair.set_visible(visible)

    def has_item(self, item):
        return item in self._plot_widget.listDataItems()

    def line(
        self,
        x,
        y,
        *,
        bottom=None,
        left=None,
        plot=None,
        mode=PLOT_MODE_REPLACE,
        zoom_region=False,
        **kwargs,
    ):
        kwargs.setdefault("pen", plot_colours()["plot_auto_pens"][0])
        if plot is not None:
            target = self._plot_target(plot)
            return target.line(
                x,
                y,
                mode=mode,
                bottom=bottom,
                left=left,
                zoom_region=zoom_region,
                **kwargs,
            )

        mode = parse_mode(mode)
        if mode == PLOT_MODE_REPLACE:
            self.clear()
        if zoom_region:
            self.zoom_region(True)
        elif mode == PLOT_MODE_REPLACE:
            self.zoom_region(False)
        if kwargs.get("name"):
            self.ensure_legend()
        item = self._plot_widget.plot(x, y, **kwargs)

        if self._zoom is not None:
            self._zoom.add_item(item)

        self.set_labels(bottom=bottom, left=left)

        return item

    def scatter(
        self,
        x,
        y,
        *,
        bottom=None,
        left=None,
        plot=None,
        mode=PLOT_MODE_REPLACE,
        zoom_region=False,
        symbol="o",
        symbol_size=None,
        **kwargs,
    ):
        kwargs.setdefault("pen", plot_colours()["plot_auto_pens"][0])
        kwargs.setdefault("symbol", symbol)
        if symbol_size is not None:
            kwargs.setdefault("symbolSize", symbol_size)
        return self.line(
            x,
            y,
            bottom=bottom,
            left=left,
            plot=plot,
            mode=mode,
            zoom_region=zoom_region,
            **kwargs,
        )

    def image(
        self,
        data,
        *,
        extent=None,
        cmap=None,
        levels=None,
        colour_bar=True,
        mode=PLOT_MODE_REPLACE,
        bottom=None,
        left=None,
    ):
        data = check_image(data)
        mode = parse_mode(mode)

        if extent is not None:
            extent = check_extent(extent)

        if cmap is None:
            cmap = plot_colours()["cmap"]

        colour_map = pg.colormap.get(cmap, source="matplotlib")

        if mode == PLOT_MODE_REPLACE:
            self.clear()
            self.zoom_region(False)

        item = pg.ImageItem(axisOrder="row-major")
        item.setZValue(-1)
        item.setColorMap(colour_map)

        # setImage(levels=None) disables autoLevels instead of enabling
        if levels is None:
            item.setImage(data, autoLevels=True)
        else:
            item.setImage(data, levels=levels)

        if extent is not None:
            x0, x1, y0, y1 = extent
            item.setRect(x0, y0, x1 - x0, y1 - y0)

        self._plot_widget.addItem(item)

        if colour_bar:
            self.release_colour_bar()
            self._colour_bar = self._plot_widget.getPlotItem().addColorBar(
                item, colorMap=colour_map
            )
            self._colour_bar_item = item

        self.set_labels(bottom=bottom, left=left)

        return item

    def release_colour_bar(self, item=None):
        bar = self._colour_bar
        if bar is None or (item is not None and item is not self._colour_bar_item):
            return

        self._plot_widget.getPlotItem().layout().removeItem(bar)
        bar.scene().removeItem(bar)
        self._colour_bar = None
        self._colour_bar_item = None

    def sync_colour_bar(self, item):
        # pretty sure ImageItem doesn't have a levels changed signal so bar can't follow auto levels
        if item is self._colour_bar_item:
            self._colour_bar.setLevels(item.getLevels())

    def ensure_legend(self):
        if self._legend is None:
            colours = plot_colours()
            self._legend = self._plot_widget.addLegend(
                offset=LEGEND_OFFSET,
                brush=colours["legend_brush"],
                pen=colours["legend_pen"],
                labelTextColor=colours["legend_text"],
                labelTextSize=LEGEND_TEXT_SIZE,
            )
        return self._legend

    def _plot_target(self, plot_widget):
        if isinstance(plot_widget, str):
            if self._manager is None:
                raise ValueError("Named plot targets require a plot manager")
            return self._manager.new(plot_widget)

        return plot_widget

    def set_table_manager(self, table_manager):
        self._table_manager = table_manager

    def show_trace_data(self, trace):
        if self._table_manager is None:
            return None

        return self._table_manager.show(
            trace.data(), name=f"{trace.name} data", activate=True
        )

    def apply_theme(self):
        colours = plot_colours()

        plot_item = self._plot_widget.getPlotItem()
        x_grid = plot_item.ctrl.xGridCheck.isChecked()
        y_grid = plot_item.ctrl.yGridCheck.isChecked()

        self._plot_widget.setBackground(colours["plot_background"])
        self._plot_widget.showGrid(x=x_grid, y=y_grid, alpha=colours["plot_grid_alpha"])

        if self._legend is not None:
            self._legend.setBrush(colours["legend_brush"])
            self._legend.setPen(colours["legend_pen"])
            self._legend.setLabelTextColor(colours["legend_text"])

            for _sample, label in self._legend.items:
                label.setText(label.text, color=colours["legend_text"])

        if self._zoom is not None:
            self._zoom.apply_theme()

        self._crosshair.apply_theme()


class ConsolePlotManager(DockedViewManager):
    kind = "plot"
    name_prefix = "Plot"
    dock_prefix = "plot"
    active_kind = "plot"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._table_manager = None

    def __call__(self, x, y, **kwargs):
        return self.current(x, y, **kwargs)

    def set_table_manager(self, table_manager):
        self._table_manager = table_manager
        for plot in self._views.values():
            plot.set_table_manager(table_manager)

    def auto_range(self):
        self.current.auto_range()

    def set_labels(self, **kwargs):
        self.current.set_labels(**kwargs)

    def grid_visible(self):
        return self.current.grid_visible()

    def set_grid_visible(self, visible):
        return self.current.set_grid_visible(visible)

    def crosshair_visible(self):
        return self.current.crosshair_visible()

    def set_crosshair_visible(self, visible):
        return self.current.set_crosshair_visible(visible)

    def line(self, *args, zoom_region=False, **kwargs):
        return self.current.line(*args, zoom_region=zoom_region, **kwargs)

    def scatter(self, *args, zoom_region=False, **kwargs):
        return self.current.scatter(*args, zoom_region=zoom_region, **kwargs)

    def image(self, *args, **kwargs):
        return self.current.image(*args, **kwargs)

    def apply_theme(self):
        for plot in self._views.values():
            plot.apply_theme()

    def _make_view(self):
        plot = ConsolePlot(_build_console_plot_widget())
        plot.set_table_manager(self._table_manager)
        return plot

    def _connect_view(self, plot):
        plot._manager = self
        plot.explore.status_message.connect(self.status_message)


class JupyterConsolePanel(QtCore.QObject):
    active_view_changed = QtCore.pyqtSignal()
    status_message = QtCore.pyqtSignal(str, bool)

    def __init__(self, dock_layout, namespace_factory, script_dir=None):
        super().__init__(dock_layout)
        self._namespace_factory = namespace_factory
        self._console = None
        self._variable_defaults = {}
        self._script_dir = script_dir
        self._active_view = "plot"
        self.dock_layout = dock_layout

        self.view3d = ConsoleView3D()
        self.view3d_dock = dock_layout.add("view3d", "3D View", self.view3d.host)

        self.views3d = ConsoleView3DManager(
            self.dock_layout,
            "3D View",
            self.view3d,
            self.view3d_dock,
            active_callback=self.set_active_view,
        )

        self.view3d_dock.activated.connect(
            lambda: self.views3d.activate(self.view3d_dock.windowTitle())
        )

        self.plot_widget = _build_console_plot_widget()
        self.plot = ConsolePlot(self.plot_widget)
        self.plot_dock = dock_layout.add("plot", "Plot", self.plot.host)
        self.plots = ConsolePlotManager(
            self.dock_layout,
            "Plot",
            self.plot,
            self.plot_dock,
            active_callback=self.set_active_view,
        )

        self.table = ConsoleTable()
        self.table_dock = dock_layout.add("table", "Table", self.table.host)
        self.tables = ConsoleTableManager(
            self.dock_layout, "Table", self.table, self.table_dock
        )
        for manager in (self.views3d, self.plots, self.tables):
            manager.status_message.connect(self.status_message)

        self.plots.set_table_manager(self.tables)

        self.plots.view_removed.connect(
            lambda _name, plot: plot.explore.stop_accumulations()
        )

        self.plot_dock.activated.connect(
            lambda: self.plots.activate(self.plot_dock.windowTitle())
        )
        self.table_dock.activated.connect(
            lambda: self.tables.activate(self.table_dock.windowTitle())
        )

        self.set_explore_visible(False)

        self._console_host = QtWidgets.QWidget()
        self._console_host.setStyleSheet("QTextEdit { border: none; }")
        self._console_layout = QtWidgets.QVBoxLayout(self._console_host)
        self._console_layout.setContentsMargins(0, 0, 0, 0)
        self._console_layout.setSpacing(0)

        self.script_panel = ScriptPanel(self._script_dir)
        self.script_panel.run_requested.connect(self.run_script_text)

        self.script_dock = dock_layout.add("script", "Script", self.script_panel)

        self.script_browser = ScriptBrowser(self.script_panel.scripts_dir)
        self.script_browser.confirm_delete = self.script_panel.confirm_delete
        self.script_browser.script_selected.connect(self._open_browser_script)
        self.script_browser.path_renamed.connect(self.script_panel.on_path_renamed)
        self.script_browser.path_deleted.connect(self.script_panel.on_path_deleted)
        self.script_panel.script_changed.connect(self.script_browser.select_path)
        self.script_browser.select_path(self.script_panel.current_script_path())

        self.variable_panel = VariablePanel()
        self.variables_dock = dock_layout.add(
            "variables", "Variables", self.variable_panel
        )

        self.files_dock = dock_layout.add("files", "Files", self.script_browser)

        self.builder = BuilderPanel(self)
        self.builder_dock = dock_layout.add("builder", "Builder", self.builder)

        self.console_dock = dock_layout.add("console", "Console", self._console_host)
        self._console_timer = QtCore.QTimer(self)
        self._console_timer.setSingleShot(True)
        self._console_timer.timeout.connect(self.ensure_console)
        self.console_dock.visibilityChanged.connect(
            lambda visible: self._console_timer.start(0) if visible else None
        )

    def _open_browser_script(self, path):
        if self.script_panel.load_script(path):
            self.script_dock.reveal()

    def active_view(self):
        if self._active_view == "view3d":
            return self.views3d.current
        return self.plots.current

    def active_explorer(self):
        return self.active_view().explore

    def workspace_view_items(self):
        items = []

        for name in self.plots.names():
            items.append(
                {
                    "kind": "plot",
                    "name": name,
                    "label": name,
                }
            )

        for name in self.views3d.names():
            items.append(
                {
                    "kind": "view3d",
                    "name": name,
                    "label": f"3D: {name}",
                }
            )

        return items

    def docks(self):
        return [
            self.script_dock,
            self.variables_dock,
            self.files_dock,
            self.builder_dock,
            self.console_dock,
            *self.plots.docks(),
            *self.views3d.docks(),
            *self.tables.docks(),
        ]

    def active_view_key(self):
        if self._active_view == "view3d":
            return ("view3d", self.views3d.current_name)

        return ("plot", self.plots.current_name)

    def set_active_workspace_view(self, kind, name, *, activate=True):
        key = str(kind).strip().lower()
        if key == "view3d":
            return self.views3d.get(name, activate=activate)
        if key == "plot":
            return self.plots.get(name, activate=activate)

        raise ValueError("Workspace view kind must be 'plot' or 'view3d'")

    def set_active_view(self, kind):
        if self._active_view == kind:
            return

        self._active_view = kind
        self.active_view_changed.emit()

    def ensure_console(self):
        if self._console is not None:
            return

        self._console = _RichJupyterConsole(
            self._namespace_factory(),
            script_dir=self._script_dir,
            parent=self._console_host,
        )
        self._console_layout.addWidget(self._console)

        shell = self._console.kernel_manager.kernel.shell
        self._variable_defaults = dict(shell.user_ns)
        shell.events.register("post_run_cell", self._refresh_variables)
        self._refresh_variables()

    def _refresh_variables(self, _result=None):
        if self._console is None:
            return

        shell = self._console.kernel_manager.kernel.shell
        self.variable_panel.set_namespace(shell.user_ns, self._variable_defaults)

    def shutdown_kernel(self):
        if self._console is not None:
            shell = self._console.kernel_manager.kernel.shell
            shell.events.unregister("post_run_cell", self._refresh_variables)
            self._console.shutdown_kernel()

    def stop_background_work(self):
        for plot in self.plots.views():
            plot.explore.stop_accumulations()

    def run_script_text(self, code):
        self.ensure_console()
        if self._console is None:
            return

        self._console.push_namespace(self._namespace_factory())
        self._console.execute(code)

    def set_explore_visible(self, visible):
        for view in (*self.plots.views(), *self.views3d.views()):
            view.param_widget.setVisible(visible and view.explore.has_controls())

    def apply_theme(self):
        self.plots.apply_theme()
        self.views3d.apply_theme()
        if self._console is not None:
            self._console.set_default_style(plot_colours()["console_theme"])


# https://github.com/pyqtgraph/pyqtgraph/blob/master/pyqtgraph/examples/crosshair.py
class ConsolePlotCrossHair(QtCore.QObject):
    def __init__(self, plot_widget, parent=None):
        super().__init__(parent)
        self.plot_widget = plot_widget
        self.plot_item = plot_widget.getPlotItem()
        self.view_box = self.plot_item.getViewBox()
        self._mouse_proxy = None
        self._visible = False

        self.v_line = pg.InfiniteLine(angle=90, movable=False)
        self.h_line = pg.InfiniteLine(angle=0, movable=False)
        self.label = pg.TextItem(anchor=(0, 1), fill=plot_colours()["legend_brush"])

        for item in (self.v_line, self.h_line, self.label):
            item.setZValue(10)
            item.hide()
            self.plot_item.addItem(item, ignoreBounds=True)

        self.apply_theme()

    def _ensure_items_added(self):
        for item in (self.v_line, self.h_line, self.label):
            if item.scene() is None:
                self.plot_item.addItem(item, ignoreBounds=True)

    def visible(self):
        return self._visible

    def set_visible(self, visible):
        visible = bool(visible)
        if self._visible == visible:
            return

        self._visible = visible
        if visible:
            self._ensure_items_added()
            self._mouse_proxy = pg.SignalProxy(
                self.plot_widget.scene().sigMouseMoved,
                rateLimit=60,
                slot=self._mouse_moved,
            )
            return

        if self._mouse_proxy is not None:
            self._mouse_proxy.disconnect()
            self._mouse_proxy = None
        self._hide_items()

    def _mouse_moved(self, ev):
        self._ensure_items_added()
        pos = ev[0]
        if not self.plot_item.sceneBoundingRect().contains(pos):
            self._hide_items()
            return

        point = self.view_box.mapSceneToView(pos)
        x = point.x()
        y = point.y()

        self.v_line.setPos(x)
        self.h_line.setPos(y)
        self.label.setText(f"x={x:.3f}\ny={y:.3f}")
        self.label.setPos(x, y)

        self.v_line.show()
        self.h_line.show()
        self.label.show()

    def _hide_items(self):
        for item in (self.v_line, self.h_line, self.label):
            item.hide()

    def apply_theme(self):
        colour = plot_colours()
        pen = pg.mkPen(colour["crosshair"], width=1)
        self.v_line.setPen(pen)
        self.h_line.setPen(pen)
        self.label.setColor(colour["legend_text"])
        self.label.fill = pg.mkBrush(colour["legend_brush"])


class ConsolePlotZoom(QtWidgets.QWidget):
    def __init__(self, plot_widget, parent=None):
        super().__init__(parent)
        self.plot_widget = plot_widget

        self.zoom_widget = pg.PlotWidget()
        self.zoom_widget.setBackground(plot_colours()["plot_background"])

        self.region = pg.LinearRegionItem()
        self.items = {}
        self.x_bounds = None
        self.updating = False

        self.zoom_widget.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
        self.zoom_widget.showGrid(
            x=True, y=True, alpha=plot_colours()["plot_grid_alpha"]
        )
        self.zoom_widget.setLabel("bottom", "x")
        self.zoom_widget.setLabel("left", "y")

        self.region.setZValue(10)
        self.plot_widget.addItem(self.region, ignoreBounds=True)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.zoom_widget, 2)
        layout.addWidget(self.plot_widget, 1)

        self.region.sigRegionChanged.connect(self.region_changed)
        self.zoom_widget.sigXRangeChanged.connect(self.zoom_range_changed)

    def _update_bounds(self, x):
        if x is None or not len(x):
            return

        x_min = float(x[0])
        x_max = float(x[-1])
        if x_max <= x_min or self.x_bounds == (x_min, x_max):
            return

        first = self.x_bounds is None
        self.x_bounds = (x_min, x_max)
        region_min, region_max = self.region.getRegion()

        self.region.setBounds((x_min, x_max))
        if first or region_max <= x_min or region_min >= x_max:
            self.region.setRegion((x_min, x_min + (x_max - x_min) * 0.1))
        else:
            self.region.setRegion((max(region_min, x_min), min(region_max, x_max)))

    def add_item(self, item):
        x, y = item.getData()
        clone_options = {
            "pen": item.opts.get("pen"),
            "symbol": item.opts.get("symbol"),
            "symbolSize": item.opts.get("symbolSize"),
            "symbolPen": item.opts.get("symbolPen"),
            "symbolBrush": item.opts.get("symbolBrush"),
        }
        clone = self.zoom_widget.plot(x, y, **clone_options)
        self.items[item] = clone

        self._update_bounds(x)
        item.sigPlotChanged.connect(lambda: self.item_changed(item))

    def clear(self):
        self.items.clear()
        self.x_bounds = None
        self.zoom_widget.clear()

    def auto_range(self):
        self.plot_widget.autoRange()
        self.zoom_widget.autoRange()

    def set_labels(self, *, bottom=None, left=None):
        if bottom is not None:
            self.zoom_widget.setLabel("bottom", bottom)
        if left is not None:
            self.zoom_widget.setLabel("left", left)

    def item_changed(self, item):
        clone = self.items.get(item)
        if clone is None:
            return

        x, y = item.getData()
        clone.setData(x, y)
        self._update_bounds(x)

    def region_changed(self):
        if self.updating:
            return

        self.updating = True
        try:
            self.zoom_widget.setXRange(*self.region.getRegion(), padding=0)
        finally:
            self.updating = False

    def zoom_range_changed(self, *_args):
        if self.updating:
            return

        self.updating = True
        try:
            self.region.setRegion(self.zoom_widget.getViewBox().viewRange()[0])
        finally:
            self.updating = False

    def apply_theme(self):
        colours = plot_colours()

        self.zoom_widget.setBackground(colours["plot_background"])
        self.zoom_widget.showGrid(x=True, y=True, alpha=colours["plot_grid_alpha"])
