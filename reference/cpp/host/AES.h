// Small AES-128 for tests on a PC. Same interface as the Crypto library used by the MeshCore firmware.
// Table lookups here are not constant-time: do not use this file on a device.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>

class AES128 {
  uint8_t rk[176];

  static uint8_t xtime(uint8_t x) { return x << 1 ^ (x >> 7) * 0x1b; }
  static uint8_t mul(uint8_t a, uint8_t b) {
    uint8_t r = 0;
    for (; b; b >>= 1, a = xtime(a)) if (b & 1) r ^= a;
    return r;
  }
  struct Tables {
    uint8_t s[256], inv[256];
    Tables() {
      for (int x = 0; x < 256; x++) {
        uint8_t i = 0;
        for (int y = 1; x && y < 256; y++) if (mul(x, y) == 1) { i = y; break; }
        uint8_t r = i;
        for (int k = 1; k < 5; k++) r ^= (uint8_t)(i << k | i >> (8 - k));
        s[x] = r ^ 0x63;
        inv[s[x]] = x;
      }
    }
  };
  static const Tables& t() { static const Tables tables; return tables; }
  void addKey(uint8_t* b, int round) const { for (int i = 0; i < 16; i++) b[i] ^= rk[16*round + i]; }

public:
  bool setKey(const uint8_t* key, size_t) {
    memcpy(rk, key, 16);
    uint8_t rcon = 1;
    for (int i = 16; i < 176; i += 4) {
      uint8_t w[4];
      memcpy(w, &rk[i - 4], 4);
      if (i % 16 == 0) {
        uint8_t first = w[0];
        w[0] = t().s[w[1]] ^ rcon; w[1] = t().s[w[2]]; w[2] = t().s[w[3]]; w[3] = t().s[first];
        rcon = xtime(rcon);
      }
      for (int j = 0; j < 4; j++) rk[i + j] = rk[i - 16 + j] ^ w[j];
    }
    return true;
  }
  void encryptBlock(uint8_t* out, const uint8_t* in) const {
    uint8_t b[16], n[16];
    memcpy(b, in, 16);
    addKey(b, 0);
    for (int round = 1; round <= 10; round++) {
      for (int i = 0; i < 16; i++) n[i] = t().s[b[(i + 4*(i % 4)) % 16]];
      for (int c = 0; c < 16; c += 4) {
        const uint8_t* a = &n[c];
        if (round == 10) { memcpy(&b[c], a, 4); continue; }
        for (int r = 0; r < 4; r++) b[c + r] = xtime(a[r]) ^ xtime(a[(r + 1) % 4]) ^ a[(r + 1) % 4] ^ a[(r + 2) % 4] ^ a[(r + 3) % 4];
      }
      addKey(b, round);
    }
    memcpy(out, b, 16);
  }
  void decryptBlock(uint8_t* out, const uint8_t* in) const {
    uint8_t b[16], n[16];
    memcpy(b, in, 16);
    for (int round = 10; round >= 1; round--) {
      addKey(b, round);
      if (round < 10) for (int c = 0; c < 16; c += 4) {
        uint8_t a[4];
        memcpy(a, &b[c], 4);
        for (int r = 0; r < 4; r++) b[c + r] = mul(a[r], 14) ^ mul(a[(r + 1) % 4], 11) ^ mul(a[(r + 2) % 4], 13) ^ mul(a[(r + 3) % 4], 9);
      }
      for (int i = 0; i < 16; i++) n[(i + 4*(i % 4)) % 16] = t().inv[b[i]];
      memcpy(b, n, 16);
    }
    addKey(b, 0);
    memcpy(out, b, 16);
  }
};
