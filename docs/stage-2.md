# Stage 2: introducing version 2

*This document covers [parts 3 and 4 of the proposal](../README.md#the-four-parts): version 2 messages between two people, and native version 2 packets between repeaters. File names and some links use the older name "stage 2".*

In this stage, nodes learn to read version 2, and repeaters learn to forward packet versions that they do not know. Private messages between two updated people use version 2 immediately. They are carried inside version 1 packets, so older repeaters forward them. Nothing changes for other people.

## How old repeaters treat new packets

The plan depends on this. It was tested with the packet code of all 37 repeater releases from v1.0.0 (March 2025) to v1.19.0. [`tests/run.sh`](../tests) compiles each release and gives it every kind of packet that the prototype sends. The build checks for memory errors, and each release must still work afterwards.

| Packet | v1.0 to v1.13 | v1.14 to v1.19 |
|---|---|---|
| **Version 2 message carried in a version 1 "group data" packet, 1-byte IDs** | **forwarded** | **forwarded** |
| The same with IDs of 2 or 3 bytes in the path | dropped | forwarded |
| The same with region codes | dropped up to v1.4, forwarded since v1.5 | forwarded |
| Native version 2 packet | dropped | dropped |
| Neighbour map, notice to a home repeater | ignored | ignored |
| New packet type with a version 1 header | dropped as a flood, forwarded on a route | the same |
| Advert with capability bits | read correctly and forwarded | the same |

Version 1 packets behave in the same way with longer IDs and region codes, so these limits are not new.

Two other implementations were checked by reading their source in December 2026: [openHop](https://github.com/openhop-dev/openhop_repeater) and [MCRS](https://github.com/neilalexander/mcrs). openHop forwards carried messages, ignores neighbour maps, and drops native version 2 packets. For MCRS, only the packet decoder was read: it accepts carried messages and neighbour maps, and rejects native packets. There are also modified versions of MeshCore whose owners can filter packets by type. A repeater that filters group data blocks version 2.

### Other findings about older repeaters

The review of the old releases found the following problems in the prototype. They are corrected, and each has a test:

| Older firmware | Effect | Correction |
|---|---|---|
| Drops native packets | A group message was lost if the sender did not know about an old repeater on the way | Group messages are always carried |
| Up to v1.13: drops packets with longer IDs | Carried messages used 2-byte IDs once nearly all known repeaters were ready | Carried messages use the ID length that is set on the radio |
| v1.7.4 to v1.15: forwards only the first 4 bytes of an ACK | A repeater did not recognise that its ACK had been forwarded, and sent it again | It compares the first 4 bytes |
| Shares a 1-byte ID with an updated neighbour, and its adverts do not arrive | The repeater was not known, and a relay that it needed could be left out | Two copies of a flood that come from the same ID by different ways show that two repeaters share it |
| Drops native packets | A native packet could be sent on a detour over a repeater that cannot forward it | Detours for native packets use only repeaters that are ready |

One problem is open: [people with older firmware who rarely transmit](stage-1.md#home-repeaters).

## What cannot be carried

An older repeater reads only the outer route of a carried message, and forwards the rest unchanged. Functions for which each repeater has to change the packet cannot be carried. An example is the route cost, to which each repeater adds the quality of its link. An older repeater does not add it. It also recognises a repeated flood by comparing the contents, so it would relay each changed copy as a new packet.

Carrying a message does not affect its encryption. The encrypted text and the tag are the same in both forms, and no repeater needs a key.

## Contents

1. The code to read version 2, both as a native packet and inside version 1. See the [specification](v2-spec.md).
2. Forwarding of newer versions that a repeater does not know ([patch 0003](../patches)). It uses only the route and the last 8 bytes. Such floods are treated like group messages: `flood.max` and the automatic flood limit apply to them. The proposal now counts this as part of part 1.
3. Capability bits in adverts ([patch 0004](../patches)).
4. The carrier marker, reserved so that nobody else uses it ([patch 0005](../patches)).

**Item 2 should be merged first, even if nothing else is accepted.** Repeaters that are already installed cannot be changed from outside, and some of them will never be updated. Every repeater that is installed without this function also limits later versions. The header has two bits for the version, so there are four versions. The last value should be reserved for a format with a larger version field.

### Capability bits

Adverts have two spare 2-byte fields, which all releases read past. The first one can hold these bits. It takes 2 of the 32 bytes that adverts have for name, position and type.

| Bits | Meaning |
|---|---|
| 0-3 | newest packet version that the node can read (0 = not stated) |
| 4 | forwards packets of versions that it cannot read |
| 5 | reads version 2 inside version 1 |
| 6 | owner allows native version 2 packets |
| 7-15 | reserved, zero |

### Height and gain of the antenna

The second spare field states where the antenna is ([patch 0007](../patches)). It is independent of version 2. Repeaters do not use it. It is meant for maps: with position and height, an application can calculate whether two repeaters that do not hear each other have a line of sight, find areas without coverage, and show where another repeater would be most useful.

| Bits | Meaning |
|---|---|
| 0-11 | height. 0 = not stated |
| 12-14 | gain of the antenna: not stated, 0, 2, 3, 5, 6, 8, 10 dBi or more |
| 15 | 0: the height is in metres above the ground, and was entered by the owner. 1: it is the altitude above sea level from GPS, in steps of 2 m, beginning at 500 m below sea level |

A device with GPS sends its altitude without any setting, if its owner shares the position in adverts and the name still fits. `set antenna.height` and `set antenna.gain` enter the values by hand.

## Conditions for each feature

| Feature | Nodes that must support it | How this is determined |
|---|---|---|
| Version 2 private messages and receipts | the two people | from each other's adverts. Works through old repeaters |
| Version 2 group channel | every member | somebody creates a channel with [`v2:` in front of its name](v2-spec.md#10-groups). Its messages are always carried. Members with older firmware see nothing |
| Hop receipts and detours | two neighbouring repeaters | from each other's maps |
| Native private messages on a known route | every repeater on it | from their adverts |
| Native private messages as a flood | enough repeaters between the two people | by the receipts, [for each contact](#when-to-use-native-packets) |
| End of version 1 | everyone | not automatic |

## When to use native packets

Native packets ([part 4](../README.md#the-four-parts)) allow better routes. Nothing else depends on them. Older repeaters drop them. A sender cannot know every repeater in a large network, and does not have to: an attempt that is not confirmed is followed by one that is carried.

**Group messages are always carried.** They have no receipts, so nobody would notice if an old repeater dropped one. The costs are two more bytes, less exact IDs, and that version 1 packets have to be forwarded for as long as groups need them.

**Known routes.** A private message goes native if every repeater on the route is ready. The sender knows this from their signed adverts, or because the route was found by a native flood. A repeater that is not known, or that shares its ID with a different kind, counts as not ready. This needs 2-byte IDs. A route that was found by a carried flood has 1-byte IDs by default, and messages on it are carried. A detour for a native packet uses only repeaters that are ready.

**Floods.** At most the first flood of a message is native. Whether it is depends on the contact:

1. The first flood to a contact is always carried. Every message states whether at least half of the repeaters around its sender are new, so the answer tells how things are at the other end.
2. If at least half are new at both ends, the first flood of the next message is native. Otherwise, seven carried ones go first.
3. After that, the receipts decide. Each native flood that is confirmed halves the interval between native floods, and each one that is not confirmed doubles it, up to one in 32. A receipt that arrives after the next attempt still counts.
4. If the sender hears repeaters, but none that is new, the flood is carried.

What has been learnt is kept in flash memory together with the counters. `get v2 <name>` shows it, and `get v2.native` counts native floods and how many were confirmed. `set v2.flood v1` or `v2` replaces these rules by a fixed choice.

**Which repeaters are ready.** A repeater is ready if it can read version 2 (bits 0-3) and its owner allows it (bit 6). Bit 4 is not enough: a repeater that forwards version 2 without understanding it does not add its link to the route cost, so routes through it look better than they are.

**Owners decide.** Clearing bit 6 with `set v2.native off` keeps a repeater off native routes, and prevents a companion from sending native packets.

### Effect in the simulator

Private messages between people who have both updated, while only a part of the repeaters has. "Carried" is part 3 alone, "native" is part 4 with the rules above. Medium traffic, 8 random networks for each row.

<!-- table: native_floods -->
| Carried → native | Confirmed in 30 s | Confirmed | Requests answered | Messages with a native flood | Of these floods, confirmed |
|---|---:|---:|---:|---:|---:|
| With hubs, 25% of repeaters updated | 31% → 32% | 55% → 55% | 49% → 47% | 2% | 17% |
| With hubs, 50% of repeaters updated | 30% → 33% | 61% → 63% | 53% → 55% | 17% | 41% |
| With hubs, 75% of repeaters updated | 30% → 41% | 66% → 76% | 62% → 62% | 39% | 47% |
| With hubs, 90% of repeaters updated | 31% → 40% | 71% → 80% | 67% → 67% | 47% | 52% |
| With hubs, 100% of repeaters updated | 33% → 42% | 79% → 86% | 68% → 70% | 51% | 54% |
| Dense, 25% of repeaters updated | 62% → 62% | 88% → 88% | 68% → 68% | 0% | 0% |
| Dense, 50% of repeaters updated | 58% → 63% | 92% → 93% | 79% → 79% | 25% | 57% |
| Dense, 75% of repeaters updated | 57% → 58% | 94% → 96% | 81% → 82% | 45% | 62% |
| Dense, 90% of repeaters updated | 61% → 61% | 96% → 98% | 84% → 82% | 45% | 64% |
| Dense, 100% of repeaters updated | 60% → 62% | 96% → 98% | 86% → 86% | 45% | 66% |
| Sparse, 25% of repeaters updated | 38% → 39% | 81% → 81% | 60% → 61% | 3% | 19% |
| Sparse, 50% of repeaters updated | 38% → 41% | 85% → 86% | 70% → 70% | 20% | 48% |
| Sparse, 75% of repeaters updated | 36% → 48% | 90% → 93% | 77% → 78% | 49% | 61% |
| Sparse, 90% of repeaters updated | 37% → 51% | 91% → 96% | 79% → 81% | 53% | 63% |
| Sparse, 100% of repeaters updated | 38% → 50% | 93% → 96% | 81% → 81% | 56% | 69% |
<!-- end -->

With few new repeaters, native floods rarely arrive, and are rarely sent. With half or more, they bring faster and more reliable delivery. Always sending the first flood as a native packet would be slightly better after a full update, but in sparse networks with one in four repeaters updated it cost about 10 percentage points of the confirmed messages.

Drafts 8 to 10 had rules for a whole area: native floods began when 95% of the known repeaters had been ready for a week, and one advert in four was sent as version 2 for a trial of four weeks. This wasted the time in which only a part of the repeaters is updated, and treated all contacts of a person in the same way.

### Borders

If one part of a large network has been updated and another has not, the effect depends on the message:

| Message | At an old repeater that the sender does not know about |
|---|---|
| Group message | No effect. It is carried, and the old repeater forwards it |
| Private message as a flood | The first attempt is lost if it was native. The second one is carried. The cost is one timeout, and the sender learns from it |
| Private message on a known route | No effect. A repeater that is not known counts as not ready |

This was tested on a PC with the message code of v1.13.0 and v1.19.0 in the old repeater. All group messages arrived. All private messages arrived by the second attempt.

In the simulator, one half of the area had new repeaters and the other half old ones:

<!-- table: border -->
| The two people. Carried → native | Confirmed in 30 s | Confirmed |
|---|---:|---:|
| With hubs, both among new repeaters | 34% → 51% | 80% → 86% |
| With hubs, one on each side | 32% → 29% | 62% → 63% |
| With hubs, both among old repeaters | 33% → 36% | 51% → 56% |
| Sparse, both among new repeaters | 55% → 65% | 94% → 97% |
| Sparse, one on each side | 28% → 31% | 81% → 85% |
| Sparse, both among old repeaters | 45% → 43% | 79% → 78% |
<!-- end -->

### No downgrades

Once a contact has sent a valid version 2 message, version 1 messages in that contact's name are refused. This ends when a newer advert of the contact no longer has bit 5, for example because it returned to older firmware. Adverts are signed, so nobody else can cause this. A contact can also have forgotten that we read version 2, because it removed us and added us again. The refusal is therefore answered with a short version 2 route return, which reminds it. If one identity is used on two radios, both have to be updated.

The prototype implements these rules. [`mcv2_choice.h`](../reference/cpp/mcv2_choice.h) contains them separately, with tests.
