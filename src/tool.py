import numpy as np
from Qt.QtWidgets import (QComboBox, QDoubleSpinBox, QCheckBox, QLabel,
                          QFormLayout, QPushButton, QHBoxLayout, QLineEdit)
from chimerax.core.models import Surface
from chimerax.core.tools import ToolInstance
from chimerax.geometry import translation
from chimerax.map import Volume, volume_from_grid_data
from chimerax.map_data import ArrayGridData
from .drag import BrushDrag
from chimerax.surface import sphere_geometry2
from chimerax.ui import MainToolWindow
from . import engine


class Cursor(Surface):
    SESSION_SAVE = False


class FreeMask(ToolInstance):
    SESSION_SAVE = False

    def __init__(self, session, name):
        super().__init__(session, name)
        self.source = self.preview = self.cursor = self.result = None
        self.history = []
        self.brush = BrushDrag(self)
        self.geometry = sphere_geometry2(1280)
        self.tool_window = MainToolWindow(self)
        form = QFormLayout(self.tool_window.ui_area)

        def row(*pairs):
            layout = QHBoxLayout()
            for title, callback in pairs:
                button = QPushButton(title)
                button.clicked.connect(lambda checked=False, fn=callback: fn())
                layout.addWidget(button)
            form.addRow(layout)

        def number(title, low, high, default):
            widget = QDoubleSpinBox()
            widget.setRange(low, high)
            widget.setValue(default)
            widget.setSingleStep(0.5)
            form.addRow(title, widget)
            return widget

        def section(title):
            label = QLabel(f"<b>{title}</b>")
            label.setContentsMargins(0, 8, 0, 0)
            form.addRow(label)

        section("1   Reference map")
        self.maps = QComboBox()
        form.addRow("Map", self.maps)
        row(("Refresh", self.refresh), ("Load", self.load))
        section("2   Brush")
        self.coordinates = QLabel("Center: —")
        form.addRow(self.coordinates)
        self.enabled = QCheckBox("Right drag · Shift for depth")
        self.enabled.setEnabled(False)
        self.enabled.toggled.connect(self.bind)
        form.addRow(self.enabled)
        self.action = QComboBox()
        self.action.addItems(["Move", "Paint", "Erase", "Pull"])
        form.addRow("Mode", self.action)
        self.radius = number("Radius (Å)", 0.01, 100000, 10)
        self.radius.valueChanged.connect(self.show_cursor)
        row(("Center", self.recenter), ("Stamp", self.stamp), ("Undo", self.undo))
        section("3   Selection and surface")
        self.mode = QComboBox()
        self.mode.addItems(["Entire region", "Keep density ≥ threshold", "Exclude density ≥ threshold"])
        form.addRow("Selection", self.mode)
        self.level = QLineEdit("0")
        form.addRow("Threshold", self.level)
        row(("Build surface", self.derive), ("Back to region", self.back))
        self.mesh = QCheckBox("Show mesh")
        self.mesh.toggled.connect(self.style)
        form.addRow(self.mesh)
        section("4   Finish and export")
        self.sigma = number("Smooth σ (px)", 0, 30, 1)
        self.extend = number("Extend (px)", -1000, 1000, 0)
        self.soft = number("Soft edge (px)", 0, 1000, 3)
        self.strict = QCheckBox("Clip to original selection")
        form.addRow(self.strict)
        row(("Create mask", self.output), ("Save last mask", self.save_result))
        self.status = QLabel("Load a reference map to start.")
        self.status.setWordWrap(True)
        form.addRow(self.status)
        self.refresh()
        self.tool_window.manage(placement="side")

    def refresh(self):
        self.maps.clear()
        self.sources = [v for v in self.session.models.list(type=Volume)
                        if v is not self.preview]
        for v in self.sources:
            self.maps.addItem(f"#{v.id_string}  {v.name}")

    def toolbar_action(self, name):
        if name == "Panel":
            return
        if name == "Load":
            self.load()
            return
        if name == "Save":
            self.save_result()
            return
        if not self.ready():
            return
        index = self.action.findText(name)
        if index >= 0:
            self.action.setCurrentIndex(index)
            self.enabled.setChecked(True)
            self.show_cursor()
        else:
            commands = {"Center": self.recenter, "Stamp": self.stamp,
                        "Undo": self.undo, "Build": self.derive,
                        "Mesh": self.mesh.toggle, "Create": self.output}
            commands[name]()

    def bind(self, active):
        window = self.session.ui.mouse_modes.graphics_window if active else None
        if active and (not self.ready() or window is None):
            self.enabled.setChecked(False)
            return
        self.brush.attach(window)
        self.show_cursor()

    def ready(self):
        if any(m is None or m.deleted for m in (self.source, self.preview, self.cursor)):
            self.status.setText("Load a map first or reload after closing a model.")
            return False
        return True

    def cleanup(self):
        self.enabled.setChecked(False)
        models = [m for m in (self.preview, self.cursor) if m is not None and not m.deleted]
        if models:
            self.session.models.close(models)
        self.preview = self.cursor = self.source = None
        self.history.clear()

    def delete(self):
        self.cleanup()
        super().delete()

    def volume(self, array, name):
        d = self.source.data
        grid = ArrayGridData(array, d.origin, d.step, d.cell_angles, d.rotation, name=name)
        v = volume_from_grid_data(grid, self.session, style="surface", show_dialog=False)
        v.position = self.source.scene_position
        v.set_parameters(surface_levels=[0.5], surface_colors=[(0.1, 0.85, 0.68, 0.65)])
        v.new_region(ijk_step=(1, 1, 1), adjust_step=False)
        return v

    def load(self):
        i = self.maps.currentIndex()
        if i < 0 or self.sources[i].deleted:
            self.status.setText("Open a map and click Refresh.")
            return
        source = self.sources[i]
        if not np.allclose(source.data.cell_angles, 90):
            self.status.setText("Only orthogonal grids are supported.")
            return
        if self.source is not None:
            from Qt.QtWidgets import QMessageBox
            if QMessageBox.question(self.tool_window.ui_area, "FreeMask",
                                    "Discard current painting and edits and reload?") != QMessageBox.StandardButton.Yes:
                return
        self.cleanup()
        self.source = source
        self.result = None
        self.region = self.rule = None
        self.field = np.zeros(source.data.size[::-1], np.float32)
        self.preview = self.volume(self.field, "FreeMask preview")
        self.cursor = Cursor("FreeMask brush", self.session)
        self.cursor.color = (255, 168, 48, 90)
        self.cursor.pickable = False
        self.session.models.add([self.cursor])
        self.level.setText(str(source.minimum_surface_level or 0))
        self.action.setCurrentIndex(0)
        self.recenter()
        self.enabled.setEnabled(True)
        self.enabled.setChecked(True)
        self.style()
        self.changed()

    def recenter(self):
        if self.ready():
            d = self.source.data
            self.center = np.array(d.ijk_to_xyz((np.array(d.size) - 1) / 2))
            self.show_cursor()

    def show_cursor(self, *_):
        if self.cursor is None or self.cursor.deleted or self.source.deleted:
            return
        vertices, normals, triangles = self.geometry
        self.cursor.set_geometry(self.radius.value() * vertices, normals, triangles)
        self.cursor.display = self.enabled.isChecked()
        self.cursor.position = self.source.scene_position * translation(self.center)
        self.coordinates.setText("Center (Å): " + ", ".join(f"{v:.2f}" for v in self.center))

    def style(self, *_):
        if self.preview is not None and not self.preview.deleted:
            self.preview.set_display_style("mesh" if self.mesh.isChecked() else "surface")

    def changed(self):
        self.preview.position = self.source.scene_position
        self.preview.data.values_changed()
        stage = "Painting" if self.region is None else "Sculpting"
        self.status.setText(f"#{self.source.id_string} · {stage} · Undo steps: {len(self.history)}")

    def snapshot(self):
        self.history.append(self.field.copy())
        count = min(10, max(1, 256 * 1024**2 // self.field.nbytes))
        del self.history[:-count]

    def undo(self):
        if self.ready() and self.history:
            self.field[:] = self.history.pop()
            self.changed()

    def stamp(self):
        if self.ready():
            self.snapshot()
            self.move(self.center, 2 if self.action.currentIndex() == 2 else 1)

    def move(self, target, action=None):
        d = self.source.data
        radius = self.radius.value()
        start = np.array(d.xyz_to_ijk(self.center))
        end = np.array(d.xyz_to_ijk(target))
        if action is None:
            action = self.action.currentIndex()
        if action == 3:
            n = max(1, int(np.ceil(np.linalg.norm(target - self.center) / (radius * 0.25))))
            delta = (end - start) / n
            for i in range(1, n + 1):
                engine.pull(self.field, start + i * delta, delta, radius, d.step)
        elif action:
            engine.stroke(self.field, start, end, radius, d.step, action == 1)
        self.center = target
        self.show_cursor()
        if action:
            self.changed()

    def selection(self, rule):
        mode, threshold = rule
        density = None if mode == "all" else self.source.data.full_matrix()
        region = self.field if self.region is None else self.region
        return engine.select(region, density, threshold, mode)

    def derive(self):
        if not self.ready():
            return
        try:
            level = float(self.level.text())
            if not np.isfinite(level):
                raise ValueError
        except ValueError:
            self.status.setText("Enter a finite threshold.")
            return
        rule = (("all", "inside", "outside")[self.mode.currentIndex()], level)
        selected = self.selection(rule)
        if not selected.any():
            self.status.setText("Empty selection. Check the painted area and threshold.")
            return
        if self.region is None:
            self.region = self.field.copy()
        self.used_level = self.level.text()
        self.rule = rule
        self.field[:] = selected
        self.history.clear()
        self.changed()

    def back(self):
        if self.ready() and self.region is not None:
            self.field[:] = self.region
            self.region = self.rule = None
            self.history.clear()
            self.changed()

    def output(self):
        if not self.ready():
            return
        if self.rule is None:
            self.status.setText("Click Build surface first.")
            return
        if self.rule[0] != ("all", "inside", "outside")[self.mode.currentIndex()] or (
                self.rule[0] != "all" and self.level.text() != self.used_level):
            self.status.setText("Selection changed. Rebuild the surface or restore the previous settings.")
            return
        limit = self.selection(self.rule) if self.strict.isChecked() else None
        try:
            result = engine.finish(self.field, self.sigma.value(), self.extend.value(),
                                   self.soft.value(), limit)
        except ValueError as error:
            self.status.setText(str(error))
            return
        v = self.result = self.volume(result, "FreeMask")
        self.status.setText(f"Created #{v.id_string} · save ~/mask.mrc models #{v.id_string}")

    def save_result(self):
        if self.result is None or self.result.deleted:
            self.status.setText("Create a mask first.")
            return
        from Qt.QtWidgets import QFileDialog
        from chimerax.core.commands import run, StringArg
        path, _ = QFileDialog.getSaveFileName(self.tool_window.ui_area,
                                               "Save mask", "mask.mrc", "MRC (*.mrc)")
        if path:
            if not path.lower().endswith(".mrc"):
                self.status.setText("Use the .mrc extension.")
                return
            run(self.session, f"save {StringArg.unparse(path)} models #{self.result.id_string}")
            self.status.setText(f"Saved #{self.result.id_string} · {path}")
