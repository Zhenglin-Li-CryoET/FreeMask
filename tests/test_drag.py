import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch, Mock

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6 import QtCore
    from PyQt6.QtCore import Qt, QPoint
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QWidget
except ImportError:
    raise unittest.SkipTest("PyQt6 required for Qt gesture tests")

spec = importlib.util.spec_from_file_location("drag", Path(__file__).resolve().parents[1] / "src/drag.py")
drag = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"Qt": NS(QtCore=QtCore), "Qt.QtCore": QtCore}):
    spec.loader.exec_module(drag)


class Frame:
    def __mul__(self, point):
        return point

    def inverse(self):
        return self

    def transform_vector(self, vector):
        return np.array(vector)


class GestureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.widget = QWidget()
        self.widget.show()
        self.app.processEvents()
        view = NS(camera=NS(position=Frame()), pixel_size=lambda p: 2)
        self.tool = NS(session=NS(main_view=view), ready=lambda: True,
                       source=NS(scene_position=Frame()), snapshot=Mock(),
                       action=NS(currentIndex=lambda: 0), center=np.zeros(3),
                       move=lambda p, mode: setattr(self.tool, "center", p))
        self.brush = drag.BrushDrag(self.tool)
        self.brush.attach(self.widget)

    def tearDown(self):
        self.brush.attach(None)
        self.widget.close()

    def gesture(self, mods=Qt.KeyboardModifier.NoModifier, button=Qt.MouseButton.RightButton):
        QTest.mousePress(self.widget, button, mods, QPoint(10, 10))
        QTest.mouseMove(self.widget, QPoint(14, 13))
        QTest.mouseRelease(self.widget, button, mods, QPoint(14, 13))

    def test_drag(self):
        self.gesture()
        np.testing.assert_equal(self.tool.center, [8, -6, 0])
        self.tool.snapshot.assert_not_called()

    def test_depth(self):
        self.gesture(Qt.KeyboardModifier.ShiftModifier)
        np.testing.assert_equal(self.tool.center, [0, 0, 6])

    def test_paint_and_detach(self):
        self.tool.action.currentIndex = lambda: 1
        self.gesture(button=Qt.MouseButton.LeftButton)
        self.gesture()
        self.brush.attach(None)
        self.gesture()
        self.tool.snapshot.assert_called_once()
        np.testing.assert_equal(self.tool.center, [8, -6, 0])
