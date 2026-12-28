"""Writes ../vectors.txt, which the C++ code must reproduce, and the carrier packet used by ../../tests."""
import hashlib
from pathlib import Path

import mcv2 as m

here = Path(__file__).parent
pub = lambda name: hashlib.sha256(name).digest()      # stand-ins for public keys: any 32 bytes will do
alice, bob, shared, channel = pub(b"alice"), pub(b"bob"), pub(b"shared secret"), pub(b"channel")[:16]

lines = ["# Version 2 test vectors. All values are hex. Written by python/make_vectors.py", ""]


def case(name, **fields):
    lines.append(f"[{name}]")
    lines.extend(f"{k} = {(v if isinstance(v, bytes) else bytes(v)).hex()}" for k, v in fields.items())
    lines.append("")


keys = m.message_keys(shared, alice, bob)
back = m.message_keys(shared, bob, alice)
case("message keys", shared=shared, sender=alice, recipient=bob, mac=keys.mac, enc=keys.enc, receipt=keys.third)
case("message keys", shared=shared, sender=bob, recipient=alice, mac=back.mac, enc=back.enc, receipt=back.third)
group = m.group_keys(channel)
case("group keys", secret=channel, mac=group.mac, enc=group.enc, hint=group.third[:2])

texts = [b"", b"yes", b"exactly 15 char", b"exactly 16 chars", b"On my way, there in ten minutes.", b"x" * 133]
for counter, text in zip([0, 1, 2, 65_536, 1_000_000, 0xFFFFFFFF], texts):
    plain = bytes([m.TEXT]) + text
    sealed = m.seal(keys, m.MESSAGE, bob[:2], alice[:2], counter, plain)
    assert m.open_sealed(keys, m.MESSAGE, sealed) == (counter, plain)
    path = [b"\x11\x22", b"\x33\x44"]
    case("sealed", kind=[m.MESSAGE], mac=keys.mac, enc=keys.enc, to=bob[:2], sender=alice[:2],
         counter=counter.to_bytes(4, "little"), plaintext=plain, sealed=sealed,
         native=m.native_frame(m.MESSAGE, m.FLOOD, path, sealed, b"\x18"), carrier=m.carrier_frame(m.MESSAGE, m.FLOOD, path, sealed))
    case("receipt", key=keys.third, counter=counter.to_bytes(4, "little"), receipt=m.receipt(keys, counter))
for counter in (94_000_000, 94_000_012):      # two attempts at one message: another counter, so a different packet, but the same time and text
    plain = m.timed_text(1_798_067_200, texts[2])
    sealed = m.seal(keys, m.MESSAGE, bob[:2], alice[:2], counter, plain)
    case("sealed", kind=[m.MESSAGE], mac=keys.mac, enc=keys.enc, to=bob[:2], sender=alice[:2], counter=counter.to_bytes(4, "little"),
         plaintext=plain, sealed=sealed, native=m.native_frame(m.MESSAGE, m.ROUTED, [], sealed, b"\x02\x11\x22\x33\x44"),
         carrier=m.carrier_frame(m.MESSAGE, m.ROUTED, [], sealed))

# Key renewal: both sides make a fresh pair, and arrive at the same keys, twice in a row
old = shared
for epoch in (1, 2):
    a, b = (bytes([k[0] & 0xF8]) + k[1:31] + bytes([k[31] & 0x7F | 0x40]) for k in (pub(b"fresh key of alice %d" % epoch), pub(b"fresh key of bob %d" % epoch)))
    a_public, b_public = (m.X25519PrivateKey.from_private_bytes(k).public_key().public_bytes_raw() for k in (a, b))
    new = m.next_secret(old, a, b_public, epoch)
    assert new == m.next_secret(old, b, a_public, epoch)
    case("next secret", shared=old, private=a, public=a_public, their_public=b_public, epoch=[epoch], secret=new)
    old = new
sealed = m.seal(group, m.GROUP, group.third[:2], alice[:2], 7, b"\x00Anyone near the lake?")
case("sealed", kind=[m.GROUP], mac=group.mac, enc=group.enc, to=group.third[:2], sender=alice[:2], counter=(7).to_bytes(4, "little"),
     plaintext=b"\x00Anyone near the lake?", sealed=sealed, native=m.native_frame(m.GROUP, m.FLOOD, [], sealed),
     carrier=m.carrier_frame(m.GROUP, m.FLOOD, [], sealed))
(here / "../vectors.txt").write_text("\n".join(lines))

body = m.carrier_frame(m.MESSAGE, m.FLOOD, [], m.seal(keys, m.MESSAGE, bob[:2], alice[:2], 42, b"\x00" + texts[4]))[2:]
(here / "../../tests/carrier_frame.inc").write_text(
    "// Written by reference/python/make_vectors.py: a sealed version 2 message inside a version 1 group data packet\n"
    "static const Bytes CARRIER_BODY = {" + ", ".join(f"0x{b:02x}" for b in body) + "};\n")
print(f"{sum(l.startswith('[') for l in lines)} vectors written")
