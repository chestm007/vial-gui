import struct
import unittest

from protocol.extended_rgb import BOARDS, CORNE_V4, SOFLE_PRO_R2G, find_board
from protocol.keyboard_comm import Keyboard
from test.test_keyboard import SimulatedDevice

CORNE_UID = 0x4589D8FAC72A3689
SOFLE_UID = 0x824605569CF9EB95
CORNE_DEFINITION = {"name": "Corne v4", "vendorId": "0x4653", "productId": "0x0004"}
SOFLE_DEFINITION = {"lighting": "vialrgb", "matrix": {"rows": 10, "cols": 7}}


def capabilities(layers, keys):
    selector_bytes = (layers * keys * 3 + 1) // 2
    return struct.pack("<BBBBBBH", 0, 1, layers, keys, 3, 15, selector_bytes)


class TestExtendedRGBBoards(unittest.TestCase):

    def test_find_board(self):
        self.assertIs(find_board(CORNE_DEFINITION, CORNE_UID), CORNE_V4)
        self.assertIs(find_board(SOFLE_DEFINITION, SOFLE_UID), SOFLE_PRO_R2G)
        self.assertIsNone(find_board({"vendorId": "0x0000", "productId": "0x1111"}, 0))

    def test_slot_maps_cover_every_slot_once(self):
        for board, keys in ((CORNE_V4, 46), (SOFLE_PRO_R2G, 60)):
            with self.subTest(board=board.name):
                self.assertEqual(sorted(board.slot_by_matrix.values()), list(range(keys)))
        self.assertEqual(len(BOARDS), 2)


class TestExtendedRGBProbe(unittest.TestCase):

    @staticmethod
    def probe(definition, keyboard_id, layers, keys):
        dev = SimulatedDevice()
        dev.expect("FE0E00", capabilities(layers, keys))
        dev.expect("FE0E05", struct.pack("<BBH", 0, 1, 500))
        kb = Keyboard(dev, dev.sim_send)
        kb.definition = definition
        kb.keyboard_id = keyboard_id
        kb.reload_extended_rgb()
        return kb, dev

    def test_corne(self):
        kb, dev = self.probe(CORNE_DEFINITION, CORNE_UID, 6, 46)
        dev.finish()
        self.assertTrue(kb.extended_rgb)
        self.assertIs(kb.extended_rgb_board, CORNE_V4)
        self.assertEqual((kb.extended_rgb_layers, kb.extended_rgb_keys, kb.extended_rgb_selectors), (6, 46, 414))

    def test_sofle(self):
        kb, dev = self.probe(SOFLE_DEFINITION, SOFLE_UID, 4, 60)
        dev.finish()
        self.assertTrue(kb.extended_rgb)
        self.assertIs(kb.extended_rgb_board, SOFLE_PRO_R2G)
        self.assertEqual((kb.extended_rgb_layers, kb.extended_rgb_keys, kb.extended_rgb_selectors), (4, 60, 360))
        self.assertEqual(kb.extended_rgb_held_ms, 500)

    def test_key_count_mismatch_disables_editor(self):
        dev = SimulatedDevice()
        dev.expect("FE0E00", capabilities(4, 46))
        kb = Keyboard(dev, dev.sim_send)
        kb.definition = SOFLE_DEFINITION
        kb.keyboard_id = SOFLE_UID
        kb.reload_extended_rgb()
        dev.finish()
        self.assertFalse(kb.extended_rgb)

    def test_unknown_board_is_not_probed(self):
        dev = SimulatedDevice()
        kb = Keyboard(dev, dev.sim_send)
        kb.definition = {"vendorId": "0x0000", "productId": "0x1111"}
        kb.keyboard_id = 0
        kb.reload_extended_rgb()
        dev.finish()
        self.assertFalse(kb.extended_rgb)
        self.assertIsNone(kb.extended_rgb_board)


if __name__ == "__main__":
    unittest.main()
