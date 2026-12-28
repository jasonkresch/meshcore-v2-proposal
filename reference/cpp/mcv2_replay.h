// Message counters that survive a restart. See "Counters" in docs/v2-spec.md. The same as in the prototype firmware.
#pragma once
#include <stdint.h>

namespace mcv2 {

const uint32_t SAVE_AHEAD = 600;          // flash is written at most once in this many counters, so usually once in ten minutes
const uint32_t EPOCH_2024 = 1704067200;   // 1 January 2024

// Sending side, one per contact or channel.
//
// A counter is the time in seconds, or one more than the last if that is higher. So a device that has lost its storage does not fall
// behind, and two devices with the same identity do not get in each other's way, as long as their clocks are right. A wrong clock does
// no harm by itself, as counters never go back.
//
// Writing flash for every message would wear it out, and writing less often risks using a counter twice after a crash. So flash holds
// a limit that lies ahead: counters below it may have been used, and a restart begins at the limit itself.
class SendCounter {
  uint32_t next_, limit_;     // both 0 = nothing sent yet
public:
  explicit SendCounter(uint32_t saved = 0) : next_(saved), limit_(saved) {}

  // Returns 0 when all counters are used up. If the result is not below limit(), call raiseLimit(), and write that to flash before
  // the counter is used.
  uint32_t peek(uint32_t unix_time) const {
    uint32_t now = unix_time > EPOCH_2024 ? unix_time - EPOCH_2024 : 1;
    if (now >= 0x80000000) now = 1;       // the year 2092: a broken clock, which must not use up the counters
    uint32_t c = next_ > now ? next_ : now;
    return c > 0xFFFFFFFF - 2*SAVE_AHEAD ? 0 : c;
  }
  void use(uint32_t counter) { next_ = counter + 1; }
  void raiseLimit(uint32_t counter) { limit_ = counter + SAVE_AHEAD; }
  void setLimit(uint32_t limit) { limit_ = limit; }
  uint32_t limit() const { return limit_; }
  uint32_t next() const { return next_; }
};

// Receiving side, one per contact and direction. Remembers the highest counters seen, so that messages may overtake each other on the
// way. Anything lower than all of them is refused, because it may be old. Call only after the tag has been checked.
//
// Save highest() with the contact. A few seconds' delay is fine for chat: at worst, a message accepted just before a crash could be
// shown twice. If a message triggers an action, save first and act second.
class ReplayWindow {
public:
  static const int SIZE = 6;

  // After a restart, everything up to the saved value is refused, because it may have been seen before.
  explicit ReplayWindow(uint32_t saved = 0) { for (uint32_t& s : seen_) s = saved; }

  bool accept(uint32_t counter) {
    if (counter == 0xFFFFFFFF || counter <= seen_[SIZE - 1]) return false;      // seen_ goes down, so the last is the lowest
    for (uint32_t s : seen_) if (s == counter) return false;
    int i = SIZE - 1;
    for (; i > 0 && seen_[i - 1] < counter; i--) seen_[i] = seen_[i - 1];
    seen_[i] = counter;
    return true;
  }
  uint32_t highest() const { return seen_[0]; }

private:
  uint32_t seen_[SIZE];
};

}  // namespace mcv2
