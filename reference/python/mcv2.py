"""MeshCore version 2 frames: a readable reference for docs/v2-spec.md.

DRAFT. Not reviewed by a cryptographer. For study and test vectors, not for protecting real messages.
Needs:  pip install cryptography
"""
import hashlib
import hmac
import struct
from dataclasses import dataclass

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.cmac import CMAC

VERSION_BITS = 1 << 6                      # header bits 6-7: 0 = version 1, 1 = version 2
FLOOD, ROUTED = 1, 2                       # header bits 0-1, as in version 1
MESSAGE, GROUP, RECEIPT, ROUTE, BROKEN, ADVERT, HOP_RECEIPT, LOCAL = range(8)      # header bits 2-5
TAG_SIZE = 8
RECEIPT_TAG_SIZE = 4
V1_GROUP_DATA = 0x06
CARRIER_MARKER = 0xF2                      # proposed; to be agreed

# the first plaintext byte: what follows it
TEXT, TIMED_TEXT, REQUEST, RESPONSE, ROUTES, SIGNED_TEXT, RENEWAL, GROUP_DATA = range(8)

EPOCH_2024 = 1_704_067_200                 # 1 January 2024
HAVE_YOURS = 0x80                          # in the epoch byte of a key renewal


def timed_text(unix_time: int, text: bytes) -> bytes:
    """Private messages carry the time, by which the recipient recognises further attempts at the same message."""
    return bytes([TIMED_TEXT]) + struct.pack("<I", unix_time) + text


def next_counter(last: int, unix_time: int) -> int:
    """Every attempt needs a new counter. Repeaters recognise a packet by its tag, and would drop one that is sealed again under
    the same counter, because it is byte for byte the same."""
    return max(last + 1, unix_time - EPOCH_2024, 1)


# ---- keys ------------------------------------------------------------------------------------------

@dataclass
class Keys:
    mac: bytes       # 16 bytes: integrity tag
    enc: bytes       # 16 bytes: encryption
    third: bytes     # 16 bytes: receipts between two people, or the channel hint in a group


def _hkdf(salt: bytes, secret: bytes, info: bytes) -> Keys:
    prk = hmac.new(hashlib.sha256(salt).digest(), secret, hashlib.sha256).digest()
    t1 = hmac.new(prk, info + b"\x01", hashlib.sha256).digest()
    t2 = hmac.new(prk, t1 + info + b"\x02", hashlib.sha256).digest()
    okm = t1 + t2
    return Keys(okm[0:16], okm[16:32], okm[32:48])


def message_keys(shared_secret: bytes, sender_pub: bytes, recipient_pub: bytes) -> Keys:
    """Keys for one direction. shared_secret is the 32-byte X25519 result that version 1 already computes."""
    low, high = sorted([sender_pub, recipient_pub])
    return _hkdf(b"MeshCore v2" + low + high, shared_secret, b"message" + sender_pub)


def group_keys(channel_secret: bytes) -> Keys:
    return _hkdf(b"MeshCore v2 group", channel_secret, b"group")


# ---- key renewal ---------------------------------------------------------------------------------------

def offer(epoch: int, own_public: bytes, has_theirs: bool, content: bytes) -> bytes:
    """Goes into an ordinary message, in front of its content."""
    return bytes([RENEWAL, epoch | (HAVE_YOURS if has_theirs else 0)]) + own_public + content


def next_secret(shared: bytes, own_private: bytes, their_public: bytes, epoch: int) -> bytes:
    """What takes the place of 'shared' in the next epoch. Because the old one goes in too, an attacker needs both."""
    fresh = X25519PrivateKey.from_private_bytes(own_private).exchange(X25519PublicKey.from_public_bytes(their_public))
    prk = hmac.new(shared, fresh, hashlib.sha256).digest()
    return hmac.new(prk, b"MeshCore v2 epoch" + bytes([epoch]) + b"\x01", hashlib.sha256).digest()


# ---- signed group messages -----------------------------------------------------------------------------

def signed_part(hint: bytes, sender: bytes, counter: int, text: bytes) -> bytes:
    """What the author signs with the Ed25519 key of the node. The first byte of the plaintext is SIGNED_TEXT, then come the
    signature (64 bytes) and the text."""
    return b"MeshCore v2 signed" + bytes([VERSION_BITS | GROUP << 2]) + hint + sender + struct.pack("<I", counter) + text


# ---- encryption: SIV mode (RFC 5297) with the tag cut to 8 bytes --------------------------------------

def _cmac(key: bytes, data: bytes) -> bytes:
    c = CMAC(algorithms.AES(key))
    c.update(data)
    return c.finalize()


def _double(block: bytes) -> bytes:
    n = int.from_bytes(block, "big") << 1
    if n >> 128:
        n = (n & ((1 << 128) - 1)) ^ 0x87
    return n.to_bytes(16, "big")


def _xor(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def s2v(key: bytes, associated: bytes, plaintext: bytes) -> bytes:
    d = _xor(_double(_cmac(key, bytes(16))), _cmac(key, associated))
    if len(plaintext) >= 16:
        return _cmac(key, plaintext[:-16] + _xor(plaintext[-16:], d))
    padded = plaintext + b"\x80" + bytes(15 - len(plaintext))
    return _cmac(key, _xor(_double(d), padded))


def _ctr(key: bytes, tag: bytes, counter: bytes, sender: bytes, data: bytes) -> bytes:
    start = tag + counter + sender + bytes(2)          # the last 2 bytes count blocks
    c = Cipher(algorithms.AES(key), modes.CTR(start)).encryptor()
    return c.update(data) + c.finalize()


def seal(keys: Keys, kind: int, to: bytes, sender: bytes, counter: int, plaintext: bytes) -> bytes:
    """Returns the part of a frame that never changes: to, from, counter, ciphertext, tag."""
    head = to + sender + struct.pack("<I", counter)
    tag = s2v(keys.mac, bytes([VERSION_BITS | kind << 2]) + head, plaintext)[:TAG_SIZE]
    return head + _ctr(keys.enc, tag, head[4:8], sender, plaintext) + tag


def open_sealed(keys: Keys, kind: int, sealed: bytes):
    """Returns (counter, plaintext), or None if the frame was forged, damaged or meant for other keys."""
    if len(sealed) < 8 + 1 + TAG_SIZE:
        return None
    head, ciphertext, tag = sealed[:8], sealed[8:-TAG_SIZE], sealed[-TAG_SIZE:]
    plaintext = _ctr(keys.enc, tag, head[4:8], head[2:4], ciphertext)
    expected = s2v(keys.mac, bytes([VERSION_BITS | kind << 2]) + head, plaintext)[:TAG_SIZE]
    if not hmac.compare_digest(expected, tag):
        return None
    return struct.unpack("<I", head[4:8])[0], plaintext


def receipt(keys: Keys, counter: int) -> bytes:
    """keys are those the message was sent with, so sender and recipient can both compute this."""
    c = struct.pack("<I", counter)
    return c + _cmac(keys.third, c)[:RECEIPT_TAG_SIZE]


# ---- frames ------------------------------------------------------------------------------------------

def native_frame(kind: int, route: int, path: list, fixed: bytes, hop_field: bytes = b"\x00") -> bytes:
    """path holds 2-byte IDs. hop_field is the route cost (flood), the cost and the relays left (local flood), or a count and the IDs
    passed (routed). Bit 7 of that count says that somebody has changed the route."""
    return bytes([VERSION_BITS | kind << 2 | route, 1 << 6 | len(path)]) + b"".join(path) + hop_field + fixed


def carrier_frame(kind: int, route: int, path: list, fixed: bytes, id_size: int = 2) -> bytes:
    """The same sealed part inside a version 1 packet, which version 1 repeaters forward unread."""
    v1_header = V1_GROUP_DATA << 2 | route
    path_code = (id_size - 1) << 6 | len(path)
    return bytes([v1_header, path_code]) + b"".join(path) + bytes([CARRIER_MARKER, VERSION_BITS | kind << 2]) + fixed


def unwrap_carrier(v1_payload: bytes):
    """Returns (kind, fixed part), or None if this is ordinary group data."""
    if len(v1_payload) < 2 + 8 or v1_payload[0] != CARRIER_MARKER or v1_payload[1] >> 6 != 1:
        return None
    return v1_payload[1] >> 2 & 0x0F, v1_payload[2:]
