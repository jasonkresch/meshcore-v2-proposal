// MeshCore version 2: keys, sealing, receipts and the version 1 carrier. See docs/v2-spec.md.
//
// DRAFT. Not reviewed by a cryptographer. For study, not for protecting real messages.
// Uses the AES128 and SHA256 classes of the Crypto library that MeshCore already links. Allocates nothing on the heap.
//
// Sending:    messageKeys() once per contact and direction, then seal(), then a native frame or wrapCarrier().
// Receiving:  unwrapCarrier() if it came inside version 1, then open(), then ReplayWindow in mcv2_replay.h, then receipt().
// Fresh keys now and then: mcv2_renewal.h.
#pragma once
#include <AES.h>
#include <SHA256.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace mcv2 {

enum Kind : uint8_t { MESSAGE = 0, GROUP = 1, RECEIPT = 2, ROUTE = 3, BROKEN = 4, ADVERT = 5, HOP_RECEIPT = 6, LOCAL = 7 };

const uint8_t VERSION_BITS = 1 << 6;       // header bits 6-7
const uint8_t CARRIER_MARKER = 0xF2;       // proposed; to be agreed
const int TAG_SIZE = 8;
const int HEAD_SIZE = 8;                   // to (2), from (2), counter (4)
const int OVERHEAD = HEAD_SIZE + TAG_SIZE;
const int RECEIPT_SIZE = 8;
const int MAX_TEXT = 166;                  // plaintext, including its first type byte. Fills version 1's largest payload

// The first plaintext byte: what follows it. Its high half is reserved, and 0.
enum Content : uint8_t { TEXT = 0, TIMED_TEXT = 1, REQUEST = 2, RESPONSE = 3, ROUTES = 4, SIGNED_TEXT = 5, RENEWAL = 6, GROUP_DATA = 7 };

struct Keys {
  uint8_t mac[16];      // integrity tag
  uint8_t enc[16];      // encryption
  uint8_t third[16];    // receipts between two people, or the channel hint in a group
};

namespace detail {

// HKDF-SHA256 (RFC 5869), written out for exactly 48 bytes of output. Takes the caller's hash object to save stack.
inline void hkdf(SHA256& sha, Keys& out, const uint8_t salt[32], const uint8_t* secret, size_t secret_len, const uint8_t* info, size_t info_len) {
  uint8_t prk[32], t1[32], n = 1;
  sha.resetHMAC(salt, 32);
  sha.update(secret, secret_len);
  sha.finalizeHMAC(salt, 32, prk, 32);

  sha.resetHMAC(prk, 32);
  sha.update(info, info_len);
  sha.update(&n, 1);
  sha.finalizeHMAC(prk, 32, t1, 32);
  memcpy(out.mac, t1, 16);
  memcpy(out.enc, &t1[16], 16);

  n = 2;
  sha.resetHMAC(prk, 32);
  sha.update(t1, 32);
  sha.update(info, info_len);
  sha.update(&n, 1);
  sha.finalizeHMAC(prk, 32, out.third, 16);
}

// The same for 32 bytes of output
inline void hkdf32(uint8_t out[32], const uint8_t salt[32], const uint8_t secret[32], const uint8_t* info, size_t info_len) {
  SHA256 sha;
  uint8_t prk[32], n = 1;
  sha.resetHMAC(salt, 32);
  sha.update(secret, 32);
  sha.finalizeHMAC(salt, 32, prk, 32);
  sha.resetHMAC(prk, 32);
  sha.update(info, info_len);
  sha.update(&n, 1);
  sha.finalizeHMAC(prk, 32, out, 32);
}

// In firmware, use the library's clean(), which no compiler leaves out
inline void wipe(void* dest, size_t len) { volatile uint8_t* p = (volatile uint8_t*)dest; while (len--) *p++ = 0; }

// Multiplication by x in GF(2^128), as CMAC and S2V need it
inline void doubleBlock(uint8_t b[16]) {
  uint8_t carry = b[0] >> 7;
  for (int i = 0; i < 15; i++) b[i] = b[i] << 1 | b[i + 1] >> 7;
  b[15] = b[15] << 1 ^ carry * 0x87;
}

inline void xorInto(uint8_t* dest, const uint8_t* src, size_t len) { while (len--) *dest++ ^= *src++; }

// AES-CMAC (RFC 4493) of 'data', with 'tail_mask' XORed into its last 16 bytes when given (len must then be 16 or more).
// S2V needs that XOR, and doing it here saves a second copy of the message.
inline void cmac(const AES128& aes, uint8_t out[16], const uint8_t* data, size_t len, const uint8_t* tail_mask = NULL) {
  uint8_t subkey[16] = {0}, last[16] = {0};
  AES128& cipher = const_cast<AES128&>(aes);    // the Crypto library's encryptBlock() is not const
  cipher.encryptBlock(subkey, subkey);
  doubleBlock(subkey);

  size_t blocks = len == 0 ? 1 : (len + 15) / 16;
  memset(out, 0, 16);
  for (size_t b = 0; b < blocks; b++) {
    size_t at = 16 * b, n = len - at < 16 ? len - at : 16;
    memset(last, 0, 16);
    memcpy(last, data + at, n);
    if (tail_mask) {
      for (size_t i = 0; i < n; i++) if (at + i >= len - 16) last[i] ^= tail_mask[at + i - (len - 16)];
    }
    if (b == blocks - 1) {
      if (n < 16) { last[n] ^= 0x80; doubleBlock(subkey); }
      xorInto(last, subkey, 16);
    }
    xorInto(out, last, 16);
    cipher.encryptBlock(out, out);
  }
}

// S2V of RFC 5297, for one associated string and the plaintext
inline void s2v(const uint8_t key[16], uint8_t out[16], const uint8_t* assoc, size_t assoc_len, const uint8_t* text, size_t len) {
  AES128 aes;
  aes.setKey(key, 16);
  uint8_t d[16], zero[16] = {0}, a[16];
  cmac(aes, d, zero, 16);
  doubleBlock(d);
  cmac(aes, a, assoc, assoc_len);
  xorInto(d, a, 16);
  if (len >= 16) {
    cmac(aes, out, text, len, d);
  } else {
    doubleBlock(d);
    xorInto(d, text, len);
    d[len] ^= 0x80;
    cmac(aes, out, d, 16);
  }
}

inline void ctr(const uint8_t key[16], const uint8_t tag[TAG_SIZE], const uint8_t* head, uint8_t* out, const uint8_t* in, size_t len) {
  AES128 aes;
  aes.setKey(key, 16);
  uint8_t start[16], stream[16];
  // The tag alone nearly always differs between messages. Counter and sender make sure of it, because 8 bytes are too few to
  // rule out a chance match over the life of a busy channel.
  memcpy(start, tag, TAG_SIZE);
  memcpy(&start[8], &head[4], 4);     // counter
  memcpy(&start[12], &head[2], 2);    // from
  for (size_t at = 0; at < len; at += 16) {
    start[14] = 0;
    start[15] = at / 16;
    aes.encryptBlock(stream, start);
    for (size_t i = at; i < len && i < at + 16; i++) out[i] = in[i] ^ stream[i - at];
  }
}

inline void tagFor(const Keys& keys, uint8_t kind, const uint8_t* head, const uint8_t* text, size_t len, uint8_t tag[16]) {
  uint8_t assoc[1 + HEAD_SIZE] = {(uint8_t)(VERSION_BITS | kind << 2)};
  memcpy(&assoc[1], head, HEAD_SIZE);
  s2v(keys.mac, tag, assoc, sizeof(assoc), text, len);
}

inline bool sameBytes(const uint8_t* a, const uint8_t* b, size_t len) {   // takes the same time whatever differs
  uint8_t diff = 0;
  while (len--) diff |= *a++ ^ *b++;
  return diff == 0;
}

}  // namespace detail

// Keys for one direction. 'shared_secret' is the X25519 result that version 1 already keeps per contact.
inline void messageKeys(Keys& out, const uint8_t shared_secret[32], const uint8_t sender_pub[32], const uint8_t recipient_pub[32]) {
  bool sender_low = memcmp(sender_pub, recipient_pub, 32) < 0;
  uint8_t salt[32], info[7 + 32];
  SHA256 sha;
  sha.update("MeshCore v2", 11);
  sha.update(sender_low ? sender_pub : recipient_pub, 32);
  sha.update(sender_low ? recipient_pub : sender_pub, 32);
  sha.finalize(salt, 32);
  memcpy(info, "message", 7);
  memcpy(&info[7], sender_pub, 32);
  detail::hkdf(sha, out, salt, shared_secret, 32, info, sizeof(info));
}

inline void groupKeys(Keys& out, const uint8_t channel_secret[16]) {
  uint8_t salt[32];
  SHA256 sha;
  sha.update("MeshCore v2 group", 17);
  sha.finalize(salt, 32);
  detail::hkdf(sha, out, salt, channel_secret, 16, (const uint8_t*)"group", 5);
}

// Writes to, from, counter, ciphertext and tag. Returns the length, or 0 if the text does not fit.
inline int seal(const Keys& keys, Kind kind, const uint8_t to[2], const uint8_t from[2], uint32_t counter, const uint8_t* text, size_t len,
                uint8_t* dest) {
  if (len == 0 || len > MAX_TEXT) return 0;
  memcpy(dest, to, 2);
  memcpy(&dest[2], from, 2);
  for (int i = 0; i < 4; i++) dest[4 + i] = counter >> 8*i;
  uint8_t tag[16];
  detail::tagFor(keys, kind, dest, text, len, tag);
  detail::ctr(keys.enc, tag, dest, &dest[HEAD_SIZE], text, len);
  memcpy(&dest[HEAD_SIZE + len], tag, TAG_SIZE);
  return len + OVERHEAD;
}

// Returns the length of the text, or 0 if the frame was forged, damaged or meant for other keys. 'text' needs room for MAX_TEXT
// bytes. SIV has to decrypt before it can check, so nothing may look at 'text' unless this returns more than 0.
inline int open(const Keys& keys, Kind kind, const uint8_t* sealed, size_t sealed_len, uint32_t& counter, uint8_t* text) {
  if (sealed_len <= (size_t)OVERHEAD || sealed_len > (size_t)(OVERHEAD + MAX_TEXT)) return 0;
  size_t len = sealed_len - OVERHEAD;
  const uint8_t* sent_tag = &sealed[HEAD_SIZE + len];
  uint8_t tag[16];
  detail::ctr(keys.enc, sent_tag, sealed, text, &sealed[HEAD_SIZE], len);
  detail::tagFor(keys, kind, sealed, text, len, tag);
  if (!detail::sameBytes(tag, sent_tag, TAG_SIZE)) {
    memset(text, 0, len);
    return 0;
  }
  counter = 0;
  for (int i = 0; i < 4; i++) counter |= (uint32_t)sealed[4 + i] << 8*i;
  return len;
}

// 'keys' are those the message was sent with, so sender and recipient can both compute this. The sender keeps the counters of
// all its attempts at a message, and takes a receipt for any of them.
inline void receipt(const Keys& keys, uint32_t counter, uint8_t dest[RECEIPT_SIZE]) {
  AES128 aes;
  aes.setKey(keys.third, 16);
  uint8_t mac[16];
  for (int i = 0; i < 4; i++) dest[i] = counter >> 8*i;
  detail::cmac(aes, mac, dest, 4);
  memcpy(&dest[4], mac, 4);
}

// Payload of a version 1 group data packet that carries a version 2 frame. Returns its length.
inline int wrapCarrier(Kind kind, const uint8_t* fixed, size_t len, uint8_t* v1_payload) {
  v1_payload[0] = CARRIER_MARKER;
  v1_payload[1] = VERSION_BITS | kind << 2;
  memcpy(&v1_payload[2], fixed, len);
  return len + 2;
}

// Returns the part after the inner header, or NULL if this is ordinary group data.
inline const uint8_t* unwrapCarrier(const uint8_t* v1_payload, size_t len, Kind& kind, size_t& fixed_len) {
  if (len < 2 + 8 || v1_payload[0] != CARRIER_MARKER || v1_payload[1] >> 6 != 1) return NULL;
  kind = (Kind)(v1_payload[1] >> 2 & 0x0F);
  fixed_len = len - 2;
  return &v1_payload[2];
}

}  // namespace mcv2
