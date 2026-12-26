// Behaviour of the patches in ../patches, on top of the current firmware.
#include "fake_node.h"
#include <helpers/RoutingPolicy.h>

static Bytes with_path(const Bytes& body, int type, const Bytes& path) { return frame(0, type, FLOOD, path.size(), path, body); }

int main() {
  const int GROUP = PAYLOAD_TYPE_GRP_TXT, TEXT = PAYLOAD_TYPE_TXT_MSG;

  printf(" 0001 cancel redundant relays\n");
  {
    FakeRepeater r;
    r.cancel_copies = 2;
    Bytes body = junk(35);
    r.hear(with_path(body, GROUP, {0x10}));
    check(r.waiting() == 1, "first copy: relay queued");
    r.hear(with_path(junk(35), GROUP, {0x11}));
    check(r.waiting() == 2, "a different packet does not count as a copy");
    r.hear(with_path(body, GROUP, {0x10, 0x20}));
    check(r.waiting() == 2, "one further copy: relay kept");
    r.hear(with_path(body, GROUP, {0x10, 0x30}));
    check(r.waiting() == 1, "second further copy: relay dropped");
    int free_before = r.Parts::pool.getFreeCount();
    r.wait(5000);
    check(r.Parts::radio.sent.size() == 1 && free_before == 15, "the other relay is still sent, and no packet buffer leaks");

    FakeRepeater off;
    for (int i = 0; i < 6; i++) off.hear(with_path(body, GROUP, {0x10, (uint8_t)i}));
    check(off.waiting() == 1, "switched off: relay always kept, as today");
  }
  check(mesh::relayCancelCopies(5) == 0 && mesh::relayCancelCopies(8) == 3 && mesh::relayCancelCopies(25) == 2, "few neighbours: never cancel");
  check(mesh::relayWindow(1000, 400, 3) == 1000 && mesh::relayWindow(1000, 400, 25) == 6000, "wait grows with the number of neighbours");

  printf(" 0002 direct messages first, thin out group floods\n");
  {
    FakeRepeater r;
    r.thin_groups = true;
    r.hear(with_path(junk(35), GROUP, {}));
    r.hear(with_path(junk(36), TEXT, {1, 2, 3, 4, 5}));
    r.wait(5000);
    r.wait(5000);
    check(r.Parts::radio.sent.size() == 2 && ((r.Parts::radio.sent[0][0] >> PH_TYPE_SHIFT) & PH_TYPE_MASK) == TEXT,
          "a direct message from far away goes before a group message from nearby");

    FakeRepeater busy_with_advert;
    busy_with_advert.thin_groups = true;
    busy_with_advert.hear(with_path(junk(PUB_KEY_SIZE + 4 + SIGNATURE_SIZE + 10), PAYLOAD_TYPE_ADVERT, {}));
    busy_with_advert.hear(with_path(junk(36), TEXT, {1, 2, 3, 4, 5}));
    busy_with_advert.wait(5000);
    busy_with_advert.wait(5000);
    check(busy_with_advert.Parts::radio.sent.size() == 2
          && ((busy_with_advert.Parts::radio.sent[0][0] >> PH_TYPE_SHIFT) & PH_TYPE_MASK) == TEXT, "and before an advert");

    auto relayed_share = [&](int type, int hops, int heard_per_minute, int version = 0) {
      FakeRepeater n;
      n.thin_groups = n.relay_newer = true;
      int relayed = 0;
      for (int i = 0; i < 600; i++) {
        n.wait(60000 / heard_per_minute);
        int before = n.Parts::radio.sent.size() + n.waiting();
        n.hear(frame(version, type, FLOOD, hops, Bytes(hops, 0x33), junk(35)));
        relayed += n.Parts::radio.sent.size() + n.waiting() > before;
      }
      return relayed / 600.0;
    };
    check(relayed_share(GROUP, 2, 4) > 0.95, "quiet channel (3% load): group floods relayed");
    double busy = relayed_share(GROUP, 2, 60);
    printf("        at 40%% load, %.0f%% of group floods are relayed\n", busy * 100);
    check(busy > 0.3 && busy < 0.6, "busy channel: about half of them relayed");
    check(relayed_share(TEXT, 2, 60) == 1, "busy channel: every direct message still relayed");
    check(relayed_share(GROUP, 0, 60) == 1, "busy channel: messages straight from the sender still relayed");
    check(relayed_share(GROUP, 2, 60, 1) == 1, "a version 2 packet with the same type number is not taken for a group message");
  }

  printf(" 0003 relay newer versions\n");
  {
    Bytes body = junk(50), updated = body, other = body;
    updated[0] ^= 0xFF;          // a v2 relay updated the hop field
    other.back() ^= 0xFF;        // a different packet
    FakeRepeater r;
    r.relay_newer = true;
    r.hear(frame(1, 0, FLOOD, 0x41, {0x10, 0x11}, body));
    check(r.waiting() == 1, "version 2 flood: relayed");
    r.hear(frame(1, 0, FLOOD, 0x42, {0x10, 0x11, 0x20, 0x21}, updated));
    check(r.waiting() == 1, "same packet with an updated hop field: recognised, not relayed again");
    r.hear(frame(1, 0, FLOOD, 0x41, {0x10, 0x11}, other));
    check(r.waiting() == 2, "different packet: relayed");
    Bytes trace_like = junk(50);     // version 1 uses type 9 for traces, and adds their path length to the hash
    r.hear(frame(1, PAYLOAD_TYPE_TRACE, FLOOD, 0x41, {0x10, 0x11}, trace_like));
    r.hear(frame(1, PAYLOAD_TYPE_TRACE, FLOOD, 0x42, {0x10, 0x11, 0x20, 0x21}, trace_like));
    check(r.waiting() == 3, "a type number that is special in version 1: repeats still recognised");
    r.wait(5000);
    check(r.Parts::radio.sent[0][1] == 0x42 && r.Parts::radio.sent[0][4] == 0xA1 && r.Parts::radio.sent[0][5] == 0xB2, "own 2-byte ID added to the path");

    FakeRepeater d;
    d.relay_newer = true;
    d.hear(frame(3, 15, ROUTED, 0x42, {0xA1, 0xB2, 0x44, 0x45}, body));
    check(d.waiting() == 1, "version 4 on a route through this repeater: relayed");
    d.hear(frame(2, 0, ROUTED, 0x42, {0xA1, 0x00, 0x44, 0x45}, other));
    check(d.waiting() == 1, "route through somebody else: not relayed");
    d.hear(frame(1, 0, ROUTED, 0, {}, other));
    check(d.waiting() == 1, "sent to nodes in range only: not relayed");

    FakeRepeater off;
    off.hear(frame(1, 0, FLOOD, 0x41, {0x10, 0x11}, body));
    check(off.forwarded() == 0, "switched off: dropped, as today");
    FakeRepeater v1;
    v1.relay_newer = true;
    v1.hear(frame(0, GROUP, FLOOD, 0, {}, body));
    v1.hear(frame(0, GROUP, FLOOD, 0, {}, updated));
    check(v1.waiting() == 2, "version 1 packets are still told apart by their whole payload");
  }

  printf(" 0004 advert capability bits\n");
  {
    uint8_t app[MAX_ADVERT_DATA_SIZE];
    AdvertDataBuilder builder(ADV_TYPE_REPEATER, "Hilltop North", 40.1, -75.2);
    AdvertDataParser parser(app, builder.encodeTo(app));
    check(parser.isValid() && parser.getFeat1() == ADV_CAPABILITIES && std::string(parser.getName()) == "Hilltop North",
          ADV_CAPABILITIES ? "bits are sent and read back" : "no bits set: advert unchanged");
  }
  printf(failures ? " %d FAILED\n" : " all passed\n", failures);
  return failures != 0;
}
