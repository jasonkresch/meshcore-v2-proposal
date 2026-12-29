// A simple model of a LoRa mesh running MeshCore: today's firmware, the compatible "stage 1" fixes, or version 2.
//
//   make && ./meshsim mode=1 neighbours=8 group_rate=5 seed=1
//
// Prints one line of JSON. Options are listed in options[] below; README.md explains the model and its limits.
// Time moves in steps of 2 ms, short enough next to the 150 ms preamble of a packet. Signal strengths are in dB relative to noise,
// and times are in seconds.
//
// The life of a packet, for finding your way around:  send_attempt() -> enqueue() -> try_to_send() -> transmit() decides who could
// receive it -> finish_transmissions() decides who did -> hear() -> hear_flood() or hear_routed() -> enqueue() again, or receive().
// sent_on() and no_answer() are the hop retries.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// ---- options --------------------------------------------------------------------------------------------------------

enum { TODAY, STAGE1, V2 };

static double mode = TODAY, seed = 1, hours = 3;
static double repeaters = 80, people = 60, neighbours = 8;    // 'neighbours' is the average per repeater
static double direct_rate = 1, group_rate = 2, text = 30;     // messages per minute in the whole network; characters
static double poisson = 0;    // direct messages come at random (exponential gaps), not at 0.5 to 1.5 times the average gap
static double chat = 0;       // chance that somebody answers a group message within 4 to 30 s. The average rate stays the same
static double sf = 8, cr = 5;                                 // spreading factor; coding rate 4/cr. Bandwidth is 62.5 kHz
static double slow_fade = 3, noise_spread = 2;                // dB: fading over minutes; difference in noise between places
static double strong_share = 0, strong_gain = 8;                // share of repeaters that transmit so many dB louder than the rest
static double capture = 3;                                    // dB by which a packet must beat interference
static double relock = .7;      // for this share of the preamble, a receiver can still be won over by a packet that is 6 dB stronger
static double sense_prob = 0.9;                               // chance that channel sensing notices a transmission
static double upgraded = 1;                                   // share of nodes running stage 1 (mode 1)
static double people_upgraded = -1;                           // ... of people, if different
static double upgrade_order = 0;                              // repeaters upgrade at random (0), best connected first (1) or last (-1)
static double native_ready = 1;                               // share of repeaters that relay native v2 floods (mode 2)
// While old and new repeaters live together (mode 1): private messages between people with new firmware are version 2. They are carried
// inside version 1 packets, which everybody relays, or go as native packets, which only new repeaters relay, but which bring back better routes.
static double mixed = 0;
static double native_floods = 0;  // which floods are native? 0: none. 1: the first one for every message. 2: ... for every second message.
                                  // 3: each sender learns for each contact whether they get through
static double learn_from = 1, learn_to = 5;                   // ... a flood for one message in 2^level is native. Where that begins, and ends
static double learn_share = 0;    // ... with less than this share of new repeaters around the sender, it begins with one in eight
static double learn_both = 0;     // ... and the same goes for the contact, who says so in every message. Until then, floods to it are carried
static double native_k = 0;       // the timer for a native flood, if different from flood_k
static double active_pairs = 0;   // only so many pairs write to each other, but more often
static double layout = 0;         // where the new repeaters are: 0 = see upgrade_order. 1 = in the left part of the area. 2 = in two opposite quarters
// What is known about neighbours has to fit in a packet
static double map_cap = 0;        // a neighbour map lists at most so many repeaters (0 = all that are heard)
static double map_order = 0;      // 0: the strongest first. 1: first those with old firmware, then those with few neighbours, up to 'map_few', then the strongest
static double map_few = 6;
static double map_other_way = 0;  // if a neighbour's list is full, what it hears is estimated from how well it is heard
static double cover_busy = 0;     // the busier the channel, the less sure a repeater has to be that a neighbour has the packet: up to this chance of a loss
static double cover_busy_to = 2;  // ... once the channel is so many times as full as 'budget_to' allows
static double map_total = 0;      // the map also says how many neighbours there are in total
// Large networks
static double aspect = 1;         // the area is so many times as long as it is wide
static double near_pairs = 0, near_requests = 0;              // share of pairs who live close to each other, and of requests that go to a repeater at most 3 hops away
static double local_radius = 0;   // > 0: also print how far everything gets. 'Local' is what lies within this distance. The usual range of a link is 1
static double hop_limit = 0;      // no repeater relays a group message that has crossed so many others (flood.max.unscoped, which exists)
static double radius = 0;         // group messages are relayed only within this distance from the first repeater
static double first_hop = 0;      // whoever starts a flood sends the same packet again, up to so many times, if no repeater is heard passing it on
static double first_not_kinds = 0;   // ... except for these kinds of packets (1 << kind, added up)
#define first_not ((int)first_not_kinds)
static double first_wait = 1;     // ... after so many times the usual wait
static double second_hop = 0;     // ... and so do repeaters that got it straight from there
static double answer_back = 0;    // version 1: the answer to a first flood goes back the way it came. Only if there is a second flood, the answer is flooded too, as today
static double expand = 0;         // a private message or request first floods only so many hops, or 3 more than the last known route had. Then three times as far, then everywhere
static double near_first = 0;     // the same with distance: first only within this distance from the first repeater, then three times as far, then everywhere
static double radius_all = 0;     // 'radius' holds for all floods, adverts included, as if everybody used a region
static double budget = 0;         // as the channel fills, new repeaters drop floods: the least important ones first
static double far_hops = 5;       // ... and group messages that have crossed at least so many repeaters are less important than others
static double far_from = 10;      // ... or with budget=2, everything that comes from at least so far away
static double far_private = 0;    // ... private messages and their answers only from so many times as far, or never if 0
static double no_floor = 0;       // the busier it is, the shorter the reach, without a minimum. The repeaters that hear the sender always pass it on
// Or: every node has one number, the reach. Each few seconds, it shrinks a little if the channel is used more than 'steer_to', and grows if less.
// Floods from further away are not passed on. For private messages, requests and adverts, the reach is so many times as far
static double steer = 0;          // 1: in repeaters crossed. 2: in distance from the first repeater
static double steer_power = 0;    // > 0: no memory. The reach is 'far_hops' or 'far_from', times (steer_to / use) to this power
static double steer_full = 0;     // ... but not shorter than that, unless the channel is used more than this, times 'steer_to'
static double reach_count = 0;    // 'far_from' is different for each repeater: the distance that has so many other repeaters in it
static double steer_to = .2, steer_gain = .1, reach_private = 4, reach_requests = 2, reach_adverts = .5, reach_most = 64, reach_least = 1;
static double near_auto = 0;      // private messages and requests first look for the other end within the reach that the sender's own radio has worked out
static double budget_from = .2, budget_to = .6;               // ... beginning at this share of the last minute, and as strictly as possible at that one
static double ideal = 1;          // work out the smallest possible airtime, which takes long in large networks
static double homes = 0;                                      // share of people indoors, below a repeater of their own, who hear no other
static double home_copy = 0;    // what that repeater does for them: 0 = nothing special, 1 = relays everything, 2 = a quiet copy of what it cancels,
                               // 3 = every repeater does 2, whether it knows of such people or not
static double quiet_by = 20;                                  // dB
static double towers = 0, tower_gain = 20;                      // so many repeaters stand so high that all their links are so many dB better
static double offline = 0;                                    // share of pairs in which one writes to somebody whose radio is off
static double cancel_load = 0;  // leave out relays only while the channel is at least this busy (0 to 1)
static double terrain = 0;      // dB: how much better or worse some repeaters stand than others. Makes hubs and spokes, as in real networks
static double cover = 0;        // leave out a relay only if every neighbour has probably heard the packet from others, going by the maps
static double cover_link = 0;   // ... or this much for each link of the neighbour, as those with many will hear it from yet others
static double cover_any = 0;    // ... then also with few neighbours, and after a single copy
static double hubs_first = 0;   // the relay window grows only with the number of neighbours that have more links than this repeater
static double window_min = 2, window_each = .6;               // the relay window: at least so many airtimes, or so many for each neighbour that counts
static double useful_first = 0; // 1: only neighbours count that would reach more repeaters without this packet. 2: wait for each of those in turn.
                                // 3: the same, but going only by the maps that a repeater really has: those of its neighbours
static double turns_from = 0;    // take turns only if at least this share of the repeaters around has new firmware. Otherwise wait as today
static double turns_blend = 0;   // ... or the larger that share above 'turns_from', the longer the turns
static double extend = 0;       // when the wait is over, wait again up to so many times if another copy has come in the meantime
static double timers_blend = 0; // 1: between the old and the new timers, by the share of new repeaters that the sender hears. 2: the new ones if
                                // at least half of them are new
static double flood_k = 45;     // the new timer for a flood: 2 s + so many times the airtime
static double salt = 0;         // other random events in the same network, to see how much is chance
static double cover_old = 0;    // ... what a neighbour with old firmware has heard follows from how well the senders hear it, less an allowance
static double cover_loss = .1;                                // ... which means: the chance that a neighbour has missed it is at most this
static double as_built = 0;     // go only by what the firmware can know: nothing about who hears a person, and nothing from old repeaters' maps
static double advert_rate = 0, request_rate = 0;    // the rest of real traffic, per minute: flooded adverts, and requests to repeaters (logins, status, telemetry)
static double roll_call = 0;    // everybody who hears one group message in four, or an advert, straight from its sender relays it (see docs/stage-1.md)
static double byte_trust = 0;     // with 1-byte IDs in the path: how sure can a repeater be that one belongs to the neighbour that it fits?
static double person_wait = 0, stale_loss = 0;     // as_built: how to wait for a flood heard straight from a person; when to drop a stale relay
static double group_stretch = 2;      // floods that can wait take 1 + so many times the load longer
static double requests_later = 0;     // requests to repeaters wait behind private messages, receipts and routes
static double urgent_turn = 1, urgent_extend = 1;   // for floods that somebody waits for: how much of the turn to wait, and whether to wait again
static double short_ids = 0;    // paths have 1-byte IDs. A copy then counts only for the neighbour that sent it, and only if no other neighbour has the same ID
static double regard = 0;       // a repeater never leaves out a relay if it knows of a person (1), or also of a repeater (2), that depends on it.
                                // 3: people with new firmware say so. Others are noticed only if they hear nobody else
                                // 4: ... or few others. A repeater can't tell whether it is the best one, so all of them take care
static double regard_below = -4, regard_others = 0;           // ... which is so if it hears at most so many others better than this, in dB above the decoding limit
static double per_person = 0;   // also print how many group messages each person got, and how long they took
static double event_at = 1e18, fail_share = 0, move_share = 0;  // at this time, so many repeaters vanish or people move
static double max_attempts = 4, no_routes = 0, timer_scale = 1; // for looking at today's flood timer alone
static double policy = 0;       // senders on today's firmware: 0 = FAQ (3 routed tries, 1 flood); 1 = docs/agents/sending_packets.md
static double long_flood_timer = 0;                           // today's firmware with only this timer changed: 2 s + 45 x airtime

// parts of stage 1, to test alone. All are always on in version 2.
static double cancel = 1, scale_wait = 1, sense = 1, backoff = 1, direct_first = 1, thin = 1, group_max_age = 6;
static double hop_retry = 1, detour = 1, map_routes = 1, strong_first = 1, timers = 1, load_timers = 1;
static double route_tries = 1;    // with the new timers: attempts on a known route before looking for another one
static double alternate = 0;      // with the new timers: known route, flood, known route, flood. Forgets a route only when it learns a new one
static double pr2670_waits = 0;   // hop retries wait as long as in MeshCore's pull request 2670, not as short as proposed here

static struct { const char *name; double *value; } options[] = {
#define OPTION(x) {#x, &x}
    OPTION(mode), OPTION(seed), OPTION(hours), OPTION(repeaters), OPTION(people), OPTION(neighbours), OPTION(direct_rate),
    OPTION(group_rate), OPTION(text), OPTION(sf), OPTION(cr), OPTION(slow_fade), OPTION(noise_spread),
    OPTION(strong_share), OPTION(strong_gain), OPTION(capture), OPTION(relock),
    OPTION(sense_prob), OPTION(upgraded), OPTION(people_upgraded), OPTION(upgrade_order), OPTION(native_ready), OPTION(event_at), OPTION(fail_share), OPTION(move_share),
    OPTION(max_attempts), OPTION(no_routes), OPTION(timer_scale), OPTION(policy), OPTION(long_flood_timer), OPTION(cancel),
    OPTION(scale_wait), OPTION(sense), OPTION(backoff), OPTION(direct_first), OPTION(thin), OPTION(group_max_age), OPTION(hop_retry),
    OPTION(detour), OPTION(map_routes), OPTION(strong_first), OPTION(timers), OPTION(load_timers),
    OPTION(route_tries), OPTION(alternate), OPTION(pr2670_waits), OPTION(poisson), OPTION(chat),
    OPTION(homes), OPTION(home_copy), OPTION(quiet_by), OPTION(towers), OPTION(tower_gain),
    OPTION(offline), OPTION(cancel_load), OPTION(terrain), OPTION(short_ids), OPTION(as_built), OPTION(advert_rate), OPTION(request_rate), OPTION(roll_call), OPTION(byte_trust), OPTION(person_wait), OPTION(stale_loss), OPTION(requests_later), OPTION(group_stretch), OPTION(urgent_turn), OPTION(urgent_extend), OPTION(cover), OPTION(cover_loss), OPTION(cover_old), OPTION(cover_any), OPTION(cover_link), OPTION(hubs_first), OPTION(flood_k), OPTION(timers_blend), OPTION(window_min), OPTION(window_each), OPTION(useful_first), OPTION(extend), OPTION(turns_from), OPTION(turns_blend), OPTION(salt), OPTION(regard), OPTION(regard_below), OPTION(regard_others), OPTION(per_person), OPTION(mixed), OPTION(native_floods), OPTION(learn_from), OPTION(learn_to), OPTION(learn_share), OPTION(learn_both), OPTION(native_k), OPTION(active_pairs), OPTION(layout), OPTION(map_cap), OPTION(map_order), OPTION(map_few), OPTION(map_total), OPTION(aspect), OPTION(near_pairs), OPTION(near_requests), OPTION(local_radius), OPTION(hop_limit), OPTION(radius), OPTION(radius_all), OPTION(first_hop), OPTION(second_hop), OPTION(first_not_kinds), OPTION(first_wait), OPTION(answer_back), OPTION(map_other_way), OPTION(cover_busy), OPTION(cover_busy_to), OPTION(expand), OPTION(near_first), OPTION(budget), OPTION(far_hops), OPTION(far_from), OPTION(far_private), OPTION(no_floor), OPTION(steer), OPTION(steer_power), OPTION(steer_full), OPTION(reach_count), OPTION(steer_to), OPTION(steer_gain), OPTION(reach_private), OPTION(reach_requests), OPTION(reach_adverts), OPTION(reach_most), OPTION(reach_least), OPTION(near_auto), OPTION(budget_from), OPTION(budget_to), OPTION(ideal)};

// ---- constants ------------------------------------------------------------------------------------------------------

#define STEP 0.002
#ifdef LARGE                  // meshsim_large. It leaves out the influence of nodes that are much too far away to be heard
  #define MAX_NODES 1500
  #define MAX_ON_AIR 800
  #define MAX_HOPS 62
  #define MAX_MESSAGES 14000
  #ifndef HORIZON
    #define HORIZON 25        // dB below the decoding limit
  #endif
#else
  #define MAX_NODES 380
  #define MAX_ON_AIR 96
  #define MAX_HOPS 28
  #define MAX_MESSAGES 6000
#endif
#define QUEUE_SIZE 32         // MeshCore's packet pool on repeaters
#define MAX_WATCHED 16
#define MAX_IDS (1 << 18)
#define NEVER -1e9
#define FAST_FADE 2.5         // dB, from one packet to the next
#define LINK_MARGIN 3         // dB above the decoding limit for a link to count as a link
#define MAP_EVERY 1800.       // seconds between a repeater's neighbour maps, on average
#define MAP_MAX_AGE 6000      // seconds: a neighbour stays on record until about three of its maps in a row are missed
#define MAP_MAX_LINKS 24

// ---- random numbers -------------------------------------------------------------------------------------------------

static uint64_t rng0, rng1;
static uint64_t random_bits(void) {
  uint64_t a = rng0, b = rng1;
  rng0 = b;
  a ^= a << 23;
  rng1 = a ^ b ^ (a >> 17) ^ (b >> 26);
  return rng1 + b;
}
static double uniform(void) { return (random_bits() >> 11) * (1.0 / 9007199254740992.0); }
static double normal(void) {
  double radius = sqrt(-2 * log(uniform() + 1e-300));
  return radius * cos(6.283185307179586 * uniform());
}

// ---- state ----------------------------------------------------------------------------------------------------------

typedef enum { GROUP, DIRECT, ROUTE_RETURN, RECEIPT, ROUTE_BROKEN, HOP_RECEIPT, NEIGHBOUR_MAP, ADVERT, KINDS } Kind;
static int can_wait(Kind k) { return k == GROUP || k == ADVERT; }      // nobody is waiting for these

typedef struct {
  Kind kind;
  int flood;                    // else routed
  int n, pos;                   // route length; hops done (routed)
  int attempt, ttl, hops;
  int reciprocal;               // route return sent back in answer to another one (v1)
  int detours, route_changed;   // detours counts those of the repeater that has the packet now
  int src, dst, id, msg, quiet;
  int v2, native, long_ids;     // with 'mixed': a version 2 message; as such, not inside version 1; the route consists of 2-byte IDs
  int answers;                  // the attempt that a receipt or route return confirms
  float cost;                   // of the route so far, in expected transmissions
  float ox, oy, within;         // where the first repeater is, and how far from there new repeaters pass this on. 0 = everywhere
  short route[MAX_HOPS];
  int most_hops;                // with 'expand': new repeaters pass it on only if it has crossed fewer than this. 0 = no limit
  int found_long;               // 2-byte IDs in the following
  int found_n, backup_n;        // the route, and a backup, that a route return reports
  short found[MAX_HOPS], backup[MAX_HOPS];
} Packet;

typedef struct { uint8_t bits[MAX_NODES / 8 + 1], bytes[32]; } NodeSet;      // 'bytes': 1-byte IDs, which may fit several nodes
typedef struct { Packet p; double due, queued_at; int priority, tries, copies; NodeSet senders; int extended, copies_then, from; } Queued;     // senders: who has sent it, as far as known
typedef struct { Packet p; double deadline; int tries, used; } Watched;       // sent on; waiting to hear the next hop
typedef struct { Packet p; int from, on, tries; double start, end; } OnAir;
typedef struct { int tx; double signal, interference; int overlap, same, late; } Receiving;           // tx is an index in on_air, or -1
typedef struct { int known, n, has_backup, backup_n, long_ids; short route[MAX_HOPS], backup[MAX_HOPS]; } Route;

typedef struct {
  int src, dst, is_group, attempts, floods, finished;       // is_group: 2 = an advert
  int is_request;
  int native_attempt, by_native, retry_route;     // the attempt that was a native flood; whether that one was confirmed; go by the route now
  int after_event, connected, first_contact, reached, reached_homes;
  double sent, delivered, confirmed, give_up_at, airtime;
  double choose_at;             // when the recipient picks the best of the copies it heard; negative = not waiting
  int has_best, has_second;
  Packet best, second;
} Message;

typedef struct {
  double x, y, noise, tx_gain;  // tx_gain: dB louder than an ordinary node
  double height;                // dB by which all links are better, both ways
  int got, could_get;           // person: group messages received, and sent by others
  int alive, moved, new_firmware, relays_native, id_byte, in_range;
  int has_home, at_home;        // repeater: somebody depends on it. Person: depends on one
  int relays_all;               // see 'regard'
  int better;                   // see 'hubs_first'
  double share_new;             // of the repeaters that it hears, how many have new firmware?
  Queued queue[QUEUE_SIZE];
  int queued;
  Watched watched[MAX_WATCHED];
  uint8_t *seen;
  Receiving rx;
  int sending, backoffs;
  double next_try, busy_since;
  double next_map;
} Node;

static int count, relays;       // all nodes; nodes 0..relays-1 are repeaters
// Looked at all the time, so these are kept close together, outside of Node
static double load[MAX_NODES], own_load[MAX_NODES];  // airtime heard, and own airtime, fading over a minute
static long over_budget;
static double around[MAX_NODES], reach_now[MAX_NODES], in_use[MAX_NODES];
static long heard_busy[MAX_NODES];
static int in_queue[MAX_NODES], watches[MAX_NODES];     // packets waiting; 0 if it surely watches for no answer
static int in_all_queues;
static double wake[MAX_NODES];                           // nothing in the queue is due before this
static int on_from[MAX_ON_AIR];                          // who sends, or -1
static double next_end;                                  // when the first transmission ends
static short near[MAX_NODES][MAX_NODES];                 // [n]: all nodes that can matter to n, in order, so repeaters first. Everybody, unless LARGE
static int near_n[MAX_NODES], near_relays[MAX_NODES];
static unsigned char listed[MAX_NODES][MAX_NODES];       // with 'map_cap': [n][j]: is j in n's map?
static int map_true[MAX_NODES], map_listed[MAX_NODES];
static unsigned char far_away[MAX_NODES][MAX_NODES];     // with 'local_radius': repeaters between two nodes, by the shortest way. 255 = no way
#define NEAR(j, n) for (int i_##j = 0, j; i_##j < near_n[n] && (j = near[n][i_##j], 1); i_##j++)
#define NEAR_RELAYS(j, n) for (int i_##j = 0, j; i_##j < near_relays[n] && (j = near[n][i_##j], 1); i_##j++)
static struct { Packet p; double deadline; int tries, used; } started[MAX_NODES][8];       // floods sent, until a repeater is heard passing them on
static int starts[MAX_NODES];
static uint8_t passed_on[MAX_NODES][MAX_IDS / 8];        // ... those that one was heard passing on
static long sent_again;
static int in_map(int of, int whom) { return !map_cap || listed[of][whom]; }
static char settled[MAX_MESSAGES];                       // nothing left to do for this message
static Node nodes[MAX_NODES];
static double path_gain[MAX_NODES][MAX_NODES], fade[MAX_NODES][MAX_NODES], snr[MAX_NODES][MAX_NODES];    // [from][to]
static double last_heard[MAX_NODES][MAX_NODES], last_map[MAX_NODES][MAX_NODES];                         // [by][whom]
static Route routes[MAX_NODES][MAX_NODES];
static struct { int level, floods, met; } learnt[MAX_NODES][MAX_NODES];      // see native_floods
static OnAir on_air[MAX_ON_AIR];
static int on_air_count;
static Message messages[MAX_MESSAGES];
static double group_delay;      // sum over everybody who received one
static int message_count, next_id = 1;
static double now, side;                 // side of the square area
static double symbol, preamble, limit;   // seconds, seconds, dB

static double airtime_by_kind[KINDS];
static long sent_by_kind[KINDS], dropped, forced, too_many_on_air;

// Does this packet have the format and the rules of version 2?
static int is_v2(const Packet *p) { return mode == V2 || p->native; }
static int uses_maps(void) { return mode != TODAY && (detour || map_routes); }
static int is_repeater(int n) { return n < relays; }
static int seen(int n, int id) { return nodes[n].seen[id >> 3] >> (id & 7) & 1; }
static void mark_seen(int n, int id) { nodes[n].seen[id >> 3] |= 1 << (id & 7); }
// Share of the last minute filled by packets this node heard, as new firmware would measure it
static double busy_share(int n) { return fmin(load[n] / 60, .8); }
static double timer_stretch(int n) { return nodes[n].new_firmware ? 1 + (load_timers ? 2 : 0) * busy_share(n) : 1; }

// ---- radio ----------------------------------------------------------------------------------------------------------

#define ADVERT_BYTES 124        // public key, time, signature, flags, position, name
#define RESPONSE_BYTES 56
static double airtime_of(int bytes) {     // Semtech AN1200.13
  double symbols = 8 + fmax(ceil((8.0 * bytes - 4 * sf + 28 + 16) / (4.0 * sf)) * cr, 0);
  return preamble + symbols * symbol;
}
static int whole_blocks(int n) { return (n + 15) / 16 * 16; }

static int packet_size(const Packet *p) {
  if (p->kind == NEIGHBOUR_MAP) return 2 + 8 + 4 * p->n + 64;                    // here n is the number of links listed
  if (p->kind == ADVERT) return 2 + (mode == V2 ? 2 : 1) * p->n + ADVERT_BYTES;
  if (p->msg >= 0 && messages[p->msg].is_request) {        // these stay in version 1
    int size = 2 + (p->flood ? p->n : p->n - p->pos);
    if (p->kind == DIRECT) return size + (p->flood ? 1 + 32 + 2 + 16 : 4 + 16);       // the first one is a login, with the public key
    if (p->kind == RECEIPT) return size + 4 + whole_blocks(4 + RESPONSE_BYTES);
    if (p->kind == ROUTE_RETURN) return size + 4 + whole_blocks(1 + p->found_n + 1 + (p->reciprocal ? 4 : 4 + RESPONSE_BYTES));
  }
  if (p->v2) {
    int ids = p->native || p->long_ids ? 2 : 1;
    int size = p->native ? 3 + 2 * p->n : 2 + ids * (p->flood ? p->n : p->n - p->pos) + 2;     // carried: a marker and the inner header
    switch (p->kind) {
      case DIRECT:       return size + 21 + (int)text;
      case ROUTE_RETURN: return size + 23 + (p->found_long ? 2 : 1) * (p->found_n + p->backup_n);
      case HOP_RECEIPT:  return 3 + 5;
      default:           return size + 8;
    }
  }
  if (mode != V2) {
    int size = 2 + (p->flood ? p->n : p->n - p->pos);    // 1-byte IDs; routed packets drop those already passed
    switch (p->kind) {
      case GROUP:        return size + 3 + whole_blocks(5 + 10 + (int)text);     // 8-character name, ": "
      case DIRECT:       return size + 4 + whole_blocks(5 + (int)text + (p->attempt > 3 ? 2 : 0));
      case ROUTE_RETURN: return size + 4 + whole_blocks(1 + p->found_n + 1 + (p->reciprocal ? 4 : 6));
      case RECEIPT:      return size + 6;
      default:           return size + 8;
    }
  }
  int size = 3 + 2 * p->n;                               // 2-byte IDs; the whole route stays in the packet
  switch (p->kind) {
    case GROUP:
    case DIRECT:       return size + 17 + (int)text;
    case ROUTE_RETURN: return size + 23 + 2 * p->found_n + 2 * p->backup_n;
    case RECEIPT:      return size + 8;
    case ROUTE_BROKEN: return size + 8;
    default:           return 3 + 5;
  }
}
static double airtime(const Packet *p) { return airtime_of(packet_size(p)); }

// Transmissions needed on average to cross a link, judged from one reading, which may have been lucky. The reading and the next
// packet both vary by FAST_FADE, so their difference varies by about 3.6 dB.
static double link_cost(double signal) {
  double p = 0.5 * erfc(-(signal - limit) / 3.6 / 1.41421356);
  return 1 / (p < .05 ? .05 : p);
}
// Long-run margin of a link, as the receiving end measures it.
static double usual_margin(int from, int to) { return path_gain[from][to] - nodes[to].noise - limit; }
// The same, as 'from' or its neighbours can know it. A new node tells its neighbours how well it hears them. An old one does
// not, so 'from' has to go by how well it hears 'to', with an allowance because the two directions differ.
static double reported_margin(int from, int to) {
  if (!nodes[to].new_firmware) return usual_margin(to, from) - 3;
  if (map_cap && !listed[to][from]) return map_true[to] > map_listed[to] && usual_margin(to, from) >= 0 ? 0 : -1;     // its list is full: it may well hear us
  return usual_margin(from, to);
}

static void update_signals(void) {
#ifdef LARGE
  if (near_n[0]) {
    for (int i = 0; i < count; i++) NEAR(j, i) snr[i][j] = i == j ? -999 : path_gain[i][j] + fade[i][j] - nodes[j].noise;
    return;
  }
#endif
  for (int i = 0; i < count; i++)
    for (int j = 0; j < count; j++) snr[i][j] = i == j ? -999 : path_gain[i][j] + fade[i][j] - nodes[j].noise;
}
static double gain_between(int i, int j, double shadowing) {
  double d = hypot(nodes[i].x - nodes[j].x, nodes[i].y - nodes[j].y) + .02;
  return limit + LINK_MARGIN - 35 * log10(d) + shadowing;
}
// The path itself loses the same both ways, but a louder node is heard better than it hears.
static void set_gain(int i, int j, double gain) {
  gain += nodes[i].height + nodes[j].height;
  path_gain[i][j] = gain + nodes[i].tx_gain;
  path_gain[j][i] = gain + nodes[j].tx_gain;
}
static int linked(int a, int b) { return snr[a][b] >= limit + LINK_MARGIN && snr[b][a] >= limit + LINK_MARGIN; }

// ---- queues ---------------------------------------------------------------------------------------------------------

static void enqueue(int n, const Packet *p, double due, int priority, int tries) {
  Node *node = &nodes[n];
  if (!node->alive) return;
  if (node->queued >= QUEUE_SIZE) { dropped++; return; }
  in_queue[n]++;
  in_all_queues++;
  if (due < wake[n]) wake[n] = due;
  node->queue[node->queued++] = (Queued){*p, due, now, priority, tries, 0, {{0}}, 0, 0, 0};
}
static void unqueue(int n, int i) { in_queue[n]--; in_all_queues--; nodes[n].queue[i] = nodes[n].queue[--nodes[n].queued]; }

static Packet new_packet(Kind kind, int src, int dst, int msg) {
  Packet p;
  memset(&p, 0, sizeof p);
  p.kind = kind;
  p.src = src;
  p.dst = dst;
  p.msg = msg;
  p.id = next_id++;
  if (next_id >= MAX_IDS) next_id = 1;
  return p;
}
static void send_routed(int n, Packet *p, const Route *r, double delay) {
  p->n = r->n;
  p->long_ids = r->long_ids;
  if (!r->long_ids) p->native = 0;         // some repeater on it may be old
  memcpy(p->route, r->route, sizeof p->route);
  p->flood = p->pos = 0;
  enqueue(n, p, now + delay, 0, 0);
}
static void send_flood(int n, Packet *p, int priority, double delay) {
  p->flood = 1;
  p->ttl = 60;
  enqueue(n, p, now + delay, priority, 0);
}

// ---- sender and recipient -------------------------------------------------------------------------------------------

static void set_route(int from, int to, int n, const short *route, int long_ids) {
  if (no_routes) return;
  Route *r = &routes[from][to];
  r->known = 1;
  r->n = n;
  r->long_ids = long_ids;
  memcpy(r->route, route, sizeof r->route);
}
static void reversed(short *out, const short *in, int n) {
  memset(out, 0, MAX_HOPS * sizeof *out);
  for (int i = 0; i < n; i++) out[i] = in[n - 1 - i];
}

// Should this attempt use the known route? Forgets a route that is given up on.
static int use_route(const Message *m, Route *r, int new_timers) {
  if (!r->known) return 0;
  if (m->retry_route) return 1;
  if (mode == TODAY || !new_timers) {
    if (m->attempts <= (policy ? 4 : 3)) return 1;
  } else if (alternate) {
    return m->attempts % 2;
  } else if (m->attempts <= route_tries) {
    return 1;
  } else if (mode == V2 && m->attempts == 2 && r->has_backup) {
    r->n = r->backup_n;
    memcpy(r->route, r->backup, sizeof r->route);
    r->has_backup = 0;
    return 1;
  }
  r->known = 0;
  return 0;
}

static double share_of_new_repeaters(int n) {
  int new = 0, all = 0;
  NEAR_RELAYS(j, n) if (usual_margin(j, n) >= 1) { all++; new += nodes[j].new_firmware; }
  return all ? (double)new / all : 0;
}
// Shall this flood be native? Only if a new repeater, or the contact, is near. Otherwise it would end right there.
static int goes_native(const Message *m) {
  if (!native_floods || m->floods) return 0;
  int close = usual_margin(m->src, m->dst) >= 0;
  NEAR_RELAYS(j, m->src) if (nodes[j].new_firmware && usual_margin(j, m->src) >= 1) close = 1;
  if (!close) return 0;
  if (learn_both && !learnt[m->src][m->dst].met) return 0;          // see FloodChoice in the firmware
  int count = learnt[m->src][m->dst].floods++;
  if (count == 0 && fmin(nodes[m->src].share_new, learn_both ? nodes[m->dst].share_new : 1) < learn_share) {
    learnt[m->src][m->dst].level = 3 - learn_from;
    learnt[m->src][m->dst].floods = learn_both;           // the first native one is number eight
    if (learn_both) return 0;
  }
  return native_floods == 1 || count % (native_floods == 2 ? 2 : 1 << ((int)learn_from + learnt[m->src][m->dst].level)) == 0;
}
static void learn(const Message *m, int got_through) {      // 'level' is relative to learn_from
  int *level = &learnt[m->src][m->dst].level;
  *level += got_through ? -1 : 1;
  if (*level < -learn_from) *level = -learn_from;
  if (*level > learn_to - learn_from) *level = learn_to - learn_from;
}
static void send_attempt(int msg) {
  Message *m = &messages[msg];
  Route *r = &routes[m->src][m->dst];
  int new_timers = nodes[m->src].new_firmware && timers;
  double share = !new_timers ? 0 : timers_blend ? share_of_new_repeaters(m->src) : 1;
  if (timers_blend == 2 && new_timers) { new_timers = share >= .5; share = 1; }
  if (!m->retry_route) m->attempts++;
  Packet p = new_packet(DIRECT, m->src, m->dst, msg);
  p.attempt = m->attempts;
  p.ttl = 60;
  p.v2 = mixed && !m->is_request && nodes[m->src].new_firmware && nodes[m->dst].new_firmware;
  mark_seen(m->src, p.id);

  if (use_route(m, r, new_timers)) {
    p.native = p.v2 && r->long_ids && (m->attempts == 1 || m->retry_route);
    p.route_changed = m->retry_route && p.native;        // so that the recipient answers by the way this comes
    m->retry_route = 0;
    send_routed(m->src, &p, r, 0);
    double t = airtime(&p);
    if (new_timers) m->give_up_at = now + (share * (1.0 + ((is_v2(&p) ? 10 : 7) * t + .3) * (r->n + 1)) + (1 - share) * (.5 + (6 * t + .25) * (r->n + 1))) * timer_stretch(m->src);
    else m->give_up_at = now + timer_scale * (.5 + (6 * t + .25) * (r->n + 1));                  // calcDirectTimeoutMillisFor()
  } else {
    if (p.v2 && goes_native(m)) { p.native = 1; m->native_attempt = m->attempts; }
    if (near_auto && steer == 2 && nodes[m->src].new_firmware && m->floods < 2) p.within = (m->floods ? 3 : 1) * fmin(reach_now[m->src], reach_count ? around[m->src] : far_from);
    if (near_auto && steer == 1 && nodes[m->src].new_firmware && m->floods < 2) p.most_hops = (m->floods ? 3 : 1) * (int)ceil(fmin(reach_now[m->src], far_hops));
    if (near_first && nodes[m->src].new_firmware && m->floods < 2) p.within = (m->floods ? 3 : 1) * near_first;
    if (expand && nodes[m->src].new_firmware && m->floods < 2) p.most_hops = (m->floods ? 3 : 1) * (int)fmax(expand, r->n ? r->n + 3 : 0);
    send_flood(m->src, &p, 1, 0);
    double t = airtime(&p);
    m->floods++;
    if (new_timers) m->give_up_at = now + (share * (2 + (p.native && native_k ? native_k : flood_k) * t) + (1 - share) * (.5 + 16 * t)) * (1 << (m->floods - 1)) * (.8 + .4 * uniform()) * timer_stretch(m->src);
    else if (long_flood_timer) m->give_up_at = now + 2 + 45 * t;                                 // an idea that was dropped
    else m->give_up_at = now + timer_scale * (.5 + 16 * t);                                      // calcFloodTimeoutMillisFor()
  }
}
static int may_try_again(const Message *m) {
  if (m->is_request) return m->attempts < 2;        // the user tries once more
  if (!policy) return m->attempts < max_attempts;
  // docs/agents/sending_packets.md: a message floods at most twice. After four tries on a known route, only once.
  int spent_routed_tries = m->attempts - m->floods >= 4;
  return m->floods < (spent_routed_tries ? 1 : 2);
}

static void confirm(int msg, int attempt) {
  Message *m = &messages[msg];
  if (m->confirmed >= 0) return;
  m->confirmed = now;
  m->finished = 1;
  m->by_native = m->native_attempt && m->native_attempt == attempt;
  if (m->native_attempt) learn(m, m->by_native);
}
static void send_receipt(int n, int to, int msg, const Packet *heard) {
  Packet p = new_packet(RECEIPT, n, to, msg);
  if (heard) { p.v2 = heard->v2; p.native = heard->native; p.answers = heard->attempt; if (expand) p.most_hops = heard->n + 4; p.within = heard->within; }
  mark_seen(n, p.id);
  if (routes[n][to].known) send_routed(n, &p, &routes[n][to], .2);
  else { p.native = 0; send_flood(n, &p, 1, .2); }
}
// Tells 'to' the route its message took, which also confirms the message.
static void send_route_return(int n, int to, int msg, const Packet *heard, const Packet *second, int reciprocal, int flood, double delay) {
  Packet p = new_packet(ROUTE_RETURN, n, to, msg);
  p.reciprocal = reciprocal;
  p.v2 = heard->v2;
  p.native = heard->native && !flood;
  p.answers = heard->kind == DIRECT ? heard->attempt : 0;
  p.found_long = heard->native;
  p.found_n = heard->n;
  memcpy(p.found, heard->route, sizeof p.found);
  if (second) { p.backup_n = second->n; memcpy(p.backup, second->route, sizeof p.backup); }
  mark_seen(n, p.id);
  if (flood && expand) p.most_hops = heard->n + 4;
  if (flood) p.within = heard->within * 1.5;      // it starts at the other end
  if (flood) send_flood(n, &p, 2, delay);
  else send_routed(n, &p, &routes[n][to], delay);
}

static void receive_direct_v1(int n, const Packet *p, double cost, int repeat) {
  Message *m = &messages[p->msg];
  int choosy = nodes[n].new_firmware && strong_first;
  if (repeat) {
    if (p->flood && nodes[n].new_firmware && m->has_best && m->choose_at > 0 && m->best.id == p->id) {
      if (cost < m->best.cost) { m->best = *p; m->best.cost = cost; }
    } else if (nodes[n].new_firmware && !p->flood) {
      send_receipt(n, p->src, p->msg, p);       // the last repeater missed the first one
    }
    return;
  }
  mark_seen(n, p->id);
  if (!p->flood) { send_receipt(n, p->src, p->msg, p); return; }
  if (choosy || !m->has_best) { m->best = *p; m->has_best = 1; }
  if (choosy) {
    m->best.cost = cost;
    m->has_second = 0;
    m->choose_at = now + .3 + 1.5 * airtime(p);
    settled[p->msg] = 0;
  } else {
    int back_the_same_way = answer_back && nodes[n].new_firmware && m->floods <= 1;
    if (back_the_same_way) {
      short back[MAX_HOPS];
      reversed(back, p->route, p->n);
      set_route(n, p->src, p->n, back, 0);
    }
    send_route_return(n, p->src, p->msg, p, NULL, 0, !back_the_same_way, .2);
  }
}
static void receive_direct_v2(int n, const Packet *p, double cost, int repeat) {
  Message *m = &messages[p->msg];
  if (!p->flood) {
    if (repeat) return;
    mark_seen(n, p->id);
    if (p->route_changed) {                  // it came by a detour: both sides adopt the new route
      short back[MAX_HOPS];
      reversed(back, p->route, p->n);
      set_route(n, p->src, p->n, back, p->native);
      send_route_return(n, p->src, p->msg, p, NULL, 0, 0, .05);
    } else {
      send_receipt(n, p->src, p->msg, p);
    }
    return;
  }
  int is_best = m->has_best && m->best.id == p->id;
  if (repeat && !is_best) return;            // came along a route first, and was answered then
  Packet copy = *p;
  copy.cost = cost;
  mark_seen(n, p->id);
  if (!is_best) {
    m->best = copy;
    m->has_best = 1;
    m->has_second = 0;
    m->choose_at = now + (p->ttl <= 3 && p->route_changed ? .3 : .6 + 2 * airtime(p));
    settled[p->msg] = 0;
    return;
  }
  if (m->choose_at < 0) return;
  if (cost < m->best.cost) { Packet old = m->best; m->best = copy; copy = old; }
  int differs = copy.n != m->best.n;
  for (int i = 0; i < copy.n && !differs; i++) differs = copy.route[i] != m->best.route[i];
  if (differs && (!m->has_second || copy.cost < m->second.cost)) { m->second = copy; m->has_second = 1; }
}
static void choose_route(int msg) {          // the recipient has waited long enough for more copies
  Message *m = &messages[msg];
  m->choose_at = -2;
  if (!is_v2(&m->best)) { send_route_return(m->dst, m->src, msg, &m->best, NULL, 0, 1, .05); return; }
  short back[MAX_HOPS];
  reversed(back, m->best.route, m->best.n);
  set_route(m->dst, m->src, m->best.n, back, m->best.native);
  send_route_return(m->dst, m->src, msg, &m->best, m->has_second ? &m->second : NULL, 0, m->floods > 1 && !m->best.route_changed, .05);
}

static void receive(int n, const Packet *p, double cost) {
  if (p->v2 && p->src != n) learnt[n][p->src].met = 1;
  int repeat = seen(n, p->id);
  Message *m = &messages[p->msg];
  switch (p->kind) {
    case DIRECT:
      if (m->delivered < 0) m->delivered = now;
      if (is_v2(p)) receive_direct_v2(n, p, cost, repeat);
      else receive_direct_v1(n, p, cost, repeat);
      break;
    case ROUTE_RETURN: {
      if (repeat) break;
      mark_seen(n, p->id);
      set_route(n, p->src, p->found_n, p->found, p->found_long);
      Route *r = &routes[n][p->src];
      r->has_backup = p->backup_n > 0;
      if (r->has_backup) { r->backup_n = p->backup_n; memcpy(r->backup, p->backup, sizeof r->backup); }
      if (p->reciprocal) break;
      confirm(p->msg, p->answers);
      if (p->flood && mode != V2) send_route_return(n, p->src, p->msg, p, NULL, 1, 0, .5);
      break;
    }
    case RECEIPT:
      mark_seen(n, p->id);
      confirm(p->msg, p->answers);
      break;
    case ROUTE_BROKEN: {
      if (repeat) break;
      mark_seen(n, p->id);
      if (m->src == n) {
        if (!m->finished && m->attempts == p->attempt && m->give_up_at > now + .1) {
          m->give_up_at = now + .05;
          Route *r = &routes[n][m->dst];
          if (mixed && r->has_backup) {              // as the firmware does: at once by the second route, without counting this as an attempt
            r->n = r->backup_n;
            memcpy(r->route, r->backup, sizeof r->route);
            r->has_backup = 0;
            m->retry_route = 1;
          } else if (mixed) {
            r->known = 0;
          }
        }
        break;
      }
      Route *r = &routes[n][m->src];         // the way back is broken: send the confirmation again, as a flood
      if (!r->known) break;
      r->known = 0;
      if (m->confirmed >= 0) break;
      if (m->has_best) send_route_return(n, m->src, p->msg, &m->best, m->has_second ? &m->second : NULL, 0, 1, .05);
      else send_receipt(n, m->src, p->msg, NULL);
      break;
    }
    default: break;
  }
}

// ---- how far floods travel ------------------------------------------------------------------------------------------

#define BINS 6
static const int bin_ends[BINS] = {2, 5, 10, 20, 40, 254};      // repeaters crossed
static int bin_of(int hops) { int b = 0; while (b < BINS - 1 && hops > bin_ends[b]) b++; return b; }
static double local_delay;
static double distance(int a, int b) { return hypot(nodes[a].x - nodes[b].x, nodes[a].y - nodes[b].y); }
static double flood_air[2][BINS], flood_air_local[2], flood_air_far[2];        // of relays, for group messages and adverts: by how far they are from the origin
static long got_at[BINS], could_at[BINS], arrived_after[MAX_HOPS + 2], got_local, could_local, group_relays;

// ---- repeaters ------------------------------------------------------------------------------------------------------

static int on_route(const Packet *p, int n) {
  for (int i = 0; i < p->n; i++) if (p->route[i] == n) return 1;
  return 0;
}
static int recently_heard(int by, int whom) { return now - last_heard[by][whom] <= MAP_MAX_AGE; }

// The repeater that best joins 'from' and 'to', by the weaker of its two links, or -1. 'asker' is one of the two, and may use
// only what it knows: its own readings, and the maps it has received. b's map covers both links, in both directions.
static int find_middle(int from, int to, int avoid, const Packet *p, double better_than, int asker) {
  int best = -1, other = asker == to ? from : to;
  NEAR_RELAYS(b, asker) {
    if (b == from || b == to || b == avoid || now - last_map[asker][b] > MAP_MAX_AGE || !recently_heard(asker, b)) continue;
    if (!in_map(b, from) || !in_map(b, to)) continue;
    if (!recently_heard(b, other) || on_route(p, b)) continue;
    double margin = fmin(usual_margin(from, b), reported_margin(b, to));
    if (margin > better_than) { better_than = margin; best = b; }
  }
  return best;
}

static int in_set(const NodeSet *s, int n) { return s->bits[n / 8] >> n % 8 & 1; }
static int by_byte(const NodeSet *s, int n) { return byte_trust && s->bytes[nodes[n].id_byte / 8] >> nodes[n].id_byte % 8 & 1; }
static int is_ambiguous(int from, int n) {       // could this 1-byte ID be that of another neighbour?
  NEAR_RELAYS(j, n) if (j != from && j != n && nodes[j].id_byte == nodes[from].id_byte && usual_margin(j, n) >= 0) return 1;
  return 0;
}
static void add_senders(NodeSet *s, const Packet *p, int from, int n) {
  if (short_ids && !p->native) {
    if (byte_trust) for (int i = 0; i < p->n; i++) s->bytes[nodes[p->route[i]].id_byte / 8] |= 1 << nodes[p->route[i]].id_byte % 8;
    if (is_ambiguous(from, n)) return;
    s->bits[from / 8] |= 1 << from % 8;
    return;
  }
  s->bits[from / 8] |= 1 << from % 8;
  for (int i = 0; i < p->n; i++) s->bits[p->route[i] / 8] |= 1 << p->route[i] % 8;
}
// Have all our neighbours probably heard what 'senders' have sent? Each one's map tells whom it hears, and how well. Old firmware sends
// no maps, but it relays every flood that it hears, so as long as we have not heard that, the answer is no.
static double fullness(int n) { return ((load[n] + own_load[n]) / 60 - budget_from) / (budget_to - budget_from); }     // 0: quiet. 1: as full as it should be
static int all_covered(int n, const NodeSet *senders, double max_loss) {
  double lax = cover_busy ? fmin(fmax(fullness(n) / cover_busy_to, 0), 1) : 0;
  NEAR_RELAYS(j, n) {
    if (j == n || in_set(senders, j) || reported_margin(n, j) < 0) continue;
    if (!nodes[j].new_firmware) {        // it sends no map, but it is in the maps of those senders that are new
      double loss = by_byte(senders, j) ? 1 - byte_trust : 1;
      if (cover_old) NEAR_RELAYS(k, j)
        if (nodes[k].new_firmware && in_map(k, j) && (in_set(senders, k) || by_byte(senders, k)) && usual_margin(n, k) >= 0 && usual_margin(j, k) >= 0)
          loss *= 1 - (in_set(senders, k) ? 1 : byte_trust) * .9 * .5 * erfc(-(usual_margin(j, k) - 3) / 3.9 / 1.41421356);
      if (loss > cover_old) return 0;
      continue;
    }
    double loss = by_byte(senders, j) ? 1 - byte_trust : 1;
    if (max_loss < 0) max_loss = -max_loss; else if (cover_link) max_loss = fmin(.5, cover_link * nodes[j].in_range);
    if (lax && max_loss < cover_busy) max_loss += (cover_busy - max_loss) * lax;
    if (loss > max_loss) NEAR(k, j) {
      if ((as_built && k >= relays) || loss <= max_loss) break;
      if ((in_set(senders, k) || by_byte(senders, k)) && in_map(j, k)) loss *= 1 - (in_set(senders, k) ? 1 : byte_trust) * .9 * .5 * erfc(-usual_margin(k, j) / 3.9 / 1.41421356);      // a tenth is lost in collisions
      else if (map_other_way && map_cap && map_true[j] > map_listed[j] && is_repeater(k) && nodes[k].new_firmware && (in_set(senders, k) || by_byte(senders, k)) && in_map(k, j) && usual_margin(n, k) >= 0)
        loss *= 1 - (in_set(senders, k) ? 1 : byte_trust) * .9 * .5 * erfc(-(usual_margin(j, k) - 3) / 3.9 / 1.41421356);
    }
    if (loss > max_loss) return 0;
  }
  return 1;
}

// How long to wait at most before relaying a flood. The wait keeps neighbours from talking at once, and leaves time to hear them.
// What the firmware does: waits in turn, but as today if it cannot tell who sent the first copy
static int more_useful(int n, int from, const NodeSet *senders);
static double wait_in_turn(int n, int from, const NodeSet *senders, const Packet *p) {
  double t = airtime(p), load_too = direct_first && !can_wait(p->kind) ? 1 : 1 + group_stretch * busy_share(n);
  if (short_ids && !p->native && is_repeater(from) && is_ambiguous(from, n)) return uniform() * 2.5 * t;
  if (nodes[n].share_new < turns_from) return uniform() * 2.5 * t;
  if (person_wait == 1 && !is_repeater(from)) return uniform() * 2.5 * t;
  double turn = fmin(more_useful(n, from, senders), 8);
  if (person_wait == 2 && !is_repeater(from)) turn = fmin(turn, 2);
  if (person_wait == 3 && !is_repeater(from)) turn /= 2;
  if (!can_wait(p->kind)) turn *= urgent_turn;
  if (turns_blend) turn *= (nodes[n].share_new - turns_from) / (1 - turns_from);
  return t * (uniform() * window_min + window_each * turn) * load_too;
}
static double relay_window(int n, const Packet *p) {
  double t = airtime(p);
  if (!nodes[n].new_firmware || !scale_wait) return 2.5 * t;
  return t * fmax(window_min, window_each * (hubs_first ? nodes[n].better : nodes[n].in_range)) * (direct_first && !can_wait(p->kind) ? 1 : 1 + group_stretch * busy_share(n));
}

// How many neighbours of n have probably not heard what 'senders' have sent?
static int still_missing(int n, const NodeSet *senders) {
  int missing = 0;
  for (int j = 0; j < relays; j++) {
    if (j == n || in_set(senders, j) || usual_margin(n, j) < 0) continue;
    double loss = 1;
    for (int k = 0; k < count; k++) if (in_set(senders, k)) loss *= 1 - .9 * .5 * erfc(-usual_margin(k, j) / 3.9 / 1.41421356);
    missing += loss > .3;
  }
  return missing;
}
// The same as far as others can tell from two maps: those of n and of 'from'
static int still_missing_by_map(int n, int from, const NodeSet *senders, int viewer) {
  int missing = 0;
  NEAR_RELAYS(j, n)
    if (j != n && j != from && usual_margin(j, n) >= 0 && !in_set(senders, j) && (n == viewer || in_map(n, j)))
      missing += !is_repeater(from) || (as_built && !nodes[from].new_firmware) || usual_margin(j, from) < 0 || !in_map(from, j);
  if (map_total && map_cap && n != viewer && map_true[n] > map_listed[n]) missing = missing * map_true[n] / map_listed[n];
  return missing;
}
// How many neighbours that have probably heard 'from' would reach more repeaters without this packet than n?
static int more_useful(int n, int from, const NodeSet *senders) {
  int by_map = useful_first == 3, mine = by_map ? still_missing_by_map(n, from, senders, n) : still_missing(n, senders), more = 0;
  NEAR_RELAYS(j, n)
    if (j != n && j != from && usual_margin(j, n) >= 1 && (as_built && (!is_repeater(from) || !nodes[from].new_firmware) ? 0 : by_map && is_repeater(from) ? (in_map(from, j) ? usual_margin(j, from) : -1) : usual_margin(from, j)) >= 0 && !in_set(senders, j)) {
      if (by_map && !nodes[j].new_firmware) continue;
      int theirs = by_map ? still_missing_by_map(j, from, senders, n) : still_missing(j, senders);
      more += theirs > mine || (theirs == mine && j < n && useful_first >= 2);
    }
  return more;
}
static int sends_quietly(int n) { return home_copy == 3 || (home_copy == 2 && nodes[n].has_home); }
static int copies_to_cancel(int n) {
  int in_range = nodes[n].in_range;
  if (cover_any && nodes[n].new_firmware && cancel && !nodes[n].relays_all && load[n] / 60 >= cancel_load) return 1;
  if (!nodes[n].new_firmware || !cancel || in_range <= 5 || nodes[n].relays_all || load[n] / 60 < cancel_load) return 999;
  return in_range <= 10 ? 3 : 2;
}

static void hop_receipt(int n, const Packet *p, int to) {
  Packet r = *p;
  r.kind = HOP_RECEIPT;
  r.dst = to;
  r.src = n;
  enqueue(n, &r, now + .03 + uniform() * .05, 0, 0);
}

static void hear_routed(int n, const Packet *p, int from) {
  if (p->dst == n && is_v2(p)) {
    int repeat = seen(n, p->id);
    receive(n, p, 0);
    if ((p->kind != DIRECT || repeat) && p->pos >= p->n) hop_receipt(n, p, from);
    return;
  }
  if (p->dst == n && (p->kind == RECEIPT || p->pos >= p->n)) { receive(n, p, 0); return; }
  if (p->pos >= p->n || !is_repeater(n)) return;

  int next = p->route[p->pos];
  if (is_v2(p) || p->long_ids ? next != n : nodes[next].id_byte != nodes[n].id_byte) return;      // v1 matches on a 1-byte ID
  if (seen(n, p->id)) {
    if (is_v2(p)) hop_receipt(n, p, from);
    return;
  }
  mark_seen(n, p->id);
  Packet on = *p;
  on.pos++;
  on.detours = 0;
  int quick = mode == V2 || (nodes[n].new_firmware && hop_retry);
  double wait = quick ? .02 + uniform() * .3 * airtime(&on) : uniform() * 1.5 * airtime(&on);
  enqueue(n, &on, now + wait, 0, 0);
}

// A node hears a flood: either another copy of one that it is waiting to relay, or something new, which it may relay in turn.
static void hear_flood(int n, const Packet *p, int from, double signal) {
  Node *node = &nodes[n];
  int choosy = mode == STAGE1 && node->new_firmware && strong_first;
  if (map_routes && node->new_firmware && is_repeater(from) && is_repeater(n)) signal = .35 * signal + .65 * (usual_margin(from, n) + limit);
  double cost = is_v2(p) ? p->cost + (float)link_cost(signal) : link_cost(signal) + .5 * p->n;    // v1 packets carry no cost

  if (p->dst == n && !can_wait(p->kind)) { receive(n, p, cost); return; }
  if (seen(n, p->id)) {
    for (int i = 0; i < node->queued; i++) {
      Queued *q = &node->queue[i];
      if (q->p.id != p->id || !q->p.flood) continue;
      q->copies++;
      add_senders(&q->senders, p, from, n);
      if (q->copies >= copies_to_cancel(n) && !(roll_call && q->p.hops == 1 && (q->p.kind == ADVERT || (q->p.kind == GROUP && q->p.id % 4 == 0)))
          && (!cover || all_covered(n, &q->senders, cover_loss))) {
        if (sends_quietly(n)) q->p.quiet = 1; else unqueue(n, i);
      } else if ((is_v2(p) || (choosy && q->p.cost - cost > .5)) && cost < q->p.cost && p->n < MAX_HOPS - 1) {
        memcpy(q->p.route, p->route, sizeof q->p.route);      // a better copy: pass that one on instead
        q->p.route[p->n] = n;
        q->p.n = p->n + 1;
        q->p.cost = cost;
      }
      break;
    }
    return;
  }
  mark_seen(n, p->id);
  if (p->kind == GROUP && !is_repeater(n)) {
    node->got++;
    group_delay += now - messages[p->msg].sent;
    messages[p->msg].reached++; messages[p->msg].reached_homes += nodes[n].at_home;
    if (local_radius) {
      got_at[bin_of(far_away[p->src][n])]++;
      arrived_after[p->hops]++;
      if (distance(p->src, n) <= local_radius) { got_local++; local_delay += now - messages[p->msg].sent; }
    }
  }
  if (p->kind == ADVERT && !is_repeater(n)) messages[p->msg].reached++;
  if (p->kind == ADVERT && p->n >= 8) return;                 // flood.max.advert
  if (!is_repeater(n) || p->n >= MAX_HOPS - 1 || !node->relays_native) return;
  if (is_v2(p) && p->ttl <= 1) return;
  if (hop_limit && p->hops >= hop_limit) return;
  if (p->most_hops && p->hops >= p->most_hops && node->new_firmware) return;
  if (p->hops > 0 && (radius || p->within)) {
    double far = hypot(node->x - p->ox, node->y - p->oy);
    if ((p->within && far > p->within && node->new_firmware) || (radius && far > radius && (p->kind == GROUP || radius_all))) return;
  }
  if (steer && node->new_firmware && p->hops > 0) {       // the first repeater always passes it on
    double far = steer == 2 ? hypot(node->x - p->ox, node->y - p->oy) : p->hops;
    int request = p->kind == DIRECT && messages[p->msg].is_request;
    if (far > reach_now[n] * (p->kind == ADVERT ? reach_adverts : p->kind == GROUP ? 1 : request ? reach_requests : reach_private)) { over_budget++; return; }
  }
  if (budget && node->new_firmware && p->hops > 0) {      // the first repeater always passes it on
    double full = ((load[n] + own_load[n]) / 60 - budget_from) / (budget_to - budget_from);
    double far = budget == 2 ? hypot(node->x - p->ox, node->y - p->oy) / far_from : (p->hops + 1e-6) / far_hops;
    int awaited = !can_wait(p->kind) && !(p->kind == DIRECT && messages[p->msg].is_request);
    double reach = p->kind == ADVERT ? fmax(1 / full - 1, 0) : fmax(1 / full, no_floor ? 0 : 1);
    if (awaited) reach *= far_private;
    if (full > 0 && !(awaited && !far_private) && far > reach) { over_budget++; return; }
  }

  Packet on = *p;
  if ((radius || budget == 2 || steer == 2 || p->within) && p->hops == 0) { on.ox = node->x; on.oy = node->y; }
  on.quiet = 0;
  if (map_routes && node->new_firmware && is_repeater(from) && on.n > 0 && on.route[on.n - 1] == from && on.n < MAX_HOPS - 3
      && usual_margin(from, n) < 7) {
    int middle = find_middle(from, n, -1, &on, usual_margin(from, n) + 3, n);     // this link is usually weak: record a way round it
    if (middle >= 0) {
      on.route[on.n++] = middle;
      if (mode == V2) cost = p->cost + link_cost(usual_margin(from, middle) + limit) + link_cost(usual_margin(middle, n) + limit);
    }
  }
  on.route[on.n++] = n;
  on.cost = cost;
  on.hops++;
  if (on.ttl) on.ttl--;

  double window = relay_window(n, &on), extra = 0;
  if (((choosy || mode == V2) && strong_first) || p->native) extra = fmin(fmax((6 - (signal - limit)) / 6, 0), 1) * (as_built ? 1.5 * airtime(&on) : window * .6);   // weak copies wait longer
  double busy = load[n] / 60;
  int quiet = sends_quietly(n);
  NodeSet senders = {{0}};
  add_senders(&senders, p, from, n);
  if (node->new_firmware && thin && on.kind == GROUP && busy > .05 && on.hops > 1 && !node->relays_all
      && uniform() < (busy - .05) / .95 * 1.5 && (!cover || all_covered(n, &senders, cover_loss))) {
    if (!quiet) return;
    on.quiet = 1;
  }
  int priority = node->new_firmware && direct_first ? (can_wait(on.kind) ? 10 + on.hops : requests_later && on.kind == DIRECT && on.msg >= 0 && messages[on.msg].is_request ? 2 : 1) : on.hops;
  double wait = uniform() * window;
  if (useful_first && node->new_firmware) {
    int more = as_built ? 0 : more_useful(n, from, &senders);
    double t = airtime(&on), load_too = direct_first && !can_wait(on.kind) ? 1 : 1 + group_stretch * busy_share(n);
    wait = useful_first == 1 ? uniform() * t * fmax(window_min, window_each * more) * load_too : t * (uniform() * window_min + window_each * fmin(more, 8)) * load_too;
    if (as_built) wait = wait_in_turn(n, from, &senders, &on);
  }
  enqueue(n, &on, now + extra + wait, priority, 0);
  if (node->queued && node->queue[node->queued - 1].p.id == on.id) { node->queue[node->queued - 1].senders = senders; node->queue[node->queued - 1].from = from; }
}

static void hear(int n, const OnAir *tx, double signal) {
  const Packet *p = &tx->p;
  Node *node = &nodes[n];
  last_heard[n][tx->from] = now;
  load[n] += tx->end - tx->start;
  if (p->kind == NEIGHBOUR_MAP) { last_map[n][tx->from] = now; return; }
  if (p->native && !node->new_firmware) return;           // a version that old firmware does not know

  if (node->new_firmware && hop_retry) {      // does this show that something we sent on has arrived?
    for (int i = 0; i < MAX_WATCHED; i++) {
      Watched *w = &node->watched[i];
      if (!w->used) continue;
      int same = p->id == w->p.id;
      if ((same && (p->flood || p->pos > w->p.pos || (p->kind == HOP_RECEIPT && p->dst == n)))
          || (w->p.pos >= w->p.n && w->p.kind == DIRECT && (p->kind == RECEIPT || p->kind == ROUTE_RETURN) && p->msg == w->p.msg && tx->from == w->p.dst))
        w->used = 0;
    }
    if (!p->flood)
      for (int i = 0; i < node->queued; i++) {
        Queued *q = &node->queue[i];
        if (q->p.id == p->id && !q->p.flood && p->pos > q->p.pos && q->tries > 0) unqueue(n, i--);
      }
  }
  if (p->kind == HOP_RECEIPT) return;
  if (p->flood && is_repeater(tx->from)) passed_on[n][p->id >> 3] |= 1 << (p->id & 7);
  if (p->flood) hear_flood(n, p, tx->from, signal);
  else hear_routed(n, p, tx->from);
}

// When should the next hop have been heard passing the packet on, or the recipient confirming it?
static double time_to_answer(int n, const Packet *p, int tries) {
  if (pr2670_waits) return 1.54 + 2 * airtime(p) + .1 * tries;
  double t = airtime(p), wait;
  if (p->pos >= p->n) {
    wait = .2 + airtime_of(mode == V2 ? 14 : 12) + .35;
  } else {
    int quick = mode == V2 || (hop_retry && nodes[p->route[p->pos]].new_firmware);
    wait = (quick ? .3 : 1.5) * t + t + .15 + .25;
  }
  return (wait * (1 + .6 * tries) + uniform() * t) * timer_stretch(n);
}
static void sent_on(int n, const Packet *p, int tries) {       // watch for the next hop, or repeat blindly if it will be silent
  if (p->flood && nodes[n].new_firmware && !(first_not & 1 << p->kind) && (p->hops == 0 ? first_hop : p->hops == 1 ? second_hop : 0) > tries && !(passed_on[n][p->id >> 3] >> (p->id & 7) & 1))
    for (int i = 0; i < 8; i++) {
      if (started[n][i].used) continue;
      started[n][i].p = *p;
      started[n][i].tries = tries;
      started[n][i].used = 1;
      started[n][i].deadline = now + first_wait * (1 + (6 + 3 * uniform()) * airtime(p)) * (1 + 2 * busy_share(n));
      starts[n]++;
      break;
    }
  if (!nodes[n].new_firmware || !hop_retry || !nodes[n].alive || p->flood || p->kind == HOP_RECEIPT || p->kind == NEIGHBOUR_MAP) return;
  int last_link = p->pos >= p->n;
  if (last_link && (p->kind == RECEIPT || (p->kind != DIRECT && !is_v2(p)))) {
    if (tries < 1) enqueue(n, p, now + .25 + uniform() * .3, 0, 1);
    return;
  }
  double wait = time_to_answer(n, p, tries);
  for (int i = 0; i < MAX_WATCHED; i++) {
    Watched *w = &nodes[n].watched[i];
    if (w->used) continue;
    *w = (Watched){*p, now + wait, tries, 1};
    watches[n] = 1;
    return;
  }
}

// Version 2 only: tells the sender, back along the hops passed so far, that a route has failed.
static void report_broken_route(int n, const Packet *p) {
  Message *m = &messages[p->msg];
  int last_link = p->pos >= p->n;
  if (n == p->src) {
    if (m->src != n || mixed) {
      Packet e = new_packet(ROUTE_BROKEN, n, n, p->msg);
      e.attempt = p->attempt;
      receive(n, &e, 0);
    } else if (!m->finished && m->attempts == p->attempt && m->give_up_at > now + .1 && !(last_link && is_repeater(n))) {
      m->give_up_at = now + .05;
    }
    return;
  }
  int me = -1;
  for (int i = 0; i < p->n && i <= p->pos; i++) if (p->route[i] == n) me = i;
  if (me < 0) return;
  Packet e = new_packet(ROUTE_BROKEN, n, p->src, p->msg);
  e.attempt = p->attempt;
  e.v2 = p->v2; e.native = p->native; e.long_ids = p->long_ids;
  e.n = me;
  reversed(e.route, p->route, me);
  mark_seen(n, e.id);
  enqueue(n, &e, now, 0, 0);
}

// The next hop stayed silent. Try again twice, then look for a way around it, then give up as version 1 or 2 would.
static void no_answer(int n, Watched *w) {
  Packet p = w->p;
  w->used = 0;
  if (w->tries < 2) { enqueue(n, &p, now, 0, w->tries + 1); return; }
  if (p.kind == HOP_RECEIPT) return;

  int last_link = p.pos >= p.n;
  if (!last_link) last_map[n][p.route[p.pos]] = NEVER;               // silent three times: no longer a candidate for detours
  if (detour && !last_link && p.detours < 2) {
    int after = p.pos + 1 < p.n ? p.route[p.pos + 1] : p.dst;        // the hop after the silent one
    if (is_repeater(after)) {                                        // maps list repeaters, not people
      int middle = find_middle(n, after, p.route[p.pos], &p, 3, n);
      if (middle >= 0) {
        p.route[p.pos] = middle;
        p.detours++;
        p.route_changed = 1;
        enqueue(n, &p, now, 0, 0);
        return;
      }
    }
  }
  if (!is_v2(&p)) return;
  if (last_link && p.kind == DIRECT && is_repeater(n)) {             // the person is not where they were: small local flood
    Packet local = p;
    local.flood = local.route_changed = local.hops = 1;
    local.ttl = 3;
    local.cost = local.n;
    local.pos = 0;
    enqueue(n, &local, now, 0, 0);
    return;                                                          // the sender's own timer covers the rest
  }
  if (p.kind == DIRECT || p.kind == RECEIPT || p.kind == ROUTE_RETURN) report_broken_route(n, &p);
}

// ---- transmitting ---------------------------------------------------------------------------------------------------

static double power(double db) { return pow(10, db / 10); }
static double interference_at(int n, int except_a, int except_b) {
  double sum = 0;
  for (int i = 0; i < MAX_ON_AIR; i++)
    if (on_from[i] >= 0 && i != except_a && i != except_b) {
    #ifdef LARGE
      if (snr[on_from[i]][n] < limit - HORIZON) continue;
    #endif
      sum += power(snr[on_from[i]][n] - quiet_by * on_air[i].p.quiet);
    }
  return sum;
}

// Today's firmware, with 'set cad on' left off, notices only a packet that it is itself receiving, and only once the preamble is well
// under way. New firmware also senses packets that it cannot follow.
static int channel_busy(int n) {
  Node *node = &nodes[n];
  if (node->rx.tx >= 0 && now - on_air[node->rx.tx].start > 8 * symbol) return 1;       // receiving a packet
  if (!node->new_firmware || !sense || !on_air_count) return 0;
  for (int i = 0; i < MAX_ON_AIR; i++)
    if (on_from[i] >= 0 && snr[on_from[i]][n] >= limit + 6 && now - on_air[i].start > 3 * symbol && snr[on_from[i]][n] - quiet_by * on_air[i].p.quiet >= limit + 6 && uniform() < sense_prob) return 1;
  return 0;
}

// Starts a transmission, and settles for every other node whether it locks on to it. A LoRa receiver locks on to a preamble and then
// stays with that packet. It can only be won over by a much stronger one while the preamble is still running.
static void note_distance(int n, const Packet *p, double t) {
  if (!can_wait(p->kind) || !is_repeater(n)) return;
  int advert = p->kind == ADVERT;
  flood_air[advert][bin_of(p->hops - 1)] += t;                  // how many repeaters it has crossed before this one
  if (!advert) group_relays++;
  *(distance(n, p->src) <= local_radius ? &flood_air_local[advert] : &flood_air_far[advert]) += t;
}
static void transmit(int n, const Queued *q) {
  int slot = 0;
  while (on_from[slot] >= 0) slot++;
  double t = airtime(&q->p);
  on_air[slot] = (OnAir){q->p, n, 1, q->tries, now, now + t};
  on_from[slot] = n;
  own_load[n] += t;
  if (!on_air_count || now + t < next_end) next_end = now + t;
  on_air_count++;
  nodes[n].sending = 1;
  nodes[n].rx.tx = -1;
  airtime_by_kind[q->p.kind] += t;
  sent_by_kind[q->p.kind]++;
  if (q->p.kind != NEIGHBOUR_MAP) messages[q->p.msg].airtime += t;
  if (local_radius) note_distance(n, &q->p, t);

  NEAR(j, n) {
    Receiving *rx = &nodes[j].rx;
    if (j == n || nodes[j].sending || !nodes[j].alive) continue;
    double signal = snr[n][j] - quiet_by * q->p.quiet + FAST_FADE * normal();
    double as_interference = power(signal);
    if (signal < limit - 15) continue;
    if (rx->tx >= 0) {
      if (now - on_air[rx->tx].start < preamble * relock && signal > rx->signal + 6 && signal >= limit) {
        int same = on_air[rx->tx].p.id == q->p.id;
        *rx = (Receiving){slot, signal, power(rx->signal), 1, same, 0};           // much stronger, and early enough to take over
      } else {
        if (signal > rx->signal - 20) { rx->overlap = 1; rx->same |= on_air[rx->tx].p.id == q->p.id; }
        if (signal > rx->signal + capture) rx->late = 1;
        rx->interference = fmax(rx->interference, as_interference + interference_at(j, slot, rx->tx));
      }
    } else if (signal >= limit) {
      *rx = (Receiving){slot, signal, interference_at(j, slot, -1), 0, 0, 0};
      if (rx->interference > 0 && signal - 10 * log10(rx->interference) < 20) {
        rx->overlap = 1;
        for (int i = 0; i < MAX_ON_AIR; i++) rx->same |= on_from[i] >= 0 && i != slot && snr[on_from[i]][j] > signal - 20 && on_air[i].p.id == q->p.id;
      }
    }
  }
}

static void try_to_send(int n) {
  Node *node = &nodes[n];
  if (!node->queued || node->sending || now < node->next_try) return;
  int best = -1;
  double first = 1e18;
  for (int i = 0; i < node->queued; i++) {
    Queued *q = &node->queue[i];
    if (node->new_firmware && q->p.kind == GROUP && now - q->queued_at > group_max_age && !node->relays_all && (!cover || all_covered(n, &q->senders, stale_loss ? -stale_loss : .5))) {
      if (!sends_quietly(n)) { unqueue(n, i--); dropped++; continue; }
      q->p.quiet = 1;
    }
    if (extend && node->new_firmware && node->share_new >= turns_from && q->p.flood && (urgent_extend || can_wait(q->p.kind)) && q->due <= now && q->extended < extend && q->copies > q->copies_then && !node->relays_all) {
      q->extended++;
      q->copies_then = q->copies;
      q->due = now + (as_built ? wait_in_turn(n, q->from, &q->senders, &q->p) : uniform() * relay_window(n, &q->p));
    }
    if (q->due <= now && (best < 0 || q->priority < node->queue[best].priority)) best = i;
    if (q->due < first) first = q->due;
  }
  if (best < 0) { wake[n] = group_max_age > 1e8 ? first : now; return; }
  if (channel_busy(n)) {
    if (node->busy_since == 0) node->busy_since = now;
    if (node->new_firmware && backoff == 2 && now - node->busy_since <= 30) { node->next_try = now + .12 * (1 + (int)(uniform() * 3)); return; }
    if (node->new_firmware && scale_wait && backoff == 1) {
      if (node->backoffs < 2) node->backoffs++;
      node->next_try = now + .02 + uniform() * .25 * (1 << node->backoffs);
      return;
    }
    if (now - node->busy_since <= 4) { node->next_try = now + .12 * (1 + (int)(uniform() * 3)); return; }   // getCADFailRetryDelay()
    forced++;                                                                                              // getCADFailMaxDuration()
  }
  node->busy_since = 0;
  node->backoffs = 0;
  if (on_air_count == MAX_ON_AIR) { too_many_on_air++; return; }
  Queued q = node->queue[best];
  unqueue(n, best);
  transmit(n, &q);
}

static long overlaps[3][3];     // receptions: alone, with another message, with another copy of the same; received, lost, lost to a later and stronger one

static void finish_transmissions(void) {
  if (!on_air_count || now < next_end) return;
  next_end = 1e18;
  for (int k = 0; k < MAX_ON_AIR; k++) {
    if (on_from[k] < 0) continue;
    OnAir *tx = &on_air[k];
    if (now < tx->end) { next_end = fmin(next_end, tx->end); continue; }
    tx->on = 0;
    on_from[k] = -1;
    on_air_count--;
    nodes[tx->from].sending = 0;
    NEAR(n, tx->from) {
      if (nodes[n].rx.tx != k) continue;
      Receiving rx = nodes[n].rx;
      nodes[n].rx.tx = -1;
      if (!nodes[n].alive || rx.signal < limit) continue;
      int lost = rx.interference > 0 && rx.signal - 10 * log10(rx.interference) < capture;
      overlaps[rx.overlap ? 1 + rx.same : 0][lost ? 1 + rx.late : 0]++;
      if (lost) continue;                                              // in a collision
      hear(n, tx, rx.signal);
    }
    sent_on(tx->from, &tx->p, tx->tries);
  }
}

// ---- the network and what happens in it -----------------------------------------------------------------------------

static int connected(int a, int b) {                 // could a packet get from a to b at all?
  int reached[MAX_NODES] = {0}, todo[MAX_NODES], first = 0, last = 0;
  todo[last++] = a;
  reached[a] = 1;
  while (first < last) {
    int n = todo[first++];
    if (n == b) return 1;
    if (!is_repeater(n) && n != a) continue;
    NEAR(j, n)
      if (j < count && !reached[j] && nodes[j].alive && linked(n, j)) { reached[j] = 1; todo[last++] = j; }
  }
  return 0;
}
#ifdef LARGE
// Which nodes can be reached from 'a' at all?
static void component(int a, int *reached) {
  int todo[MAX_NODES], first = 0, last = 0;
  memset(reached, 0, MAX_NODES * sizeof *reached);
  todo[last++] = a;
  reached[a] = 1;
  while (first < last) {
    int n = todo[first++];
    if (!is_repeater(n) && n != a) continue;
    NEAR(j, n) if (j < count && !reached[j] && nodes[j].alive && linked(n, j)) { reached[j] = 1; todo[last++] = j; }
  }
}
#endif
static void everybody_is_near(int all) {
  for (int i = 0; i < all; i++) {
    for (int j = 0; j < all; j++) near[i][j] = j;
    near_n[i] = all;
    near_relays[i] = relays;
  }
}
// Which of its neighbours does each repeater put in its map?
static void make_lists(void) {
  for (int n = 0; n < relays; n++) {
    int order[MAX_NODES], all = 0;
    double rank[MAX_NODES];
    NEAR_RELAYS(j, n) {
      double margin = usual_margin(j, n);
      if (j == n || margin < 0) continue;
      if (map_order == 1) margin += !nodes[j].new_firmware ? 2000 : nodes[j].in_range <= map_few ? 1000 : 0;
      int at = all++;
      for (; at > 0 && rank[at - 1] < margin; at--) { rank[at] = rank[at - 1]; order[at] = order[at - 1]; }
      rank[at] = margin; order[at] = j;
    }
    map_true[n] = all;
    map_listed[n] = all < map_cap ? all : (int)map_cap;
    for (int i = 0; i < map_listed[n]; i++) listed[n][order[i]] = 1;
  }
}
// How many repeaters are between any two nodes, by the shortest way?
static void measure_distances(void) {
  memset(far_away, 255, sizeof far_away);
  for (int a = 0; a < count; a++) {
    int todo[MAX_NODES], first = 0, last = 0;
    far_away[a][a] = 0;
    todo[last++] = a;
    while (first < last) {
      int n = todo[first++];
      if (!is_repeater(n) && n != a) continue;
      int next = n == a ? 0 : far_away[a][n] + 1;
      NEAR(j, n) if (far_away[a][j] == 255 && linked(n, j)) { far_away[a][j] = next < 254 ? next : 254; todo[last++] = j; }
    }
  }
}
static int hears_a_repeater(int n) {
  for (int j = 0; j < relays; j++) if (nodes[j].alive && linked(n, j)) return 1;
  return 0;
}

static int build_network(void) {
  count = relays + (int)people;
  double across = sqrt(aspect);
  everybody_is_near(count);
  for (int i = 0; i < count; i++) {
    nodes[i].seen = calloc(MAX_IDS / 8 + 1, 1);
    nodes[i].alive = 1;
    nodes[i].rx.tx = -1;
    nodes[i].noise = noise_spread * normal();
    if (strong_share > 0 && i < relays && uniform() < strong_share) nodes[i].tx_gain = strong_gain;
    if (i < towers) nodes[i].height = tower_gain;
    if (terrain > 0 && i < relays) nodes[i].height = terrain * fmin(-log(uniform() + 1e-300), 3.5);
  }
  // repeaters: random places until the average number of neighbours is right and all are connected
  side = sqrt(relays * 3.1 / neighbours) * pow(10, 2 * terrain / 35);
  for (int tries = 0;; tries++) {
    if (tries > 400000) return 0;
    for (int i = 0; i < relays; i++) { nodes[i].x = uniform() * side * across; nodes[i].y = uniform() * side / across; }
    for (int i = 0; i < relays; i++)
      for (int j = i + 1; j < relays; j++) set_gain(i, j, gain_between(i, j, 6 * normal()));
    double total = 0;
    for (int i = 0; i < relays; i++)
      for (int j = 0; j < relays; j++)
        if (j != i && path_gain[i][j] - nodes[j].noise >= limit + LINK_MARGIN && path_gain[j][i] - nodes[i].noise >= limit + LINK_MARGIN) total++;
    double average = total / relays;
    if (fabs(average - neighbours) < neighbours * .08) {
      int all = count, ok = 1;
      count = relays;
      update_signals();
      for (int again = 0; terrain > 0 && again < 100; again++) {       // move whoever is cut off, as nobody would put a repeater there
        int moved = 0, hub = 0, most = 0;
        for (int i = 0; i < relays; i++) {
          int links = 0;
          for (int j = 0; j < relays; j++) links += j != i && linked(i, j);
          if (links > most) { most = links; hub = i; }
        }
      #ifdef LARGE
        static int reached[MAX_NODES];
        component(hub, reached);
      #endif
        for (int i = 0; i < relays; i++) {
        #ifdef LARGE
          if (reached[i]) continue;
        #else
          if (i == hub || connected(hub, i)) continue;
        #endif
          moved++;
          nodes[i].x = uniform() * side * across;
          nodes[i].y = uniform() * side / across;
          for (int j = 0; j < relays; j++) if (j != i) set_gain(i, j, gain_between(i, j, 6 * normal()));
        }
        update_signals();
        if (!moved) break;
      }
    #ifdef LARGE
      static int all_reached[MAX_NODES];
      component(0, all_reached);
      for (int i = 1; i < relays; i++) ok &= all_reached[i];
    #else
      for (int i = 1; i < relays && ok; i++) ok = connected(0, i);
    #endif
      count = all;
      if (ok) break;
    }
    side *= average > neighbours ? 1.004 : .996;
  }
  // people: anywhere that hears at least one repeater
  for (int i = relays; i < count; i++) {
    if (homes > 0 && i - relays < homes * people) {          // 25 dB of walls: hears its own repeater well, and nobody else
      int own = (int)(uniform() * relays);
      nodes[i].x = nodes[own].x + .01;
      nodes[i].y = nodes[own].y;
      nodes[i].at_home = nodes[own].has_home = 1;
      for (int j = 0; j < i; j++) set_gain(i, j, j == own ? limit + 28 : fmin(gain_between(i, j, 6 * normal()) - 25, limit - 6));
      continue;
    }
    int close = near_pairs && (i - relays) % 2 && uniform() < near_pairs;
    do {
      nodes[i].x = uniform() * side * across;
      nodes[i].y = uniform() * side / across;
      while (close) {
        double angle = 2 * M_PI * uniform(), far = local_radius / 2 * sqrt(uniform());
        nodes[i].x = nodes[i - 1].x + far * cos(angle);
        nodes[i].y = nodes[i - 1].y + far * sin(angle);
        if (nodes[i].x >= 0 && nodes[i].y >= 0 && nodes[i].x < side * across && nodes[i].y < side / across) break;
      }
      for (int j = 0; j < i; j++) set_gain(i, j, gain_between(i, j, 6 * normal()) - 3);
      for (int j = 0; j < i; j++) {
        snr[i][j] = path_gain[i][j] - nodes[j].noise;
        snr[j][i] = path_gain[j][i] - nodes[i].noise;
      }
    } while (!hears_a_repeater(i));
  }
  update_signals();
#ifdef LARGE
  for (int i = 0; i < count; i++) {
    near_n[i] = near_relays[i] = 0;
    for (int j = 0; j < count; j++)
      if (i == j || fmax(snr[i][j], snr[j][i]) >= limit - HORIZON) { near[i][near_n[i]++] = j; near_relays[i] += is_repeater(j); }
  }
#endif
  for (int i = 0; i < count; i++) nodes[i].id_byte = random_bits() % 254;
  for (int i = 0; i < count; i++) {
    nodes[i].new_firmware = mode == TODAY ? 0 : mode == V2 ? 1 : uniform() < (is_repeater(i) || people_upgraded < 0 ? upgraded : people_upgraded);
    nodes[i].relays_native = !is_repeater(i) || uniform() < native_ready;
  }
  if (upgrade_order && mode == STAGE1)
    for (int i = 0; i < relays; i++) {
      int links = 0, ahead = 0;
      for (int j = 0; j < relays; j++) links += j != i && linked(i, j);
      for (int j = 0; j < relays; j++) {
        int theirs = 0;
        for (int k = 0; k < relays; k++) theirs += k != j && linked(j, k);
        ahead += j != i && (upgrade_order * theirs > upgrade_order * links || (theirs == links && j < i));
      }
      nodes[i].new_firmware = ahead < upgraded * relays;
    }
  for (int i = 0; layout && i < relays; i++) {
    double left = side * (layout == 2 ? .5 : upgraded);
    nodes[i].new_firmware = layout == 2 ? (nodes[i].x < left) == (nodes[i].y < left) : nodes[i].x < left;
  }
  for (int i = 0; i < count; i++) {
    for (int j = 0; j < relays; j++) if (j != i && nodes[j].relays_native && snr[j][i] >= limit + 1) nodes[i].in_range++;
    for (int j = 0; j < count; j++) {
      last_heard[i][j] = snr[j][i] >= limit + 1 ? 0 : NEVER;
      last_map[i][j] = is_repeater(j) && nodes[j].new_firmware ? last_heard[i][j] : NEVER;       // start with everybody informed
    }
    if (uses_maps()) nodes[i].next_map = uniform() * MAP_EVERY;
  }
  for (int i = 0; i < count; i++) nodes[i].share_new = share_of_new_repeaters(i);
  if (map_cap) make_lists();
  for (int n = 0; reach_count && n < count; n++) {
    double low = 0, high = 1000;
    while (high - low > .01) {
      int within = 0;
      for (int j = 0; j < relays; j++) within += j != n && hypot(nodes[j].x - nodes[n].x, nodes[j].y - nodes[n].y) <= (low + high) / 2;
      if (within >= reach_count) high = (low + high) / 2; else low = (low + high) / 2;
    }
    around[n] = high;
  }
  if (local_radius || near_requests) measure_distances();
  for (int i = 0; i < relays; i++)
    for (int j = 0; j < relays; j++) nodes[i].better += j != i && snr[j][i] >= limit + 1 && nodes[j].in_range > nodes[i].in_range;
  for (int i = 0; i < count; i++) {
    if (nodes[i].has_home && home_copy == 1) nodes[i].relays_all = 1;
    if (!regard || (is_repeater(i) && regard != 2)) continue;
    int best = -1, others = 0, tells = regard < 3 || nodes[i].new_firmware;
    for (int j = 0; j < relays; j++) if (j != i && (best < 0 || usual_margin(j, i) > usual_margin(best, i))) best = j;
    for (int j = 0; j < relays; j++) others += j != i && j != best && usual_margin(j, i) > (tells ? regard_below : -4);
    if (others <= (tells ? regard_others : 0)) nodes[best].relays_all = 1;
    if (tells || regard != 4) continue;
    int near = 0;
    for (int j = 0; j < relays; j++) near += usual_margin(i, j) > regard_below;
    for (int j = 0; j < relays; j++) if (near <= regard_others + 1 && usual_margin(i, j) > regard_below) nodes[j].relays_all = 1;
  }
  for (int i = 0; i < salt; i++) random_bits();
  return 1;
}

static int among_new(int n) {              // is the repeater that this person hears best a new one?
  int best = 0;
  for (int j = 1; j < relays; j++) if (usual_margin(j, n) > usual_margin(best, n)) best = j;
  return nodes[best].new_firmware;
}
// Once, at 'event_at': some repeaters go silent for good, and some people turn up elsewhere. Nobody is told.
static void event(void) {
  for (int i = 0; i < relays; i++)
    if (uniform() < fail_share) {
      nodes[i].alive = 0;
      in_all_queues -= in_queue[i];
      nodes[i].queued = in_queue[i] = 0;
      for (int w = 0; w < MAX_WATCHED; w++) nodes[i].watched[w].used = 0;
    }
  for (int i = relays; i < count; i++) {
    if (uniform() >= move_share) continue;
    double x = nodes[i].x, y = nodes[i].y;
    nodes[i].moved = 1;
    for (int tries = 0; tries < 500; tries++) {
      double angle = uniform() * 6.2832, distance = .5 + uniform() * 1.0;       // 1 is about the usual range of a link
      nodes[i].x = x + distance * cos(angle);
      nodes[i].y = y + distance * sin(angle);
      if (nodes[i].x < 0 || nodes[i].y < 0 || nodes[i].x > side || nodes[i].y > side) continue;
      for (int j = 0; j < count; j++) if (j != i) set_gain(i, j, gain_between(i, j, 6 * normal()) - 3);
      update_signals();
      if (hears_a_repeater(i)) break;
    }
  }
  update_signals();
}

static void send_neighbour_maps(void) {
  for (int n = 0; n < relays; n++) {
    if (now < nodes[n].next_map || !nodes[n].new_firmware) continue;
    nodes[n].next_map = now + MAP_EVERY * (.8 + .4 * uniform());
    Packet p = new_packet(NEIGHBOUR_MAP, n, -1, 0);
    p.n = nodes[n].in_range < MAP_MAX_LINKS ? nodes[n].in_range : MAP_MAX_LINKS;
    if (map_cap) p.n = map_listed[n];
    enqueue(n, &p, now, 99, 0);              // everything else goes first
  }
}
// Every 10 s. Signals wander by 'slow_fade' dB and forget where they were after about 5 minutes. Both directions wander together.
static void drift_signals(void) {
  double keep = exp(-10 / 300.), change = slow_fade * sqrt(1 - keep * keep);
  for (int i = 0; i < count; i++) NEAR(j, i) if (j > i) fade[i][j] = fade[j][i] = keep * fade[i][j] + change * normal();
  update_signals();
}

static Message *new_message(int src, int dst, int is_group) {
  Message *m = &messages[message_count++];
  m->src = src;
  m->dst = dst;
  m->is_group = is_group;
  m->sent = now;
  m->delivered = m->confirmed = m->choose_at = -1;
  return m;
}
static void send_group_message(void) {
  int from = relays + (int)(uniform() * people);
  Message *m = new_message(from, -1, 1);
  for (int i = relays; i < count; i++) nodes[i].could_get += i != from;
  for (int i = relays; local_radius && i < count; i++)
    if (i != from) { could_at[bin_of(far_away[from][i])]++; could_local += distance(from, i) <= local_radius; }
  Packet p = new_packet(GROUP, from, -1, m - messages);
  mark_seen(from, p.id);
  send_flood(from, &p, 1, 0);
}
static void send_direct_message(int pair, int after_event) {
  int a = relays + 2 * pair, b = a + 1;
  if (pair < offline * (int)(people / 2)) nodes[b].alive = 0;
  if (uniform() < .5 && nodes[b].alive) { int c = a; a = b; b = c; }
  Message *m = new_message(a, b, 0);
  m->after_event = after_event;
  m->connected = connected(a, b);
  m->first_contact = !routes[a][b].known;
  send_attempt(m - messages);
}

static void send_advert(void) {
  int from = (int)(uniform() * relays);
  if (!nodes[from].alive) return;
  Message *m = new_message(from, -1, 2);
  Packet p = new_packet(ADVERT, from, -1, m - messages);
  mark_seen(from, p.id);
  send_flood(from, &p, 3, 0);
}
static void send_request(void) {       // each person deals with three repeaters, somewhere in the network
  int from = relays + (int)(uniform() * people), to = (from * 7919 + (int)(uniform() * 3) * 104729) % relays;
  if (near_requests && uniform() < near_requests) {      // ... or most of them close by
    int candidates = 0, chosen = (from * 31 + (int)(uniform() * 3)) % 1009;
    for (int j = 0; j < relays; j++) candidates += far_away[from][j] <= 3;
    for (int j = 0, k = candidates ? chosen % candidates : -1; j < relays && k >= 0; j++) if (far_away[from][j] <= 3 && k-- == 0) to = j;
  }
  Message *m = new_message(from, to, 0);
  m->is_request = 1;
  m->connected = nodes[to].alive && connected(from, to);
  m->first_contact = !routes[from][to].known;
  send_attempt(m - messages);
}

// ---- how much airtime would have been enough? --------------------------------------------------------------------------
//
// The yardstick is somebody who knows the whole network: every packet is sent only by the fewest repeaters that get it to everybody,
// or along the shortest route, and never twice. Only links with LINK_MARGIN to spare count, or if there is no such way, any link.

static double least_margin;
static int good_link(int a, int b) { return usual_margin(a, b) >= least_margin; }

static double ideal_flood(int src, Kind kind) {      // found by always adding the repeater that brings most
  int has[MAX_NODES] = {0}, sends[MAX_NODES] = {0}, missing = 0, senders = 0;
  sends[src] = has[src] = 1;
  for (int j = 0; j < count; j++) if (good_link(src, j)) has[j] = 1;
  for (int i = relays; i < count; i++) missing += !has[i];
  int useful[MAX_NODES], order[MAX_NODES];
  while (missing) {
    int best = -1, most = 0;
    for (int j = 0; j < relays; j++) {
      if (!has[j] || sends[j]) continue;
      int gain = 0;
      for (int k = 0; k < count; k++) if (!has[k] && good_link(j, k)) gain += is_repeater(k) ? 1 : 4;
      if (gain > most) { most = gain; best = j; }
    }
    if (best < 0) break;                 // the rest cannot be reached
    sends[best] = 1;
    order[senders++] = best;
    for (int k = 0; k < count; k++) if (!has[k] && good_link(best, k)) { has[k] = 1; missing -= !is_repeater(k); }
  }
  // Drop those who turn out not to be needed, the last ones first
  for (int i = senders - 1; i >= 0; i--) {
    int has2[MAX_NODES] = {0}, todo[MAX_NODES], first = 0, last = 0, still = 0, before = 0;
    sends[order[i]] = 0;
    has2[src] = 1; todo[last++] = src;
    while (first < last) {
      int n = todo[first++];
      for (int k = 0; k < count; k++) if (!has2[k] && good_link(n, k)) { has2[k] = 1; if (sends[k]) todo[last++] = k; }
    }
    for (int k = relays; k < count; k++) { still += has2[k]; before += has[k]; }
    if (still < before) sends[order[i]] = 1;
  }
  int n = 0;
  for (int j = 0; j < count; j++) n += sends[j];
  (void)useful;
  Packet p = {.kind = kind, .flood = 1, .n = 2, .msg = -1};
  return n * airtime(&p);
}
static double ideal_route(int a, int b, Kind kind, int msg) {
  int from[MAX_NODES], todo[MAX_NODES], first = 0, last = 0;
  for (int i = 0; i < count; i++) from[i] = -1;
  from[a] = a; todo[last++] = a;
  while (first < last && from[b] < 0) {
    int n = todo[first++];
    if (!is_repeater(n) && n != a) continue;
    for (int k = 0; k < count; k++) if (from[k] < 0 && good_link(n, k)) { from[k] = n; todo[last++] = k; }
  }
  if (from[b] < 0) return -1;
  Packet p = {.kind = kind, .msg = msg};
  for (int k = from[b]; k != a; k = from[k]) p.n++;
  double sum = 0;
  for (p.pos = 0; p.pos <= p.n; p.pos++) sum += airtime(&p);
  return sum;
}
static double ideal_airtime(void) {
  static double flood[2][MAX_NODES];
  double sum = 0;
  for (int i = 0; i < message_count; i++) {
    const Message *m = &messages[i];
    least_margin = LINK_MARGIN;
    if (m->is_group) {
      double *f = &flood[m->is_group - 1][m->src];
      if (*f == 0) *f = ideal_flood(m->src, m->is_group == 2 ? ADVERT : GROUP);
      sum += *f * m->reached / (people - (m->is_group == 1));
      continue;
    }
    for (int back = 0; back < 2; back++) {
      if (back ? m->confirmed < 0 : m->delivered < 0) continue;
      double t = back ? ideal_route(m->dst, m->src, RECEIPT, i) : ideal_route(m->src, m->dst, DIRECT, i);
      if (t < 0) { least_margin = 0; t = back ? ideal_route(m->dst, m->src, RECEIPT, i) : ideal_route(m->src, m->dst, DIRECT, i); }
      if (t > 0) sum += t;
    }
  }
  return sum;
}

static void print_results(double busy) {
  double reach = 0, reach_homes = 0, group_airtime = 0, total = 0;
  int indoors = 0;
  for (int i = relays; i < count; i++) indoors += nodes[i].at_home;
  int groups = 0, listed = 0;
  printf("{\"messages\":[");
  for (int i = 0; i < message_count; i++) {
    const Message *m = &messages[i];
    if (m->is_group == 2 || m->is_request) continue;
    if (m->is_group) {
      reach += m->reached / (people - 1);
      if (indoors) reach_homes += (double)m->reached_homes / (indoors - nodes[m->src].at_home);
      group_airtime += m->airtime;
      groups++;
      continue;
    }
    // after_event, connected, first_contact, delivery time, confirmation time (-1 = never), attempts, floods, airtime, sent at,
    // how many of the two people moved, repeaters crossed by the first flood (-1 = none), last timeout
    printf("%s[%d,%d,%d,%.2f,%.2f,%d,%d,%.2f,%.1f,%d,%d,%.2f", listed++ ? "," : "", m->after_event, m->connected, m->first_contact,
           m->delivered < 0 ? -1 : m->delivered - m->sent, m->confirmed < 0 ? -1 : m->confirmed - m->sent, m->attempts, m->floods, m->airtime,
           m->sent, m->after_event ? nodes[m->src].moved + nodes[m->dst].moved : 0, m->has_best ? m->best.n : -1, m->give_up_at - m->sent);
    // ... with 'mixed': the pair, a flood went native, and was confirmed, how many of the two live among new repeaters
    if (mixed) printf(",%d,%d,%d,%d", (m->src - relays) / 2, m->native_attempt > 0, m->by_native, among_new(m->src) + among_new(m->dst));
    if (local_radius) printf(",%.2f,%d", distance(m->src, m->dst), far_away[m->src][m->dst]);
    printf("]");
  }
  for (int k = 0; k < KINDS; k++) total += airtime_by_kind[k];
  printf("]");
  double least = ideal ? ideal_airtime() : 0, advert_reach = 0, request_airtime = 0;
  int adverts = 0, requests = 0, answered = 0;
  for (int i = 0; i < message_count; i++) {
    const Message *m = &messages[i];
    if (m->is_group == 2) { adverts++; advert_reach += m->reached / people; }
    if (!m->is_request) continue;
    request_airtime += m->airtime;
    if (m->connected) { requests++; answered += m->confirmed >= 0; }
  }
  printf(",\"ideal\":%.2f,\"adverts\":%d,\"advert_reach\":%.4f,\"requests\":%d,\"answered\":%.4f,\"request_airtime\":%.2f,\"airtime_by_kind\":[", least, adverts,
         adverts ? advert_reach / adverts : 0, requests, requests ? (double)answered / requests : 0, request_airtime);
  for (int k = 0; k < KINDS; k++) printf("%s%.1f", k ? "," : "", airtime_by_kind[k]);
  printf("]");
  if (per_person) {
    long got = 0;
    printf(",\"people\":[");
    for (int i = relays; i < count; i++) { printf("%s%.4f", i > relays ? "," : "", (double)nodes[i].got / fmax(nodes[i].could_get, 1)); got += nodes[i].got; }
    printf("],\"overlaps\":[%ld,%ld,%ld,%ld,%ld,%ld,%ld,%ld,%ld", overlaps[0][0], overlaps[0][1], overlaps[0][2], overlaps[1][0], overlaps[1][1], overlaps[1][2], overlaps[2][0], overlaps[2][1], overlaps[2][2]);
    printf("],\"among_new\":[");
    for (int i = relays; i < count && mixed; i++) printf("%s%d", i > relays ? "," : "", among_new(i));
    printf("],\"group_delay\":%.2f,\"links\":[", got ? group_delay / got : 0);
    for (int i = 0; i < relays; i++) {
      int links = 0;
      for (int j = 0; j < relays; j++) links += j != i && usual_margin(j, i) >= LINK_MARGIN && usual_margin(i, j) >= LINK_MARGIN;
      printf("%s%d", i ? "," : "", links);
    }
    printf("]");
  }
  if (local_radius) {
    double local_relays = 0, local_people = 0;
    for (int a = 0; a < relays; a++) for (int b = 0; b < count; b++) if (a != b && distance(a, b) <= local_radius) { if (is_repeater(b)) local_relays++; else local_people++; }
    int far = 0;
    for (int a = 0; a < relays; a++) for (int b = 0; b < relays; b++) if (far_away[a][b] < 255 && far_away[a][b] > far) far = far_away[a][b];
    int order[MAX_NODES];                 // channel use at the tenth of all repeaters that hear most
    double most = 0, all_samples = 0;
    for (int i = 0; i < relays; i++) { int at = i; for (; at > 0 && heard_busy[order[at - 1]] < heard_busy[i]; at--) order[at] = order[at - 1]; order[at] = i; all_samples += heard_busy[i]; }
    for (int i = 0; i < relays / 10; i++) most += heard_busy[order[i]];
    printf(",\"busiest_tenth\":%.4f", all_samples ? most / (relays / 10) * busy * relays / all_samples : 0);
    printf(",\"nearby\":[%.1f,%.1f,%d],\"local\":[%ld,%ld,%.2f],\"relays_per_group\":%.1f,\"over_budget\":%ld,\"sent_again\":%ld,\"air_local\":[%.1f,%.1f],\"air_far\":[%.1f,%.1f],\"got_at\":[",
           local_relays / relays, local_people / relays, far, got_local, could_local, local_delay / fmax(got_local, 1), groups ? (double)group_relays / groups : 0, over_budget, sent_again,
           flood_air_local[0], flood_air_local[1], flood_air_far[0], flood_air_far[1]);
    for (int b = 0; b < BINS; b++) printf("%s[%d,%ld,%ld,%.1f,%.1f]", b ? "," : "", bin_ends[b], got_at[b], could_at[b], flood_air[0][b], flood_air[1][b]);
    printf("],\"reached\":[");         // group messages by the share of all people who got them, in tenths
    for (int tenth = 0; tenth < 10; tenth++) {
      int n = 0;
      for (int i = 0; i < message_count; i++) n += messages[i].is_group == 1 && (int)fmin(9, 10. * messages[i].reached / (people - 1)) == tenth;
      printf("%s%d", tenth ? "," : "", n);
    }
    printf("],\"arrived_after\":[");
    for (int h = 0; h < MAX_HOPS; h++) printf("%s%ld", h ? "," : "", arrived_after[h]);
    printf("]");
  }
  printf(",\"group_reach\":%.5f,\"group_airtime\":%.4f,\"groups\":%d,\"channel_busy\":%.4f,\"airtime\":%.2f,\"hours\":%.2f,"
         "\"group_reach_homes\":%.5f,\"dropped\":%ld,\"forced\":%ld,\"overflow\":%ld,\"transmissions\":[%ld,%ld,%ld,%ld,%ld,%ld,%ld]}\n",
         groups ? reach / groups : 0, groups ? group_airtime / groups : 0, groups, busy, total, hours, groups ? reach_homes / groups : 0, dropped, forced, too_many_on_air,
         sent_by_kind[0], sent_by_kind[1], sent_by_kind[2], sent_by_kind[3], sent_by_kind[4], sent_by_kind[5], sent_by_kind[6]);
}

int main(int argc, char **argv) {
  int known_options = sizeof options / sizeof *options;
  for (int i = 1; i < argc; i++) {
    char *eq = strchr(argv[i], '=');
    int o = 0;
    while (eq && o < known_options && (strlen(options[o].name) != (size_t)(eq - argv[i]) || strncmp(options[o].name, argv[i], eq - argv[i]))) o++;
    if (!eq || o == known_options) { fprintf(stderr, "unknown option: %s\n", argv[i]); return 2; }
    *options[o].value = atof(eq + 1);
  }
  if (repeaters + people > MAX_NODES) { fprintf(stderr, "at most %d nodes\n", MAX_NODES); return 2; }

  rng0 = (uint64_t)seed * 0x9E3779B97F4A7C15ULL + 7;
  rng1 = ((uint64_t)seed + 99) ^ 0xD1B54A32D192ED03ULL;
  for (int i = 0; i < 30; i++) random_bits();
  relays = repeaters;
  symbol = pow(2, sf) / 62500;
  limit = sf == 7 ? -7.5 : sf == 8 ? -10 : -12.5;
  preamble = ((sf <= 8 ? 32 : 16) + 4.25) * symbol;
  for (int i = 0; i < MAX_ON_AIR; i++) on_from[i] = -1;
  for (int i = 0; i < MAX_NODES; i++) wake[i] = 1e18;
  if (!build_network()) { fprintf(stderr, "no connected network found for this density\n"); return 1; }

  double end = hours * 3600, next_group = 1 + uniform() * 60 / fmax(group_rate, 1e-9), next_direct = 2, next_drift = 10, next_advert = 5, next_request = 3;
  double busy = 0;
  long samples = 0;
  int happened = 0, turn = 0, pairs = active_pairs ? active_pairs : people / 2, answers = 0;
  double answer_at[64] = {0};

  for (now = 0; now < end + 150; now += STEP) {
    long step = (long)(now / STEP + .5);
    if (!happened && now >= event_at) { happened = 1; event(); }
    if (uses_maps() && step % 500 == 0) send_neighbour_maps();
    if (slow_fade > 0 && now >= next_drift) { next_drift = now + 10; drift_signals(); }
    if (group_rate > 0 && now >= next_group && now < end && message_count < MAX_MESSAGES) {
      send_group_message();
      next_group = now - log(uniform() + 1e-300) * 60 / (group_rate * (1 - chat));
      if (chat > 0 && uniform() < chat) answer_at[answers++ % 64] = now + 4 + 26 * uniform();
    }
    for (int i = 0; chat > 0 && i < 64; i++)
      if (answer_at[i] > 0 && now >= answer_at[i] && now < end && message_count < MAX_MESSAGES) {
        send_group_message();
        answer_at[i] = uniform() < chat ? now + 4 + 26 * uniform() : 0;       // and so on
      }
    if (direct_rate > 0 && now >= next_direct && now < end && message_count < MAX_MESSAGES) {
      send_direct_message(turn++ % pairs, happened);
      next_direct = now + 60 / direct_rate * (poisson ? -log(uniform() + 1e-300) : .5 + uniform());
    }
    if (advert_rate > 0 && now >= next_advert && now < end && message_count < MAX_MESSAGES) {
      send_advert();
      next_advert = now - log(uniform() + 1e-300) * 60 / advert_rate;
    }
    if (request_rate > 0 && now >= next_request && now < end && message_count < MAX_MESSAGES) {
      send_request();
      next_request = now - log(uniform() + 1e-300) * 60 / request_rate;
    }
    finish_transmissions();

    if (step % 5 == 0) {                 // every 10 ms
      for (int n = 0; n < count; n++)
        for (int i = 0; starts[n] && i < 8; i++) {
          if (!started[n][i].used || now < started[n][i].deadline) continue;
          Packet p = started[n][i].p;
          started[n][i].used = 0;
          starts[n]--;
          if (passed_on[n][p.id >> 3] >> (p.id & 7) & 1) continue;
          sent_again++;
          enqueue(n, &p, now, 1, started[n][i].tries + 1);
        }
      for (int n = 0; n < count; n++) {
        if (!watches[n]) continue;
        watches[n] = 0;
        for (int i = 0; i < MAX_WATCHED; i++) {
          Watched *w = &nodes[n].watched[i];
          if (w->used) watches[n] = 1;
          if (w->used && now >= w->deadline) no_answer(n, w);
        }
      }
      for (int i = message_count > 400 ? message_count - 400 : 0; i < message_count; i++) {
        if (settled[i]) continue;
        Message *m = &messages[i];
        if (m->is_group || (m->finished && m->choose_at <= 0)) { settled[i] = 1; continue; }
        if (m->choose_at > 0 && now >= m->choose_at) {
          choose_route(i);
          if (mode == STAGE1 && !mixed) continue;
        }
        if (!m->finished && now >= m->give_up_at) {
          if (may_try_again(m)) send_attempt(i);
          else { m->finished = 2; if (m->native_attempt) learn(m, 0); }
        }
      }
      for (int n = 0; n < count; n++) { load[n] *= 1 - 5 * STEP / 60; own_load[n] *= 1 - 5 * STEP / 60; }
      if (steer && step % 2500 == 0)     // every 5 s
        for (int n = 0; n < count; n++) {
          double use = in_use[n] / steer_to;
          if (steer_power) {
            double usual = steer == 1 ? far_hops : reach_count ? around[n] : far_from;
            reach_now[n] = use > 0 ? fmin(usual * fmax(pow(use, -steer_power), use < steer_full ? 1 : pow(use / steer_full, -steer_power)), reach_most) : reach_most;
            if (steer == 1) reach_now[n] = fmax(reach_now[n], 1);
          }
          else reach_now[n] = step ? fmin(fmax(reach_now[n] * exp(-steer_gain * fmin(use - 1, 1)), reach_least), reach_most) : reach_most;
        }
    }
    if (steer && step % 100 == 0)        // every node listens five times a second, and works out how much of the last minute the channel was in use
      for (int n = 0; n < count; n++) {
        int busy = nodes[n].sending;
        for (int k = 0, left = on_air_count; left && !busy; k++) if (on_from[k] >= 0) { left--; busy = snr[on_from[k]][n] >= limit; }
        in_use[n] += (busy - in_use[n]) * 100 * STEP / 60;
      }
    if (step % 100 == 0 && now < end) {  // how busy is the channel, as repeaters hear it?
      for (int n = 0; on_air_count && n < relays; n++) {
        int hears = nodes[n].sending;
        for (int k = 0, left = on_air_count; left && !hears; k++) if (on_from[k] >= 0) { left--; hears = snr[on_from[k]][n] >= limit; }
        busy += hears;
        heard_busy[n] += hears;
      }
      samples += relays;
    }
    for (int n = 0, left = in_all_queues; left && n < count; n++) if (in_queue[n]) { left -= in_queue[n]; if (now >= wake[n]) try_to_send(n); }
  }
  print_results(samples ? busy / samples : 0);
  return 0;
}
