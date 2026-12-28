// Fresh keys now and then, so that whoever steals a device cannot read what was recorded before.
// See "Key renewal" in docs/v2-spec.md. Nearly the same as in the prototype firmware.
//
// The two sides exchange public keys inside ordinary messages. Neither has to be there when the other one writes, and nothing is lost
// if one of these messages is. This class only keeps the state of one contact. It knows nothing of packets or flash.
#pragma once
#include "mcv2_frame.h"
#include <Curve25519.h>

namespace mcv2 {

const uint8_t HAVE_YOURS = 0x80;          // in the epoch byte of an offer
const int OFFER_SIZE = 1 + 1 + 32;        // content type, epoch, public key. An ordinary first byte and content follow

const uint32_t RENEW_AFTER_SECS = 30*24*60*60, RENEW_AFTER_MESSAGES = 1000;
const uint32_t FORGET_AFTER_SECS = 7*24*60*60, FORGET_AFTER_MESSAGES = 64;

inline bool isAllZero(const uint8_t* b, size_t len) {
  uint8_t any = 0;
  while (len--) any |= *b++;
  return any == 0;
}

class Renewal {
public:
  enum Flags : uint8_t {
    OFFERING = 1,             // own_private_ belongs to the next epoch
    COMPUTED = 2,             // other_ holds the keys of the next epoch
    THEY_HAVE_OURS = 4,       // so they can compute them too
    KEEPS_OLD = 8,            // other_ holds the keys of the last epoch
    UNSAVED = 16              // there is something here that must be in flash before it is used
  };

  // All secrets are what section 3 calls 'shared'. 'long_term' is that of epoch 0, which is kept elsewhere.
  uint8_t epoch() const { return epoch_; }
  uint8_t nextEpoch() const { return epoch_ == 0x7F ? 1 : epoch_ + 1; }
  bool has(Flags f) const { return flags_ & f; }
  bool isInUse() const { return epoch_ || flags_; }
  void clear() { *this = Renewal(); }
  void saved() { flags_ &= ~UNSAVED; }

  const uint8_t* present(const uint8_t* long_term) const { return epoch_ ? present_ : long_term; }

  // What to seal a message with. The first try uses the next keys as soon as the other side can compute them. Further tries go back to
  // the present ones, which the other side has for certain, until something has shown that the next ones work.
  const uint8_t* forSending(const uint8_t* long_term, bool first_try) const {
    return has(COMPUTED) && has(THEY_HAVE_OURS) && first_try ? other_ : present(long_term);
  }

  // Keys to try on a received message. Returns NULL after the last.
  enum Which : uint8_t { PRESENT, OTHER, LONG_TERM, END };
  const uint8_t* candidate(int i, const uint8_t* long_term, Which& which) const {
    which = (Which)i;
    switch (which) {
      case PRESENT: return present(long_term);
      case OTHER: return has(COMPUTED) || has(KEEPS_OLD) ? other_ : NULL;
      case LONG_TERM: return epoch_ > 1 || (epoch_ == 1 && !has(KEEPS_OLD)) ? long_term : NULL;     // only if they have started over
      default: return NULL;
    }
  }

  // Time for new keys?  Not while the last exchange is still going on.
  bool isDue(uint32_t unix_time) const {
    if (flags_ & (OFFERING | COMPUTED | KEEPS_OLD)) return false;
    return epoch_ == 0 || messages_ >= RENEW_AFTER_MESSAGES || (unix_time > since_ && unix_time - since_ >= RENEW_AFTER_SECS);
  }

  // Makes our key pair for the next epoch, from 32 random bytes. Save this before the offer is sent.
  void begin(const uint8_t random[32]) {
    memcpy(own_private_, random, 32);
    own_private_[0] &= 0xF8;                                  // as RFC 7748 asks
    own_private_[31] = (own_private_[31] & 0x7F) | 0x40;
    flags_ |= OFFERING | UNSAVED;
    offers_ = 0;
  }

  // Is there something to put into the next message?  Three times in a row, then in every fourth, until the new keys are in use.
  bool wantsToOffer(bool first_try) {
    if (!has(OFFERING)) return false;
    if (has(COMPUTED) && has(THEY_HAVE_OURS)) return !first_try;      // the first try shows by itself that we have the keys
    uint8_t n = offers_;
    if (offers_ < 255) offers_++;
    return !first_try || n < 3 || n % 4 == 0;
  }
  // Writes OFFER_SIZE bytes
  void writeOffer(uint8_t* dest) const {
    dest[0] = 6;
    dest[1] = nextEpoch() | (has(COMPUTED) ? HAVE_YOURS : 0);
    Curve25519::eval(&dest[2], own_private_, NULL);
  }

  enum Result { NOTHING_NEW, NEEDS_KEY_PAIR, GOT_KEYS, IGNORED, STARTED_OVER };
  // An offer has arrived, inside a message sealed with 'which'. After NEEDS_KEY_PAIR, call begin() and then this again.
  Result onOffer(const uint8_t* offer, Which which, const uint8_t* long_term) {
    uint8_t n = offer[1] & 0x7F;
    const uint8_t* theirs = &offer[2];
    if (n == epoch_ && memcmp(their_mark_, theirs, 4) == 0) return NOTHING_NEW;       // the last exchange, and this was late
    if (n == 1 && epoch_ == 1 && which == OTHER) return STARTED_OVER;                 // back to the long-term key, with a new offer
    if (n != nextEpoch()) return IGNORED;
    if (!has(OFFERING)) return NEEDS_KEY_PAIR;                // whatever is left of the last epoch can go now

    if (has(COMPUTED) && memcmp(their_mark_, theirs, 4) == 0) {
      if (offer[1] & HAVE_YOURS && !has(THEY_HAVE_OURS)) flags_ |= THEY_HAVE_OURS | UNSAVED;
      return NOTHING_NEW;
    }
    uint8_t next[32];
    if (!nextSecret(next, present(long_term), own_private_, theirs, n)) return IGNORED;
    memcpy(other_, next, 32);
    detail::wipe(next, sizeof(next));
    memcpy(their_mark_, theirs, 4);
    flags_ = (flags_ & ~(KEEPS_OLD | THEY_HAVE_OURS)) | COMPUTED | UNSAVED | (offer[1] & HAVE_YOURS ? THEY_HAVE_OURS : 0);
    return GOT_KEYS;
  }

  // A message or receipt has arrived that was made with the next keys, so both sides have them
  void onNextKeysUsed(const uint8_t* long_term, uint32_t unix_time) {
    if (!has(COMPUTED)) return;
    if (epoch_ == 0) memcpy(present_, long_term, 32);
    for (int i = 0; i < 32; i++) { uint8_t b = present_[i]; present_[i] = other_[i]; other_[i] = b; }
    detail::wipe(own_private_, sizeof(own_private_));
    epoch_ = nextEpoch();
    flags_ = KEEPS_OLD | UNSAVED;
    since_ = unix_time;
    messages_ = 0;
  }

  void onMessage() { if (messages_ < 0xFFFF) messages_++; }      // sent or received

  // Call now and then. The old keys are needed only for messages that were still on their way.
  void forgetOldKeys(uint32_t unix_time) {
    if (has(KEEPS_OLD) && (messages_ >= FORGET_AFTER_MESSAGES || (unix_time > since_ && unix_time - since_ >= FORGET_AFTER_SECS))) {
      detail::wipe(other_, sizeof(other_));
      flags_ = (flags_ & ~KEEPS_OLD) | UNSAVED;
    }
  }

  // shared' = HKDF(salt = shared, secret = X25519(fresh keys), info = "MeshCore v2 epoch" | epoch). Returns false for an invalid key.
  static bool nextSecret(uint8_t dest[32], const uint8_t shared[32], const uint8_t own_private[32], const uint8_t their_public[32], uint8_t epoch) {
    uint8_t secret[32], info[18];
    bool ok = Curve25519::eval(secret, own_private, their_public) && !isAllZero(secret, 32);
    if (ok) {
      memcpy(info, "MeshCore v2 epoch", 17);
      info[17] = epoch;
      detail::hkdf32(dest, shared, secret, info, sizeof(info));
    }
    detail::wipe(secret, sizeof(secret));
    return ok;
  }

private:
  uint8_t epoch_ = 0, flags_ = 0, offers_ = 0;
  uint8_t their_mark_[4] = {};            // start of the public key that other_ was computed with
  uint16_t messages_ = 0;                 // since the present epoch began
  uint32_t since_ = 0;
  uint8_t present_[32] = {};              // unless epoch 0
  uint8_t other_[32] = {};
  uint8_t own_private_[32] = {};
};

}  // namespace mcv2
