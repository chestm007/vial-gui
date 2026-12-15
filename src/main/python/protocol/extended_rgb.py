# SPDX-License-Identifier: GPL-2.0-or-later
"""Keyboards running the layerled extended RGB firmware.

Each board maps matrix positions to the firmware's key slots: the LEDs that
sit under a switch, numbered in ascending LED-index order (see
users/layerled/EXTENDED_RGB_PROTOCOL.md in vial-qmk).  Matrix positions with
no LED, such as encoder presses, are absent.
"""


class ExtendedRGBBoard:

    def __init__(self, name, slot_by_matrix, definition_ids=(), keyboard_ids=(), screens=False):
        self.name = name
        self.slot_by_matrix = slot_by_matrix
        # (vendorId, productId) strings as given in the Vial definition.
        self.definition_ids = set(definition_ids)
        # Vial keyboard UIDs, for definitions that carry no USB IDs.
        self.keyboard_ids = set(keyboard_ids)
        # Whether the firmware also offers configurable screens; see
        # protocol.screens.
        self.screens = screens

    def matches(self, definition, keyboard_id):
        ids = (definition.get("vendorId"), definition.get("productId"))
        return ids in self.definition_ids or keyboard_id in self.keyboard_ids


CORNE_V4 = ExtendedRGBBoard(
    "Corne v4",
    {
        (3, 5): 0, (2, 5): 1, (1, 5): 2, (0, 5): 3, (0, 4): 4, (1, 4): 5, (2, 4): 6,
        (3, 4): 7, (3, 3): 8, (2, 3): 9, (1, 3): 10, (0, 3): 11, (0, 2): 12,
        (1, 2): 13, (2, 2): 14, (2, 1): 15, (1, 1): 16, (0, 1): 17, (0, 0): 18,
        (1, 0): 19, (2, 0): 20, (0, 6): 21, (1, 6): 22,
        (7, 5): 23, (6, 5): 24, (5, 5): 25, (4, 5): 26, (4, 4): 27, (5, 4): 28,
        (6, 4): 29, (7, 4): 30, (7, 3): 31, (6, 3): 32, (5, 3): 33, (4, 3): 34,
        (4, 2): 35, (5, 2): 36, (6, 2): 37, (6, 1): 38, (5, 1): 39, (4, 1): 40,
        (4, 0): 41, (5, 0): 42, (6, 0): 43, (4, 6): 44, (5, 6): 45,
    },
    definition_ids=[("0x4653", "0x0004")],
)

# The Sofle's Vial definition has no USB IDs, so it is recognised by its UID
# {0x95, 0xEB, 0xF9, 0x9C, 0x56, 0x05, 0x46, 0x82}.  Its 20 underglow LEDs are
# not key slots.
SOFLE_PRO_R2G = ExtendedRGBBoard(
    "Sofle Pro R2G",
    {
        (0, 5): 0, (0, 4): 1, (0, 3): 2, (0, 2): 3, (0, 1): 4, (0, 0): 5, (1, 0): 6,
        (1, 1): 7, (1, 2): 8, (1, 3): 9, (1, 4): 10, (1, 5): 11, (2, 5): 12, (2, 4): 13,
        (2, 3): 14, (2, 2): 15, (2, 1): 16, (2, 0): 17, (3, 0): 18, (3, 1): 19, (3, 2): 20,
        (3, 3): 21, (3, 4): 22, (3, 5): 23, (4, 5): 24, (4, 4): 25, (4, 3): 26, (4, 2): 27,
        (4, 1): 28, (4, 0): 29, (5, 0): 30, (5, 1): 31, (5, 2): 32, (5, 3): 33, (5, 4): 34,
        (5, 5): 35, (6, 5): 36, (6, 4): 37, (6, 3): 38, (6, 2): 39, (6, 1): 40, (6, 0): 41,
        (7, 0): 42, (7, 1): 43, (7, 2): 44, (7, 3): 45, (7, 4): 46, (7, 5): 47, (8, 5): 48,
        (8, 4): 49, (8, 3): 50, (8, 2): 51, (8, 1): 52, (8, 0): 53, (9, 0): 54, (9, 1): 55,
        (9, 2): 56, (9, 3): 57, (9, 4): 58, (9, 5): 59,
    },
    keyboard_ids=[0x824605569CF9EB95],
    screens=True,
)

BOARDS = [CORNE_V4, SOFLE_PRO_R2G]


def find_board(definition, keyboard_id):
    for board in BOARDS:
        if board.matches(definition, keyboard_id):
            return board
    return None
