import unittest
from importlib.util import find_spec
from unittest import mock

from speedway.i18n import Translator
from speedway.models import Heat, HeatEntry, IndividualMatch, Rider
from speedway.preview import MOST_ZOOM, PADDING, View, page_image, page_part, page_size
from speedway.race_card import create_race_card


class PageSizeTest(unittest.TestCase):
    def test_fits_any_window_in_the_shape_of_a4(self):
        for room in ((1600, 300), (300, 1600), (842, 595), (240, 180), (1, 1)):
            width, height = page_size(*room)
            with self.subTest(room=room):
                self.assertTrue(width <= room[0] and height <= room[1])
                self.assertTrue(width >= room[0] - 1 or height >= room[1] - 1)
                if min(room) > 1:
                    self.assertAlmostEqual(width / height, 297 / 210, delta=0.02)


class ZoomTest(unittest.TestCase):
    window = (800, 580)

    def test_the_point_under_the_cursor_stays(self):
        view = View.fitted(self.window).zoomed(self.window, 2, (400, 290))
        for cursor in ((400, 290), (250, 200), (610, 420)):
            closer = view.zoomed(self.window, 3, cursor)
            for axis, (start, length) in enumerate((("left", "width"), ("top", "height"))):
                along = (cursor[axis] - getattr(view, start)) / getattr(view, length)
                now = getattr(closer, start) + along * getattr(closer, length)
                self.assertAlmostEqual(now, cursor[axis], delta=1)

    def test_no_further_out_than_fitted_or_in_than_the_limit(self):
        fitted = View.fitted(self.window)
        view = fitted.zoomed(self.window, 5, (700, 100))
        for zoom in (1, 0.5, 0.01):
            self.assertEqual(view.zoomed(self.window, zoom, (20, 500)), fitted)
        self.assertEqual(fitted.zoomed(self.window, 99, (1, 1)).zoom, MOST_ZOOM)

    def test_the_page_cannot_leave_the_window(self):
        for window in ((800, 580), (240, 700), (1500, 200)):
            for cursor in ((0, 0), (window[0] - 1, window[1] - 1), (window[0] // 2, 5)):
                view = View.fitted(window)
                for zoom in (1.2, 2, 4, 8, 3, 1.1):
                    view = view.zoomed(window, zoom, cursor)
                    for room, start, length in (
                        (window[0], view.left, view.width), (window[1], view.top, view.height)
                    ):
                        if length <= room - 2 * PADDING:  # centred
                            self.assertAlmostEqual(start, (room - length) / 2, delta=1)
                        else:  # no empty space beyond the padding
                            self.assertLessEqual(start, PADDING)
                            self.assertGreaterEqual(start + length, room - PADDING)


@unittest.skipUnless(find_spec("pypdfium2"), "pypdfium2 is not installed")
class PageImageTest(unittest.TestCase):
    def setUp(self):
        match = IndividualMatch(entrants=[Rider(1, "First"), Rider(2, "Second")])
        heat = Heat(1, (HeatEntry("red", 1), HeatEntry("blue", 2)))
        self.pdf = create_race_card(match, (heat,), Translator())

    def test_any_size(self):
        for room in ((240, 180), (701, 700), (1600, 900)):
            size = page_size(*room)
            with self.subTest(room=room):
                image = page_image(self.pdf, size)
                self.assertEqual((image.mode, image.size), ("RGB", size))
                low, high = image.convert("L").getextrema()
                self.assertTrue(low < 200 and high == 255, "the page is blank")

    def test_a_part_is_that_part_of_the_whole_page(self):
        size = page_size(1400, 1000)
        whole = page_image(self.pdf, size)
        width, height = size
        for box in ((0, 0, 300, 200), (401, 333, 999, 777), (width - 250, height - 170, width, height)):
            with self.subTest(box=box):
                part = page_part(self.pdf, size, box)
                self.assertEqual(part.size, (box[2] - box[0], box[3] - box[1]))
                # PDFium smooths a few pixels differently along the cut.
                wanted, got = whole.crop(box).tobytes(), part.tobytes()
                self.assertLess(sum(abs(a - b) for a, b in zip(wanted, got)) / len(got), 3)


class MissingPackageTest(unittest.TestCase):
    def test_without_the_package(self):
        with mock.patch.dict("sys.modules", pypdfium2=None), self.assertRaises(ImportError):
            page_image(b"", (10, 10))


if __name__ == "__main__":
    unittest.main()
