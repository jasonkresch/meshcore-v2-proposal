// Message counters that survive a restart. See "Counters" in docs/v2-spec.md.
#pragma once
#include <stdint.h>

namespace mcv2 {

const uint32_t SAVE_EVERY = 64;      // flash is written once per this many messages

// Sending side. Counters below 'reserved' may already have been used, so a restart begins there.
class SendCounter {
  uint32_t next_, reserved_;
public:
  explicit SendCounter(uint32_t saved = 0) : next_(saved), reserved_(saved) {}

  // Returns false when all counters are used up. Set 'save' in flash before sending whenever needs_saving is true.
  bool next(uint32_t& counter, bool& needs_saving, uint32_t& save) {
    if (next_ > 0xFFFFFFFF - 2*SAVE_EVERY) return false;
    needs_saving = next_ >= reserved_;
    if (needs_saving) reserved_ = next_ + SAVE_EVERY;
    save = reserved_;
    counter = next_++;
    return true;
  }
};

// Receiving side, one per contact and direction. Call only after the tag has been checked.
//
// Save highest() with the contact. A few seconds' delay is fine for chat: at worst, a message accepted just before a crash
// could be shown twice. If a message triggers an action, save first and act second.
class ReplayWindow {
  uint32_t top_;        // one above the highest counter seen; 0 = none yet
  uint64_t seen_;       // bit n: counter top_ - 1 - n was seen
public:
  // After a restart, everything up to the saved value is refused, because it may have been seen before.
  explicit ReplayWindow(uint32_t saved = 0) : top_(saved), seen_(~0ULL) {}

  bool accept(uint32_t counter) {
    if (counter == 0xFFFFFFFF) return false;        // never sent, and would wrap 'top_'
    if (counter >= top_) {
      uint32_t shift = counter + 1 - top_;
      seen_ = shift >= 64 ? 0 : seen_ << shift;
      seen_ |= 1;
      top_ = counter + 1;
      return true;
    }
    uint32_t age = top_ - 1 - counter;
    if (age >= 64 || (seen_ >> age & 1)) return false;
    seen_ |= 1ULL << age;
    return true;
  }

  uint32_t highest() const { return top_; }
};

}  // namespace mcv2
