# Stage 2: ship version 2 switched off

In this stage, nodes learn to read version 2 and to pass on packets they can't read. Two people who have both updated get secure private messages right away, carried inside version 1 packets. For everyone else nothing changes until enough repeaters are ready.

## How old repeaters treat new packets

The whole plan depends on this, so it was tested by compiling the real packet code of v1.9.1, v1.11.0, v1.13.0, v1.14.1, v1.17.0 and v1.19.0 and feeding it packets. All six behave the same. You can repeat it with [`tests/run.sh`](../tests).

| Packet | Flood | Routed |
|---|---|---|
| Marked with a newer version number | dropped | dropped |
| New packet type with a version 1 header | dropped | forwarded |
| **Version 2 message inside a version 1 group data packet** | **forwarded** | **forwarded** |
| Advert with capability bits | read correctly and forwarded | not tested |

## What ships

1. The code to read version 2, both as a packet of its own and inside version 1. See the [specification](v2-spec.md).
2. Passing on newer versions unread, using only the route and the last 8 bytes ([patch 0003](../patches)). Unknown versions together get at most a tenth of a repeater's airtime, so that they can't crowd out the rest.
3. Capability bits in adverts ([patch 0004](../patches)).
4. The carrier marker, reserved so that nobody else starts using it ([patch 0005](../patches)).

### Capability bits

Adverts have two spare 2-byte fields, and firmware since May 2025 reads past them. The first one can hold these bits. It takes 2 of the 32 bytes that adverts have for name, position and type.

| Bits | Meaning |
|---|---|
| 0-3 | newest packet version the node can read (0 = not stated) |
| 4 | passes on packets of versions it can't read |
| 5 | reads version 2 inside version 1 |
| 6 | owner allows version 2 packets to be sent as such |
| 7-15 | reserved, zero |

The second spare field could hold height above ground and antenna gain, as an option for fixed repeaters. An app could combine those with a terrain map to plan sites and suggest routes. A measured signal should always win over that kind of prediction.

## Nobody waits for more people than necessary

| Feature | Who has to be ready | When it turns on |
|---|---|---|
| Secure private messages and receipts | the two people | as soon as each has the other's version 2 advert. Works through old repeaters |
| Secure group channel | every member | when somebody creates a channel with [`v2:` in front of its name](v2-spec.md#10-groups). Members with older firmware see nothing of it |
| Hop receipts and detours | two neighbouring repeaters | as soon as they hear each other's map |
| Native version 2 on a known route | every repeater on it | route by route, from their adverts |
| Native version 2 floods | nearly all repeaters in the area, and for group messages all of them | area by area, by the rules below |
| Ending version 1 | everyone | never automatically |

## When an area switches over

![People reached by a native version 2 flood, by share of repeaters that can relay it, on a network with hubs](figures/native-threshold.png)

Around hubs, one old repeater can cut off many people, because old repeaters drop native packets. In the model, a native flood reaches as many people as today's floods do, on average, once a little more than 80% of the repeaters are ready. But the worst-served tenth depend on single repeaters: with 95% ready, they still get slightly fewer messages than today, and with all of them ready, clearly more.

So there are two limits:

- **A trial starts at 95%.** Once it has shown that native packets get through, *private* messages go out as native floods. If one isn't confirmed, it is sent again inside version 1.
- **Group messages wait for everybody.** They have no receipts, so nobody would notice if one got lost. They go native only while the area is on and *every* repeater seen in the past week is ready.

Drafts up to number 6 said 60%. That came from evenly spread networks, where it is enough. Draft 7 said 95% for everything.

**Waiting costs almost nothing.** Until then, floods travel inside version 1 packets, for one byte more, and are just as secure. Known routes don't wait for the area: they use native version 2 as soon as every repeater on them is ready.

The share isn't enough to go by, though, because it doesn't show whether packets really arrive. That is what the trial measures, before anything relies on it.

```mermaid
stateDiagram-v2
    direction LR
    Dormant --> Trial: 95% of repeaters ready for 7 days
    Trial --> On: version 2 adverts arrive 90% as often as version 1
    On --> Trial: below 75% for 7 days
    Trial --> Dormant: below 90% ready
    On --> Dormant: below 90% ready
```

| State | Private messages | Group messages | Adverts from repeaters |
|---|---|---|---|
| Dormant | v2 inside v1 | v1 | v1 |
| Trial | v2 inside v1 | v1 | one in four as native v2 |
| On | native v2 first, then inside v1 | native v2 on v2 channels if every repeater is ready, else inside v1. v1 on v1 channels | one in four as native v2 |

Each node works this out once a day from what it hears. `get v2.native` shows the result.

**Who counts.** A repeater counts if its ID appeared in the path of a received packet in the past week. That way, made-up or abandoned repeaters carry no weight. It counts as ready if it says it can read version 2 (bits 0-3) and its owner allows it (bit 6). Bit 4 is not enough: a repeater that passes version 2 on without understanding it leaves its own link out of the route cost, which makes routes through it look better than they are. If a ready and an unready repeater share an ID, neither counts. At least 3 repeaters must be seen.

**What the trial measures.** Repeaters send adverts anyway, about every 47 hours. During a trial, one in four goes out as native version 2, and each node compares how many of each kind arrive over the past 28 days. This takes no extra airtime. Old nodes miss one advert in four while it lasts. The area switches on after 7 days in a row in which version 2 did at least 90% as well, with at least 30 native adverts counted. It goes back to the trial after 7 days in a row below 75%.

**If it goes wrong.** A private message that was sent natively and isn't confirmed is sent again inside version 1. Group messages have no receipts, so they stay inside version 1 until the area is on and every repeater that the node knows about is ready. This does not cover every case, see [Borders](#borders). If some members of a channel miss messages, `set v2.native off` keeps a radio's own messages inside version 1.

**Owners have the last word.** Clearing bit 6 takes a repeater out of the count, and keeps the node itself from sending native version 2.

**No downgrades.** Once a contact has sent a valid version 2 message, version 1 messages in that contact's name are refused. This ends when a newer advert of the contact no longer has bit 5, for example because it went back to older firmware. Adverts are signed, so nobody else can bring that about. A contact may also have forgotten that we read version 2, because it removed us and added us again. So the refusal is answered with a short version 2 route return, which reminds it, and its next attempt goes out in version 2.

### Borders

An area is not a fixed region with a border. Each node keeps its own list of the repeaters that relayed a packet that it received in the past 7 days, and that list is its area. Nodes that are close to each other have similar lists. If messages from far away arrive, the repeaters on the way are on the list as well.

Every version 2 node can read both forms at any time, so two nodes can come to different conclusions and still read each other's messages. If one part of a large network has been updated and another has not, the effect depends on the message:

| Message | What happens at the old repeaters |
|---|---|
| On a known route | The sender checks every repeater on the route. If one is old, the message goes inside version 1 and arrives |
| Private message as a flood | A native first attempt stops there. The next attempt goes inside version 1 and arrives. The cost is one timeout |
| Group message, and the sender received something by way of the old repeaters in the past 7 days | They are on its list, so the message goes inside version 1 and arrives |
| Group message, and the sender received nothing by way of them for 7 days | **They are not on its list. The message can go out natively and stop there, and nobody is told** |

The last case was confirmed with the prototype on simulated radios. There is also a limitation in the other direction: on a large connected network, a few old repeaters far away are enough to keep native floods switched off. This costs one byte per packet, and the better routes of native floods are not available.

**Proposed solution, not implemented or simulated:** each repeater decides for its own links. A repeater with an old neighbour relays a native flood inside a version 1 packet. The sealed part is the same in both forms, so this needs no keys. The trial and the percentages above would then probably not be needed.

### Why 28 days, 90% and 75%

An advert every 47 hours is not much to go on, and chance moves the counts more than one would think. An earlier draft of this proposal used one week of adverts, with limits of 95% and 85%. That sounds stricter. In a [small model](../simulator/switching.c) of a node that listens to adverts for three years, it hardly ever worked, even where version 2 got through perfectly:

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

Nodes that hear only about 10 repeaters rarely collect 30 native adverts in 28 days, so their areas mostly stay in the trial. They lose little by it: private messages are just as secure inside version 1 and cost one byte more.

The prototype firmware implements these rules, and [`mcv2_activation.h`](../reference/cpp/mcv2_activation.h) shows them by themselves, with tests.
