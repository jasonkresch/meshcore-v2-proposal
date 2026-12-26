// Build and run:  make test
#include "mcv2_activation.h"
#include "mcv2_frame.h"
#include "mcv2_neighbour_map.h"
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
  bool ok = w.accept(0) && !w.accept(0) && w.accept(3) && w.accept(1) && !w.accept(1) && !w.accept(3) && w.accept(2);
  check(ok, "each counter is accepted once, in any order");
  w.accept(100);
  check(!w.accept(36) && w.accept(37), "counters 64 or more behind are refused");
  ReplayWindow restarted(w.highest());
  check(!restarted.accept(100) && !restarted.accept(50) && restarted.accept(101), "receiver restart: old messages refused, the next one accepted");

  SendCounter s;
  uint32_t c = 0, save = 0, flash = 0, writes = 0;
  bool needs;
  for (int i = 0; i < 200; i++) { s.next(c, needs, save); if (needs) { flash = save; writes++; } }
  SendCounter after(flash);
  uint32_t first = 0;
  after.next(first, needs, save);
  check(c == 199 && first > c && first - c <= SAVE_EVERY && writes == 4, "sender restart: never repeats a counter, one flash write per 64 messages");
  SendCounter last(0xFFFFFFF0);
  check(!last.next(c, needs, save), "stops instead of wrapping around");
}

static void neighbourMap() {
  NodeId me{{1, 0}}, dead{{2, 0}}, next{{3, 0}}, good{{4, 0}}, weak{{5, 0}}, used{{6, 0}};
  uint8_t body[128];
  Link heard[] = {{me, 12}, {next, 9}}, out[MAX_LINKS];
  NodeId from;
  uint32_t time;
  int len = encodeMap(body, good, 123456, heard, 2);
  check(len == 14 && decodeMap(body, len, from, time, out) == 2 && from == good && time == 123456 && out[1].id == next && out[1].margin == 9, "map survives encoding");
  check(decodeMap(body, len - 1, from, time, out) == -1, "cut-off map: refused");

  NeighbourMap<8> m;
  Link next_hears[] = {{dead, 20}, {good, 8}, {weak, 4}, {used, 15}}, hears_me[] = {{me, 12}}, hears_me_weakly[] = {{me, 2}};
  m.store(next, 1000, next_hears, 4);
  m.store(dead, 1000, hears_me, 1);
  m.store(good, 1000, hears_me, 1);
  m.store(weak, 1000, hears_me_weakly, 1);
  m.store(used, 1000, hears_me, 1);
  NodeId route[] = {used, me, dead, next}, best;
  check(m.findDetour(me, dead, next, route, 4, 1100, best) && best == good, "detour picks the best repeater not already on the route");
  check(!m.findDetour(me, dead, next, route, 4, 1000 + 3600, best), "old maps are not used");
  check(m.margin(good, next, 1100) == 8 && m.margin(next, good, 1100) == NO_SIGNAL, "links are known in each direction separately");
}

static void activation() {
  AreaSwitch s;
  DayReport few{80, 40, 0, 0}, many{80, 52, 0, 0};
  for (int i = 0; i < 30; i++) s.update(few);
  check(s.state() == Area::DORMANT, "50% ready: stays dormant");
  for (int i = 0; i < 6; i++) s.update(many);
  s.update(few);
  for (int i = 0; i < 6; i++) s.update(many);
  check(s.state() == Area::DORMANT, "65% ready, but not for 7 days in a row: stays dormant");
  s.update(many);
  check(s.state() == Area::TRIAL, "65% ready for 7 days: trial");
  DayReport hill{80, 60, 210, 40}, too_few{80, 60, 60, 20}, good{80, 60, 210, 69}, bad{80, 60, 210, 50}, exodus{80, 30, 210, 69};
  for (int i = 0; i < 10; i++) s.update(hill);
  check(s.state() == Area::TRIAL, "75% ready but too few native adverts arrive: stays in trial");
  for (int i = 0; i < 10; i++) s.update(too_few);
  check(s.state() == Area::TRIAL, "fewer than 50 native adverts counted: stays in trial");
  for (int i = 0; i < 7; i++) s.update(good);
  check(s.state() == Area::ON, "native adverts arrive as often as plain ones for 7 days: on");
  s.update(bad);
  check(s.state() == Area::TRIAL, "arrivals drop: back to trial");
  s.update(exodus);
  check(s.state() == Area::DORMANT, "fewer than half ready: dormant");
  s.setOwnerAllows(false);
  for (int i = 0; i < 30; i++) s.update(many);
  check(s.state() == Area::DORMANT, "owner says no: stays dormant");

  Recipient old{false, false, true, true}, friend_{true, true, true, true}, behind_old{true, true, true, false}, first{true, false, false, false};
  Recipient claims_old{false, true, true, true};
  check(chooseFormat(old, Area::ON, 0) == SendAs::V1, "contact cannot read v2: v1");
  check(chooseFormat(friend_, Area::DORMANT, 0) == SendAs::V2_NATIVE && chooseFormat(friend_, Area::DORMANT, 1) == SendAs::V2_IN_V1, "route fully ready: native first, then inside v1");
  check(chooseFormat(behind_old, Area::ON, 0) == SendAs::V2_IN_V1, "an old repeater on the route: inside v1");
  check(chooseFormat(first, Area::TRIAL, 0) == SendAs::V2_IN_V1 && chooseFormat(first, Area::ON, 0) == SendAs::V2_NATIVE, "no route yet: decided by the area");
  check(chooseFormat(claims_old, Area::ON, 0) != SendAs::V1, "contact has used v2 before: never back to v1");
}

int main(int argc, char** argv) {
  printf(" shared test vectors\n");
  vectors(argc > 1 ? argv[1] : "../vectors.txt");
  printf(" forgery\n");
  forgery();
  printf(" counters\n");
  replay();
  printf(" neighbour map\n");
  neighbourMap();
  printf(" switching on by area\n");
  activation();
  printf(failures ? " %d FAILED\n" : " all passed\n", failures);
  return failures != 0;
}
