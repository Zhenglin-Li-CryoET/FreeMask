import unittest
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import engine


class MaskTests(unittest.TestCase):
    def setUp(self):
        self.a = np.zeros((13, 17, 25), np.float32)

    def test_stroke_and_erase(self):
        engine.stroke(self.a, (-5, 8, 6), (20, 8, 6), 3, (1, 2, 3), True)
        self.assertTrue(self.a[6, 8, :21].all())
        self.assertEqual(self.a[7, 8, 6], 1)
        self.assertEqual(self.a[6, 10, 6], 0)
        engine.stroke(self.a, (5, 8, 6), (5, 8, 6), 1, (1, 2, 3), False)
        self.assertEqual(self.a[6, 8, 5], 0)
        self.assertEqual(self.a[6, 8, 7], 1)
        self.assertFalse(self.a[:, :, -1].any())

    def test_selection(self):
        d = np.array([0, 1, 2, np.nan, 0])
        r = np.array([1, 1, 0, 1, 0])
        np.testing.assert_array_equal(engine.select(r, d, 1, "inside"), [0, 1, 0, 0, 0])
        np.testing.assert_array_equal(engine.select(r, d, 1, "outside"), [1, 0, 0, 0, 0])

    def test_pull(self):
        self.a[:, :, :10] = 1
        engine.pull(self.a, (11, 8, 6), (2, 0, 0), 8, (1, 1, 1))
        self.assertEqual(self.a[6, 8, 11], 1)
        self.assertEqual(self.a[6, 0, 11], 0)
        self.assertEqual(engine.finish(self.a, 0, 0, 0)[6, 8, 11], 1)

    def test_edge(self):
        self.a[6, 8, 10] = 1
        out = engine.finish(self.a, 0, 2, 4)
        np.testing.assert_allclose(out[6, 8, [10, 12, 14, 16]], [1, 1, .5, 0])
        self.assertEqual(out.dtype, np.float32)

    def test_smooth_and_shrink(self):
        self.a[2:11, 3:14, 4:21] = 1
        self.a[0, 0, 0] = 1
        for params in [(1, 0, 0), (0, -1, 0)]:
            out = engine.finish(self.a, *params)
            self.assertFalse(out[0, 0, 0])
            self.assertFalse(out[2, 3, 4])
            self.assertTrue(out[6, 8, 12])

    def test_exclusion(self):
        self.a[2:11, 3:14, 4:21] = 1
        density = np.zeros_like(self.a)
        density[:, :, 12:] = 5
        limit = engine.select(self.a, density, 1, "outside")
        mask = engine.finish(limit, 1, 2, 3, limit)
        self.assertTrue(mask.any())
        self.assertFalse(mask[~limit].any())

    def test_empty(self):
        with self.assertRaises(ValueError):
            engine.finish(self.a, 0, 2, 3)


if __name__ == "__main__":
    unittest.main()
