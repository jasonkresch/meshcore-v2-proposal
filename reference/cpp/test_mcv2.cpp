// Build and run:  make test
#include "mcv2_choice.h"
#include "mcv2_frame.h"
#include "mcv2_neighbour_map.h"
#include "mcv2_renewal.h"
#include "mcv2_replay.h"

#include <cstdio>
#include <fstream>
#include <map>
#include <string>
#include <vector>

using namespace mcv2;
typedef std::vector<uint8_t> Bytes;
static int failures = 0;
static void check(bool ok, const std::string& what) { printf("  %s  %s\n", ok ? "ok  " : "FAIL", what.c_str()); failures += !ok; }

static Bytes unhex(const std::string& s) {
  Bytes b;
  for (size_t i = 0; i + 1 < s.size(); i += 2) b.push_back(std::stoi(s.substr(i, 2), nullptr, 16));
  return b;
}

static void vectors(const char* file) {
  std::ifstream in(file);
  std::string line, name;
  std::map<std::string, Bytes> v;
  int n = 0, good = 0;
  auto finish = [&]() {
    if (name.empty()) return;
    bool ok = false;
    Keys k;
    if (name == "message keys") {
      messageKeys(k, v["shared"].data(), v["sender"].data(), v["recipient"].data());
      ok = !memcmp(k.mac, v["mac"].data(), 16) && !memcmp(k.enc, v["enc"].data(), 16) && !memcmp(k.third, v["receipt"].data(), 16);
    } else if (name == "group keys") {
      groupKeys(k, v["secret"].data());
      ok = !memcmp(k.mac, v["mac"].data(), 16) && !memcmp(k.enc, v["enc"].data(), 16) && !memcmp(k.third, v["hint"].data(), 2);
    } else if (name == "receipt") {
      memcpy(k.third, v["key"].data(), 16);
      uint8_t out[RECEIPT_SIZE];
      uint32_t c;
      memcpy(&c, v["counter"].data(), 4);
      receipt(k, c, out);
      ok = !memcmp(out, v["receipt"].data(), RECEIPT_SIZE);
    } else if (name == "sealed") {
      memcpy(k.mac, v["mac"].data(), 16);
      memcpy(k.enc, v["enc"].data(), 16);
      uint32_t c, got = 0;
      memcpy(&c, v["counter"].data(), 4);
      Bytes text = v["plaintext"], sealed = v["sealed"], out(256), back(256), wrapped(256);
      Kind kind = (Kind)v["kind"][0], inner;
      int len = seal(k, kind, v["to"].data(), v["sender"].data(), c, text.data(), text.size(), out.data());
      ok = len == (int)sealed.size() && !memcmp(out.data(), sealed.data(), len);
      ok = ok && open(k, kind, sealed.data(), sealed.size(), got, back.data()) == (int)text.size() && got == c && !memcmp(back.data(), text.data(), text.size());
      int w = wrapCarrier(kind, sealed.data(), sealed.size(), wrapped.data());
      const Bytes& carrier = v["carrier"];
      ok = ok && w < (int)carrier.size() && !memcmp(wrapped.data(), &carrier[carrier.size() - w], w);
      size_t inner_len;
      const uint8_t* fixed = unwrapCarrier(wrapped.data(), w, inner, inner_len);
      ok = ok && fixed && inner == kind && inner_len == sealed.size();
    } else if (name == "next secret") {
      uint8_t pub[32], next[32];
      ok = Curve25519::eval(pub, v["private"].data(), NULL) && !memcmp(pub, v["public"].data(), 32)
        && Renewal::nextSecret(next, v["shared"].data(), v["private"].data(), v["their_public"].data(), v["epoch"][0]) && !memcmp(next, v["secret"].data(), 32);
    }
    n++;
    good += ok;
  };
  while (std::getline(in, line)) {
    if (line.empty() || line[0] == '#') continue;
    if (line[0] == '[') { finish(); v.clear(); name = line.substr(1, line.size() - 2); continue; }
    size_t eq = line.find(" = ");
    v[line.substr(0, eq)] = unhex(line.substr(eq + 3));
  }
  finish();
  check(n > 0 && good == n, "agrees with the Python version on " + std::to_string(good) + " of " + std::to_string(n) + " vectors");
}

static void forgery() {
  uint8_t shared[32], a[32], b[32];
  for (int i = 0; i < 32; i++) { shared[i] = i * 7; a[i] = i; b[i] = 200 - i; }
  Keys k, reverse;
  messageKeys(k, shared, a, b);
  messageKeys(reverse, shared, b, a);
  uint8_t sealed[64], text[64];
  uint32_t counter;
  int len = seal(k, MESSAGE, b, a, 5, (const uint8_t*)"\0meet at the bridge", 19, sealed), caught = 0;
  for (int bit = 0; bit < len * 8; bit++) {
    sealed[bit / 8] ^= 1 << bit % 8;
    caught += open(k, MESSAGE, sealed, len, counter, text) == 0;
    sealed[bit / 8] ^= 1 << bit % 8;
  }
  check(caught == len * 8, "every single changed bit is noticed");
  check(!open(k, ROUTE, sealed, len, counter, text) && !open(reverse, MESSAGE, sealed, len, counter, text), "cannot be relabelled, or sent back to its sender");
  check(!open(k, MESSAGE, sealed, 16, counter, text) && !open(k, MESSAGE, sealed, 0, counter, text), "too short: refused");
}

static void replay() {
  ReplayWindow w;
  check(w.accept(1) && !w.accept(1) && w.accept(4) && w.accept(2) && !w.accept(2) && !w.accept(4) && w.accept(3), "each counter is accepted once, in any order");
  for (uint32_t c = 100; c < 105; c++) w.accept(c);
  check(!w.accept(3) && w.accept(5) && !w.accept(4), "lower than the 6 highest seen: refused");
  ReplayWindow restarted(w.highest());
  check(!restarted.accept(104) && !restarted.accept(50) && restarted.accept(105), "receiver restart: old messages refused, the next one accepted");

  const uint32_t NOON = 1798300000;
  uint32_t flash = 0, writes = 0, last = 0;
  bool rises = true;
  SendCounter s;
  auto send = [&](SendCounter& from, uint32_t time) {
    uint32_t c = from.peek(time);
    if (c >= from.limit()) { from.raiseLimit(c); flash = from.limit(); writes++; }
    from.use(c);
    rises = rises && c > last;
    return last = c;
  };
  send(s, NOON);
  check(last == NOON - EPOCH_2024, "the first counter is the time");
  for (int i = 0; i < 300; i++) send(s, NOON + 2);
  check(rises && writes == 1, "300 messages at once: each has its own counter, and one flash write is enough");
  SendCounter after(flash);
  send(after, NOON + 5);
  check(rises, "sender restart: never repeats a counter");
  SendCounter lost_storage, wrong_clock(flash);
  check(lost_storage.peek(NOON + 7200) > last, "storage lost: the clock is ahead of all counters used before");
  check(wrong_clock.peek(0) == flash && SendCounter(0xFFFFFFF0).peek(NOON) == 0, "clock lost: goes on from the last. All used up: stops");
}

// Two radios, with every message sealed under the keys that Renewal tells. Returns what the recipient makes of an offer.
struct Side {
  Renewal keys;
  uint8_t seed;
  explicit Side(uint8_t seed) : seed(seed) {}
  void begin() { uint8_t random[32]; for (int i = 0; i < 32; i++) random[i] = seed * 31 + i * 7; seed++; keys.begin(random); }
};
static const uint8_t LONG_TERM[32] = {9, 8, 7, 6, 5, 4, 3, 2, 1};

// One message. False if the other side has no keys for it
static bool say(Side& from, Side& to, uint32_t time, bool arrives = true, bool first_try = true) {
  if (from.keys.isDue(time)) from.begin();
  uint8_t offer[OFFER_SIZE], secret[32];
  bool offers = from.keys.wantsToOffer(first_try);
  if (offers) from.keys.writeOffer(offer);
  memcpy(secret, from.keys.forSending(LONG_TERM, first_try), 32);
  from.keys.onMessage();
  if (!arrives) return true;
  Renewal::Which which = Renewal::PRESENT;
  for (int i = 0; which != Renewal::END; i++) {
    const uint8_t* k = to.keys.candidate(i, LONG_TERM, which);
    if (!k || memcmp(k, secret, 32) != 0) continue;
    if (which == Renewal::OTHER && to.keys.has(Renewal::COMPUTED)) to.keys.onNextKeysUsed(LONG_TERM, time);
    if (offers && to.keys.onOffer(offer, which, LONG_TERM) == Renewal::NEEDS_KEY_PAIR) { to.begin(); to.keys.onOffer(offer, which, LONG_TERM); }
    to.keys.onMessage();
    to.keys.forgetOldKeys(time);
    return true;
  }
  return false;
}

static void renewal() {
  Side ann(1), ben(100);
  uint32_t t = 1000;
  bool read = true;
  for (int i = 0; i < 3; i++) read = say(ann, ben, t++) && say(ben, ann, t++) && read;
  check(read && ann.keys.epoch() == 1 && ben.keys.epoch() == 1 && !memcmp(ann.keys.present(LONG_TERM), ben.keys.present(LONG_TERM), 32)
        && memcmp(ann.keys.present(LONG_TERM), LONG_TERM, 32), "after a few messages, both have the same new keys");
  for (int i = 0; i < 40; i++) read = say(ann, ben, t++) && say(ben, ann, t++) && read;
  check(read && !ann.keys.has(Renewal::KEEPS_OLD), "and have forgotten the old ones after 64 more");
  t += RENEW_AFTER_SECS;
  for (int i = 0; i < 40; i++) read = say(ben, ann, t++) && say(ann, ben, t++) && read;
  check(read && ann.keys.epoch() == 2 && ben.keys.epoch() == 2, "a month later: once more");

  // Messages get lost at random, for as long as it takes. A further try must always be readable
  int unreadable = 0, renewed = 0;
  srand(1);
  for (int run = 0; run < 300; run++) {
    Side a(run), b(run + 77);
    uint32_t now = 1000;
    for (int i = 0; i < 60; i++, now += 60) {
      Side &from = rand() % 2 ? a : b, &to = &from == &a ? b : a;
      bool arrives = rand() % 3 > 0;
      if (!say(from, to, now, arrives) || !arrives) unreadable += !say(from, to, now, true, false);
    }
    renewed += a.keys.epoch() == 1 && b.keys.epoch() == 1;
  }
  check(unreadable == 0 && renewed == 300, "one message in three is lost: further tries are always readable, and all get new keys");
  uint8_t next[32], zero[32] = {0}, own[32] = {8};
  check(!Renewal::nextSecret(next, LONG_TERM, own, zero, 1), "an invalid public key is refused");
}

static void neighbourMap() {
  NodeId me{{1, 0}}, dead{{2, 0}}, next{{3, 0}}, good{{4, 0}}, weak{{5, 0}}, used{{6, 0}}, loud{{7, 0}}, old_next{{8, 0}};
  uint8_t body[MAP_HEAD_SIZE + MAX_LINKS * LINK_SIZE];
  Link heard[] = {{me, 12, 10}, {next, 9, NOT_REPORTED}}, out[MAX_LINKS];
  NodeId from;
  uint32_t time;
  int len = encodeMap(body, good, 123456, heard, 2);
  check(len == 16 && decodeMap(body, len, from, time, out) == 2 && from == good && time == 123456 && out[0].out == 10 && out[1].id == next
        && out[1].in == 9 && out[1].out == NOT_REPORTED, "map survives encoding");
  check(decodeMap(body, len - 1, from, time, out) == -1, "cut-off map: refused");
  body[1] = MAX_LINKS + 1;
  check(decodeMap(body, sizeof(body), from, time, out) == -1, "map that claims too many links: refused");

  // Only maps from repeaters in range are known. 'next' is out of range, so nothing here comes from 'next' itself.
  NeighbourMaps<8> m;
  Link good_map[] = {{me, 12, 12}, {next, 5, 8}}, weak_map[] = {{me, 2, 9}, {next, 9, 9}}, used_map[] = {{me, 20, 20}, {next, 20, 20}};
  Link loud_map[] = {{me, 15, 25}, {next, 1, 2}};     // hears me well, but 'next' hardly hears it
  m.store(good, 1000, good_map, 2);
  m.store(weak, 1000, weak_map, 2);
  m.store(used, 1000, used_map, 2);
  m.store(loud, 1000, loud_map, 2);
  m.store(dead, 1000, used_map, 2);
  NodeId route[] = {used, me, dead, next}, best;
  check(m.findDetour(me, dead, next, route, 4, 1100, best) && best == good, "detour picks the best repeater not already on the route");
  check(!m.findDetour(me, dead, next, route, 4, 1000 + 2*3600, best), "old maps are not used");
  m.store(good, 1200, good_map, decodeMap(body, 3, from, time, out));
  check(m.findDetour(me, dead, next, route, 4, 1300, best), "storing a malformed map changes nothing");
  m.forget(good);
  check(!m.findDetour(me, dead, next, route, 4, 1300, best), "links are judged by the direction the packet will take");

  Link next_is_old[] = {{me, 12, 12}, {old_next, 7, NOT_REPORTED}}, next_is_old_and_weak[] = {{me, 12, 12}, {old_next, 6, NOT_REPORTED}};
  m.store(weak, 1300, next_is_old_and_weak, 2);
  check(!m.findDetour(me, dead, old_next, route, 4, 1400, best), "hop after it runs old firmware: only the opposite direction is known, so allow for a difference");
  m.store(good, 1300, next_is_old, 2);
  check(m.findDetour(me, dead, old_next, route, 4, 1400, best) && best == good, "and take it if there is margin to spare");
}

static void choice() {
  const uint16_t FULL = 2 | CAP_V2_IN_V1 | CAP_V2_NATIVE_OK, CARRIER_ONLY = 1 | CAP_V2_IN_V1;
  check(readyForNative(FULL) && !readyForNative(1 | CAP_RELAYS_NEWER | CAP_V2_NATIVE_OK) && !readyForNative(2), "a repeater counts if it reads version 2 and its owner agrees");

  Recipient old{0, false, false, true, true}, ready{FULL, true, true, true, true}, behind_old{FULL, true, true, true, false}, carrier_only{CARRIER_ONLY, true, true, true, true};
  check(chooseFormat(old, true, true, 0) == SendAs::V1, "contact cannot read v2: v1");
  check(chooseFormat(ready, true, true, 0) == SendAs::V2_NATIVE && chooseFormat(ready, true, true, 1) == SendAs::V2_IN_V1, "route fully ready: native first, then inside v1");
  check(chooseFormat(ready, false, true, 0) == SendAs::V2_IN_V1, "own owner says no: never native");
  check(chooseFormat(carrier_only, true, true, 0) == SendAs::V2_IN_V1, "contact reads v2 only inside v1: inside v1");
  check(chooseFormat(behind_old, true, true, 0) == SendAs::V2_IN_V1, "an old repeater on the route: inside v1");
  Recipient forgetful{0, true, true, true, true};
  check(chooseFormat(forgetful, true, true, 0) != SendAs::V1, "contact has used v2 before: never back to v1");

  Recipient stranger{FULL, false, false, false, false};
  check(chooseFormat(stranger, true, true, 0) == SendAs::V2_IN_V1, "first flood to a contact: inside v1");
  stranger.has_sent_v2 = stranger.new_around = true;            // it has answered
  auto natives = [](Recipient& to, bool confirmed, int messages) {
    int n = 0;
    for (int i = 0; i < messages; i++) {
      if (chooseFormat(to, true, true, 0) != SendAs::V2_NATIVE) continue;
      n++;
      to.floods.onResult(confirmed);
    }
    return n;
  };
  check(natives(stranger, true, 50) == 50, "native floods that are confirmed: all of them are native");
  int n = natives(stranger, false, 200);
  check(n >= 10 && n <= 12 && stranger.floods.level() == 5, "none confirmed: soon only one in 32");
  natives(stranger, true, 200);
  check(stranger.floods.level() == 0 && natives(stranger, true, 20) == 20, "confirmed again: all of them, after some time");
  Recipient far{FULL, true, false, false, false};
  int first = 0;
  while (chooseFormat(far, true, true, 0) != SendAs::V2_NATIVE) first++;
  check(first == 7, "few new repeaters around the contact: seven inside v1 go first");
}

int main(int argc, char** argv) {
  printf(" shared test vectors\n");
  vectors(argc > 1 ? argv[1] : "../vectors.txt");
  printf(" forgery\n");
  forgery();
  printf(" counters\n");
  replay();
  printf(" key renewal\n");
  renewal();
  printf(" neighbour map\n");
  neighbourMap();
  printf(" native or inside version 1\n");
  choice();
  printf(failures ? " %d FAILED\n" : " all passed\n", failures);
  return failures != 0;
}
