#!/usr/bin/env python3
"""Writes every kind of packet that the prototype firmware sends in its own tests to every_packet.txt.

Usage: record_packets.py <fork>/test/v2_network new.so v1.19.so v1.13.so > every_packet.txt     (see run.sh in that folder for the .so files)

Run this again whenever the prototype sends something new.  every_packet_test.cpp then shows what all old releases do with it.
"""
import sys

sys.path.insert(0, sys.argv[1])
import network

CONTROL, GROUP_DATA, MARKER = 11, 6, 0xF2
kinds = {}


def kind_of(f):
    version, packet_type, route = f[0] >> 6, f[0] >> 2 & 15, f[0] & 3
    at = 1 + (4 if route in (0, 3) else 0)
    size, count = (f[at] >> 6) + 1, f[at] & 63
    payload = f[at + 1 + size * count:]
    inner = ""
    if version == 0 and packet_type == CONTROL:
        inner = "%02X" % (payload[0] & 0xF0)
    if version == 0 and packet_type == GROUP_DATA and payload[0] == MARKER and payload[1] >> 6 == 1:
        inner = "v2 kind %d" % (payload[1] >> 2 & 15)
    return version, packet_type, route, size, min(count, 3), inner, len(payload) // 24


class Air(list):
    def append(self, item):
        list.append(self, item)
        kinds.setdefault(kind_of(item[2]), []).append(item[2])


original = network.World.__init__


def recording(self):
    original(self)
    self.air = Air()


network.World.__init__ = recording
output, sys.stdout = sys.stdout, sys.stderr
sys.argv = ["network.py"] + sys.argv[2:]
network.main()
for kind, frames in sorted(kinds.items()):
    for f in [frames[0], max(frames, key=len)][:len(frames)]:
        print("%s|%s" % (",".join(map(str, kind)), f.hex()), file=output)
