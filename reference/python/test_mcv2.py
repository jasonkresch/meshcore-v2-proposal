"""Run with:  python3 -m unittest -v   (from this folder)"""
import os
import unittest

from cryptography.hazmat.primitives.ciphers.aead import AESSIV

import mcv2 as m

SHARED, ALICE, BOB = os.urandom(32), os.urandom(32), os.urandom(32)
KEYS = m.message_keys(SHARED, ALICE, BOB)


class Sealing(unittest.TestCase):
    def test_tag_matches_the_standard_siv_construction(self):
        for size in range(0, 60):
            text, associated = os.urandom(size + 1), os.urandom(9)
            standard = AESSIV(KEYS.mac + KEYS.enc).encrypt(text, [associated])
            self.assertEqual(m.s2v(KEYS.mac, associated, text), standard[:16])

    def test_every_changed_bit_is_noticed(self):
        sealed = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 5, m.first_byte(m.TEXT) + b"meet at the bridge")
        for i in range(len(sealed) * 8):
            bad = bytearray(sealed)
            bad[i // 8] ^= 1 << i % 8
            self.assertIsNone(m.open_sealed(KEYS, m.MESSAGE, bytes(bad)))

    def test_message_cannot_be_relabelled(self):
        sealed = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 5, b"\x00hello")
        for kind in range(1, 16):
            self.assertIsNone(m.open_sealed(KEYS, kind, sealed))

    def test_message_cannot_be_sent_back_to_its_sender(self):
        sealed = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 5, b"\x00hello")
        self.assertIsNone(m.open_sealed(m.message_keys(SHARED, BOB, ALICE), m.MESSAGE, sealed))

    def test_equal_text_looks_different_each_time(self):
        a, b = (m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], n, b"\x00" + b"A" * 48) for n in (1, 2))
        blocks = [x[8 + i:8 + i + 16] for x in (a, b) for i in (0, 16, 32)]
        self.assertEqual(len(set(blocks)), 6)

    def test_reused_counter_reveals_only_equal_messages(self):
        a, b, c = (m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 9, t) for t in (b"\x00same text", b"\x00same text", b"\x00same tex!"))
        self.assertEqual(a, b)
        keystream_a, keystream_c = m._xor(a[8:-8], b"\x00same text"), m._xor(c[8:-8], b"\x00same tex!")
        self.assertNotEqual(keystream_a, keystream_c)

    def test_a_repeat_looks_like_a_new_packet(self):
        first = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 5, m.first_byte(m.TEXT) + b"hello")
        again = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 6, m.first_byte(m.TEXT, back=1) + b"hello")
        self.assertNotEqual(first[-8:], again[-8:])               # the bytes by which repeaters recognise a packet
        counter, text = m.open_sealed(KEYS, m.MESSAGE, again)
        self.assertEqual((counter - (text[0] >> 4), text[0] & 15, text[1:]), (5, m.TEXT, b"hello"))

    def test_overhead(self):
        self.assertEqual(len(m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 1, b"\x00" + b"x" * 30)), 30 + 17)


class Receipts(unittest.TestCase):
    def test_depends_on_key_and_counter_only(self):
        self.assertEqual(len(m.receipt(KEYS, 7)), 8)
        self.assertNotEqual(m.receipt(KEYS, 7)[4:], m.receipt(KEYS, 8)[4:])
        self.assertNotEqual(m.receipt(KEYS, 7), m.receipt(m.message_keys(os.urandom(32), ALICE, BOB), 7))


class Frames(unittest.TestCase):
    def test_carrier_costs_one_byte_and_keeps_the_sealed_part(self):
        sealed = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 5, b"\x00hello")
        native, carrier = m.native_frame(m.MESSAGE, m.FLOOD, [], sealed), m.carrier_frame(m.MESSAGE, m.FLOOD, [], sealed)
        self.assertEqual(len(carrier), len(native) + 1)
        self.assertEqual(m.unwrap_carrier(carrier[2:]), (m.MESSAGE, sealed))
        self.assertEqual(native[-8:], carrier[-8:])

    def test_ordinary_group_data_is_not_mistaken_for_a_carrier(self):
        self.assertIsNone(m.unwrap_carrier(b"\x11" + os.urandom(40)))


if __name__ == "__main__":
    unittest.main()
