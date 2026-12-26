# Stage 1: compatible fixes

These change when and how often a node transmits, and which route it writes into a packet. They do not change the packets themselves, so old and new nodes work side by side. Each one works alone from the first upgrade, but not all of them *help* alone. See [what to ship together](#what-to-ship-together).

`t` is the airtime of the packet. "Load" is the share of the last minute that was filled by packets the node heard.

## Hop retries

After forwarding a routed packet, a repeater listens for the next one to forward it. If it hears nothing, it sends the packet again.

- **Confirmed** when the same packet is heard with fewer hops left. On the last link, a receipt heard from the recipient counts.
- **Wait** 2.5`t` + 0.4 s plus a random 0 to `t`. If the next repeater is known to be new, 1.3`t` + 0.4 s. Add 60% for each retry, and stretch by 1 + 2 × load.
- **At most 2 retries.** If the next repeater did forward the packet and only the echo was lost, it ignores the repeats, because version 1 already discards packets it has seen.
- On the last link of a receipt there is no echo to hear, so the repeater sends it twice.

[#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already implement this idea, so there is no patch for it here. #2670 has been tested on hardware.

## Neighbour map

Today a repeater keeps one signal reading for each repeater it hears, and only displays it. It does not know how well others hear *it*, or what lies beyond them.

Each repeater sends a short list of who it hears, and how well, to the nodes in range. The list is never relayed.

| Bytes | Contents |
|---|---|
| 1 | `A0`: an unused sub-type of version 1's control packet, which old nodes ignore |
| 1 | number of links, at most 24 |
| 2 | own ID |
| 4 | time |
| 3 per link | ID (2), margin in dB above the weakest signal the radio can decode, averaged (1, signed) |
| 64 | signature |

Sent about twice an hour with random spacing. This costs about 110 to 150 seconds of airtime an hour for 80 repeaters together, which is 1 to 3% of today's traffic in the model. Flooding the same lists would cost about 5,600 seconds.

It is used in two ways:

- **Detour.** After the last retry, find a repeater that hears this one and is heard by the hop after the silent one. Both links need more than 3 dB of margin. Replace the silent repeater in the path and send. Version 1 repeaters accept this, because they recognise repeats by the payload and not by the path.
- **Better first routes.** When a flood arrives over a link that is usually weak (under 7 dB), and the map shows a repeater that joins both ends at least 3 dB better, add that repeater to the recorded path.

[`mcv2_neighbour_map.h`](../reference/cpp/mcv2_neighbour_map.h) has the encoding and the search, with tests.

## Cancel needless relays

While a flood waits in the send queue, count further copies of it. Drop it when enough have been heard:

| Repeaters in range | Drop after |
|---|---|
| 5 or fewer | never |
| 6 to 10 | 3 further copies |
| more than 10 | 2 further copies |

A node with few neighbours may be the only link to somebody, so it always relays. This is [patch 0001](../patches). [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) asks for the same thing.

## Adapt to neighbours and traffic

- **Wait before relaying a flood:** random, up to `t` × 0.6 × repeaters in range, and at least 2`t`. For group messages, multiply by 1 + 2 × load. Today the limit is 2.5`t` everywhere.
- **Order:** receipts and routed packets, then direct messages that flood, then group messages.
- **Thin out group floods:** do not relay one with probability 1.5 × (load - 5%) / 95%. The first relay after the sender always relays. Drop group messages that have waited more than 6 s.
- **Busy channel:** wait a random time, doubling up to 1 s, for as long as it stays busy. Today a node transmits regardless after 4 s.

Patches 0001 and 0002 contain the first three, without the 6 s limit and the load factor.

## Retry timers

- **Flood:** wait 2 s + 45`t`, doubled for the second try. Today it is 0.5 s + 16`t`, whatever the distance.
- **Known route:** wait 1 s + (7`t` + 0.3 s) per link.
- Stretch both by 1 + 2 × load.
- With hop retries in place, one failed try on a known route is enough reason to look for a new one.

## Better routes without a map

- Relays hold back weak copies of a flood a little longer, so strong copies usually go first. If a clearly better copy arrives while one is waiting, relay the better one.
- The recipient waits 0.3 s + 1.5`t` for further copies and returns the best route, not the first.

## Security

These help against some weaknesses until version 2 arrives. They come from reading the source. There is no patch, and none has been tested.

- Remember the timestamps of recent messages from each contact, and discard repeats. Proposed in [#259](https://github.com/meshcore-dev/MeshCore/issues/259).
- Send receipts inside the encrypted route-return packet, which version 1 senders already understand, and not as a bare hash. This costs about 14 bytes. The recipient has to repeat the route it returned last, so that the sender's route does not change.

## What to ship together

Tested one at a time on a busy network (5 group messages a minute), added to today's firmware:

<!-- table: parts -->
| Added alone | Confirmed in 30 s, sparse | Dense | Never confirmed, sparse | Dense | Airtime, sparse | Dense |
|---|---:|---:|---:|---:|---:|---:|
| *Today's firmware* | 55% | 63% | 19% | 18% | 100% | 100% |
| All congestion changes and timers | 58% | 93% | 0.8% | 0% | 72% | 31% |
| Hop retries with neighbour map | 67% | 80% | 12% | 7.6% | 95% | 94% |
| Hop retries only | 62% | 75% | 17% | 10% | 96% | 95% |
| All congestion changes | 52% | 77% | 6.9% | 0.8% | 74% | 31% |
| Direct messages first, thin out group floods | 55% | 70% | 19% | 14% | 89% | 87% |
| Cancel needless relays | 56% | 69% | 20% | 14% | 95% | 88% |
| Prefer strong copies | 56% | 65% | 19% | 17% | 101% | 100% |
| Better first routes from the map | 57% | 62% | 21% | 18% | 99% | 100% |
| Retry timers | 53% | 59% | 9.8% | 9.1% | 101% | 102% |
| Channel sensing | 54% | 55% | 16% | 14% | 103% | 105% |
| Longer, scaled waits | 42% | 24% | 14% | 16% | 110% | 114% |
| **All of stage 1** | 65% | 94% | 0.4% | 0% | 65% | 24% |
<!-- end -->

The order this suggests:

1. **Hop retries with the neighbour map.** The most useful step on its own.
2. **Cancelling, scaled waits, channel sensing, priorities and timers, as one set.** A longer wait without cancelling makes things much worse, and channel sensing alone slows dense networks down.

## What was tried and dropped

- **A longer flood timer alone.** Today's timer is too short for messages that cross several repeaters, but the early second flood also acts as a useful repeat. Changing only the timer made confirmation within 30 seconds 5 to 8 points rarer and gained little else. It helps only together with the other changes.
- **Starting with a small flood** and widening it if nobody answers. It saved almost no airtime and delayed first contact.
- **Holding back weak copies for much longer.** No gain over the short delay above.
