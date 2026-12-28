// When may a node send a private message as a native version 2 packet, instead of inside version 1? See docs/stage-2.md.
// Group messages always go inside version 1: they have no receipts, so nobody would notice if an old repeater had dropped one.
#pragma once
#include <stdint.h>

namespace mcv2 {

// Capability bits in signed adverts, as in patches/0004
const uint16_t CAP_VERSION_MASK = 0x000F, CAP_RELAYS_NEWER = 0x0010, CAP_V2_IN_V1 = 0x0020, CAP_V2_NATIVE_OK = 0x0040;

// Does a repeater count towards version 2 in its area? It has to understand version 2. One that merely passes on versions it
// does not know leaves its link out of the route cost and the hop list, which makes routes through it look too good.
inline bool readyForNative(uint16_t caps) { return (caps & CAP_VERSION_MASK) >= 2 && (caps & CAP_V2_NATIVE_OK); }

enum class Area : uint8_t { DORMANT, TRIAL, ON };

struct Report {
  int repeaters_seen;        // distinct repeaters whose ID appeared in the paths of received packets, past 7 days
  int repeaters_ready;       // of those, how many are readyForNative()
  int plain_adverts;         // adverts sent as version 1 that arrived, past 28 days or since the trial began
  int native_adverts;        // the same for adverts sent as version 2
};

// During a trial, one advert in four is sent as version 2, so one third as many of those should arrive.
const int NATIVE_ADVERT_EVERY = 4;

// Each node runs this for itself. Repeaters send an advert only every 47 hours, so evidence comes in slowly, and chance alone
// moves the counts a lot. That is why arrivals are judged over 28 days, with a wide gap between turning on and off, and why
// one bad day changes nothing. simulator/switching.c shows what happens with shorter windows and tighter limits: areas that
// work perfectly never turn on, or keep switching back and forth.
class AreaSwitch {
  Area state_ = Area::DORMANT;
  int days_ = 0;                // days in a row that spoke for the next change of state
  bool owner_allows_ = true;

  void enter(Area a) { state_ = a; days_ = 0; }

public:
  static const int DAYS = 7;                                  // for every change of state except to DORMANT
  static const int MIN_REPEATERS = 3, MIN_NATIVE_ADVERTS = 30;
  static const int START_TRIAL = 95, STOP_TRIAL = 90;         // percent of repeaters ready
  static const int TURN_ON = 90, TURN_OFF = 75;               // native arrivals as a percentage of what plain adverts achieve

  Area state() const { return state_; }

  void setOwnerAllows(bool allows) {
    owner_allows_ = allows;
    if (!allows) enter(Area::DORMANT);
  }
  bool ownerAllows() const { return owner_allows_; }

  // Call once a day.
  void update(const Report& r) {
    if (!owner_allows_) return;
    int ready = r.repeaters_seen >= MIN_REPEATERS ? 100L * r.repeaters_ready / r.repeaters_seen : 0;
    if (ready < STOP_TRIAL) { enter(Area::DORMANT); return; }

    // Without plain adverts there is nothing to compare with, so such a day speaks for neither side.
    bool comparable = r.plain_adverts > 0;
    long arriving = comparable ? 100L * r.native_adverts * (NATIVE_ADVERT_EVERY - 1) / r.plain_adverts : 0;

    switch (state_) {
      case Area::DORMANT:
        days_ = ready >= START_TRIAL ? days_ + 1 : 0;
        if (days_ >= DAYS) enter(Area::TRIAL);
        break;
      case Area::TRIAL:
        days_ = comparable && r.native_adverts >= MIN_NATIVE_ADVERTS && arriving >= TURN_ON ? days_ + 1 : 0;
        if (days_ >= DAYS) enter(Area::ON);
        break;
      case Area::ON:
        days_ = comparable && arriving < TURN_OFF ? days_ + 1 : 0;
        if (days_ >= DAYS) enter(Area::TRIAL);
        break;
    }
  }
};

enum class SendAs : uint8_t { V1, V2_IN_V1, V2_NATIVE };

struct Recipient {
  uint16_t caps;              // from the contact's signed advert; 0 if it has none
  bool has_sent_v2;           // it has sent a valid version 2 message before
  bool route_known;
  bool route_all_ready;       // every repeater on the route is readyForNative()
};

// 'attempt' counts from 0. A native attempt that is not confirmed is repeated inside a version 1 packet.
inline SendAs chooseFormat(const Recipient& to, const AreaSwitch& here, int attempt) {
  // Never fall back to version 1 for somebody who has used version 2. Otherwise an attacker could bring that about by
  // getting rid of version 2 packets.
  if (!(to.caps & CAP_V2_IN_V1) && !to.has_sent_v2) return SendAs::V1;
  bool way_is_ready = to.route_known ? to.route_all_ready : here.state() == Area::ON;
  bool native = attempt == 0 && way_is_ready && here.ownerAllows() && (to.caps & CAP_VERSION_MASK) >= 2;
  return native ? SendAs::V2_NATIVE : SendAs::V2_IN_V1;
}

}  // namespace mcv2
