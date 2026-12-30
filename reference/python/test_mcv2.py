"""Run with:  python3 -m unittest -v   (from this folder)"""
import os
import unittest

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.hmac import HMAC

import mcv2 as m

SHARED, ALICE, BOB = os.urandom(32), os.urandom(32), os.urandom(32)


def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))

KEYS = m.message_keys(SHARED, ALICE, BOB)


class Sealing(unittest.TestCase):
    def test_frame_is_hmac_then_counter_mode_as_specified(self):
        """Rebuilt from the library's HMAC and single AES blocks, independently of mcv2's own helpers."""
        for size in range(1, 60):
            text, counter = os.urandom(size), 1000 + size
            sealed = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], counter, text)
            head = BOB[:2] + ALICE[:2] + counter.to_bytes(4, "little")
            h = HMAC(KEYS.mac, hashes.SHA256())
            h.update(bytes([m.VERSION_BITS | m.MESSAGE << 2]) + head + text)
            tag = h.finalize()[:8]
            aes = Cipher(algorithms.AES(KEYS.enc), modes.ECB()).encryptor()
            stream = b"".join(aes.update(tag + head[4:8] + ALICE[:2] + n.to_bytes(2, "big")) for n in range(4))
            self.assertEqual(sealed, head + bytes(x ^ y for x, y in zip(text, stream)) + tag)

    def test_receipt_is_truncated_hmac(self):
        h = HMAC(KEYS.third, hashes.SHA256())
        h.update((77).to_bytes(4, "little"))
        self.assertEqual(m.receipt(KEYS, 77), (77).to_bytes(4, "little") + h.finalize()[:4])

    def test_every_changed_bit_is_noticed(self):
        sealed = m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 5, b"\x00meet at the bridge")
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
        keystream_a, keystream_c = _xor(a[8:-8], b"\x00same text"), _xor(c[8:-8], b"\x00same tex!")
        self.assertNotEqual(keystream_a, keystream_c)

    def test_a_repeat_looks_like_a_new_packet(self):
        plain = m.timed_text(1_798_067_200, b"hello")
        first, again = (m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], n, plain) for n in (5, 6))
        self.assertNotEqual(first[-8:], again[-8:])               # the bytes by which repeaters recognise a packet
        self.assertEqual(m.open_sealed(KEYS, m.MESSAGE, first)[1], m.open_sealed(KEYS, m.MESSAGE, again)[1])    # and the recipient

    def test_overhead(self):
        self.assertEqual(len(m.seal(KEYS, m.MESSAGE, BOB[:2], ALICE[:2], 1, b"\x00" + b"x" * 30)), 30 + 17)


class Renewal(unittest.TestCase):
    def test_both_sides_agree_and_need_the_old_secret(self):
        a, b = m.X25519PrivateKey.generate(), m.X25519PrivateKey.generate()
        raw, pub = lambda k: k.private_bytes_raw(), lambda k: k.public_key().public_bytes_raw()
        new = m.next_secret(SHARED, raw(a), pub(b), 1)
        self.assertEqual(new, m.next_secret(SHARED, raw(b), pub(a), 1))
        self.assertNotEqual(new, m.next_secret(SHARED, raw(b), pub(a), 2))
        self.assertNotEqual(new, m.next_secret(os.urandom(32), raw(b), pub(a), 1))

    def test_counters_follow_the_clock_and_never_go_back(self):
        now = 1_798_067_200
        self.assertEqual(m.next_counter(0, now), now - m.EPOCH_2024)
        self.assertEqual(m.next_counter(now - m.EPOCH_2024, now), now - m.EPOCH_2024 + 1)
        self.assertEqual(m.next_counter(5, 0), 6)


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
