# SPDX-License-Identifier: GPL-2.0-or-later
from PyQt5 import QtCore
from PyQt5.QtCore import pyqtSignal, QObject
from PyQt5.QtGui import QColor
import copy

from PyQt5.QtWidgets import QWidget, QPushButton, QHBoxLayout, QSizePolicy, QGridLayout, QLabel, QSlider, \
    QComboBox, QColorDialog, QCheckBox, QSpinBox

from editor.basic_editor import BasicEditor
from protocol.extended_rgb import CORNE_V4
from widgets.clickable_label import ClickableLabel
from util import tr
from vial_device import VialKeyboard
from widgets.keyboard_widget import KeyboardWidget


class QmkRgblightEffect:

    def __init__(self, idx, name, color_picker):
        self.idx = idx
        self.name = name
        self.color_picker = color_picker


QMK_RGBLIGHT_EFFECTS = [
    QmkRgblightEffect(0, "All Off", False),
    QmkRgblightEffect(1, "Solid Color", True),
    QmkRgblightEffect(2, "Breathing 1", True),
    QmkRgblightEffect(3, "Breathing 2", True),
    QmkRgblightEffect(4, "Breathing 3", True),
    QmkRgblightEffect(5, "Breathing 4", True),
    QmkRgblightEffect(6, "Rainbow Mood 1", False),
    QmkRgblightEffect(7, "Rainbow Mood 2", False),
    QmkRgblightEffect(8, "Rainbow Mood 3", False),
    QmkRgblightEffect(9, "Rainbow Swirl 1", False),
    QmkRgblightEffect(10, "Rainbow Swirl 2", False),
    QmkRgblightEffect(11, "Rainbow Swirl 3", False),
    QmkRgblightEffect(12, "Rainbow Swirl 4", False),
    QmkRgblightEffect(13, "Rainbow Swirl 5", False),
    QmkRgblightEffect(14, "Rainbow Swirl 6", False),
    QmkRgblightEffect(15, "Snake 1", True),
    QmkRgblightEffect(16, "Snake 2", True),
    QmkRgblightEffect(17, "Snake 3", True),
    QmkRgblightEffect(18, "Snake 4", True),
    QmkRgblightEffect(19, "Snake 5", True),
    QmkRgblightEffect(20, "Snake 6", True),
    QmkRgblightEffect(21, "Knight 1", True),
    QmkRgblightEffect(22, "Knight 2", True),
    QmkRgblightEffect(23, "Knight 3", True),
    QmkRgblightEffect(24, "Christmas", True),
    QmkRgblightEffect(25, "Gradient 1", True),
    QmkRgblightEffect(26, "Gradient 2", True),
    QmkRgblightEffect(27, "Gradient 3", True),
    QmkRgblightEffect(28, "Gradient 4", True),
    QmkRgblightEffect(29, "Gradient 5", True),
    QmkRgblightEffect(30, "Gradient 6", True),
    QmkRgblightEffect(31, "Gradient 7", True),
    QmkRgblightEffect(32, "Gradient 8", True),
    QmkRgblightEffect(33, "Gradient 9", True),
    QmkRgblightEffect(34, "Gradient 10", True),
    QmkRgblightEffect(35, "RGB Test", True),
    QmkRgblightEffect(36, "Alternating", True),
]


class VialRGBEffect:

    def __init__(self, idx, name):
        self.idx = idx
        self.name = name


VIALRGB_EFFECTS = [
    VialRGBEffect(0, "Disable"),
    VialRGBEffect(1, "Direct Control"),
    VialRGBEffect(2, "Solid Color"),
    VialRGBEffect(3, "Alphas Mods"),
    VialRGBEffect(4, "Gradient Up Down"),
    VialRGBEffect(5, "Gradient Left Right"),
    VialRGBEffect(6, "Breathing"),
    VialRGBEffect(7, "Band Sat"),
    VialRGBEffect(8, "Band Val"),
    VialRGBEffect(9, "Band Pinwheel Sat"),
    VialRGBEffect(10, "Band Pinwheel Val"),
    VialRGBEffect(11, "Band Spiral Sat"),
    VialRGBEffect(12, "Band Spiral Val"),
    VialRGBEffect(13, "Cycle All"),
    VialRGBEffect(14, "Cycle Left Right"),
    VialRGBEffect(15, "Cycle Up Down"),
    VialRGBEffect(16, "Rainbow Moving Chevron"),
    VialRGBEffect(17, "Cycle Out In"),
    VialRGBEffect(18, "Cycle Out In Dual"),
    VialRGBEffect(19, "Cycle Pinwheel"),
    VialRGBEffect(20, "Cycle Spiral"),
    VialRGBEffect(21, "Dual Beacon"),
    VialRGBEffect(22, "Rainbow Beacon"),
    VialRGBEffect(23, "Rainbow Pinwheels"),
    VialRGBEffect(24, "Raindrops"),
    VialRGBEffect(25, "Jellybean Raindrops"),
    VialRGBEffect(26, "Hue Breathing"),
    VialRGBEffect(27, "Hue Pendulum"),
    VialRGBEffect(28, "Hue Wave"),
    VialRGBEffect(29, "Typing Heatmap"),
    VialRGBEffect(30, "Digital Rain"),
    VialRGBEffect(31, "Solid Reactive Simple"),
    VialRGBEffect(32, "Solid Reactive"),
    VialRGBEffect(33, "Solid Reactive Wide"),
    VialRGBEffect(34, "Solid Reactive Multiwide"),
    VialRGBEffect(35, "Solid Reactive Cross"),
    VialRGBEffect(36, "Solid Reactive Multicross"),
    VialRGBEffect(37, "Solid Reactive Nexus"),
    VialRGBEffect(38, "Solid Reactive Multinexus"),
    VialRGBEffect(39, "Splash"),
    VialRGBEffect(40, "Multisplash"),
    VialRGBEffect(41, "Solid Splash"),
    VialRGBEffect(42, "Solid Multisplash"),
    VialRGBEffect(43, "Pixel Rain"),
    VialRGBEffect(44, "Pixel Fractal"),
]


class BasicHandler(QObject):

    update = pyqtSignal()

    def __init__(self, container):
        super().__init__()
        self.device = self.keyboard = None
        self.widgets = []

    def set_device(self, device):
        self.device = device
        if self.valid():
            self.keyboard = self.device.keyboard
            self.show()
        else:
            self.hide()

    def show(self):
        for w in self.widgets:
            w.show()

    def hide(self):
        for w in self.widgets:
            w.hide()

    def block_signals(self):
        for w in self.widgets:
            w.blockSignals(True)

    def unblock_signals(self):
        for w in self.widgets:
            w.blockSignals(False)

    def update_from_keyboard(self):
        raise NotImplementedError

    def valid(self):
        raise NotImplementedError


class QmkRgblightHandler(BasicHandler):

    def __init__(self, container):
        super().__init__(container)

        row = container.rowCount()

        self.lbl_underglow_effect = QLabel(tr("RGBConfigurator", "Underglow Effect"))
        container.addWidget(self.lbl_underglow_effect, row, 0)
        self.underglow_effect = QComboBox()
        for ef in QMK_RGBLIGHT_EFFECTS:
            self.underglow_effect.addItem(ef.name)
        container.addWidget(self.underglow_effect, row, 1)

        self.lbl_underglow_brightness = QLabel(tr("RGBConfigurator", "Underglow Brightness"))
        container.addWidget(self.lbl_underglow_brightness, row + 1, 0)
        self.underglow_brightness = QSlider(QtCore.Qt.Horizontal)
        self.underglow_brightness.setMinimum(0)
        self.underglow_brightness.setMaximum(255)
        self.underglow_brightness.valueChanged.connect(self.on_underglow_brightness_changed)
        container.addWidget(self.underglow_brightness, row + 1, 1)

        self.lbl_underglow_color = QLabel(tr("RGBConfigurator", "Underglow Color"))
        container.addWidget(self.lbl_underglow_color, row + 2, 0)
        self.underglow_color = ClickableLabel(" ")
        self.underglow_color.clicked.connect(self.on_underglow_color)
        container.addWidget(self.underglow_color, row + 2, 1)

        self.underglow_effect.currentIndexChanged.connect(self.on_underglow_effect_changed)

        self.widgets = [self.lbl_underglow_effect, self.underglow_effect, self.lbl_underglow_brightness,
                        self.underglow_brightness, self.lbl_underglow_color, self.underglow_color]

    def update_from_keyboard(self):
        if not self.valid():
            return

        self.underglow_brightness.setValue(self.device.keyboard.underglow_brightness)
        self.underglow_effect.setCurrentIndex(self.device.keyboard.underglow_effect)
        self.underglow_color.setStyleSheet("QWidget { background-color: %s}" % self.current_color().name())

    def valid(self):
        return isinstance(self.device, VialKeyboard) and self.device.keyboard.lighting_qmk_rgblight

    def on_underglow_brightness_changed(self, value):
        self.device.keyboard.set_qmk_rgblight_brightness(value)
        self.update.emit()

    def on_underglow_effect_changed(self, index):
        self.lbl_underglow_color.setVisible(QMK_RGBLIGHT_EFFECTS[index].color_picker)
        self.underglow_color.setVisible(QMK_RGBLIGHT_EFFECTS[index].color_picker)

        self.device.keyboard.set_qmk_rgblight_effect(index)

    def on_underglow_color(self):
        self.dlg_color = QColorDialog()
        self.dlg_color.setModal(True)
        self.dlg_color.finished.connect(self.on_underglow_color_finished)
        self.dlg_color.setCurrentColor(self.current_color())
        self.dlg_color.show()

    def on_underglow_color_finished(self):
        color = self.dlg_color.selectedColor()
        if not color.isValid():
            return
        self.underglow_color.setStyleSheet("QWidget { background-color: %s}" % color.name())
        h, s, v, a = color.getHsvF()
        if h < 0:
            h = 0
        self.device.keyboard.set_qmk_rgblight_color(int(255 * h), int(255 * s), int(255 * v))
        self.update.emit()

    def current_color(self):
        return QColor.fromHsvF(self.device.keyboard.underglow_color[0] / 255.0,
                               self.device.keyboard.underglow_color[1] / 255.0,
                               self.device.keyboard.underglow_brightness / 255.0)


class QmkBacklightHandler(BasicHandler):

    def __init__(self, container):
        super().__init__(container)

        row = container.rowCount()

        self.lbl_backlight_brightness = QLabel(tr("RGBConfigurator", "Backlight Brightness"))
        container.addWidget(self.lbl_backlight_brightness, row, 0)
        self.backlight_brightness = QSlider(QtCore.Qt.Horizontal)
        self.backlight_brightness.setMinimum(0)
        self.backlight_brightness.setMaximum(255)
        self.backlight_brightness.valueChanged.connect(self.on_backlight_brightness_changed)
        container.addWidget(self.backlight_brightness, row, 1)

        self.lbl_backlight_breathing = QLabel(tr("RGBConfigurator", "Backlight Breathing"))
        container.addWidget(self.lbl_backlight_breathing, row + 1, 0)
        self.backlight_breathing = QCheckBox()
        self.backlight_breathing.stateChanged.connect(self.on_backlight_breathing_changed)
        container.addWidget(self.backlight_breathing, row + 1, 1)

        self.widgets = [self.lbl_backlight_brightness, self.backlight_brightness, self.lbl_backlight_breathing,
                        self.backlight_breathing]

    def update_from_keyboard(self):
        if not self.valid():
            return

        self.backlight_brightness.setValue(self.device.keyboard.backlight_brightness)
        self.backlight_breathing.setChecked(self.device.keyboard.backlight_effect == 1)

    def valid(self):
        return isinstance(self.device, VialKeyboard) and self.device.keyboard.lighting_qmk_backlight

    def on_backlight_brightness_changed(self, value):
        self.device.keyboard.set_qmk_backlight_brightness(value)

    def on_backlight_breathing_changed(self, checked):
        self.device.keyboard.set_qmk_backlight_effect(int(checked))


class VialRGBHandler(BasicHandler):

    def __init__(self, container):
        super().__init__(container)

        row = container.rowCount()

        self.lbl_rgb_effect = QLabel(tr("RGBConfigurator", "RGB Effect"))
        container.addWidget(self.lbl_rgb_effect, row, 0)
        self.rgb_effect = QComboBox()
        self.rgb_effect.addItem("0")
        self.rgb_effect.addItem("1")
        self.rgb_effect.addItem("2")
        self.rgb_effect.addItem("3")
        self.rgb_effect.currentIndexChanged.connect(self.on_rgb_effect_changed)
        container.addWidget(self.rgb_effect, row, 1)

        self.lbl_rgb_color = QLabel(tr("RGBConfigurator", "RGB Color"))
        container.addWidget(self.lbl_rgb_color, row + 1, 0)
        self.rgb_color = ClickableLabel(" ")
        self.rgb_color.clicked.connect(self.on_rgb_color)
        container.addWidget(self.rgb_color, row + 1, 1)

        self.lbl_rgb_brightness = QLabel(tr("RGBConfigurator", "RGB Brightness"))
        container.addWidget(self.lbl_rgb_brightness, row + 2, 0)
        self.rgb_brightness = QSlider(QtCore.Qt.Horizontal)
        self.rgb_brightness.setMinimum(0)
        self.rgb_brightness.setMaximum(255)
        self.rgb_brightness.valueChanged.connect(self.on_rgb_brightness_changed)
        container.addWidget(self.rgb_brightness, row + 2, 1)

        self.lbl_rgb_speed = QLabel(tr("RGBConfigurator", "RGB Speed"))
        container.addWidget(self.lbl_rgb_speed, row + 3, 0)
        self.rgb_speed = QSlider(QtCore.Qt.Horizontal)
        self.rgb_speed.setMinimum(0)
        self.rgb_speed.setMaximum(255)
        self.rgb_speed.valueChanged.connect(self.on_rgb_speed_changed)
        container.addWidget(self.rgb_speed, row + 3, 1)

        self.widgets = [self.lbl_rgb_effect, self.rgb_effect, self.lbl_rgb_brightness, self.rgb_brightness,
                        self.lbl_rgb_color, self.rgb_color, self.lbl_rgb_speed, self.rgb_speed]

        self.effects = []

    def on_rgb_brightness_changed(self, value):
        self.keyboard.set_vialrgb_brightness(value)

    def on_rgb_speed_changed(self, value):
        self.keyboard.set_vialrgb_speed(value)

    def on_rgb_effect_changed(self, index):
        self.keyboard.set_vialrgb_mode(self.effects[index].idx)

    def on_rgb_color(self):
        self.dlg_color = QColorDialog()
        self.dlg_color.setModal(True)
        self.dlg_color.finished.connect(self.on_rgb_color_finished)
        self.dlg_color.setCurrentColor(self.current_color())
        self.dlg_color.show()

    def on_rgb_color_finished(self):
        color = self.dlg_color.selectedColor()
        if not color.isValid():
            return
        self.rgb_color.setStyleSheet("QWidget { background-color: %s}" % color.name())
        h, s, v, a = color.getHsvF()
        if h < 0:
            h = 0
        self.keyboard.set_vialrgb_color(int(255 * h), int(255 * s), self.keyboard.rgb_hsv[2])
        self.update.emit()

    def current_color(self):
        return QColor.fromHsvF(self.keyboard.rgb_hsv[0] / 255.0,
                               self.keyboard.rgb_hsv[1] / 255.0,
                               1.0)

    def rebuild_effects(self):
        self.effects = []
        for effect in VIALRGB_EFFECTS:
            if effect.idx in self.keyboard.rgb_supported_effects:
                self.effects.append(effect)

        self.rgb_effect.clear()
        for effect in self.effects:
            self.rgb_effect.addItem(effect.name)

    def update_from_keyboard(self):
        if not self.valid():
            return

        self.rebuild_effects()
        for x, effect in enumerate(self.effects):
            if effect.idx == self.keyboard.rgb_mode:
                self.rgb_effect.setCurrentIndex(x)
                break
        self.rgb_brightness.setMaximum(self.keyboard.rgb_maximum_brightness)
        self.rgb_brightness.setValue(self.keyboard.rgb_hsv[2])
        self.rgb_speed.setValue(self.keyboard.rgb_speed)
        self.rgb_color.setStyleSheet("QWidget { background-color: %s}" % self.current_color().name())

    def valid(self):
        return isinstance(self.device, VialKeyboard) and self.device.keyboard.lighting_vialrgb


class ExtendedRGBHandler(BasicHandler):
    """Editor for the layerled custom per-key RGB profile."""

    # The Corne v4 map, kept for callers that read it from here; the active
    # board's map comes from protocol.extended_rgb.
    LED_BY_MATRIX = CORNE_V4.slot_by_matrix

    def __init__(self, container, layout_editor):
        super().__init__(container)
        row = container.rowCount()

        self.title = QLabel(tr("RGBConfigurator", "Extended RGB"))
        container.addWidget(self.title, row, 0, 1, 2)

        container.addWidget(QLabel(tr("RGBConfigurator", "Palette (click a square to edit)")), row + 1, 0)
        palette_banner = QWidget()
        palette_layout = QHBoxLayout(palette_banner)
        palette_layout.setContentsMargins(0, 0, 0, 0)
        palette_layout.setSpacing(3)
        self.palette_squares = []
        for index in range(15):
            square = ClickableLabel(str(index))
            square.setFixedSize(30, 30)
            square.setToolTip("Palette slot {}".format(index))
            square.clicked.connect(lambda index=index: self.on_palette_square(index))
            palette_layout.addWidget(square)
            self.palette_squares.append(square)
        palette_layout.addStretch()
        container.addWidget(palette_banner, row + 1, 1)

        self.layer = QSpinBox()
        self.layer.setRange(0, 5)
        self.key = QSpinBox()
        self.key.setRange(0, 45)
        self.state = QComboBox()
        self.state.addItems(["up", "down", "held"])
        self.selector = QComboBox()
        self.selector.addItem("inherit", 0)
        for index in range(15):
            self.selector.addItem(str(index), index + 1)
        self.layer.valueChanged.connect(self.refresh_preview)
        self.key.valueChanged.connect(self.refresh_preview)
        self.state.currentIndexChanged.connect(self.refresh_preview)
        self.selector.currentIndexChanged.connect(self.update_selector)
        container.addWidget(QLabel(tr("RGBConfigurator", "Layer")), row + 3, 0)
        container.addWidget(self.layer, row + 3, 1)
        self.key_label = QLabel(tr("RGBConfigurator", "Physical key (0-45)"))
        container.addWidget(self.key_label, row + 4, 0)
        container.addWidget(self.key, row + 4, 1)
        container.addWidget(QLabel(tr("RGBConfigurator", "State")), row + 5, 0)
        container.addWidget(self.state, row + 5, 1)
        container.addWidget(QLabel(tr("RGBConfigurator", "Palette / inheritance")), row + 6, 0)
        container.addWidget(self.selector, row + 6, 1)

        self.save = QPushButton(tr("RGBConfigurator", "Save Extended RGB"))
        self.save.clicked.connect(self.on_save)
        container.addWidget(self.save, row + 7, 1)
        self.keyboard_reference = KeyboardWidget(layout_editor)
        self.keyboard_reference.set_scale(0.8)
        self.keyboard_reference.clicked.connect(self.on_key_clicked)
        self.keyboard_reference.deselected.connect(self.on_key_deselected)
        container.addWidget(self.keyboard_reference, row + 8, 0, 1, 2)
        self.help = QLabel(tr("RGBConfigurator", "Choose layer, state, and palette, then click a key to apply it."))
        container.addWidget(self.help, row + 9, 0, 1, 2)
        self.widgets = [self.title, palette_banner, self.layer, self.key,
                        self.state, self.selector, self.save, self.keyboard_reference, self.help]
        self._updating = False
        self.selected_led = None
        self.palette_slot = 0

    def valid(self):
        return isinstance(self.device, VialKeyboard) and self.device.keyboard.extended_rgb

    @property
    def slot_by_matrix(self):
        board = getattr(self.keyboard, "extended_rgb_board", None) if self.keyboard else None
        return board.slot_by_matrix if board is not None else self.LED_BY_MATRIX

    def set_device(self, device):
        super().set_device(device)
        if self.valid():
            # Size the pickers from the firmware; range changes that clamp a
            # value must not trigger a preview before the key map is ready.
            last_key = self.keyboard.extended_rgb_keys - 1
            self._updating = True
            try:
                self.layer.setRange(0, self.keyboard.extended_rgb_layers - 1)
                self.key.setRange(0, last_key)
            finally:
                self._updating = False
            self.key_label.setText(tr("RGBConfigurator", "Physical key (0-{})").format(last_key))
            # Use copies so the numeric labels do not alter the normal keymap
            # editor's key descriptors.
            keys = []
            for key in self.keyboard.keys:
                led = self.slot_by_matrix.get((key.row, key.col))
                if led is None:
                    continue
                visual_key = copy.copy(key)
                keys.append(visual_key)
            self.keyboard_reference.set_keys(keys, [])
            for widget in self.keyboard_reference.widgets:
                led = self.slot_by_matrix.get((widget.desc.row, widget.desc.col))
                if led is not None:
                    widget.setText(str(led))
                    widget.setMaskText("")
                    widget.setToolTip("Physical key {}".format(led))

    def on_key_clicked(self):
        key = self.keyboard_reference.active_key
        if key is None:
            return
        led = self.slot_by_matrix.get((key.desc.row, key.desc.col))
        if led is None:
            return
        self.selected_led = led
        self._updating = True
        self.key.setValue(led)
        self._updating = False
        self.keyboard.extended_rgb_set_selector(self.layer.value(), led, self.state.currentIndex(),
                                                self.selector.currentData())
        self.update_from_keyboard()

    def on_key_deselected(self):
        self.selected_led = None


    def update_from_keyboard(self):
        if not self.valid() or self._updating:
            return
        self._updating = True
        try:
            palette = [self.keyboard.extended_rgb_get_palette(index) for index in range(15)]
            for index, square in enumerate(self.palette_squares):
                color = palette[index]
                border = "3px solid palette(highlight)" if index == self.palette_slot else "1px solid palette(dark)"
                square.setStyleSheet("QLabel { background-color: #%02x%02x%02x; border: %s; }" % (*color, border))
            selector_bytes = b"".join(
                self.keyboard.extended_rgb_get_selectors(offset, min(26, self.keyboard.extended_rgb_selectors - offset))
                for offset in range(0, self.keyboard.extended_rgb_selectors, 26)
            )
            layer = self.layer.value()
            state = self.state.currentIndex()
            for widget in self.keyboard_reference.widgets:
                led = self.slot_by_matrix.get((widget.desc.row, widget.desc.col))
                if led is None:
                    continue
                index = ((layer * self.keyboard.extended_rgb_keys + led) * self.keyboard.extended_rgb_states) + state
                selector = (selector_bytes[index // 2] >> 4) if index & 1 else (selector_bytes[index // 2] & 0x0F)
                search_layer = layer
                while selector == 0 and search_layer > 0:
                    search_layer -= 1
                    index = ((search_layer * self.keyboard.extended_rgb_keys + led) * self.keyboard.extended_rgb_states) + state
                    selector = (selector_bytes[index // 2] >> 4) if index & 1 else (selector_bytes[index // 2] & 0x0F)
                color = palette[selector - 1] if selector else palette[0]
                widget.setLightingColor(QColor(*color))
            value = self.keyboard.extended_rgb_get_selector(layer, self.key.value(), state)
            self.selector.setCurrentIndex(value)
        finally:
            self._updating = False

    def refresh_preview(self):
        if not self._updating:
            self.update_from_keyboard()

    def on_palette_square(self, index):
        self.palette_slot = index
        color = self.keyboard.extended_rgb_get_palette(index)
        color = QColor(*color)
        color = QColorDialog.getColor(color)
        if not color.isValid():
            return
        self.keyboard.extended_rgb_set_palette(index, (color.red(), color.green(), color.blue()))
        self.update_from_keyboard()

    def update_selector(self):
        # Selector changes are intentionally staged only.  Profile writes are
        # performed exclusively by clicking a key in the layout picker.
        return

    def on_save(self):
        self.keyboard.extended_rgb_save()


class RGBConfigurator(BasicEditor):

    def __init__(self, layout_editor):
        super().__init__()

        self.addStretch()

        w = QWidget()
        w.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Maximum)
        self.container = QGridLayout()
        w.setLayout(self.container)
        self.addWidget(w)
        self.setAlignment(w, QtCore.Qt.AlignHCenter)

        self.handler_backlight = QmkBacklightHandler(self.container)
        self.handler_backlight.update.connect(self.update_from_keyboard)
        self.handler_rgblight = QmkRgblightHandler(self.container)
        self.handler_rgblight.update.connect(self.update_from_keyboard)
        self.handler_vialrgb = VialRGBHandler(self.container)
        self.handler_vialrgb.update.connect(self.update_from_keyboard)
        self.handler_extended = ExtendedRGBHandler(self.container, layout_editor)
        self.handler_extended.update.connect(self.update_from_keyboard)
        self.handlers = [self.handler_backlight, self.handler_rgblight, self.handler_vialrgb, self.handler_extended]

        self.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        save_btn = QPushButton(tr("RGBConfigurator", "Save"))
        buttons.addWidget(save_btn)
        save_btn.clicked.connect(self.on_save)
        self.addLayout(buttons)

    def on_save(self):
        self.device.keyboard.save_rgb()

    def valid(self):
        return isinstance(self.device, VialKeyboard) and \
                (self.device.keyboard.lighting_qmk_rgblight or self.device.keyboard.lighting_qmk_backlight
                 or self.device.keyboard.lighting_vialrgb or self.device.keyboard.extended_rgb)

    def block_signals(self):
        for h in self.handlers:
            h.block_signals()

    def unblock_signals(self):
        for h in self.handlers:
            h.unblock_signals()

    def update_from_keyboard(self):
        self.device.keyboard.reload_rgb()

        self.block_signals()

        for h in self.handlers:
            h.update_from_keyboard()

        self.unblock_signals()

    def rebuild(self, device):
        super().rebuild(device)

        for h in self.handlers:
            h.set_device(device)

        if not self.valid():
            return

        self.update_from_keyboard()
