// In which form does a private message leave? In version 1, in version 2 carried inside version 1, or as a native version 2 packet.
// See docs/stage-2.md. Group messages always go inside version 1: they have no receipts, so nobody would notice if an old repeater
// had dropped one.
#pragma once
#include <stdint.h>

namespace mcv2 {

// Capability bits in signed adverts, as in patches/0004
const uint16_t CAP_VERSION_MASK = 0x000F, CAP_RELAYS_NEWER = 0x0010, CAP_V2_IN_V1 = 0x0020, CAP_V2_NATIVE_OK = 0x0040;

// Can native packets go over this repeater? It has to understand version 2. One that merely passes on versions it does not know
// leaves its link out of the route cost and the hop list, which makes routes through it look too good.
inline bool readyForNative(uint16_t caps) { return (caps & CAP_VERSION_MASK) >= 2 && (caps & CAP_V2_NATIVE_OK); }

// How often is the first flood of a message to one contact native? One in 2^level. A native flood brings back a better route, but gets
// only as far as there are new repeaters. So the receipts decide: each native flood that is confirmed halves the interval, and each one
// that is not doubles it. With few new repeaters around either of the two, seven carried floods go first.
class FloodChoice {
  bool known_ = false;
  int level_ = 0;
  uint8_t count_ = 0;

public:
  static const int MAX_LEVEL = 5, CAUTIOUS = 3;

  int level() const { return level_; }

  // 'most_are_new': of the repeaters that we hear, and also of those that the contact hears. It says so in every message.
  bool next(bool most_are_new) {
    if (!known_) {
      known_ = true;
      level_ = most_are_new ? 0 : CAUTIOUS;
      count_ = most_are_new ? 0 : 1;
    }
    return count_++ % (1 << level_) == 0;
  }
  void onResult(bool confirmed) {
    if (confirmed ? level_ > 0 : level_ < MAX_LEVEL) level_ += confirmed ? -1 : 1;
  }
};

enum class SendAs : uint8_t { V1, V2_IN_V1, V2_NATIVE };

struct Recipient {
  uint16_t caps;              // from the contact's signed advert; 0 if it has none
  bool has_sent_v2;           // it has sent a valid version 2 message before
  bool new_around;            // and said that most repeaters around it are new
  bool route_known;
  bool route_all_ready;       // every repeater on the route is readyForNative(), or a native flood has come by this route
  FloodChoice floods;
};

// 'attempt' counts from 0. A native attempt that is not confirmed is repeated inside a version 1 packet.
inline SendAs chooseFormat(Recipient& to, bool owner_allows_native, bool new_around_us, int attempt) {
  // Never fall back to version 1 for somebody who has used version 2. Otherwise an attacker could bring that about by
  // getting rid of version 2 packets.
  if (!(to.caps & CAP_V2_IN_V1) && !to.has_sent_v2) return SendAs::V1;
  if (attempt > 0 || !owner_allows_native || (to.caps & CAP_VERSION_MASK) < 2) return SendAs::V2_IN_V1;
  bool native = to.route_known ? to.route_all_ready : to.has_sent_v2 && to.floods.next(new_around_us && to.new_around);
  return native ? SendAs::V2_NATIVE : SendAs::V2_IN_V1;
}

}  // namespace mcv2
