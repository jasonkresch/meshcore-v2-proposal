// What does an existing repeater do with every kind of packet that the prototype firmware sends?
//
// every_packet.txt was recorded from the prototype, see record_packets.py. Each packet goes to a repeater that hears it by chance, or
// that is the next one on its route. Afterwards the repeater must still work. run.sh builds this with checks for memory errors.
#include "fake_node.h"
#include <fstream>
#include <map>

// run.sh finds these out from the source of the release
#ifndef LONG_IDS
#define LONG_IDS 0          // since 1.14: passes on packets with IDs of 2 or 3 bytes
#endif
#ifndef REGIONS
#define REGIONS 0           // since 1.5: understands region codes
#endif
#ifndef SHORT_ACKS
#define SHORT_ACKS 0        // 1.7.4 to 1.15: passes on only 4 bytes of an ACK
#endif

static std::map<std::string, std::pair<int, int>> results;      // right, wrong

static bool works(FakeRepeater& r) {
  size_t before = r.Parts::radio.sent.size();
  r.hear(frame(0, PAYLOAD_TYPE_GRP_TXT, FLOOD, 0, {}, junk(35)));
  for (int i = 0; i < 3; i++) r.wait(3000);
  return r.Parts::radio.sent.size() == before + 1;
}

static void tryOut(const Bytes& f) {
  int version = f[0] >> PH_VER_SHIFT, type = f[0] >> PH_TYPE_SHIFT & PH_TYPE_MASK, route = f[0] & PH_ROUTE_MASK;
  bool region = route == 0 || route == 3, flood = route < 2;
  int at = region ? 5 : 1, size = (f[at] >> 6) + 1, count = f[at] & 63;
  Bytes path(f.begin() + at + 1, f.begin() + at + 1 + size*count), body(f.begin() + at + 1 + size*count, f.end());

  Bytes id{0xA0, 0xB2};                               // even numbers, which no path below contains
  if (!flood && count) for (int i = 0; i < size && i < 2; i++) id[i] = path[i];
  FakeRepeater r(id[0], id[1]);
  r.hear(f);
  for (int i = 0; i < 8; i++) r.wait(3000);

  bool passes_on = version == 0 && type != 0x0B && (flood || count) && (size == 1 || LONG_IDS) && (!region || REGIONS);
  bool ok;
  if (passes_on) {
    Bytes want(f.begin(), f.begin() + at + 1);
    if (flood) {
      want[at]++;
      want.insert(want.end(), path.begin(), path.end());
      want.insert(want.end(), id.begin(), id.begin() + size);
    } else {
      want[at]--;
      want.insert(want.end(), path.begin() + size, path.end());
    }
    if (type == PAYLOAD_TYPE_ACK && !flood && SHORT_ACKS) body.resize(4);
    want.insert(want.end(), body.begin(), body.end());
    ok = r.Parts::radio.sent.size() == 1 && r.Parts::radio.sent[0] == want;
  } else {
    ok = r.Parts::radio.sent.empty();
  }
  std::string what = version ? "native version 2" : type == 0x0B ? "neighbour map or notice" : type == PAYLOAD_TYPE_GRP_DATA ? "carried version 2, group data" : "ordinary version 1";
  what += std::string(flood ? ", flood" : count ? ", routed" : ", no hops") + (size > 1 ? ", long IDs" : "") + (region ? ", region" : "") + (passes_on ? ": passed on unchanged" : ": ignored");
  auto& result = results[what];
  (ok && works(r) ? result.first : result.second)++;
}

int main(int argc, char** argv) {
  std::ifstream in(argv[1]);
  std::string line;
  while (std::getline(in, line)) {
    Bytes f;
    for (size_t i = line.find('|') + 1; i + 1 < line.size(); i += 2) f.push_back(std::stoi(line.substr(i, 2), nullptr, 16));
    tryOut(f);
    if ((f[0] & PH_ROUTE_MASK) == ROUTE_TYPE_FLOOD && f.size() + 4 <= 255) {      // the same with a region
      Bytes scoped{(uint8_t)(f[0] & ~PH_ROUTE_MASK), 0x12, 0x34, 0, 0};
      scoped.insert(scoped.end(), f.begin() + 1, f.end());
      tryOut(scoped);
    }
  }
  // the longest payloads and paths
  for (int size : {1, 2}) for (int hops : {0, 1, 40, 62}) for (int payload : {30, 100, 184}) {
    if (hops*size > 62 || 2 + hops*size + payload > 255) continue;
    Bytes path = junk(hops*size), body = junk(payload);
    for (auto& x : path) x |= 1;
    body[0] = 0xF2; body[1] = 0x44;
    tryOut(frame(0, PAYLOAD_TYPE_GRP_DATA, FLOOD, (size - 1) << 6 | hops, path, body));
    if (hops) tryOut(frame(0, PAYLOAD_TYPE_GRP_DATA, ROUTED, (size - 1) << 6 | hops, path, body));
  }
  int right = 0;
  for (auto& [what, n] : results) {
    right += n.first;
    if (n.second) check(false, (what + ", " + std::to_string(n.second) + " times not").c_str());
    else if (getenv("VERBOSE")) printf("  ok    %3d %s\n", n.first, what.c_str());
  }
  printf(failures ? "  %d kinds FAILED\n" : "  all %d packets as expected\n", failures ? failures : right);
  return failures != 0;
}
