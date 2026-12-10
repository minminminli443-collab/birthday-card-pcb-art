import importlib.util
import unittest

import numpy as np

spec = importlib.util.find_spec("build_pcb_provided")
try:
    import build_pcb_provided as pcb
except ModuleNotFoundError:
    pcb = None


class ProvidedLineartTests(unittest.TestCase):
    def test_module_exists(self):
        self.assertIsNotNone(pcb)

    @unittest.skipIf(pcb is None or not pcb.REFS.exists(), "需要自备线稿素材")
    def test_loaded_lineart_is_binary(self):
        ink = pcb.load_lineart("back_cat")
        self.assertTrue(set(np.unique(ink)).issubset({0, 255}))
        self.assertGreater(np.count_nonzero(ink) / ink.size, 0.02)
        self.assertLess(np.count_nonzero(ink) / ink.size, 0.30)

    @unittest.skipIf(pcb is None or not pcb.REFS.exists(), "需要自备线稿素材")
    def test_cached_lineart_keeps_black_lines_on_white_background(self):
        ink = pcb.load_lineart("left_3")
        self.assertLess(np.count_nonzero(ink) / ink.size, 0.30)
        cached = pcb.cv2.imread(str(pcb.CLEAN / "left_3.png"), pcb.cv2.IMREAD_GRAYSCALE)
        self.assertEqual(int(cached[0, 0]), 255)

    @unittest.skipIf(pcb is None or not pcb.REFS.exists(), "需要自备线稿素材")
    def test_placed_lineart_stays_inside_box(self):
        path = pcb.place_lineart("left_1", (2, 5, 36, 60), 0.20, "left", 3, 0.06)
        self.assertIn("contours", path)
        self.assertTrue(path["contours"])
        for contour in path["contours"]:
            for x, y in contour["points"]:
                self.assertGreaterEqual(x, 1.99)
                self.assertLessEqual(x, 38.01)
                self.assertGreaterEqual(y, 4.99)
                self.assertLessEqual(y, 65.01)

    @unittest.skipIf(pcb is None or not pcb.REFS.exists(), "需要自备线稿素材")
    def test_board_has_two_front_characters_and_one_back_character(self):
        front, back = pcb.make_board("fine")
        front_groups = {item["group"] for item in front}
        back_groups = {item["group"] for item in back}
        self.assertTrue({"left", "right"}.issubset(front_groups))
        self.assertTrue(any(group.startswith("back") for group in back_groups))
        self.assertFalse(any("name" in group.lower() for group in front_groups | back_groups))


if __name__ == "__main__":
    unittest.main()
