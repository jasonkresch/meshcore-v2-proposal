// Behaviour of the patches in ../patches, on top of the current firmware.
#include "fake_node.h"
#include <helpers/RoutingPolicy.h>

// Repeater number n, with a 2-byte ID in paths
static Bytes from(const Bytes& body, int type, const std::vector<int>& repeaters, int version = 0) {
  Bytes path;
  for (int n : repeaters) { path.push_back(0x10 + n); path.push_back(0x40 + n); }
  return frame(version, type, FLOOD, 0x40 | repeaters.size(), path, body);
}

// A repeater among others that send maps.  All hear each other well, unless a test says otherwise.
struct Hill : FakeRepeater {
  struct Link { int neighbour; int margin; };
  static const int OLD = 7;            // repeaters from this number on have older firmware, so they never tell how well they hear others
  int others;
  uint32_t map_time = 0;
  explicit Hill(int others) : others(others) { keep(); }
  static Bytes key(int n) { Bytes k(PUB_KEY_SIZE, n); k[0] = 0x10 + n; k[1] = 0x40 + n; return k; }
  void meet(int n, const std::vector<Link>& hears) {
    maps.heard(key(n).data(), Parts::radio.snr, SF, secs());
    Bytes map{CTL_TYPE_NEIGHBOUR_MAP, (uint8_t)(hears.size() + 1), key(n)[0], key(n)[1]};
    uint32_t t = ++map_time;
    for (int i = 0; i < 4; i++) map.push_back(t >> 8*i);
    for (uint8_t b : {0xA1, 0xB2, 20, 20}) map.push_back(b);             // it hears us, and we hear it
    for (const Link& l : hears) for (int b : {(int)key(l.neighbour)[0], (int)key(l.neighbour)[1], l.margin, l.neighbour >= OLD ? NeighbourMaps::NOT_REPORTED : l.margin}) map.push_back(b);
    map.insert(map.end(), SIGNATURE_SIZE, 1);
    hear(frame(0, PAYLOAD_TYPE_CONTROL, ROUTED, 0, {}, map));
  }
  // Everybody sends a new map
  void keep() {
    for (int i = 0; i < others; i++) {
      std::vector<Link> hears;
      for (int k = 0; k < others; k++) if (k != i) hears.push_back({k, 20});
      meet(i, hears);
    }
  }
  mesh::Packet* packetFrom(const std::vector<int>& repeaters) {
    static mesh::Packet p;
    Bytes raw = from(junk(35), PAYLOAD_TYPE_GRP_TXT, repeaters);
    p.readFrom(raw.data(), raw.size());
    p._snr = Parts::radio.snr * 4;
    maps.noteSenders(&p, &p, SF);
    p.path[p.getPathHashCount()*2] = 0xA1;
    p.path[p.getPathHashCount()*2 + 1] = 0xB2;
    p.setPathHashCount(p.getPathHashCount() + 1);
    return &p;
  }
};

static Bytes with_path(const Bytes& body, int type, const Bytes& path) { return frame(0, type, FLOOD, path.size(), path, body); }

int main() {
  const int GROUP = PAYLOAD_TYPE_GRP_TXT, TEXT = PAYLOAD_TYPE_TXT_MSG;

  printf(" 0001 take turns, leave out covered relays\n");
  {
    Hill h(3);
    Bytes body = junk(35);
    h.hear(from(body, GROUP, {0}));
    check(h.waiting() == 1, "first copy, from repeater 1: relay queued, as repeater 3 may have missed it");
    h.hear(from(junk(35), GROUP, {1}));
    check(h.waiting() == 2, "a different packet is not taken for a copy");
    h.hear(from(body, GROUP, {0, 1}));
    check(h.waiting() == 1 && h.left_out == 1, "repeater 2 has relayed it too, and repeater 3 hears both: left out");
    int free_before = h.Parts::pool.getFreeCount();
    h.wait(5000);
    check(h.Parts::radio.sent.size() == 1 && free_before == 15, "the other relay is still sent, and no packet buffer leaks");
  }
  {
    // Everything that must keep the relay, although two others have sent it
    auto kept = [&](const char* what, auto prepare) {
      Hill h(3);
      prepare(h);
      Bytes body = junk(35);
      h.hear(from(body, GROUP, {0}));
      h.hear(from(body, GROUP, {0, 1}));
      check(h.waiting() == 1 && h.left_out == 0, what);
    };
    kept("a repeater that only hears us: kept", [](Hill& h) { h.meet(7, {}); });
    kept("a repeater with older firmware, which sends no map: kept", [](Hill& h) { h.maps.heard(Hill::key(7).data(), 0, h.SF, h.secs()); });
    kept("... or whom the others hear badly: kept", [](Hill& h) {
      h.maps.heard(Hill::key(7).data(), 0, h.SF, h.secs());
      h.meet(0, {{1, 20}, {2, 20}, {7, 1}}); h.meet(1, {{0, 20}, {2, 20}, {7, 1}});
    });
    kept("a repeater that we know only from the paths of floods: kept", [](Hill& h) { h.hear(from(junk(35), GROUP, {7})); h.wait(5000); });
    kept("repeater 3 hears the others badly: kept", [](Hill& h) { h.meet(2, {{0, 1}, {1, 1}}); });
    kept("a copy with an odd signal may be from somebody else: kept", [](Hill& h) { h.Parts::radio.snr = 12; });
    kept("somebody depends on this repeater: kept", [](Hill& h) { h.hear(frame(0, PAYLOAD_TYPE_CONTROL, ROUTED, 0, {}, {CTL_TYPE_HOME_REPEATER, 1, 2, 10, 2, 0xA1, 0xB2})); });
    kept("switched off, or in the first hours after a start: kept", [](Hill& h) { h.leave_out = false; });

    Hill h(3);
    h.maps.heard(Hill::key(7).data(), 0, h.SF, h.secs());
    h.meet(0, {{1, 20}, {2, 20}, {7, 20}}); h.meet(1, {{0, 20}, {2, 20}, {7, 20}});
    Bytes body = junk(35);
    h.hear(from(body, GROUP, {0}));
    h.hear(from(body, GROUP, {0, 1}));
    check(h.waiting() == 0 && h.left_out == 1, "a repeater with older firmware, whom both others hear well: left out");
  }
  {
    // MeshCore drops a packet that is more than 60 s late (MAX_PACKET_QUEUE_AGE_MS). A planned wait is not late.
    Hill h(3);
    h.meet(7, {});
    h.relay_wait = 30000;
    h.second_wait = 70000;
    Bytes body = junk(35);
    h.hear(from(body, GROUP, {0}));
    h.hear(from(body, GROUP, {0, 1}));
    for (int i = 0; i < 110; i++) h.wait(1000);
    check(h.Parts::radio.sent.size() == 1 && h.getNumExpired() == 0, "a second wait does not count towards the age limit of the send queue");
  }
  {
    // A person sends, and then some of the four other repeaters relay it
    auto relayed = [](Hill& h, int relays) {
      for (int i = 0; i < 400; i++) {
        h.keep();
        Bytes body = junk(35);
        h.hear(frame(0, GROUP, FLOOD, 0, {}, body));
        for (int k = 0; k < relays; k++) h.hear(from(body, GROUP, {k}));
        for (int k = 0; k < 10; k++) h.wait(5000);
      }
      return (int)h.Parts::radio.sent.size();
    };
    Hill many(4), few(4);
    int kept = relayed(many, 4);
    printf("        of 400 packets heard straight from a person, %d are relayed although all others did\n", kept);
    check(kept > 70 && kept < 130 && many.dependents.count(many.secs()) == 0, "one in four is a roll call, which everybody relays");
    kept = relayed(few, 2);
    printf("        if only 2 of them relay, %d\n", kept);
    check(kept > 380 && few.dependents.count(few.secs()) > 0, "only 2 others relay the roll calls: somebody may depend on us, so from the third one on, all are kept");
  }
  {
    // Repeater 1 sent the first copy.  Repeater 2 heard it, and reaches two that repeater 1 does not.  We reach one of those.
    Hill h(0);
    h.meet(0, {{1, 20}});
    h.meet(1, {{0, 20}, {2, 20}, {3, 20}});
    h.meet(2, {{1, 20}});
    mesh::Packet* p = h.packetFrom({0});
    check(h.maps.getTurn(h.self_id, p, h.secs()) == 2, "one that reaches more goes first: wait for one packet");
    h.meet(4, {});
    h.meet(5, {});
    check(h.maps.getTurn(h.self_id, p, h.secs()) == 0, "once we reach the most: our turn at once");
    h.maps.heard(Hill::key(7).data(), 0, h.SF, h.secs());
    check(h.maps.getTurn(h.self_id, p, h.secs()) == 0, "one old repeater among five new ones changes nothing");
    h.maps.heard(Hill::key(8).data(), 0, h.SF, h.secs());
    check(h.maps.getTurn(h.self_id, p, h.secs()) == -1, "two of them: random wait, as today, since they don't wait for others");
    FakeRepeater alone;
    check(alone.maps.getTurn(alone.self_id, p, alone.secs()) == -1, "no maps yet: random wait, as today");
  }

  printf(" 0002 private messages first, thin out group floods\n");
  {
    FakeRepeater r;
    r.thin_groups = true;
    r.hear(with_path(junk(35), GROUP, {}));
    r.hear(with_path(junk(36), TEXT, {1, 2, 3, 4, 5}));
    r.wait(5000);
    r.wait(5000);
    check(r.Parts::radio.sent.size() == 2 && ((r.Parts::radio.sent[0][0] >> PH_TYPE_SHIFT) & PH_TYPE_MASK) == TEXT,
          "a private message from far away goes before a group message from nearby");

    FakeRepeater busy_with_advert;
    busy_with_advert.thin_groups = true;
    busy_with_advert.hear(with_path(junk(PUB_KEY_SIZE + 4 + SIGNATURE_SIZE + 10), PAYLOAD_TYPE_ADVERT, {}));
    busy_with_advert.hear(with_path(junk(36), TEXT, {1, 2, 3, 4, 5}));
    busy_with_advert.wait(5000);
    busy_with_advert.wait(5000);
    check(busy_with_advert.Parts::radio.sent.size() == 2
          && ((busy_with_advert.Parts::radio.sent[0][0] >> PH_TYPE_SHIFT) & PH_TYPE_MASK) == TEXT, "and before an advert");

    auto relayed_share = [&](int type, int hops, int heard_per_minute, bool covered = true, int version = 0) {
      Hill n(3);
      if (!covered) n.meet(7, {});
      n.thin_groups = n.relay_newer = true;
      n.relay_wait = 10;
      int relayed = 0;
      for (int i = 0; i < 600; i++) {
        n.wait(60000 / heard_per_minute);
        if (i % 20 == 0) n.keep();
        Bytes body = junk(35);
        int before = n.forwarded();
        n.hear(from(body, type, hops ? std::vector<int>{0, 1} : std::vector<int>{}, version));
        relayed += n.forwarded() > before;
      }
      return relayed / 600.0;
    };
    check(relayed_share(GROUP, 2, 4) > 0.95, "quiet channel (3% load): group floods relayed");
    double busy = relayed_share(GROUP, 2, 60);
    printf("        at 40%% load, %.0f%% of group floods that everybody has are relayed\n", busy * 100);
    check(busy > 0.3 && busy < 0.6, "busy channel: about half of them relayed, without waiting for another copy");
    check(relayed_share(GROUP, 2, 60, false) == 1, "but every one of them if a neighbour may lack it");
    check(relayed_share(TEXT, 2, 60) == 1, "busy channel: every private message still relayed");
    check(relayed_share(GROUP, 0, 60) == 1, "busy channel: messages straight from the sender still relayed");
    check(relayed_share(GROUP, 2, 8, true, 1) == 1, "a version 2 packet with the same type number is not taken for a group message");
  }

  printf(" 0003 relay newer versions\n");
  {
    Bytes body = junk(50), updated = body, other = body;
    updated[0] ^= 0xFF;          // a v2 relay updated the hop field
    other.back() ^= 0xFF;        // a different packet
    FakeRepeater r;
    r.relay_newer = true;
    r.leave_out = false;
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

  {
    FakeRepeater n;
    n.relay_newer = true;
    n.relay_wait = 10;
    int relayed = 0;
    for (int i = 0; i < 600; i++) {
      n.wait(1000);
      int before = n.forwarded();
      n.hear(frame(1, 0, FLOOD, 0x41, {0x10, 0x11}, junk(50)));
      relayed += n.forwarded() > before;
    }
    check(relayed == 600, "unknown packets are relayed like version 1 floods, with no limit of their own");

    Hill h(3);
    h.relay_newer = true;
    Bytes body = junk(50);
    h.hear(from(body, 0, {0}, 1));
    h.hear(from(body, 0, {0, 1}, 1));
    check(h.waiting() == 0 && h.left_out == 1, "with 0001: also left out if everybody has it");
  }

  printf(" 0004 advert capability bits\n");
  {
    uint8_t app[MAX_ADVERT_DATA_SIZE];
    AdvertDataBuilder builder(ADV_TYPE_REPEATER, "Hilltop North", 40.1, -75.2);
    AdvertDataParser parser(app, builder.encodeTo(app));
    check(parser.isValid() && parser.getFeat1() == ADV_CAPABILITIES && std::string(parser.getName()) == "Hilltop North",
          ADV_CAPABILITIES ? "bits are sent and read back" : "no bits set: advert unchanged");
  }

  printf(" 0007 height and gain of the antenna in adverts\n");
  {
    uint8_t app[MAX_ADVERT_DATA_SIZE];
    AdvertDataBuilder builder(ADV_TYPE_REPEATER, "Hilltop North", 40.1, -75.2);
    builder.setFeat2(AdvertAntenna::aboveGround(12) | AdvertAntenna::encodeGain(5));
    AdvertDataParser parser(app, builder.encodeTo(app));
    uint16_t f = parser.getFeat2();
    check(parser.isValid() && std::string(parser.getName()) == "Hilltop North" && AdvertAntenna::getHeight(f) == 12 && !AdvertAntenna::isAboveSea(f) && AdvertAntenna::getGain(f) == 5,
          "12 m above the ground, 5 dBi");
    f = AdvertAntenna::aboveSea(1917);
    check(AdvertAntenna::isAboveSea(f) && abs(AdvertAntenna::getHeight(f) - 1917) <= 1 && AdvertAntenna::getGain(f) < 0, "1917 m above sea level, from GPS. Gain not stated");
  }

  printf(" 0006 tell the home repeater\n");
  {
    FakeRandom rng;
    auto notice = [&](std::vector<int> margins, uint8_t* out) {
      RepeaterCensus census;
      for (int i = 0; i < 5 * (int)margins.size() + 10; i++) {
        mesh::Packet p;
        int n = i % margins.size();
        Bytes raw = from(junk(35), PAYLOAD_TYPE_GRP_TXT, {5, n});
        p.readFrom(raw.data(), raw.size());
        census.onRecv(&p, margins[n], i);
      }
      int early = census.poll(rng, out, 100), len = census.poll(rng, out, 1000), again = census.poll(rng, out, 2000);
      return early || again ? -1 : len;
    };
    uint8_t out[RepeaterCensus::NOTICE_SIZE];
    check(notice({5, 12}, out) == 7 && out[0] == CTL_TYPE_HOME_REPEATER && out[3] == 12 && out[4] == 2 && out[5] == 0x11 && out[6] == 0x41,
          "hears 2 repeaters: names the better one, once, some minutes after the start");
    check(notice({5, 12, 9, 8}, out) == 0, "hears 4 well: needs none");
    check(notice({5, 1, 0, 2, 12}, out) == 7, "hears 5, but only 2 of them well: names one");
  }

#ifdef AUTO_FLOOD_LIMIT
  printf(" 0008 limit for floods, by the use of the channel\n");
  {
    auto measure = [](FakeRepeater& n, int packets, int signals) {
      n.Parts::radio.packets = packets; n.Parts::radio.signals = signals;
      for (int i = 0; i < 2000; i++) { n.Parts::millis.now += 200; n.loop(); }
      return (int)(n.getChannelUse() * 100 + .5f);
    };
    auto reach = [](FakeRepeater& n, int type, int sender = ADV_TYPE_REPEATER) {      // the most repeaters that a flood of this type may have crossed
      int most = -1;
      for (int hops = 0; hops <= 40; hops++) {
        for (int i = 0; i < 2000; i++) { n.Parts::millis.now += 200; n.loop(); }      // forget the last packet
        Bytes body = junk(130);
        body[100] = 0x80 | sender;
        Bytes ids;       // of 1 byte, so that 40 fit
        for (int i = 0; i < hops; i++) ids.push_back(0x10 + i % 7);
        int before = n.over_limit;
        n.hear(with_path(body, type, ids));
        while (n.waiting()) n.wait(500);
        if (n.over_limit == before) most = hops;
      }
      return most;
    };
    const int REQUEST = PAYLOAD_TYPE_REQ, ADVERT = PAYLOAD_TYPE_ADVERT;
    struct { int use, group, request, message, advert; } expected[] = {{0, 40, 40, 40, 16}, {29, 6, 12, 18, 1}, {58, 3, 6, 9, 0}, {86, 2, 4, 6, 0}};
    for (auto& e : expected) {
      FakeRepeater n;
      n.flood_busy = 60;
      n.relay_wait = 0;
      int use = measure(n, e.use, 0);
      check(abs(use - e.use) <= 2, "the use of the channel is measured");
      auto same = [&](int type, int sender, int want) {
        int got = reach(n, type, sender);
        if (got != want) printf("        %d%%, type %d: %d\n", e.use, type, got);
        return got == want;
      };
      check(same(GROUP, 0, e.group) && same(REQUEST, 0, e.request) && same(TEXT, 0, e.message) && same(ADVERT, ADV_TYPE_REPEATER, e.advert) && same(ADVERT, ADV_TYPE_CHAT, e.group),
            "group messages, requests, private messages, adverts of repeaters and of people go as far as they should");
    }
    FakeRepeater n;
    check(measure(n, 5, 95) == 10, "constant interference counts only as much as the packets");
    FakeRepeater m;
    check(abs(measure(m, 40, 30) - 70) <= 2, "packets on top of each other count in full");
    FakeRepeater off;
    measure(off, 90, 0);
    check(reach(off, GROUP) == 40, "switched off: no limit");
  }
#endif

#ifdef FLOOD_RESEND
  printf(" 0009 send a flood again if nobody passes it on\n");
  {
    auto start = [](FakeRepeater& n, const Bytes& body) {
      n.resend_floods = true;
      mesh::Packet* p = n.obtainNewPacket();
      p->header = PAYLOAD_TYPE_GRP_TXT << PH_TYPE_SHIFT;
      memcpy(p->payload, body.data(), p->payload_len = body.size());
      n.sendFlood(p);
      n.wait(1); n.wait(1);
      return (int)n.Parts::radio.sent.size();
    };
    Bytes body = junk(35);
    FakeRepeater a;
    int sent = start(a, body);
    a.wait(3000);
    check(sent == 1 && a.Parts::radio.sent.size() == 1 && a.waiting() == 1, "listens for a few seconds first");
    for (int i = 0; i < 60; i++) a.wait(1000);
    auto& all = a.Parts::radio.sent;
    check(all.size() == 3 && all[1] == all[0] && all[2] == all[0] && a.waiting() == 0 && a.getNumResentFlood() == 2, "then sends the same packet, at most twice more");

    FakeRepeater b;
    start(b, body);
    b.hear(from(body, GROUP, {}));
    check(b.waiting() == 1, "its own packet from somewhere else, without a repeater in the path, does not count");
    b.hear(from(junk(35), GROUP, {3})); b.hear(from(body, TEXT, {3}));
    for (int i = 0; i < 60 && b.waiting() > 1; i++) b.wait(10);
    b.hear(from(body, GROUP, {3}));
    for (int i = 0; i < 60; i++) b.wait(1000);
    int copies = 0;
    for (auto& f : b.Parts::radio.sent) copies += f == b.Parts::radio.sent[0];
    check(copies == 1, "stops as soon as a repeater is heard passing it on");

    for (int hops : {0, 1}) {
      FakeRepeater r;
      r.resend_floods = true;
      std::vector<int> path(hops, 2);
      r.hear(from(junk(35), GROUP, path));
      for (int i = 0; i < 60; i++) r.wait(1000);
      check((int)r.Parts::radio.sent.size() == 2 - hops, hops ? "the repeaters after it do not" : "the repeaters that heard the sender do it once");
    }
    FakeRepeater d;
    d.Parts::radio.airtime = 4000;
    start(d, body);
    for (int i = 0; i < 300; i++) d.wait(1000);
    check(d.Parts::radio.sent.size() == 3 && d.getNumExpired() == 0, "with slow radio settings too, where it waits for more than a minute");

    FakeRepeater c;
    c.resend_floods = true;
    c.leave_out = false;
    c.hear(from(body, GROUP, {}));
    c.hear(from(body, GROUP, {4}));
    for (int i = 0; i < 60; i++) c.wait(1000);
    check(c.Parts::radio.sent.size() == 1, "nor if another one was quicker");
  }
#endif

  printf(" 0010 the age limit of the send queue counts from when a packet is due\n");
  {
    auto flood = [](FakeRepeater& n, uint32_t delay) {
      mesh::Packet* p = n.obtainNewPacket();
      p->header = PAYLOAD_TYPE_GRP_TXT << PH_TYPE_SHIFT;
      Bytes body = junk(35);
      memcpy(p->payload, body.data(), p->payload_len = body.size());
      n.sendFlood(p, delay);
    };
    FakeRepeater a;
    flood(a, 70000);
    a.wait(70000);
    check(a.Parts::radio.sent.size() == 1 && a.getNumExpired() == 0, "a packet sent with a delay of 70 s goes out after 70 s");
    FakeRepeater b;
    flood(b, 1000);
    b.Parts::millis.now += 62000;       // it could not be sent all this time
    b.loop();
    check(b.Parts::radio.sent.size() == 0 && b.getNumExpired() == 1, "a packet that is more than 60 s late is still dropped");
  }

  printf(failures ? " %d FAILED\n" : " all passed\n", failures);
  return failures != 0;
}
