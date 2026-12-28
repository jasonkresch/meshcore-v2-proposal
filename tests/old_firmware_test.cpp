// What does an existing repeater do with packets it has never seen before?
//
// The upgrade path rests on the answers. If any of these fail for a release that is still in use, stage 2 needs another carrier.
#include "fake_node.h"
#include "carrier_frame.inc"   // a real v2 message in a v1 carrier, from reference/python

static bool forwards(const Bytes& raw) { FakeRepeater r; r.hear(raw); return r.forwarded() > 0; }

int main() {
  const int GROUP_DATA = PAYLOAD_TYPE_GRP_DATA, TEXT = PAYLOAD_TYPE_TXT_MSG, UNASSIGNED = 0x0C;
  const Bytes me_then_44{0xA1, 0x44};

  check(forwards(frame(0, GROUP_DATA, FLOOD, 0, {}, CARRIER_BODY)), "v2 message inside a v1 packet, flood: forwarded");
  check(forwards(frame(0, GROUP_DATA, ROUTED, 2, me_then_44, CARRIER_BODY)), "v2 message inside a v1 packet, routed: forwarded");
  check(!forwards(frame(1, TEXT, FLOOD, 0, {}, junk(47))), "marked as version 2, flood: dropped");
  check(!forwards(frame(1, TEXT, ROUTED, 2, me_then_44, junk(47))), "marked as version 2, routed: dropped");
  check(!forwards(frame(0, UNASSIGNED, FLOOD, 0, {}, junk(47))), "new packet type, flood: dropped");
  check(forwards(frame(0, UNASSIGNED, ROUTED, 2, me_then_44, junk(47))), "new packet type, routed: forwarded");

  {
    FakeRepeater r;
    Bytes body = junk(PUB_KEY_SIZE + 4 + SIGNATURE_SIZE);
    uint8_t app[MAX_ADVERT_DATA_SIZE];
    AdvertDataBuilder builder(ADV_TYPE_REPEATER, "Hilltop North", 40.1, -75.2);
  #ifndef NO_FEATURES
    builder.setFeat1(0x0032);
  #else
    r.advert_feature1 = 0x0032;      // too old to have a name for these bits, which it skips. every_packet_test has real adverts
  #endif
    int len = builder.encodeTo(app);
    body.insert(body.end(), app, app + len);
    r.hear(frame(0, PAYLOAD_TYPE_ADVERT, FLOOD, 0, {}, body));
    check(r.advert_ok && r.advert_name == "Hilltop North" && r.advert_feature1 == 0x0032, "advert with capability bits: read correctly");
    check(r.forwarded() > 0, "advert with capability bits: forwarded");
  }
  {
    // stage 1 neighbour map: version 1's control type, with a sub-type that nobody uses yet
    FakeRepeater r;
    Bytes map = junk(8 + 4*24 + 64);
    map[0] = 0xA0;
    r.hear(frame(0, 0x0B, ROUTED, 0, {}, map));
    r.wait(5000);
    check(r.forwarded() == 0, "neighbour map: ignored, and not passed on");
    r.hear(frame(0, TEXT, FLOOD, 0, {}, junk(36)));
    check(r.forwarded() == 1, "and the next packet is handled as usual");
  }
  {
    // a hop retry, or a detour around a repeater that did not answer, changes only the route
    FakeRepeater r;
    Bytes first = frame(0, TEXT, ROUTED, 3, {0xA1, 0x44, 0x55}, junk(36)), again = first;
    again[3] = 0x77;
    r.hear(first);
    r.wait(5000);
    int before = r.forwarded();
    r.hear(again);
    r.wait(5000);
    check(before == 1 && r.forwarded() == before, "same packet again with an edited route: ignored");

    FakeRepeater stand_in(0xB7);
    stand_in.hear(frame(0, TEXT, ROUTED, 2, {0xB7, 0x55}, junk(36)));
    check(stand_in.forwarded() > 0, "route rewritten to use this repeater instead: forwarded");
  }
  printf(failures ? "  %d FAILED\n" : "  all passed\n", failures);
  return failures != 0;
}
