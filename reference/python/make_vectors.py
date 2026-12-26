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
    plain = m.first_byte(m.TEXT) + text
    sealed = m.seal(keys, m.MESSAGE, bob[:2], alice[:2], counter, plain)
    assert m.open_sealed(keys, m.MESSAGE, sealed) == (counter, plain)
    path = [b"\x11\x22", b"\x33\x44"]
    case("sealed", kind=[m.MESSAGE], mac=keys.mac, enc=keys.enc, to=bob[:2], sender=alice[:2],
         counter=counter.to_bytes(4, "little"), plaintext=plain, sealed=sealed,
         native=m.native_frame(m.MESSAGE, m.FLOOD, path, sealed, b"\x18"), carrier=m.carrier_frame(m.MESSAGE, m.FLOOD, path, sealed))
    case("receipt", key=keys.third, counter=counter.to_bytes(4, "little"), receipt=m.receipt(keys, counter))
again = m.first_byte(m.TEXT, back=1) + texts[2]       # the third message once more: new counter, so a different packet
sealed = m.seal(keys, m.MESSAGE, bob[:2], alice[:2], 3, again)
case("sealed", kind=[m.MESSAGE], mac=keys.mac, enc=keys.enc, to=bob[:2], sender=alice[:2], counter=(3).to_bytes(4, "little"),
     plaintext=again, sealed=sealed, native=m.native_frame(m.MESSAGE, m.FLOOD, path, sealed, b"\x18"),
     carrier=m.carrier_frame(m.MESSAGE, m.FLOOD, path, sealed))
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
