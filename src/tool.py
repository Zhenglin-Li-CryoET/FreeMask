import numpy as np
from Qt.QtWidgets import (QComboBox, QDoubleSpinBox, QCheckBox, QLabel,
                          QFormLayout, QPushButton, QHBoxLayout, QLineEdit)
from chimerax.core.models import Surface
from chimerax.core.tools import ToolInstance
from chimerax.geometry import translation
from chimerax.map import Volume, volume_from_grid_data
from chimerax.map_data import ArrayGridData
from chimerax.mouse_modes import MouseMode
from chimerax.surface import sphere_geometry2
from chimerax.ui import MainToolWindow
from . import engine


class Brush(MouseMode):
    name = "FreeMask brush"

    def __init__(self, tool):
        super().__init__(tool.session)
        self.tool = tool
        self.active = False

    def mouse_down(self, event):
        super().mouse_down(event)
        t = self.tool
        self.active = t.ready()
        if self.active and t.action.currentIndex():
            t.snapshot()
            t.move(t.center)

    def mouse_drag(self, event):
        t = self.tool
        if not self.active or not t.ready():
            return
        dx, dy = self.mouse_motion(event)
        view = self.session.main_view
        pos = t.source.scene_position
        scale = view.pixel_size(pos * t.center)
        motion = (0, 0, dy) if event.shift_down() else (dx, -dy, 0)
        vector = view.camera.position.transform_vector(np.multiply(scale, motion))
        t.move(t.center + pos.inverse().transform_vector(vector))

    def mouse_up(self, event):
        super().mouse_up(event)
        self.active = False


class Cursor(Surface):
    SESSION_SAVE = False


class FreeMask(ToolInstance):
    SESSION_SAVE = False

    def __init__(self, session, name):
        super().__init__(session, name)
        self.source = self.preview = self.cursor = self.result = None
        self.history = []
        self.previous = {}
        self.brush = Brush(self)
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

        self.maps = QComboBox()
        form.addRow("参考 Map", self.maps)
        row(("刷新列表", self.refresh), ("载入", self.load))
        self.enabled = QCheckBox("启用右键拖动 · Shift + 右键调深度")
        self.enabled.toggled.connect(self.bind)
        form.addRow(self.enabled)
        self.action = QComboBox()
        self.action.addItems(["定位", "绘制", "擦除", "拉伸表面"])
        form.addRow("球形笔刷", self.action)
        self.radius = number("半径 (Å)", 0.01, 100000, 10)
        self.radius.valueChanged.connect(self.show_cursor)
        row(("球回中心", self.recenter), ("盖章", self.stamp), ("撤销", self.undo))
        self.mode = QComboBox()
        self.mode.addItems(["整个绘制区", "保留密度 ≥ 阈值", "排除密度 ≥ 阈值"])
        form.addRow("生成方式", self.mode)
        self.level = QLineEdit("0")
        form.addRow("密度阈值", self.level)
        row(("生成可编辑表面", self.derive), ("返回绘制区", self.back))
        self.mesh = QCheckBox("显示三角网格")
        self.mesh.toggled.connect(self.style)
        form.addRow(self.mesh)
        self.sigma = number("平滑 σ (px)", 0, 30, 1)
        self.extend = number("Extend (px)", -1000, 1000, 0)
        self.soft = number("Soft edge (px)", 0, 1000, 3)
        self.strict = QCheckBox("严格限制在绘制区和密度条件内")
        form.addRow(self.strict)
        row(("生成独立 Mask", self.output), ("保存上次结果", self.save_result))
        self.status = QLabel("请载入参考 Map")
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

    def bind(self, active):
        mm = self.session.ui.mouse_modes
        for mods in ((), ("shift",)):
            current = mm.mode("right", list(mods), exact=True)
            if active:
                self.previous[mods] = current
                mm.bind_mouse_mode("right", list(mods), self.brush)
            elif current is self.brush:
                mm.bind_mouse_mode("right", list(mods), self.previous.get(mods))
        self.show_cursor()

    def ready(self):
        if any(m is None or m.deleted for m in (self.source, self.preview, self.cursor)):
            self.status.setText("请先载入 Map，或重新载入已关闭的模型")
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
            self.status.setText("请打开 Map 并刷新列表")
            return
        source = self.sources[i]
        if not np.allclose(source.data.cell_angles, 90):
            self.status.setText("当前只支持正交网格")
            return
        if self.source is not None:
            from Qt.QtWidgets import QMessageBox
            if QMessageBox.question(self.tool_window.ui_area, "FreeMask",
                                    "重新载入将清空当前绘制和编辑，继续？") != QMessageBox.StandardButton.Yes:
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

    def style(self, *_):
        if self.preview is not None and not self.preview.deleted:
            self.preview.set_display_style("mesh" if self.mesh.isChecked() else "surface")

    def changed(self):
        self.preview.position = self.source.scene_position
        self.preview.data.values_changed()
        stage = "绘制范围" if self.region is None else "编辑表面"
        self.status.setText(f"#{self.source.id_string} · {stage} · 可撤销 {len(self.history)} 步")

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
            self.status.setText("请输入有限的密度阈值")
            return
        rule = (("all", "inside", "outside")[self.mode.currentIndex()], level)
        selected = self.selection(rule)
        if not selected.any():
            self.status.setText("选区为空，请检查范围和阈值")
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
            self.status.setText("请先生成可编辑表面")
            return
        if self.rule[0] != ("all", "inside", "outside")[self.mode.currentIndex()] or (
                self.rule[0] != "all" and self.level.text() != self.used_level):
            self.status.setText("条件已变，请重新生成可编辑表面或还原条件")
            return
        limit = self.selection(self.rule) if self.strict.isChecked() else None
        try:
            result = engine.finish(self.field, self.sigma.value(), self.extend.value(),
                                   self.soft.value(), limit)
        except ValueError as error:
            self.status.setText(str(error))
            return
        v = self.result = self.volume(result, "FreeMask")
        self.status.setText(f"已生成 #{v.id_string} · save ~/mask.mrc models #{v.id_string}")

    def save_result(self):
        if self.result is None or self.result.deleted:
            self.status.setText("请先生成独立 Mask")
            return
        from Qt.QtWidgets import QFileDialog
        from chimerax.core.commands import run, StringArg
        path, _ = QFileDialog.getSaveFileName(self.tool_window.ui_area,
                                               "保存 Mask", "mask.mrc", "MRC (*.mrc)")
        if path:
            if not path.lower().endswith(".mrc"):
                self.status.setText("请使用 .mrc 扩展名")
                return
            run(self.session, f"save {StringArg.unparse(path)} models #{self.result.id_string}")
            self.status.setText(f"已保存 #{self.result.id_string} · {path}")
