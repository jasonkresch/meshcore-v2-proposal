# Stage 2: introducing version 2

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
2. Forwarding of newer versions that a repeater does not know ([patch 0003](../patches)). It uses only the route and the last 8 bytes. Together, such packets can use at most a tenth of a repeater's airtime.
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

## Conditions for each feature

| Feature | Nodes that must support it | How this is determined |
|---|---|---|
| Version 2 private messages and receipts | the two people | from each other's adverts. Works through old repeaters |
| Version 2 group channel | every member | somebody creates a channel with [`v2:` in front of its name](v2-spec.md#10-groups). Its messages are always carried. Members with older firmware see nothing |
| Hop receipts and detours | two neighbouring repeaters | from each other's maps |
| Native private messages on a known route | every repeater on it | from their adverts |
| Native private messages as a flood | nearly all repeaters that the sender has heard | by the rules below |
| End of version 1 | everyone | not automatic |

## When an area switches over

Native packets are an optional improvement (stage 3). They allow better routes. Nothing else depends on them. An "area" is not a region on a map. Each node has its own: the repeaters that relayed something that it received in the past 7 days. Two nodes that are close to each other have similar lists.

**Group messages are always carried.** They have no receipts, so nobody would notice if an old repeater dropped one. A sender cannot know every repeater in a large network. With 1-byte IDs, it can also confuse an old repeater with an updated one. Carrying the message avoids the question. The costs are one more byte, less exact IDs, and that version 1 packets have to be forwarded for as long as groups need them.

**Known routes.** A private message goes native if every repeater on the route is ready. The sender knows this from their signed adverts. A repeater that is not known, or that shares its ID with a different kind, counts as not ready. This needs 2-byte IDs. With 1-byte IDs, which are the default, the message is carried.

**Floods.** Only the first attempt at a private message can be a native flood, and only while the node's state is "on". If the message is not confirmed, the next attempt is carried.

![People reached by a native version 2 flood, by share of repeaters that can relay it, on a network with hubs](figures/native-threshold.png)

In the model, a native flood reaches as many people as today's floods do, on average, once slightly more than 80% of the repeaters are ready. The worst-served tenth depend on single repeaters. With 95% ready, they still receive slightly fewer messages than today. A trial therefore starts at 95%, and measures whether native packets arrive before private messages use them.

```mermaid
stateDiagram-v2
    direction LR
    Dormant --> Trial: 95% of repeaters ready for 7 days
    Trial --> On: version 2 adverts arrive 90% as often as version 1
    On --> Trial: below 75% for 7 days
    Trial --> Dormant: below 90% ready
    On --> Dormant: below 90% ready
```

| State | Private messages as a flood | Group messages | Adverts from repeaters |
|---|---|---|---|
| Dormant | carried | carried on version 2 channels | version 1 |
| Trial | carried | carried | one in four native |
| On | native first, then carried | carried | one in four native |

Each node works this out once a day. `get v2.native` shows the result.

**Which repeaters count.** A repeater counts if its ID appeared in the path of a received packet in the past week. It is ready if it can read version 2 (bits 0-3) and its owner allows it (bit 6). Bit 4 is not enough: a repeater that forwards version 2 without understanding it does not add its link to the route cost, so routes through it look better than they are. If a ready and an unready repeater share an ID, neither counts. At least 3 repeaters must be seen.

**What the trial measures.** Repeaters send adverts about every 47 hours. During a trial, one in four is native, and each node compares how many of each kind arrive over 28 days. This takes no additional airtime. Nodes with older firmware miss one advert in four during this time. The state changes to "on" after 7 days in a row in which native adverts arrived at least 90% as often, with at least 30 counted. It returns to the trial after 7 days in a row below 75%.

**Owners decide.** Clearing bit 6 removes a repeater from the count, and prevents the node itself from sending native packets.

**No downgrades.** Once a contact has sent a valid version 2 message, version 1 messages in that contact's name are refused. This ends when a newer advert of the contact no longer has bit 5, for example because it returned to older firmware. Adverts are signed, so nobody else can cause this. A contact can also have forgotten that we read version 2, because it removed us and added us again. The refusal is therefore answered with a short version 2 route return, which reminds it. If one identity is used on two radios, both have to be updated.

### Borders

If one part of a large network has been updated and another has not, the effect depends on the message:

| Message | At an old repeater that the sender does not know about |
|---|---|
| Group message | No effect. It is carried, and the old repeater forwards it |
| Private message as a flood | The first attempt is lost if it was native. The second one is carried. The cost is one timeout |
| Private message on a known route | No effect. A repeater that is not known counts as not ready |

This was tested on a PC with the message code of v1.13.0 and v1.19.0 in the old repeater, and all other nodes set to "on". All group messages arrived. All private messages arrived by the second attempt.

A repeater with an old neighbour could also put a native packet into a version 1 packet before relaying it. This would only save the timeout for some private messages, so it is not planned.

### Why 28 days, 90% and 75%

With one advert every 47 hours, there is little evidence, and chance has a large effect. An earlier draft used one week of adverts, with limits of 95% and 85%. In a [small model](../simulator/switching.c) of a node that listens to adverts for three years, this hardly ever worked, even if native packets always arrived:

<!-- table: switching -->
| Repeaters heard | Version 2 gets through, against version 1 | Time switched on: 7 days, 95%, 85% | Time switched on: 28 days, 90%, 75% | Days until on (median) | Falls back, times a year |
|---|---:|---:|---:|---:|---:|
| 15 | 100% | 0% | 96% | 31 | 0.07 |
| 15 | 90% | 0% | 81% | 59 | 0.71 |
| 15 | 70% | 0% | 2% | rarely on |  |
| 40 | 100% | 0% | 98% | 16 | 0.00 |
| 40 | 90% | 0% | 94% | 30 | 0.07 |
| 40 | 70% | 0% | 0% | rarely on |  |
| 80 | 100% | 17% | 99% | 11 | 0.00 |
| 80 | 90% | 0% | 96% | 31 | 0.00 |
| 80 | 70% | 0% | 0% | rarely on |  |
<!-- end -->

Nodes that hear only about 10 repeaters rarely collect 30 native adverts in 28 days, so they usually remain in the trial, and their messages are carried.

The prototype implements these rules. [`mcv2_activation.h`](../reference/cpp/mcv2_activation.h) contains them separately, with tests.
