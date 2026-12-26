// When may a node send version 2 packets as such, instead of inside version 1? See docs/stage-2.md.
#pragma once
#include <stdint.h>

namespace mcv2 {

enum class Area : uint8_t { DORMANT, TRIAL, ON };

struct DayReport {
  int repeaters_seen;        // distinct repeaters whose ID appeared in the paths of received packets, past 7 days
  int repeaters_ready;       // of those, how many advertise ADV_CAP_RELAYS_NEWER and ADV_CAP_V2_NATIVE_OK
  int plain_adverts;         // trial: adverts sent as version 1 that arrived, past 7 days
  int native_adverts;        // trial: adverts sent as version 2 that arrived, past 7 days
};

// One advert in four is sent as version 2 during a trial, so one third as many should arrive.
const int NATIVE_ADVERT_EVERY = 4;

class AreaSwitch {
  Area state_ = Area::DORMANT;
  int good_days_ = 0;
  bool owner_allows_ = true;

  static int percent(long part, long whole) { return whole > 0 ? 100 * part / whole : 0; }

public:
  static const int MIN_REPEATERS = 3, MIN_NATIVE_ADVERTS = 50, DAYS = 7;
  static const int START_TRIAL = 60, STOP_TRIAL = 50, TURN_ON = 95, TURN_OFF = 85;    // percent

  Area state() const { return state_; }

  void setOwnerAllows(bool allows) {
    owner_allows_ = allows;
    if (!allows) { state_ = Area::DORMANT; good_days_ = 0; }
  }

  // Call once a day.
  void update(const DayReport& r) {
    if (!owner_allows_) return;
    int ready = r.repeaters_seen >= MIN_REPEATERS ? percent(r.repeaters_ready, r.repeaters_seen) : 0;
    int arriving = percent((long)r.native_adverts * (NATIVE_ADVERT_EVERY - 1), r.plain_adverts);

    if (ready < STOP_TRIAL) { state_ = Area::DORMANT; good_days_ = 0; return; }
    bool good = false;
    switch (state_) {
      case Area::DORMANT: good = ready >= START_TRIAL; break;
      case Area::TRIAL:   good = arriving >= TURN_ON && r.native_adverts >= MIN_NATIVE_ADVERTS; break;
      case Area::ON:
        if (arriving < TURN_OFF && r.native_adverts + r.plain_adverts >= MIN_NATIVE_ADVERTS) state_ = Area::TRIAL;
        break;
    }
    good_days_ = good ? good_days_ + 1 : 0;
    if (good_days_ >= DAYS) {
      state_ = state_ == Area::DORMANT ? Area::TRIAL : Area::ON;
      good_days_ = 0;
    }
  }
};

enum class SendAs : uint8_t { V1, V2_IN_V1, V2_NATIVE };

struct Recipient {
  bool reads_v2;              // from the contact's signed advert
  bool has_sent_v2;           // it has sent a valid version 2 message before
  bool route_known;
  bool route_all_ready;       // every repeater on the route advertises both capabilities
};

// 'attempt' counts from 0. A native attempt that is not confirmed is repeated inside a version 1 packet.
inline SendAs chooseFormat(const Recipient& r, Area area, int attempt) {
  if (!r.reads_v2 && !r.has_sent_v2) return SendAs::V1;       // never fall back to version 1 for somebody who has used version 2
  bool native_ok = r.route_known ? r.route_all_ready : area == Area::ON;
  return native_ok && attempt == 0 ? SendAs::V2_NATIVE : SendAs::V2_IN_V1;
}

}  // namespace mcv2
