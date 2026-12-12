"""Exercise the Qt panel against lightweight ChimeraX model doubles."""
import importlib
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PyQt6 import QtCore, QtWidgets
    from PyQt6.QtTest import QTest
except ImportError:
    raise unittest.SkipTest("PyQt6 required for panel tests")


class Tool:
    def __init__(self, session, name):
        self.session = session

    def delete(self):
        pass


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        package = ModuleType("preview_test")
        package.__path__ = [str(Path(__file__).resolve().parents[1] / "src")]
        self.save = Mock()
        modules = {
            "preview_test": package,
            "Qt": NS(QtCore=QtCore, QtWidgets=QtWidgets),
            "Qt.QtCore": QtCore, "Qt.QtWidgets": QtWidgets,
            "chimerax.core.models": NS(Surface=object),
            "chimerax.core.tools": NS(ToolInstance=Tool),
            "chimerax.geometry": NS(translation=Mock()),
            "chimerax.map": NS(Volume=object, volume_from_grid_data=Mock()),
            "chimerax.map.volume": NS(save_map=self.save),
            "chimerax.map_data": NS(ArrayGridData=Mock()),
            "chimerax.surface": NS(sphere_geometry2=Mock()),
            "chimerax.ui": NS(MainToolWindow=lambda t: NS(
                ui_area=QtWidgets.QWidget(), manage=Mock())),
        }
        self.modules = patch.dict(sys.modules, modules)
        self.modules.start()
        self.addCleanup(self.modules.stop)
        module = importlib.import_module("preview_test.tool")
        session = NS(models=NS(list=lambda **kw: [], close=Mock()))
        t = self.t = module.FreeMask(session, "FreeMask")
        self.addCleanup(t.delete)
        t.source = NS(deleted=False, id_string="1", scene_position=None,
                      data=NS(step=(1, 1, 1)))
        t.preview = Mock(deleted=False)
        t.cursor = NS(deleted=False)
        t.region = t.rule = None
        t.field = np.zeros((32, 32, 32), np.float32)
        t.buffer = np.zeros_like(t.field)
        t.field[10:22, 10:22, 10:22] = 1

    def test_live_controls_and_save(self):
        t = self.t
        t.sigma.setValue(0)
        t.soft.setValue(0)
        for _ in range(100):
            if t.displayed_revision == t.revision:
                break
            QTest.qWait(10)
        np.testing.assert_array_equal(t.preview.data.array, t.field)
        t.extend.setValue(2)
        t.update_preview()
        t.extend.setValue(4)
        t.lowpass.setValue(8)
        with patch.object(QtWidgets, "QFileDialog") as dialog:
            dialog.return_value.exec.return_value = 1
            dialog.return_value.selectedFiles.return_value = ["/tmp/test mask.mrc"]
            t.save_result()
        self.save.assert_called_once_with(t.session, "/tmp/test mask.mrc", None,
                                          models=[t.preview], region="all",
                                          step=(1, 1, 1), mask_zone=False, value_type="float32")
        self.assertGreater(t.preview.data.array[7, 16, 16], 0.5)
        self.assertLess(t.preview.data.array[7, 16, 16], 1)
        self.assertEqual(t.field[7, 16, 16], 0)
        self.assertEqual(t.displayed_revision, t.revision)

    def test_cancel_and_empty(self):
        t = self.t
        with patch.object(QtWidgets, "QFileDialog") as dialog:
            dialog.return_value.exec.return_value = 0
            t.save_result()
            self.assertTrue(t.field.any())
            dialog.return_value.exec.return_value = 1
            dialog.return_value.selectedFiles.return_value = ["mask.mrc"]
            t.field.fill(0)
            t.changed()
            t.save_result()
        self.save.assert_not_called()
        self.assertFalse(t.preview.data.array.any())
