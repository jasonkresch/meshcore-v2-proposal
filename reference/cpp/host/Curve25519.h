// Stand-in for the Crypto library's X25519 (RFC 7748), for tests on a PC
#pragma once
#include <stdint.h>
#include <string.h>

class Curve25519 {
  typedef unsigned __int128 u128;
  struct Fe { uint64_t v[5]; };       // 51 bits each
  static const uint64_t MASK = (1ULL << 51) - 1;

  static Fe load(const uint8_t b[32]) {
    auto at = [&](int i) { uint64_t x; memcpy(&x, b + i, 8); return x; };
    return {{at(0) & MASK, (at(6) >> 3) & MASK, (at(12) >> 6) & MASK, (at(19) >> 1) & MASK, (at(24) >> 12) & MASK}};
  }
  static Fe carry(Fe a) {
    for (int round = 0; round < 2; round++)
      for (int i = 0; i < 5; i++) {
        uint64_t c = a.v[i] >> 51;
        a.v[i] &= MASK;
        a.v[(i + 1) % 5] += i == 4 ? 19 * c : c;
      }
    return a;
  }
  static void store(uint8_t b[32], Fe a) {
    a = carry(a);
    Fe t = a;                         // subtract p if that does not go below zero
    t.v[0] += 19;
    t = carry(t);
    uint64_t q = (a.v[0] + 19) >> 51;
    for (int i = 1; i < 5; i++) q = (a.v[i] + q) >> 51;
    a.v[0] += 19 * q;
    for (int i = 0; i < 4; i++) { a.v[i + 1] += a.v[i] >> 51; a.v[i] &= MASK; }
    a.v[4] &= MASK;
    for (int bit = 0; bit < 256; bit++) {
      if (bit % 8 == 0) b[bit / 8] = 0;
      if (bit < 255) b[bit / 8] |= (a.v[bit / 51] >> bit % 51 & 1) << bit % 8;
    }
  }
  static Fe add(Fe a, Fe b) { for (int i = 0; i < 5; i++) a.v[i] += b.v[i]; return carry(a); }
  static Fe sub(Fe a, Fe b) {
    a.v[0] += 8 * (MASK - 18) ;
    for (int i = 1; i < 5; i++) a.v[i] += 8 * MASK;
    for (int i = 0; i < 5; i++) a.v[i] -= b.v[i];
    return carry(a);
  }
  static Fe mul(Fe a, Fe b) {
    u128 r[5] = {0};
    for (int i = 0; i < 5; i++) for (int j = 0; j < 5; j++) r[(i + j) % 5] += (u128)a.v[i] * b.v[j] * (i + j >= 5 ? 19 : 1);
    Fe out;
    u128 c = 0;
    for (int i = 0; i < 5; i++) { r[i] += c; out.v[i] = (uint64_t)r[i] & MASK; c = r[i] >> 51; }
    out.v[0] += (uint64_t)c * 19;
    return carry(out);
  }
  static Fe invert(Fe a) {            // a^(p-2)
    Fe r = {{1}};
    for (int bit = 254; bit >= 0; bit--) { r = mul(r, r); if (bit != 2 && bit != 4) r = mul(r, a); }
    return r;
  }

public:
  // As in the library: the caller has to clamp 's'
  static bool eval(uint8_t result[32], const uint8_t s[32], const uint8_t x[32]) {
    uint8_t nine[32] = {9};
    Fe x1 = load(x ? x : nine), x2 = {{1}}, z2 = {{0}}, x3 = x1, z3 = {{1}}, a24 = {{121665}};
    for (int t = 254; t >= 0; t--) {
      bool bit = s[t / 8] >> t % 8 & 1;
      if (bit) { Fe tmp = x2; x2 = x3; x3 = tmp; tmp = z2; z2 = z3; z3 = tmp; }
      Fe a = add(x2, z2), aa = mul(a, a), b = sub(x2, z2), bb = mul(b, b), e = sub(aa, bb), c = add(x3, z3), d = sub(x3, z3);
      Fe da = mul(d, a), cb = mul(c, b), sum = add(da, cb), diff = sub(da, cb);
      x3 = mul(sum, sum);
      z3 = mul(x1, mul(diff, diff));
      x2 = mul(aa, bb);
      z2 = mul(e, add(aa, mul(a24, e)));
      if (bit) { Fe tmp = x2; x2 = x3; x3 = tmp; tmp = z2; z2 = z3; z3 = tmp; }
    }
    store(result, mul(x2, invert(z2)));
    return true;
  }
};
