# Parts 3 and 4: version 2 messages and version 2 packets

This document describes parts 3 and 4 of the [proposal](../README.md#the-four-parts) in detail. It is written for firmware developers. Part 3 adds version 2 messages between two people, and part 4 adds native version 2 packets that repeaters forward and improve on the way. The exact packet formats and the cryptography are in the [version 2 specification](v2-spec.md). (The file is called `stage-2.md` because earlier drafts called these two parts "stage 2".)

With part 3, nodes learn to read version 2. Private messages between two people who have both updated use version 2 at once. These messages are sent inside version 1 "group data" packets, so repeaters with older firmware forward them. The proposal calls such a message **wrapped**. Nothing changes for other people.

With part 4, version 2 packets can also be sent without a version 1 packet around them. The proposal calls these packets **native**. Repeaters can add information to a native packet on the way, but repeaters with older firmware drop it. So the sender decides for each contact which form to use.

## How old repeaters treat new packets

The whole plan depends on how repeaters with older firmware treat the new packets. This was tested with the packet code of all 37 repeater releases from v1.0.0 (March 2025) to v1.19.0. The script [`tests/run.sh`](../tests) compiles each release and gives it every kind of packet that the prototype sends. The build checks for memory errors, and each release must still work afterwards.

| Packet | v1.0 to v1.13 | v1.14 to v1.19 |
|---|---|---|
| **Wrapped version 2 message, with 1-byte IDs** | **Forwarded** | **Forwarded** |
| The same, with IDs of 2 or 3 bytes in the path | Dropped | Forwarded |
| The same, with region codes | Dropped up to v1.4, forwarded since v1.5 | Forwarded |
| Native version 2 packet | Dropped | Dropped |
| Neighbor map, notice to a home repeater | Ignored | Ignored |
| New packet type with a version 1 header | Dropped as a flood, forwarded on a route | The same |
| Advert with capability bits | Read correctly and forwarded | The same |

Version 1 packets with longer IDs or region codes are treated in the same way, so these limits are not new.

Two other repeater programs were checked by reading their source code in December 2026: [openHop](https://github.com/openhop-dev/openhop_repeater) and [MCRS](https://github.com/neilalexander/mcrs). openHop forwards wrapped messages, ignores neighbor maps, and drops native version 2 packets. For MCRS, only the packet decoder was read. It accepts wrapped messages and neighbor maps, and it rejects native packets. There are also modified versions of MeshCore whose owners can filter packets by type. A repeater that filters out group data packets blocks wrapped messages.

### Other findings about older repeaters

The review of the old releases found the following problems in the prototype. They have been corrected, and each one has a test.

| Older firmware | Effect | Correction |
|---|---|---|
| Drops native packets | A native group message was lost if the sender didn't know about a repeater with older firmware on the way | Group messages are always wrapped |
| Up to v1.13: drops packets with longer IDs | Wrapped messages used 2-byte IDs once nearly all known repeaters had been updated | Wrapped messages use the ID length that is set on the radio |
| v1.7.4 to v1.15: forwards only the first 4 bytes of an ACK | A repeater didn't recognize that its ACK had been forwarded, and sent it again | The repeater compares only the first 4 bytes |
| Has the same 1-byte ID as an updated neighbor, and its adverts don't arrive | The repeater wasn't known, and a relay that it needed could be left out | Two copies of a flood that come from the same ID by different ways show that two repeaters share that ID |
| Drops native packets | A native packet could be sent on a detour through a repeater that can't forward it | Detours for native packets use only repeaters that can forward them |

One problem is still open: [people with older firmware who rarely transmit](stage-1.md#home-repeaters).

## What can't be wrapped

A repeater with older firmware reads only the outer route of a wrapped message, and it forwards the rest unchanged. So functions for which each repeater has to change the packet can't work in a wrapped message. An example is the route cost, to which each repeater adds the quality of its link. A repeater with older firmware doesn't add it. Also, such a repeater recognizes a repeated flood by comparing its contents, so it would relay each changed copy as a new packet.

Wrapping a message doesn't affect its encryption. The encrypted text and the tag are the same in both forms, and no repeater needs a key.

## Contents

Parts 3 and 4 consist of:

1. The code to read version 2, both as a native packet and as a wrapped message. See the [specification](v2-spec.md).
2. Capability bits in adverts ([patch 0004](../patches)). Part 3 also needs these from part 2.
3. The marker for wrapped messages, reserved so that nobody else uses it ([patch 0005](../patches)).

Both parts also rely on one change of part 1: [forwarding packets of newer versions](#forwarding-packets-of-newer-versions).

### Forwarding packets of newer versions

Today, a repeater drops every packet whose version number it doesn't know. With this change ([patch 0003](../patches)), a repeater forwards such packets instead, without reading them. It uses only the parts of the packet that every version keeps the same: the header, the region and the path. It recognizes a packet that it has already forwarded by the last 8 bytes, which every version must leave unchanged on the way. Floods of an unknown version are treated like group messages: `flood.max` and the flood limit apply to them, and they wait behind private messages. There is no separate limit on their airtime, because repeaters can't read version 1 floods either, and those have no such limit.

**This change should be merged first, even if nothing else is accepted.** Repeaters that are already installed can't be changed remotely, and some of them will never be updated. Every repeater that is installed without this change makes later versions harder to introduce. The proposal counts it as part of part 1, because it needs nothing from other nodes.

The header has two bits for the version, so it allows four versions. The last value, `0x03`, should be reserved for a format with a longer version number, held in the first byte after the path. Repeaters don't need to read that byte. They forward such packets like any other version that they don't know. So repeaters with this change will also forward every version after that.

### Capability bits

Adverts have two spare 2-byte fields, which all releases skip when they read an advert. The first field can hold the bits below. It takes 2 of the 32 bytes that an advert has for the name, the position and the type.

| Bits | Meaning |
|---|---|
| 0-3 | The newest packet version that the node can read (0 = not stated) |
| 4 | The node forwards packets of versions that it can't read |
| 5 | The node reads wrapped version 2 messages |
| 6 | The owner allows native version 2 packets |
| 7-15 | Reserved, zero |

### Height and gain of the antenna

The second spare field describes the antenna ([patch 0007](../patches)). It doesn't depend on version 2, and repeaters don't use it. It is meant for maps. With the position and the height, a map application can calculate whether two repeaters that don't hear each other have a line of sight, find areas without coverage, and show where another repeater would be most useful.

| Bits | Meaning |
|---|---|
| 0-11 | Height. 0 = not stated |
| 12-14 | Gain of the antenna: not stated, 0, 2, 3, 5, 6, 8, or 10 dBi or more |
| 15 | 0: the height is in meters above the ground, entered by the owner. 1: the height is the altitude above sea level from GPS, in steps of 2 m, starting at 500 m below sea level |

A device with GPS sends its altitude without any setting, if its owner shares the position in adverts and the name still fits. `set antenna.height` and `set antenna.gain` set the values by hand.

## Conditions for each feature

| Feature | Nodes that must support it | How the sender knows |
|---|---|---|
| Version 2 private messages and receipts | The two people | From each other's adverts. This works through repeaters with older firmware |
| Version 2 group channel | Every member | Somebody creates a channel with [`v2:` at the start of its name](v2-spec.md#10-groups). Its messages are always wrapped. Members with older firmware see nothing |
| Hop receipts for native packets, and detours | Two neighboring repeaters | From each other's maps |
| Native private messages on a known route | Every repeater on the route | From their adverts |
| Native private messages as a flood | Enough repeaters between the two people | From the receipts, [for each contact](#when-to-use-native-packets) |
| End of version 1 | Everyone | Not automatic, and not part of this proposal |

## When to use native packets

Native packets ([part 4](../README.md#the-four-parts)) allow better routes. Nothing else depends on them. Repeaters with older firmware drop them. A sender can't know every repeater in a large network, and it doesn't have to: if a native attempt isn't confirmed, the next attempt is wrapped.

**Group messages are always wrapped.** They have no receipts, so nobody would notice if a repeater with older firmware dropped one. This has three costs: two more bytes, less exact IDs, and repeaters have to keep forwarding version 1 packets for as long as group channels need them.

**Known routes.** A private message is sent as a native packet if every repeater on its route can forward native packets. The sender knows this from the signed adverts of these repeaters, or because the route was found by a native flood. A repeater that isn't known, or that has the same ID as a different kind of node, counts as not able to forward native packets. This needs 2-byte IDs. A route that was found by a wrapped flood has 1-byte IDs by default, so messages on it are wrapped. A detour for a native packet uses only repeaters that can forward it.

**Floods.** Only the first flood of a message can be native. Whether it is native depends on the contact:

1. The first flood to a new contact is always wrapped. Every message states whether at least half of the repeaters around its sender have been updated. The sender knows this from the neighbor maps that it hears. So the reply tells the sender how things are at the other end.
2. If at least half of the repeaters have been updated at both ends, the first flood of the next message is native. If not, seven wrapped floods are sent before the next native one.
3. After that, the receipts decide. Each native flood that is confirmed halves the gap between native floods. Each native flood that isn't confirmed doubles the gap, up to one native flood in 32. A receipt that arrives after the next attempt still counts.
4. If the sender hears repeaters, but none of them has been updated, the flood is wrapped.

What the companion has learned about each contact is kept in flash memory, together with the counters. `get v2 <name>` shows it, and `get v2.native` shows how many native floods were sent and how many of them were confirmed. `set v2.flood v1` or `set v2.flood v2` replaces these rules with a fixed choice.

**Which repeaters can forward native packets.** A repeater can forward native packets if it can read version 2 (bits 0-3) and its owner allows it (bit 6). Bit 4 is not enough. A repeater that forwards version 2 without reading it doesn't add the cost of its link to the route, so routes through it look better than they are.

**Owners decide.** `set v2.native off` clears bit 6. This keeps a repeater off native routes, and it stops a companion from sending native packets.

### Effect in the simulator

The table below shows private messages between people who have both updated, while only some of the repeaters have been updated. "Wrapped" means part 3 alone, and "native" means part 4 with the rules above. The traffic is medium, and each row is the average of 8 random networks.

<!-- table: native_floods -->
| Wrapped → native | Confirmed within 30 s | Confirmed | Requests answered | Messages with a native flood | Of these floods, confirmed |
|---|---:|---:|---:|---:|---:|
| Networks with hubs, 25% of repeaters updated | 31% → 32% | 55% → 55% | 49% → 47% | 2% | 17% |
| Networks with hubs, 50% of repeaters updated | 30% → 33% | 61% → 63% | 53% → 55% | 17% | 41% |
| Networks with hubs, 75% of repeaters updated | 30% → 41% | 66% → 76% | 62% → 62% | 39% | 47% |
| Networks with hubs, 90% of repeaters updated | 31% → 40% | 71% → 80% | 67% → 67% | 47% | 52% |
| Networks with hubs, 100% of repeaters updated | 33% → 42% | 79% → 86% | 68% → 70% | 51% | 54% |
| Dense networks, 25% of repeaters updated | 62% → 62% | 88% → 88% | 68% → 68% | 0% | 0% |
| Dense networks, 50% of repeaters updated | 58% → 63% | 92% → 93% | 79% → 79% | 25% | 57% |
| Dense networks, 75% of repeaters updated | 57% → 58% | 94% → 96% | 81% → 82% | 45% | 62% |
| Dense networks, 90% of repeaters updated | 61% → 61% | 96% → 98% | 84% → 82% | 45% | 64% |
| Dense networks, 100% of repeaters updated | 60% → 62% | 96% → 98% | 86% → 86% | 45% | 66% |
| Sparse networks, 25% of repeaters updated | 38% → 39% | 81% → 81% | 60% → 61% | 3% | 19% |
| Sparse networks, 50% of repeaters updated | 38% → 41% | 85% → 86% | 70% → 70% | 20% | 48% |
| Sparse networks, 75% of repeaters updated | 36% → 48% | 90% → 93% | 77% → 78% | 49% | 61% |
| Sparse networks, 90% of repeaters updated | 37% → 51% | 91% → 96% | 79% → 81% | 53% | 63% |
| Sparse networks, 100% of repeaters updated | 38% → 50% | 93% → 96% | 81% → 81% | 56% | 69% |
<!-- end -->

When few repeaters have been updated, native floods rarely arrive, and so they are rarely sent. With half of the repeaters updated or more, native floods bring faster and more reliable delivery. Always sending the first flood as a native packet would be slightly better after a full update. But in sparse networks with one in four repeaters updated, it cost about 10 percentage points of the confirmed messages.

Drafts 8 to 10 used rules for a whole area instead. Native floods started when 95% of the known repeaters had been able to forward them for a week, and one advert in four was sent as version 2 for a trial of four weeks. This wasted the time during which only some of the repeaters have been updated, and it treated all contacts of a person in the same way.

### Borders

If one part of a large network has been updated and another part hasn't, the effect depends on the message:

| Message | Effect of a repeater with older firmware that the sender doesn't know about |
|---|---|
| Group message | None. The message is wrapped, and the repeater forwards it |
| Private message as a flood | The first attempt is lost if it was native. The second attempt is wrapped. The cost is one timeout, and the sender learns from it |
| Private message on a known route | None. A repeater that isn't known counts as not able to forward native packets |

This was tested on a PC with the message code of v1.13.0 and v1.19.0 in the repeater with older firmware. All group messages arrived. All private messages arrived by the second attempt.

In the simulator, the repeaters in one half of the area had been updated, and the repeaters in the other half had the current firmware. The table below shows the percentage of private messages that were confirmed, depending on where the two people were.

<!-- table: border -->
| Where the two people are. Wrapped → native | Confirmed within 30 s | Confirmed |
|---|---:|---:|
| Networks with hubs, both in the updated area | 34% → 51% | 80% → 86% |
| Networks with hubs, one in each area | 32% → 29% | 62% → 63% |
| Networks with hubs, both in the area with older repeaters | 33% → 36% | 51% → 56% |
| Sparse networks, both in the updated area | 55% → 65% | 94% → 97% |
| Sparse networks, one in each area | 28% → 31% | 81% → 85% |
| Sparse networks, both in the area with older repeaters | 45% → 43% | 79% → 78% |
<!-- end -->

### No downgrades

Once a contact has sent a valid version 2 message, version 1 messages in that contact's name are refused. Otherwise, an attacker could trick people into falling back to version 1. This ends when a newer advert of the contact no longer has bit 5 set, for example because the contact went back to older firmware. Adverts are signed, so nobody else can cause this.

A contact may also have forgotten that we can read version 2, for example because it removed us as a contact and added us again. So a refused version 1 message is answered with a short version 2 route return, which reminds the contact. If one identity is used on two radios, both radios have to be updated.

The prototype implements these rules. [`mcv2_choice.h`](../reference/cpp/mcv2_choice.h) contains the same rules on their own, with tests.
