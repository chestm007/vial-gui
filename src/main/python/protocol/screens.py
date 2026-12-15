# SPDX-License-Identifier: GPL-2.0-or-later
"""Configurable LCD screens on layerled firmware.

See users/layerled/SCREENS_PROTOCOL.md in vial-qmk.  The settings block is
exchanged byte for byte; its field sizes come from the capabilities reply.
"""
import struct
import time

from protocol.constants import CMD_VIA_VIAL_PREFIX, CMD_VIAL_CUSTOM, SCREENS_CAPABILITIES, SCREENS_GET_SETTINGS, \
    SCREENS_SET_SETTINGS, SCREENS_SAVE, SCREENS_RESET, SCREENS_IMAGE_BEGIN, SCREENS_IMAGE_DATA, SCREENS_IMAGE_CLEAR
from unlocker import Unlocker

SCREENS_PROTOCOL_VERSION = 1
SETTINGS_CHUNK = 26

STATUS_OK = 0
STATUS_LOCKED = 1
STATUS_INVALID = 2
STATUS_UNREACHABLE = 3

FLAG_ACCENT_FOLLOWS_RGB = 1 << 0

HALF_LEFT = 0
HALF_RIGHT = 1
HALF_NAMES = ("Left", "Right")

ROTATIONS = (0, 90, 180, 270)
MAX_SPLASH_SECONDS = 30

WIDGET_NONE = 0
WIDGET_TEXT = 10
WIDGET_SPACER = 11
# Indexed by firmware widget ID.
WIDGET_NAMES = (
    None,
    "Layer numbers",
    "Layer name",
    "Words per minute",
    "WPM chart",
    "Lock indicators",
    "Host OS",
    "RGB effect",
    "RGB colour bars",
    "LCD brightness",
    "Custom text",
    "Spacer",
)


class ScreensError(Exception):
    pass


class ScreensUnreachable(ScreensError):
    """The other half is disconnected or busy."""


class ScreensCapabilities:

    def __init__(self, data):
        (self.version, self.widget_count, self.slot_count, self.text_lines, self.text_length,
         self.layer_names, self.layer_name_length, self.panel_width, self.panel_height, self.settings_size,
         self.pixels_per_packet, self.local_half, other_connected, image_active) = \
            struct.unpack_from("<BBBBBBBHHHBBBB", data, 1)
        self.other_half_connected = bool(other_connected)
        self.image_active = bool(image_active)
        heights = data[18:18 + self.widget_count - 1]
        # Index 0 is the empty slot; the text widget's entry is per line.
        self.widget_heights = (0,) + tuple(heights)
        self.top_margin = data[18 + self.widget_count - 1]
        self.gap = data[18 + self.widget_count]

    @property
    def expected_settings_size(self):
        return 5 + 2 * (1 + self.slot_count) + self.text_lines * self.text_length + \
            self.layer_names * self.layer_name_length

    def valid(self):
        return (self.version == SCREENS_PROTOCOL_VERSION and self.widget_count > 1 and self.slot_count > 0
                and self.panel_width > 0 and self.panel_height > 0 and self.pixels_per_packet > 0
                and self.settings_size == self.expected_settings_size)

    def dimensions(self, rotation_index):
        """Width and height of a screen in the given rotation (0-3)."""
        if rotation_index & 1:
            return self.panel_height, self.panel_width
        return self.panel_width, self.panel_height


def _decode_text(raw):
    return raw.split(b"\x00", 1)[0].decode("ascii", errors="replace")


def _encode_text(value, size):
    encoded = value.encode("ascii", errors="replace")[:size - 1]
    return encoded + b"\x00" * (size - len(encoded))


class ScreenHalf:

    def __init__(self, rotation=0, widgets=()):
        self.rotation = rotation
        self.widgets = list(widgets)

    def __eq__(self, other):
        return isinstance(other, ScreenHalf) and (self.rotation, self.widgets) == (other.rotation, other.widgets)


class ScreensSettings:

    def __init__(self, caps):
        self.caps = caps
        self.splash_seconds = 0
        self.accent_follows_rgb = True
        self.accent = (0, 0, 255)
        self.halves = [ScreenHalf(), ScreenHalf()]
        self.text = [""] * caps.text_lines
        self.layer_names = [""] * caps.layer_names
        # Bytes we do not model, such as unknown flag bits, are kept as read.
        self._flags = 0

    @classmethod
    def unpack(cls, caps, data):
        if len(data) != caps.settings_size:
            raise ScreensError("settings block is {} bytes, expected {}".format(len(data), caps.settings_size))
        settings = cls(caps)
        settings.splash_seconds = data[0]
        settings._flags = data[1]
        settings.accent_follows_rgb = bool(data[1] & FLAG_ACCENT_FOLLOWS_RGB)
        settings.accent = tuple(data[2:5])
        offset = 5
        for half in range(2):
            rotation = data[offset] & 3
            slots = data[offset + 1:offset + 1 + caps.slot_count]
            widgets = [w for w in slots if WIDGET_NONE < w < caps.widget_count]
            settings.halves[half] = ScreenHalf(rotation, widgets)
            offset += 1 + caps.slot_count
        settings.text = []
        for _ in range(caps.text_lines):
            settings.text.append(_decode_text(data[offset:offset + caps.text_length]))
            offset += caps.text_length
        settings.layer_names = []
        for _ in range(caps.layer_names):
            settings.layer_names.append(_decode_text(data[offset:offset + caps.layer_name_length]))
            offset += caps.layer_name_length
        return settings

    def pack(self):
        caps = self.caps
        flags = self._flags & ~FLAG_ACCENT_FOLLOWS_RGB
        if self.accent_follows_rgb:
            flags |= FLAG_ACCENT_FOLLOWS_RGB
        out = bytes((min(max(self.splash_seconds, 0), MAX_SPLASH_SECONDS), flags)) + bytes(self.accent)
        for half in self.halves:
            widgets = list(half.widgets)[:caps.slot_count]
            widgets += [WIDGET_NONE] * (caps.slot_count - len(widgets))
            out += bytes((half.rotation & 3,)) + bytes(widgets)
        text = (list(self.text) + [""] * caps.text_lines)[:caps.text_lines]
        for line in text:
            out += _encode_text(line, caps.text_length)
        names = (list(self.layer_names) + [""] * caps.layer_names)[:caps.layer_names]
        for name in names:
            out += _encode_text(name, caps.layer_name_length)
        return out

    def copy(self):
        return ScreensSettings.unpack(self.caps, self.pack())


def text_line_count(settings):
    count = 0
    for index, line in enumerate(settings.text):
        if line:
            count = index + 1
    return count


def widget_height(caps, settings, widget):
    if widget == WIDGET_TEXT:
        lines = text_line_count(settings)
        return lines * caps.widget_heights[widget] + caps.gap if lines else 0
    return caps.widget_heights[widget]


def layout(caps, settings, half):
    """Mirror of the firmware's stacking: returns (placed, dropped) lists of
    (widget, top, height) and widget IDs."""
    screen = settings.halves[half]
    _, screen_height = caps.dimensions(screen.rotation)
    y = caps.top_margin
    placed = []
    dropped = []
    for index, widget in enumerate(screen.widgets):
        if not WIDGET_NONE < widget < caps.widget_count:
            continue
        height = widget_height(caps, settings, widget)
        if height == 0:
            continue
        # The trailing gap may fall off the bottom of the screen.
        needed = height if widget == WIDGET_SPACER else height - caps.gap
        if y + needed > screen_height:
            dropped = [w for w in screen.widgets[index:] if WIDGET_NONE < w < caps.widget_count]
            break
        placed.append((widget, y, height))
        y += height
    return placed, dropped


def changed_ranges(old, new, chunk=SETTINGS_CHUNK):
    """Yields (offset, bytes) runs, at most chunk long, where new differs from old."""
    index = 0
    while index < len(new):
        if old is not None and index < len(old) and old[index] == new[index]:
            index += 1
            continue
        start = index
        while index < len(new) and index - start < chunk and \
                (old is None or index >= len(old) or old[index] != new[index]):
            index += 1
        yield start, new[start:index]


class ProtocolScreens:
    """Mixed into protocol.keyboard_comm.Keyboard."""

    screens = False
    screens_caps = None
    screens_settings = None
    _screens_raw = None

    def screens_request(self, operation, payload=b"", retries=0):
        message = bytes((CMD_VIA_VIAL_PREFIX, CMD_VIAL_CUSTOM, operation)) + bytes(payload)
        while True:
            data = self.usb_send(self.dev, message, retries=20)
            status = data[0]
            if status == STATUS_UNREACHABLE and retries > 0:
                retries -= 1
                time.sleep(0.01)
                continue
            if status == STATUS_UNREACHABLE:
                raise ScreensUnreachable("the other half did not respond")
            if status == STATUS_LOCKED:
                raise ScreensError("the keyboard is locked")
            if status != STATUS_OK:
                raise ScreensError("screens request 0x{:02X} rejected".format(operation))
            return data

    def reload_screens(self):
        # Probe only boards known to run layerled firmware with screens; see
        # protocol.extended_rgb.
        self.screens = False
        board = getattr(self, "extended_rgb_board", None)
        if board is None or not board.screens:
            return
        try:
            caps = ScreensCapabilities(self.screens_request(SCREENS_CAPABILITIES))
            if not caps.valid():
                return
            self.screens_caps = caps
            self._screens_raw = self._screens_read_settings()
            self.screens_settings = ScreensSettings.unpack(caps, self._screens_raw)
        except (RuntimeError, OSError, ScreensError, struct.error):
            return
        self.screens = True

    def screens_refresh_capabilities(self):
        self.screens_caps = ScreensCapabilities(self.screens_request(SCREENS_CAPABILITIES))
        return self.screens_caps

    def _screens_read_settings(self):
        out = b""
        size = self.screens_caps.settings_size
        while len(out) < size:
            count = min(SETTINGS_CHUNK, size - len(out))
            data = self.screens_request(SCREENS_GET_SETTINGS, struct.pack("<HB", len(out), count))
            if data[1] != count:
                raise ScreensError("short settings read")
            out += data[2:2 + count]
        return out

    def _screens_unlock(self):
        if not Unlocker.unlock(self):
            raise ScreensError("the keyboard was not unlocked")

    def screens_apply(self, settings):
        """Sends the bytes that differ from the keyboard's current settings."""
        raw = settings.pack()
        ranges = list(changed_ranges(self._screens_raw, raw))
        if not ranges:
            return
        self._screens_unlock()
        for offset, chunk in ranges:
            self.screens_request(SCREENS_SET_SETTINGS, struct.pack("<HB", offset, len(chunk)) + chunk)
            # Track each acknowledged write, so a later failure leaves the
            # cache describing what the keyboard actually holds.
            current = self._screens_raw or bytes(len(raw))
            self._screens_raw = current[:offset] + chunk + current[offset + len(chunk):]
            self.screens_settings = ScreensSettings.unpack(self.screens_caps, self._screens_raw)

    def screens_save(self):
        self._screens_unlock()
        self.screens_request(SCREENS_SAVE)

    def screens_reset(self):
        self._screens_unlock()
        self.screens_request(SCREENS_RESET)
        self._screens_raw = self._screens_read_settings()
        self.screens_settings = ScreensSettings.unpack(self.screens_caps, self._screens_raw)

    def screens_send_image(self, half, x, y, width, height, pixels, progress=None):
        """Streams big-endian RGB565 pixels into a window on one half.

        progress(sent, total) is called between packets; returning False
        cancels the transfer, leaving a partial image on screen."""
        total = width * height
        if len(pixels) != 2 * total:
            raise ValueError("expected {} bytes of pixel data, got {}".format(2 * total, len(pixels)))
        self._screens_unlock()
        self.screens_request(SCREENS_IMAGE_BEGIN, struct.pack("<BHHHH", half, x, y, width, height), retries=50)
        per_packet = self.screens_caps.pixels_per_packet
        sent = 0
        while sent < total:
            count = min(per_packet, total - sent)
            chunk = pixels[2 * sent:2 * (sent + count)]
            self.screens_request(SCREENS_IMAGE_DATA, struct.pack("<BHB", half, sent, count) + chunk, retries=50)
            sent += count
            if progress is not None and progress(sent, total) is False:
                return False
        return True

    def screens_snapshot(self):
        """The screen settings as stored in a layout file; images are not included."""
        return {"version": self.screens_caps.version, "settings": self._screens_raw.hex()}

    def screens_restore(self, data):
        """Applies and saves settings from a layout file.  Returns False, changing
        nothing, if they were made for a different settings layout."""
        raw = bytes.fromhex(data.get("settings", ""))
        if data.get("version") != self.screens_caps.version or len(raw) != self.screens_caps.settings_size:
            return False
        self.screens_apply(ScreensSettings.unpack(self.screens_caps, raw))
        self.screens_save()
        return True

    def screens_clear_image(self, half):
        self._screens_unlock()
        self.screens_request(SCREENS_IMAGE_CLEAR, bytes((half,)), retries=50)
