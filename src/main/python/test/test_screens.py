import struct
import unittest
from unittest import mock

from PyQt5.QtGui import QImage, QColor

from protocol.extended_rgb import CORNE_V4, SOFLE_PRO_R2G
from protocol.keyboard_comm import Keyboard
from protocol.screens import ScreensCapabilities, ScreensSettings, ScreenHalf, ScreensError, ScreensUnreachable, layout, \
    changed_ranges, WIDGET_TEXT, WIDGET_SPACER
from test.test_keyboard import SimulatedDevice

# Heights the Sofle firmware reports for widgets 1-11 with its Pixellari fonts.
HEIGHTS = (52, 46, 30, 76, 24, 24, 88, 66, 58, 20, 12)


def caps_reply(local_half=0, connected=1, image=0):
    return struct.pack("<BBBBBBBBHHHBBBB", 0, 1, 12, 8, 4, 21, 4, 11, 135, 240, 151, 12, local_half, connected,
                       image) + bytes(HEIGHTS) + bytes((4, 6))


def caps():
    return ScreensCapabilities(caps_reply())


def default_settings():
    settings = ScreensSettings(caps())
    settings.splash_seconds = 7
    settings.accent = (129, 189, 255)
    settings.halves = [ScreenHalf(0, [1, 3, 4, 5, 6]), ScreenHalf(0, [7, 8, 9])]
    settings.layer_names = ["Layer 1", "Layer 2", "Layer 3", "Layer 4"]
    return settings


def request(operation, payload=b""):
    return bytes((0xFE, 0x0E, operation)) + payload


class TestScreensModel(unittest.TestCase):

    def test_capabilities(self):
        c = caps()
        self.assertTrue(c.valid())
        self.assertEqual(c.settings_size, 151)
        self.assertEqual(c.widget_heights[1], 52)
        self.assertEqual((c.top_margin, c.gap), (4, 6))
        self.assertEqual(c.dimensions(1), (240, 135))

    def test_settings_round_trip(self):
        settings = default_settings()
        settings.text = ["Hello", "", "naïve", "x" * 30]
        raw = settings.pack()
        self.assertEqual(len(raw), 151)
        self.assertEqual(raw[5:14], bytes((0, 1, 3, 4, 5, 6, 0, 0, 0)))
        parsed = ScreensSettings.unpack(caps(), raw)
        self.assertEqual(parsed.text, ["Hello", "", "na?ve", "x" * 20])
        self.assertEqual(parsed.halves, settings.halves)
        self.assertTrue(parsed.accent_follows_rgb)
        self.assertEqual(parsed.layer_names[3], "Layer 4")

    def test_pack_pads_short_lists(self):
        settings = default_settings()
        settings.text = ["only"]
        settings.layer_names = ["a", "b", "c", "d", "e"]
        raw = settings.pack()
        self.assertEqual(len(raw), 151)
        parsed = ScreensSettings.unpack(caps(), raw)
        self.assertEqual(parsed.text, ["only", "", "", ""])
        self.assertEqual(parsed.layer_names, ["a", "b", "c", "d"])

    def test_unknown_widget_ids_are_skipped(self):
        raw = bytearray(default_settings().pack())
        raw[6:9] = bytes((1, 99, 3))
        self.assertEqual(ScreensSettings.unpack(caps(), bytes(raw)).halves[0].widgets[:2], [1, 3])

    def test_default_layout_fits(self):
        placed, dropped = layout(caps(), default_settings(), 0)
        self.assertEqual([w for w, _, _ in placed], [1, 3, 4, 5, 6])
        self.assertEqual(placed[1][1], 4 + 52)
        self.assertEqual(dropped, [])

    def test_overflow_and_landscape(self):
        settings = default_settings()
        settings.halves[0].widgets = [4, 4, 4, 1]
        placed, dropped = layout(caps(), settings, 0)
        self.assertEqual([w for w, _, _ in placed], [4, 4, 4])
        self.assertEqual(dropped, [1])
        settings.halves[0].rotation = 1
        placed, dropped = layout(caps(), settings, 0)
        self.assertEqual(len(placed), 1)
        self.assertEqual(dropped, [4, 4, 1])

    def test_text_widget_height_follows_lines(self):
        settings = default_settings()
        settings.halves[0].widgets = [WIDGET_TEXT, WIDGET_SPACER]
        placed, _ = layout(caps(), settings, 0)
        self.assertEqual([w for w, _, _ in placed], [WIDGET_SPACER])
        settings.text = ["", "two"]
        placed, _ = layout(caps(), settings, 0)
        self.assertEqual(placed[0], (WIDGET_TEXT, 4, 2 * 20 + 6))

    def test_changed_ranges(self):
        old = bytes(60)
        self.assertEqual(list(changed_ranges(old, old)), [])
        new = bytearray(old)
        new[2] = 1
        new[10:40] = b"\x01" * 30
        self.assertEqual(list(changed_ranges(old, bytes(new))),
                         [(2, b"\x01"), (10, b"\x01" * 26), (36, b"\x01" * 4)])


class TestScreensProtocol(unittest.TestCase):

    @staticmethod
    def keyboard(dev, board=SOFLE_PRO_R2G):
        kb = Keyboard(dev, dev.sim_send)
        kb.extended_rgb_board = board
        return kb

    @staticmethod
    def expect_settings(dev, raw):
        for offset in range(0, len(raw), 26):
            chunk = raw[offset:offset + 26]
            dev.expect(request(0x21, struct.pack("<HB", offset, len(chunk))), bytes((0, len(chunk))) + chunk)

    def test_probe(self):
        dev = SimulatedDevice()
        dev.expect(request(0x20), caps_reply())
        self.expect_settings(dev, default_settings().pack())
        kb = self.keyboard(dev)
        kb.reload_screens()
        dev.finish()
        self.assertTrue(kb.screens)
        self.assertEqual(kb.screens_settings.halves[1].widgets, [7, 8, 9])

    def test_boards_without_screens_are_not_probed(self):
        dev = SimulatedDevice()
        kb = self.keyboard(dev, CORNE_V4)
        kb.reload_screens()
        dev.finish()
        self.assertFalse(kb.screens)

    def test_firmware_without_screens(self):
        dev = SimulatedDevice()
        dev.expect(request(0x20), b"\x02")
        kb = self.keyboard(dev)
        kb.reload_screens()
        dev.finish()
        self.assertFalse(kb.screens)

    @mock.patch("protocol.screens.Unlocker.unlock", return_value=True)
    def test_apply_sends_only_changes(self, _unlock):
        dev = SimulatedDevice()
        dev.expect(request(0x20), caps_reply())
        raw = default_settings().pack()
        self.expect_settings(dev, raw)
        kb = self.keyboard(dev)
        kb.reload_screens()

        settings = kb.screens_settings.copy()
        settings.halves[1].rotation = 2
        settings.text[0] = "Hi"
        dev.expect(request(0x22, struct.pack("<HB", 14, 1) + b"\x02"), b"\x00")
        dev.expect(request(0x22, struct.pack("<HB", 23, 2) + b"Hi"), b"\x00")
        kb.screens_apply(settings)
        kb.screens_apply(settings)
        dev.finish()
        self.assertEqual(kb.screens_settings.halves[1].rotation, 2)

    @mock.patch("protocol.screens.Unlocker.unlock", return_value=True)
    def test_partial_apply_keeps_acknowledged_writes(self, _unlock):
        dev = SimulatedDevice()
        dev.expect(request(0x20), caps_reply())
        self.expect_settings(dev, default_settings().pack())
        kb = self.keyboard(dev)
        kb.reload_screens()

        settings = kb.screens_settings.copy()
        settings.halves[1].rotation = 2
        settings.text[0] = "Hi"
        dev.expect(request(0x22, struct.pack("<HB", 14, 1) + b"\x02"), b"\x00")
        dev.expect(request(0x22, struct.pack("<HB", 23, 2) + b"Hi"), b"\x02")
        with self.assertRaises(ScreensError):
            kb.screens_apply(settings)
        dev.finish()
        self.assertEqual(kb.screens_settings.halves[1].rotation, 2)
        self.assertEqual(kb.screens_settings.text[0], "")

    @mock.patch("protocol.screens.time.sleep")
    @mock.patch("protocol.screens.Unlocker.unlock", return_value=True)
    def test_send_image_retries_busy_half(self, _unlock, _sleep):
        dev = SimulatedDevice()
        dev.expect(request(0x20), caps_reply())
        self.expect_settings(dev, default_settings().pack())
        kb = self.keyboard(dev)
        kb.reload_screens()

        pixels = bytes(range(2 * 13))
        dev.expect(request(0x25, struct.pack("<BHHHH", 1, 0, 0, 13, 1)), b"\x00")
        first = request(0x26, struct.pack("<BHB", 1, 0, 12) + pixels[:24])
        dev.expect(first, b"\x03")
        dev.expect(first, b"\x00")
        dev.expect(request(0x26, struct.pack("<BHB", 1, 12, 1) + pixels[24:]), b"\x00")
        progress = []
        self.assertTrue(kb.screens_send_image(1, 0, 0, 13, 1, pixels, lambda sent, total: progress.append(sent)))
        dev.finish()
        self.assertEqual(progress, [12, 13])

    @mock.patch("protocol.screens.time.sleep")
    def test_unreachable_half_raises(self, _sleep):
        dev = SimulatedDevice()
        for _ in range(3):
            dev.expect(request(0x20), b"\x03")
        kb = self.keyboard(dev)
        with self.assertRaises(ScreensUnreachable):
            kb.screens_request(0x20, retries=2)
        dev.finish()


def test_image_conversion(qtbot):
    from editor.screens_editor import image_to_rgb565
    image = QImage(10, 10, QImage.Format_RGB32)
    image.fill(QColor(255, 0, 0))
    x, y, w, h, pixels = image_to_rgb565(image, 135, 240)
    assert (x, y, w, h) == (0, 52, 135, 135)
    assert len(pixels) == 2 * 135 * 135
    assert pixels[:2] == b"\xf8\x00"


def test_editor_edits_widget_list(qtbot):
    from editor.screens_editor import ScreensEditor

    class FakeKeyboard:
        def __init__(self):
            self.screens_caps = caps()
            self.screens_settings = default_settings()
            self.applied = []

        def screens_apply(self, settings):
            self.applied.append(settings.pack())
            self.screens_settings = settings.copy()

    class FakeDevice:
        keyboard = FakeKeyboard()

    editor = ScreensEditor()
    editor.device = FakeDevice()
    editor.load(caps(), default_settings())
    right = editor.half_editors[1]
    assert right.widget_list.count() == 3

    right.widget_choice.setCurrentIndex(right.widget_choice.findData(WIDGET_TEXT))
    right.on_add()
    assert editor.settings.halves[1].widgets == [7, 8, 9, WIDGET_TEXT]
    assert right.widget_list.currentRow() == 3

    right.on_move(-1)
    assert editor.settings.halves[1].widgets == [7, 8, WIDGET_TEXT, 9]
    right.widget_list.setCurrentRow(0)
    right.on_remove()
    assert editor.settings.halves[1].widgets == [8, WIDGET_TEXT, 9]

    editor.text_edits[0].setText("Hello")
    editor.text_edits[0].textEdited.emit("Hello")
    assert editor.settings.text[0] == "Hello"
    assert len(FakeDevice.keyboard.applied) == 4


class TestScreensLayoutFile(unittest.TestCase):

    @mock.patch("protocol.screens.Unlocker.unlock", return_value=True)
    def test_snapshot_and_restore(self, _unlock):
        dev = SimulatedDevice()
        dev.expect(request(0x20), caps_reply())
        raw = default_settings().pack()
        TestScreensProtocol.expect_settings(dev, raw)
        kb = TestScreensProtocol.keyboard(dev)
        kb.reload_screens()
        snapshot = kb.screens_snapshot()
        self.assertEqual(snapshot, {"version": 1, "settings": raw.hex()})

        wanted = default_settings()
        wanted.splash_seconds = 0
        dev.expect(request(0x22, struct.pack("<HB", 0, 1) + bytes((0,))), b"\x00")
        dev.expect(request(0x23), b"\x00")
        self.assertTrue(kb.screens_restore({"version": 1, "settings": wanted.pack().hex()}))
        self.assertFalse(kb.screens_restore({"version": 1, "settings": "00"}))
        dev.finish()
        self.assertEqual(kb.screens_settings.splash_seconds, 0)
