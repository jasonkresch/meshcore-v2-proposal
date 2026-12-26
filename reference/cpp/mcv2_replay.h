// Message counters that survive a restart. See "Counters" in docs/v2-spec.md.
#pragma once
#include <stdint.h>

namespace mcv2 {

const uint32_t SAVE_EVERY = 64;      // flash is written once per this many messages

// Sending side, one per contact or channel.
//
// Writing flash for every message would wear it out, and writing less often risks using a counter twice after a crash. So
// flash holds a limit that lies ahead: counters below it may have been used, and a restart begins at the limit itself.
class SendCounter {
  uint32_t next_, limit_;
public:
  explicit SendCounter(uint32_t saved = 0) : next_(saved), limit_(saved) {}

  // Returns false when all counters are used up. When 'needs_saving' is set, write 'save' to flash before sending.
  bool next(uint32_t& counter, bool& needs_saving, uint32_t& save) {
    if (next_ > 0xFFFFFFFF - 2*SAVE_EVERY) return false;
    needs_saving = next_ >= limit_;
    if (needs_saving) limit_ = next_ + SAVE_EVERY;
    save = limit_;
    counter = next_++;
    return true;
  }

  // Where to begin when the identity was restored from a backup but the counters were not. Seconds since 1 January 2024 are
  // ahead of anything used before, as long as the clock is right and there was less than one message a second.
  static uint32_t afterLoss(uint32_t unix_time) { return unix_time - 1704067200; }
};

// Receiving side, one per contact and direction. Remembers the highest counter seen, and which of the 64 up to it were seen, so
// that messages may overtake each other on the way. Call only after the tag has been checked.
//
//   if (!window.accept(counter)) return;                       // an exact repeat, or too old
//   ... send the receipt for 'counter' ...
//   if (window.firstTime(counter, back)) ... show it ...       // false: another attempt at a message we already have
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
      seen_ = shift >= 64 ? 0 : seen_ << shift;     // shifting a 64-bit value by 64 or more is undefined
      seen_ |= 1;
      top_ = counter + 1;
      return true;
    }
    uint32_t age = top_ - 1 - counter;
    if (age >= 64 || (seen_ >> age & 1)) return false;
    seen_ |= 1ULL << age;
    return true;
  }

  // Every attempt at a message has its own counter, and says how many counters back the first attempt was (0 = this is the
  // first). Marks that first counter as seen too, so that the original is ignored if it turns up late.
  bool firstTime(uint32_t counter, uint8_t back) {
    if (back == 0) return true;
    return back <= counter && accept(counter - back);
  }

  uint32_t highest() const { return top_; }
};

}  // namespace mcv2
