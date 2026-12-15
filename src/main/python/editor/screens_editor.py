# SPDX-License-Identifier: GPL-2.0-or-later
from PyQt5 import QtCore
from PyQt5.QtCore import Qt, QRect
from PyQt5.QtGui import QColor, QPainter, QImage, QPen
from PyQt5.QtWidgets import QWidget, QGridLayout, QLabel, QComboBox, QListWidget, QListWidgetItem, QPushButton, \
    QHBoxLayout, QVBoxLayout, QGroupBox, QSpinBox, QCheckBox, QLineEdit, QSizePolicy, QColorDialog, QFileDialog, \
    QMessageBox, QProgressDialog, QApplication

from editor.basic_editor import BasicEditor
from protocol.screens import ROTATIONS, WIDGET_NAMES, WIDGET_TEXT, WIDGET_SPACER, WIDGET_NONE, HALF_NAMES, \
    MAX_SPLASH_SECONDS, ScreensError, layout, text_line_count
from util import tr
from vial_device import VialKeyboard


def qmk_hsv_to_qcolor(hsv):
    hue, sat, val = hsv
    return QColor.fromHsv(round(hue * 360 / 256) % 360, sat, val)


def qcolor_to_qmk_hsv(color):
    hue = color.hsvHue()
    return (round(max(hue, 0) * 256 / 360) % 256, color.hsvSaturation(), color.value())


def image_to_rgb565(image, width, height):
    """Scales an image to fit width x height, keeping its aspect ratio.

    Returns (x, y, w, h, pixels): the centred window and its big-endian RGB565
    pixel data."""
    scaled = image.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    scaled = scaled.convertToFormat(QImage.Format_RGB16)
    w, h = scaled.width(), scaled.height()
    bits = scaled.constBits()
    bits.setsize(scaled.sizeInBytes())
    raw = bytes(bits)
    stride = scaled.bytesPerLine()
    pixels = bytearray()
    for row in range(h):
        pixels += raw[row * stride:row * stride + 2 * w]
    # Format_RGB16 stores each pixel little-endian; the panel wants high byte first.
    pixels[0::2], pixels[1::2] = pixels[1::2], pixels[0::2]
    return (width - w) // 2, (height - h) // 2, w, h, bytes(pixels)


class ScreenPreview(QWidget):
    """Approximates one screen: the widgets that fit, in their slots."""

    def __init__(self):
        super().__init__()
        self.caps = None
        self.settings = None
        self.half = 0
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_state(self, caps, settings, half):
        self.caps, self.settings, self.half = caps, settings, half
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        if self.caps is None:
            return QtCore.QSize(135, 240)
        width, height = self.caps.dimensions(self.settings.halves[self.half].rotation)
        return QtCore.QSize(width + 2, height + 2)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        if self.caps is None:
            return
        width, height = self.caps.dimensions(self.settings.halves[self.half].rotation)
        accent = qmk_hsv_to_qcolor(self.settings.accent) if not self.settings.accent_follows_rgb \
            else QColor(0, 200, 180)
        painter = QPainter(self)
        painter.fillRect(QRect(0, 0, width + 2, height + 2), QColor(80, 80, 80))
        painter.fillRect(QRect(1, 1, width, height), Qt.black)
        painter.setClipRect(QRect(1, 1, width, height))
        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        placed, _ = layout(self.caps, self.settings, self.half)
        for widget, top, widget_height in placed:
            box = QRect(3, 1 + top, width - 4, max(widget_height - self.caps.gap, 4))
            if widget == WIDGET_SPACER:
                continue
            painter.setPen(QPen(accent, 1, Qt.DashLine))
            painter.drawRect(box)
            painter.setPen(Qt.white)
            if widget == WIDGET_TEXT:
                lines = self.settings.text[:text_line_count(self.settings)]
                painter.drawText(box, Qt.AlignCenter, "\n".join(lines))
            else:
                painter.drawText(box, Qt.AlignCenter, WIDGET_NAMES[widget])
        painter.end()


class ScreenHalfEditor(QGroupBox):

    def __init__(self, editor, half):
        super().__init__(tr("ScreensEditor", "{} screen").format(HALF_NAMES[half]))
        self.editor = editor
        self.half = half

        grid = QGridLayout()
        self.setLayout(grid)

        grid.addWidget(QLabel(tr("ScreensEditor", "Rotation")), 0, 0)
        self.rotation = QComboBox()
        for degrees in ROTATIONS:
            self.rotation.addItem("{}°".format(degrees))
        self.rotation.currentIndexChanged.connect(self.on_rotation)
        grid.addWidget(self.rotation, 0, 1)

        self.widget_list = QListWidget()
        self.widget_list.setMinimumWidth(180)
        self.widget_list.currentRowChanged.connect(self.update_buttons)
        grid.addWidget(self.widget_list, 1, 0, 1, 2)

        add_row = QHBoxLayout()
        self.widget_choice = QComboBox()
        for widget_id, name in enumerate(WIDGET_NAMES):
            if widget_id != WIDGET_NONE:
                self.widget_choice.addItem(tr("ScreensEditor", name), widget_id)
        add_row.addWidget(self.widget_choice, 1)
        self.btn_add = QPushButton(tr("ScreensEditor", "Add"))
        self.btn_add.clicked.connect(self.on_add)
        add_row.addWidget(self.btn_add)
        grid.addLayout(add_row, 2, 0, 1, 2)

        move_row = QHBoxLayout()
        self.btn_up = QPushButton(tr("ScreensEditor", "Up"))
        self.btn_up.clicked.connect(lambda: self.on_move(-1))
        self.btn_down = QPushButton(tr("ScreensEditor", "Down"))
        self.btn_down.clicked.connect(lambda: self.on_move(1))
        self.btn_remove = QPushButton(tr("ScreensEditor", "Remove"))
        self.btn_remove.clicked.connect(self.on_remove)
        for button in (self.btn_up, self.btn_down, self.btn_remove):
            move_row.addWidget(button)
        grid.addLayout(move_row, 3, 0, 1, 2)

        self.overflow = QLabel()
        self.overflow.setWordWrap(True)
        self.overflow.setStyleSheet("QLabel { color: palette(link); }")
        grid.addWidget(self.overflow, 4, 0, 1, 2)

        image_row = QHBoxLayout()
        self.btn_image = QPushButton(tr("ScreensEditor", "Show image..."))
        self.btn_image.clicked.connect(self.on_image)
        self.btn_clear_image = QPushButton(tr("ScreensEditor", "Clear image"))
        self.btn_clear_image.clicked.connect(self.on_clear_image)
        self.btn_image.setToolTip(tr("ScreensEditor", "Save keeps the image after unplugging."))
        self.btn_clear_image.setToolTip(tr("ScreensEditor", "Also removes a saved image."))
        image_row.addWidget(self.btn_image)
        image_row.addWidget(self.btn_clear_image)
        grid.addLayout(image_row, 5, 0, 1, 2)

        self.preview = ScreenPreview()
        grid.addWidget(self.preview, 0, 2, 6, 1, Qt.AlignTop | Qt.AlignHCenter)

    @property
    def settings(self):
        return self.editor.settings

    @property
    def screen(self):
        return self.settings.halves[self.half]

    def populate(self, caps):
        self.rotation.blockSignals(True)
        self.rotation.setCurrentIndex(self.screen.rotation)
        self.rotation.blockSignals(False)
        row = self.widget_list.currentRow()
        self.widget_list.blockSignals(True)
        self.widget_list.clear()
        _, dropped = layout(caps, self.settings, self.half)
        for widget in self.screen.widgets:
            self.widget_list.addItem(QListWidgetItem(tr("ScreensEditor", WIDGET_NAMES[widget])))
        self.widget_list.setCurrentRow(min(row, self.widget_list.count() - 1))
        self.widget_list.blockSignals(False)
        if dropped:
            names = ", ".join(tr("ScreensEditor", WIDGET_NAMES[w]) for w in dropped)
            self.overflow.setText(tr("ScreensEditor", "Doesn't fit, not shown: {}").format(names))
        else:
            self.overflow.setText("")
        self.preview.set_state(caps, self.settings, self.half)
        self.update_buttons()

    def update_buttons(self):
        caps = self.editor.caps
        row = self.widget_list.currentRow()
        count = len(self.screen.widgets)
        self.btn_add.setEnabled(caps is not None and count < caps.slot_count)
        self.btn_up.setEnabled(row > 0)
        self.btn_down.setEnabled(0 <= row < count - 1)
        self.btn_remove.setEnabled(0 <= row < count)
        reachable = caps is not None and (caps.local_half == self.half or caps.other_half_connected)
        self.btn_image.setEnabled(reachable)
        self.btn_clear_image.setEnabled(reachable)

    def on_rotation(self, index):
        self.screen.rotation = index
        self.editor.apply()

    def on_add(self):
        self.screen.widgets.append(self.widget_choice.currentData())
        self.editor.apply()
        self.widget_list.setCurrentRow(len(self.screen.widgets) - 1)

    def on_remove(self):
        row = self.widget_list.currentRow()
        if 0 <= row < len(self.screen.widgets):
            del self.screen.widgets[row]
            self.editor.apply()

    def on_move(self, step):
        row = self.widget_list.currentRow()
        target = row + step
        widgets = self.screen.widgets
        if 0 <= row < len(widgets) and 0 <= target < len(widgets):
            widgets[row], widgets[target] = widgets[target], widgets[row]
            self.widget_list.setCurrentRow(target)
            self.editor.apply()

    def on_image(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("ScreensEditor", "Show image"), "",
                                              tr("ScreensEditor", "Images (*.png *.jpg *.jpeg *.bmp *.gif)"))
        if path:
            self.editor.send_image(self.half, path)

    def on_clear_image(self):
        self.editor.run(lambda keyboard: keyboard.screens_clear_image(self.half))


class ScreensEditor(BasicEditor):

    def __init__(self):
        super().__init__()
        self.caps = None
        self.settings = None
        self._populating = False

        self.status = QLabel()
        self.addWidget(self.status)

        halves = QHBoxLayout()
        self.half_editors = [ScreenHalfEditor(self, half) for half in range(2)]
        for half_editor in self.half_editors:
            halves.addWidget(half_editor)
        halves.addStretch()
        self.addLayout(halves)

        options = QHBoxLayout()

        general = QGroupBox(tr("ScreensEditor", "General"))
        general_grid = QGridLayout()
        general.setLayout(general_grid)
        general_grid.addWidget(QLabel(tr("ScreensEditor", "Splash at power-on")), 0, 0)
        self.splash = QSpinBox()
        self.splash.setRange(0, MAX_SPLASH_SECONDS)
        self.splash.setSuffix(tr("ScreensEditor", " s"))
        self.splash.setSpecialValueText(tr("ScreensEditor", "Off"))
        self.splash.valueChanged.connect(self.on_general)
        general_grid.addWidget(self.splash, 0, 1)
        self.accent_follows = QCheckBox(tr("ScreensEditor", "Accent follows RGB colour"))
        self.accent_follows.stateChanged.connect(self.on_general)
        general_grid.addWidget(self.accent_follows, 1, 0, 1, 2)
        general_grid.addWidget(QLabel(tr("ScreensEditor", "Accent colour")), 2, 0)
        self.accent = QPushButton()
        self.accent.clicked.connect(self.on_accent)
        general_grid.addWidget(self.accent, 2, 1)
        options.addWidget(general, 0, Qt.AlignTop)

        text = QGroupBox(tr("ScreensEditor", "Custom text"))
        self.text_grid = QGridLayout()
        text.setLayout(self.text_grid)
        self.text_edits = []
        options.addWidget(text, 0, Qt.AlignTop)

        names = QGroupBox(tr("ScreensEditor", "Layer names"))
        self.names_grid = QGridLayout()
        names.setLayout(self.names_grid)
        self.name_edits = []
        options.addWidget(names, 0, Qt.AlignTop)
        options.addStretch()
        self.addLayout(options)

        self.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.btn_reset = QPushButton(tr("ScreensEditor", "Reset to defaults"))
        self.btn_reset.clicked.connect(self.on_reset)
        buttons.addWidget(self.btn_reset)
        self.btn_save = QPushButton(tr("ScreensEditor", "Save"))
        self.btn_save.clicked.connect(self.on_save)
        buttons.addWidget(self.btn_save)
        self.addLayout(buttons)

    @property
    def keyboard(self):
        return self.device.keyboard

    def valid(self):
        return isinstance(self.device, VialKeyboard) and self.device.keyboard.screens

    def rebuild(self, device):
        super().rebuild(device)
        if not self.valid():
            return
        self.load(self.keyboard.screens_caps, self.keyboard.screens_settings)

    def activate(self):
        # Pick up the other half connecting or disconnecting since the last visit.
        if self.valid():
            self.run(lambda keyboard: keyboard.screens_refresh_capabilities())

    def _line_edits(self, grid, edits, count, length, label):
        while len(edits) < count:
            index = len(edits)
            edit = QLineEdit()
            edit.textEdited.connect(self.on_text)
            grid.addWidget(QLabel(label.format(index + 1)), index, 0)
            grid.addWidget(edit, index, 1)
            edits.append(edit)
        for index, edit in enumerate(edits):
            edit.setMaxLength(length - 1)
            edit.setVisible(index < count)
            grid.itemAtPosition(index, 0).widget().setVisible(index < count)

    def load(self, caps, settings):
        self.caps = caps
        self.settings = settings.copy()
        self._line_edits(self.text_grid, self.text_edits, caps.text_lines, caps.text_length,
                         tr("ScreensEditor", "Line {}"))
        self._line_edits(self.names_grid, self.name_edits, caps.layer_names, caps.layer_name_length,
                         tr("ScreensEditor", "Layer {}"))
        self.populate()

    def populate(self):
        self._populating = True
        try:
            caps, settings = self.caps, self.settings
            usb = HALF_NAMES[caps.local_half].lower()
            other = tr("ScreensEditor", "connected") if caps.other_half_connected \
                else tr("ScreensEditor", "not connected")
            self.status.setText(tr("ScreensEditor", "Changes show immediately; Save keeps them, and any image shown, after unplugging. "
                                                    "USB is on the {} half; the other half is {}.").format(usb, other))
            self.splash.setValue(settings.splash_seconds)
            self.accent_follows.setChecked(settings.accent_follows_rgb)
            self.accent.setEnabled(not settings.accent_follows_rgb)
            color = qmk_hsv_to_qcolor(settings.accent)
            self.accent.setStyleSheet("QPushButton { background-color: %s; }" % color.name())
            for edit, line in zip(self.text_edits, settings.text):
                if edit.text() != line:
                    edit.setText(line)
            for edit, name in zip(self.name_edits, settings.layer_names):
                if edit.text() != name:
                    edit.setText(name)
            for half_editor in self.half_editors:
                half_editor.populate(caps)
        finally:
            self._populating = False

    def run(self, action):
        """Runs a keyboard request, reporting failures, then refreshes the UI
        from the keyboard's state."""
        try:
            action(self.keyboard)
        except (ScreensError, RuntimeError, OSError) as error:
            QMessageBox.warning(self.half_editors[0], tr("ScreensEditor", "Screens"), str(error))
        self.load(self.keyboard.screens_caps, self.keyboard.screens_settings)

    def apply(self):
        if self._populating or self.settings is None:
            return
        settings = self.settings
        try:
            self.keyboard.screens_apply(settings)
        except (ScreensError, RuntimeError, OSError) as error:
            QMessageBox.warning(self.half_editors[0], tr("ScreensEditor", "Screens"), str(error))
            settings = self.keyboard.screens_settings
        self.settings = settings.copy()
        self.populate()

    def on_general(self):
        if self._populating:
            return
        self.settings.splash_seconds = self.splash.value()
        self.settings.accent_follows_rgb = self.accent_follows.isChecked()
        self.apply()

    def on_accent(self):
        color = QColorDialog.getColor(qmk_hsv_to_qcolor(self.settings.accent))
        if color.isValid():
            self.settings.accent = qcolor_to_qmk_hsv(color)
            self.apply()

    def on_text(self):
        if self._populating:
            return
        self.settings.text = [edit.text() for edit in self.text_edits[:self.caps.text_lines]]
        self.settings.layer_names = [edit.text() for edit in self.name_edits[:self.caps.layer_names]]
        self.apply()

    def on_save(self):
        self.run(lambda keyboard: keyboard.screens_save())

    def on_reset(self):
        self.run(lambda keyboard: keyboard.screens_reset())

    def send_image(self, half, path):
        image = QImage(path)
        if image.isNull():
            QMessageBox.warning(self.half_editors[0], tr("ScreensEditor", "Screens"),
                                tr("ScreensEditor", "Could not read {}").format(path))
            return
        width, height = self.caps.dimensions(self.settings.halves[half].rotation)
        x, y, w, h, pixels = image_to_rgb565(image, width, height)

        progress = QProgressDialog(tr("ScreensEditor", "Sending image..."), tr("ScreensEditor", "Cancel"), 0, w * h,
                                   self.half_editors[half])
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)

        def report(sent, total):
            if sent % (16 * self.caps.pixels_per_packet) == 0 or sent == total:
                progress.setValue(sent)
                QApplication.processEvents()
            return not progress.wasCanceled()

        self.run(lambda keyboard: keyboard.screens_send_image(half, x, y, w, h, pixels, report))
        progress.close()
