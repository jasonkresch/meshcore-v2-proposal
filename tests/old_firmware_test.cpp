// What does an existing repeater do with packets it has never seen before?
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
    builder.setFeat1(0x0032);
    int len = builder.encodeTo(app);
    body.insert(body.end(), app, app + len);
    r.hear(frame(0, PAYLOAD_TYPE_ADVERT, FLOOD, 0, {}, body));
    check(r.advert_ok && r.advert_name == "Hilltop North" && r.advert_feature1 == 0x0032, "advert with capability bits: read correctly");
    check(r.forwarded() > 0, "advert with capability bits: forwarded");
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
