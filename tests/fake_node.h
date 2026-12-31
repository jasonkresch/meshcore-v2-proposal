// A MeshCore repeater with a fake radio and clock, built from the real firmware sources.
//
// Only the edges are fake. Parsing, duplicate checks, routing and the send queue are MeshCore's own code, so a test that passes
// here says something about real repeaters. It says nothing about timing on the air, or about the board support code.
#pragma once
#include <Arduino.h>
#include <Mesh.h>
#include <helpers/SimpleMeshTables.h>
#include <helpers/StaticPoolPacketManager.h>
#include <helpers/AdvertDataHelpers.h>
#ifdef PATCHED
#include <helpers/Dependents.h>
#include <helpers/NeighbourMaps.h>
#include <helpers/RoutingPolicy.h>
#endif

#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

// run.sh sets these for older releases, whose interfaces differ slightly
#ifndef SECRET_ARG
#define SECRET_ARG const uint8_t*
#endif
#ifndef SECRET_CONST
#define SECRET_CONST const
#endif
#ifndef SEND_RESULT
#define SEND_RESULT bool
#endif
#ifndef QUEUE_LENGTH
#define QUEUE_LENGTH getOutboundTotal()
#endif

using Bytes = std::vector<uint8_t>;

// Identities are not under test, so signatures always verify.
namespace mesh {
Identity::Identity() { memset(pub_key, 0, PUB_KEY_SIZE); }
bool Identity::verify(const uint8_t*, const uint8_t*, int) const { return true; }
LocalIdentity::LocalIdentity() {}
void LocalIdentity::sign(uint8_t* sig, const uint8_t*, int) const { memset(sig, 1, SIGNATURE_SIZE); }
void LocalIdentity::calcSharedSecret(uint8_t* secret, SECRET_ARG) SECRET_CONST { memset(secret, 0x11, PUB_KEY_SIZE); }
}

struct FakeRadio : mesh::Radio {
  Bytes incoming;
  std::vector<Bytes> sent;
  float snr = 0;
  int recvRaw(uint8_t* dest, int) override {
    int len = incoming.size();
    if (len) memcpy(dest, incoming.data(), len);
    incoming.clear();
    return len;
  }
  uint32_t airtime = 400;           // ms for every packet; 4000 is like SF12
  uint32_t getEstAirtimeFor(int) override { return airtime; }
  float packetScore(float, int) override { return 1; }
  SEND_RESULT startSendRaw(const uint8_t* bytes, int len) override { sent.push_back(Bytes(bytes, bytes + len)); return (SEND_RESULT)true; }
  bool isSendComplete() override { return true; }
  void onSendFinished() override {}
  bool isInRecvMode() const { return true; }
  float getLastSNR() const override { return snr; }
#ifdef PATCHED
  int packets = 0, signals = 0, sensed = 0;         // percent of the time that others use the channel
  uint8_t senseChannel() override {
    int at = sensed++ * 37 % 100;
    return at < packets ? CHANNEL_PACKET : at < packets + signals ? CHANNEL_SIGNAL : CHANNEL_QUIET;
  }
#endif
};
struct FakeMillis : mesh::MillisecondClock {
  unsigned long now = 100000;
  unsigned long getMillis() override { return now; }
};
struct FakeClock : mesh::RTCClock {
  uint32_t getCurrentTime() override { return 1; }
  void setCurrentTime(uint32_t) override {}
};
struct FakeRandom : mesh::RNG {
  void random(uint8_t* dest, size_t len) override { while (len--) *dest++ = rand(); }
};

struct Parts {
  FakeRadio radio;
  FakeMillis millis;
  FakeClock clock;
  FakeRandom rng;
  SimpleMeshTables tables;
  StaticPoolPacketManager pool{16};
};

struct FakeRepeater : Parts, mesh::Mesh {
  bool advert_ok = false;
  std::string advert_name;
  uint16_t advert_feature1 = 0;
  uint32_t relay_wait = 1000;
  bool thin_groups = false, relay_newer = false;

  explicit FakeRepeater(uint8_t id0 = 0xA1, uint8_t id1 = 0xB2)
      : Mesh(Parts::radio, Parts::millis, Parts::rng, Parts::clock, Parts::pool, Parts::tables) {
    memset(self_id.pub_key, 0, PUB_KEY_SIZE);
    self_id.pub_key[0] = id0;
    self_id.pub_key[1] = id1;
  }
#ifdef PATCHED
  int flood_busy = 0, over_limit = 0;
  bool allowPacketForward(const mesh::Packet* p) override {
    if (!p->isRouteFlood() || !mesh::isTooFarForLoad(p, getChannelUse(), flood_busy)) return true;
    over_limit++;
    return false;
  }
#else
  bool allowPacketForward(const mesh::Packet*) override { return true; }
#endif
  uint32_t getRetransmitDelay(const mesh::Packet*) override { return relay_wait; }
  uint32_t getDirectRetransmitDelay(const mesh::Packet*) override { return 1000; }
  void onAdvertRecv(mesh::Packet*, const mesh::Identity&, uint32_t, const uint8_t* data, size_t len) override {
    AdvertDataParser parser(data, len);
    advert_ok = parser.isValid() && parser.hasName();
    advert_name = parser.getName();
  #ifndef NO_FEATURES
    advert_feature1 = parser.getFeat1();
  #endif
  }
#ifdef PATCHED
  // As in examples/simple_repeater/MyMesh.cpp, which cannot be built here
  static const int SF = 8;
  NeighbourMaps maps;
  Dependents dependents;
  bool leave_out = true;
  int left_out = 0;
  uint32_t secs() { return Parts::millis.now / 1000; }
  bool mayLeaveOut() { return leave_out && dependents.count(secs()) == 0; }
  mesh::DispatcherAction onRecvPacket(mesh::Packet* pkt) override {
    if (pkt->isRouteFlood()) { maps.heardFlood(pkt, SF, secs()); dependents.onFloodRecv(pkt, self_id, secs()); }
    return Mesh::onRecvPacket(pkt);
  }
  void onControlDataRecv(mesh::Packet* pkt) override {
    if (pkt->payload[0] == CTL_TYPE_HOME_REPEATER) dependents.onNotice(pkt->payload, pkt->payload_len, self_id, secs());
    if (pkt->payload[0] == CTL_TYPE_NEIGHBOUR_MAP) maps.onMapRecv(self_id, pkt->payload, pkt->payload_len, pkt->getSNR(), SF, secs());
  }
  void noteSenders(mesh::Packet* relay, const mesh::Packet* copy) override { maps.noteSenders(relay, copy, SF); }
  bool isRelayNeeded(const mesh::Packet* relay) override {
    if (!mayLeaveOut() || !maps.isEverybodyCovered(relay, secs())) return true;
    return relay->getPathHashCount() == 1 && Dependents::isRollCall(relay);
  }
  void onRelayLeftOut(mesh::Packet*) override { left_out++; }
  uint32_t second_wait = 1000;
  uint32_t getSecondWait(const mesh::Packet*) override { return mayLeaveOut() ? second_wait : 0; }
  bool isThinningGroupFloods() const override { return thin_groups; }
  bool isRelayingNewerVersions() const override { return relay_newer; }
#ifdef FLOOD_RESEND
  bool resend_floods = false;
  bool isResendingFloods() const override { return resend_floods; }
#endif
#endif

  // Hands the repeater one received packet. Relays wait in its queue until the clock moves on, see wait().
  void hear(const Bytes& raw) { Parts::radio.incoming = raw; loop(); }
  void wait(unsigned long ms) { Parts::millis.now += ms; loop(); loop(); }
  int waiting() { return Parts::pool.QUEUE_LENGTH; }
  // Packets it has decided to pass on, sent or not
  int forwarded() { return waiting() + Parts::radio.sent.size(); }
};

enum { FLOOD = ROUTE_TYPE_FLOOD, ROUTED = ROUTE_TYPE_DIRECT };

// path_code: upper 2 bits are ID size - 1, lower 6 bits the number of IDs
inline Bytes frame(int version, int type, int route, uint8_t path_code, const Bytes& path, const Bytes& body) {
  Bytes f{(uint8_t)(version << PH_VER_SHIFT | type << PH_TYPE_SHIFT | route), path_code};
  f.insert(f.end(), path.begin(), path.end());
  f.insert(f.end(), body.begin(), body.end());
  return f;
}
inline Bytes junk(int len) { Bytes b(len); for (auto& x : b) x = rand(); return b; }

static int failures = 0;
inline void check(bool ok, const char* what) {
  printf("  %s  %s\n", ok ? "ok  " : "FAIL", what);
  if (!ok) failures++;
}
