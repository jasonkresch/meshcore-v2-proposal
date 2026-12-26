// Neighbour map: how well a repeater and its neighbours hear each other. Shared with nodes in range, never relayed.
// See "Neighbour map" in docs/stage-1.md.
//
// Links are often lopsided. A repeater on a tower with a strong transmitter is heard far away, but may not hear the answer.
// So a map lists both directions: what its sender measures, and what each neighbour has reported back. With that, one map
// is enough to judge a detour through its sender, even when the hop after it is too far away to be heard from here.
#pragma once
#include <stdint.h>
#include <string.h>

namespace mcv2 {

const uint8_t CONTROL_NEIGHBOUR_MAP = 0xA0;     // unused sub-type of version 1's zero-hop control packets
const int MAX_LINKS = 24;                       // keeps body and signature within version 1's largest payload (184 bytes)
const int LINK_SIZE = 4;
const int MAP_HEAD_SIZE = 8;
const int NOT_REPORTED = -128;

struct NodeId {
  uint8_t b[2];
  bool operator==(const NodeId& o) const { return b[0] == o.b[0] && b[1] == o.b[1]; }
};

// One line of a map. Margins are in dB above the weakest signal the radio can decode, averaged over what was heard.
struct Link {
  NodeId id;
  int8_t in;            // how well the map's sender hears this neighbour
  int8_t out;           // how well this neighbour hears the map's sender, from its own map. NOT_REPORTED for old firmware
};

// Body to be signed: sub-type and count, own ID, time (4 bytes), then the links. A 64-byte signature follows it.
// 'dest' needs room for MAP_HEAD_SIZE + MAX_LINKS * LINK_SIZE bytes.
inline int encodeMap(uint8_t* dest, NodeId self, uint32_t time, const Link* links, int count) {
  if (count > MAX_LINKS) count = MAX_LINKS;     // the caller should put the best links first
  if (count < 0) count = 0;
  int n = 0;
  dest[n++] = CONTROL_NEIGHBOUR_MAP;
  dest[n++] = count;
  dest[n++] = self.b[0];
  dest[n++] = self.b[1];
  for (int i = 0; i < 4; i++) dest[n++] = time >> 8*i;
  for (int i = 0; i < count; i++) {
    dest[n++] = links[i].id.b[0];
    dest[n++] = links[i].id.b[1];
    dest[n++] = links[i].in;
    dest[n++] = links[i].out;
  }
  return n;
}

// Returns the number of links, or -1 if the body is malformed. Check the signature, and that 'time' is newer than that of the
// last map from the same node, before using any of it.
inline int decodeMap(const uint8_t* src, int len, NodeId& from, uint32_t& time, Link links[MAX_LINKS]) {
  if (len < MAP_HEAD_SIZE || src[0] != CONTROL_NEIGHBOUR_MAP || src[1] > MAX_LINKS || len < MAP_HEAD_SIZE + LINK_SIZE*src[1]) return -1;
  from = {{src[2], src[3]}};
  time = 0;
  for (int i = 0; i < 4; i++) time |= (uint32_t)src[4 + i] << 8*i;
  for (int i = 0; i < src[1]; i++) {
    const uint8_t* p = &src[MAP_HEAD_SIZE + LINK_SIZE*i];
    links[i] = {{{p[0], p[1]}}, (int8_t)p[2], (int8_t)p[3]};
  }
  return src[1];
}

// The latest map from each neighbour, as one repeater keeps them.
template <int MAX_NEIGHBOURS>
class NeighbourMaps {
  struct Entry { NodeId id; uint32_t heard_at; uint8_t count; Link links[MAX_LINKS]; } entries_[MAX_NEIGHBOURS];
  int used_ = 0;

  // Weakest direction that matters on the way self -> via -> next, judged from via's map alone. NOT_REPORTED if a link is missing.
  static int marginThrough(const Entry& via, NodeId self, NodeId next) {
    int first = NOT_REPORTED, second = NOT_REPORTED;
    for (int i = 0; i < via.count; i++) {
      const Link& link = via.links[i];
      if (link.id == self) first = link.in;
      // An old repeater never says how well it hears others. Go by the opposite direction then, with an allowance.
      if (link.id == next) second = link.out != NOT_REPORTED ? link.out : link.in - ONE_WAY_ALLOWANCE;
    }
    return first < second ? first : second;
  }

public:
  static const uint32_t MAX_AGE_SECS = 100 * 60;    // maps come about twice an hour, so this forgives two lost ones
  static const int MIN_MARGIN = 3;                  // dB. Below this, a link fails too often to be worth a detour
  static const int ONE_WAY_ALLOWANCE = 3;           // dB

  void store(NodeId from, uint32_t now, const Link* links, int count) {
    if (count < 0) return;                          // so that decodeMap()'s result can be passed on unchecked
    if (count > MAX_LINKS) count = MAX_LINKS;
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

  // Call when a neighbour did not answer three tries. Its next map brings it back.
  void forget(NodeId id) {
    for (int i = 0; i < used_; i++) if (entries_[i].id == id) { entries_[i] = entries_[--used_]; return; }
  }

  // 'silent' did not pass a packet on. Finds the neighbour that best joins us to 'next', the hop after it.
  // 'route' is the packet's whole route, so that no repeater is used twice. Returns false if nobody qualifies.
  bool findDetour(NodeId self, NodeId silent, NodeId next, const NodeId* route, int route_len, uint32_t now, NodeId& best) const {
    int best_margin = MIN_MARGIN;
    bool found = false;
    for (int i = 0; i < used_; i++) {
      const Entry& via = entries_[i];
      bool skip = via.id == silent || via.id == next || via.id == self || now - via.heard_at >= MAX_AGE_SECS;
      for (int r = 0; r < route_len; r++) skip |= route[r] == via.id;
      if (skip) continue;
      int margin = marginThrough(via, self, next);
      if (margin > best_margin) { best_margin = margin; best = via.id; found = true; }
    }
    return found;
  }
};

}  // namespace mcv2
