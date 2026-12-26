// Neighbour map: who a repeater hears, shared with direct neighbours only. See docs/stage-1.md.
#pragma once
#include <stdint.h>
#include <string.h>

namespace mcv2 {

const uint8_t CONTROL_NEIGHBOUR_MAP = 0xA0;     // unused sub-type of version 1's zero-hop control packets
const int MAX_LINKS = 24;
const int NO_SIGNAL = -128;

struct NodeId {
  uint8_t b[2];
  bool operator==(const NodeId& o) const { return b[0] == o.b[0] && b[1] == o.b[1]; }
};

struct Link {
  NodeId id;
  int8_t margin;        // dB above the weakest signal the radio can decode, averaged over what was heard
};

// Body to be signed: sub-type and count, own ID, time (4 bytes), then 3 bytes per link. A 64-byte signature follows it.
inline int encodeMap(uint8_t* dest, NodeId self, uint32_t time, const Link* links, int count) {
  if (count > MAX_LINKS) count = MAX_LINKS;
  int n = 0;
  dest[n++] = CONTROL_NEIGHBOUR_MAP;
  dest[n++] = count;
  dest[n++] = self.b[0];
  dest[n++] = self.b[1];
  for (int i = 0; i < 4; i++) dest[n++] = time >> 8*i;
  for (int i = 0; i < count; i++) {
    dest[n++] = links[i].id.b[0];
    dest[n++] = links[i].id.b[1];
    dest[n++] = links[i].margin;
  }
  return n;
}

// Returns the number of links, or -1 if the body is malformed.
inline int decodeMap(const uint8_t* src, int len, NodeId& from, uint32_t& time, Link links[MAX_LINKS]) {
  if (len < 8 || src[0] != CONTROL_NEIGHBOUR_MAP || src[1] > MAX_LINKS || len < 8 + 3*src[1]) return -1;
  from = {{src[2], src[3]}};
  time = 0;
  for (int i = 0; i < 4; i++) time |= (uint32_t)src[4 + i] << 8*i;
  for (int i = 0; i < src[1]; i++) links[i] = {{{src[8 + 3*i], src[9 + 3*i]}}, (int8_t)src[10 + 3*i]};
  return src[1];
}

// What one repeater knows: the latest map from each neighbour. A map lists what its sender hears.
template <int MAX_NEIGHBOURS>
class NeighbourMap {
  struct Entry { NodeId id; uint32_t heard_at; uint8_t count; Link links[MAX_LINKS]; } entries_[MAX_NEIGHBOURS];
  int used_ = 0;

  const Entry* find(NodeId id, uint32_t now) const {
    for (int i = 0; i < used_; i++) if (entries_[i].id == id && now - entries_[i].heard_at < MAX_AGE_SECS) return &entries_[i];
    return nullptr;
  }

public:
  static const uint32_t MAX_AGE_SECS = 40 * 60;     // maps are sent about twice an hour

  void store(NodeId from, uint32_t now, const Link* links, int count) {
    Entry* e = nullptr;
    for (int i = 0; i < used_ && !e; i++) if (entries_[i].id == from) e = &entries_[i];
    if (!e && used_ < MAX_NEIGHBOURS) e = &entries_[used_++];
    if (!e) {                                       // full: replace the one not heard for longest
      e = &entries_[0];
      for (int i = 1; i < used_; i++) if ((int32_t)(entries_[i].heard_at - e->heard_at) < 0) e = &entries_[i];
    }
    e->id = from;
    e->heard_at = now;
    e->count = count;
    memcpy(e->links, links, count * sizeof(Link));
  }

  // How well 'to' hears 'from', by 'to's own report.
  int margin(NodeId from, NodeId to, uint32_t now) const {
    const Entry* e = find(to, now);
    if (e) for (int i = 0; i < e->count; i++) if (e->links[i].id == from) return e->links[i].margin;
    return NO_SIGNAL;
  }

  // 'silent' did not pass a packet on. Finds a neighbour that hears us and is heard by 'next', the hop after it.
  // 'route' is the packet's whole route, so that no repeater is used twice. Returns false if nobody qualifies.
  bool findDetour(NodeId self, NodeId silent, NodeId next, const NodeId* route, int route_len, uint32_t now, NodeId& best) const {
    int best_margin = 3;                            // both links need more than this, in dB
    bool found = false;
    for (int i = 0; i < used_; i++) {
      NodeId c = entries_[i].id;
      bool skip = c == silent || c == next || c == self;
      for (int r = 0; r < route_len; r++) skip |= route[r] == c;
      if (skip) continue;
      int in = margin(self, c, now), out = margin(c, next, now), weakest = in < out ? in : out;
      if (weakest > best_margin) { best_margin = weakest; best = c; found = true; }
    }
    return found;
  }
};

}  // namespace mcv2
