# Stage 1: compatible fixes

Everything here changes when a node transmits, how often, or which route it writes into a packet. The packets themselves stay as they are, so old and new nodes can work side by side from the first upgrade. A few of these changes only pay off in combination, though, and one makes things worse by itself. See [what to ship together](#what-to-ship-together) before picking one.

Throughout, `t` is the airtime of the packet, and "load" is the share of the last minute that was taken up by packets the node heard.

## Hop retries

After passing on a routed packet, a repeater listens for the next one to do the same. If it hears nothing, it sends the packet again.

- It counts as delivered once the same packet is heard with fewer hops left. On the last link, hearing the recipient's receipt will do.
- The wait is 2.5`t` + 0.4 s, or 1.3`t` + 0.4 s if the next repeater is known to run new firmware, plus a random 0 to `t`. It grows by 60% with each retry, and by a factor of 1 + 2 × load.
- Two retries at most. If the next repeater did pass the packet on and only the echo was lost, the retry does no harm, because version 1 already ignores packets it has seen.
- A receipt on its last link never produces an echo, so the repeater simply sends it twice.

There is no patch for this here, because [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already implement the idea, and #2670 has been tested on hardware.

## Neighbour map

A repeater today keeps one signal reading for each repeater it hears, and does nothing with it except display it. It has no idea how well the others hear *it*, or what lies beyond them. Links are often lopsided, so that matters: a repeater on a tower with a strong transmitter may reach you easily and never hear your answer.

So each repeater sends its neighbours a short list of the repeaters it hears. For each one, it gives its own reading, and the reading that repeater has reported back. The list goes only to nodes in range and is never relayed.

| Bytes | Contents |
|---|---|
| 1 | `A0`, an unused sub-type of version 1's control packet. Old nodes ignore it |
| 1 | number of links, at most 24 |
| 2 | own ID |
| 4 | time |
| 4 per link | ID (2), how well this repeater hears it (1), how well it hears this repeater (1) |
| 64 | signature |

Both readings are in dB above the weakest signal the radio can decode, averaged over time. The second is −128 if the neighbour hasn't reported one, as with old firmware.

Repeaters send this about twice an hour, at random intervals. For 80 repeaters together it takes about 120 to 170 seconds of airtime an hour, which is 1 to 2% of today's traffic in the model. All results for stage 1 and version 2 include it. Flooding the same lists to everybody would take about 5,900 seconds.

The map gets used in two ways. When all retries have failed, the repeater looks for a *detour*: a neighbour that hears it, and that is heard by the hop after the silent one, with more than 3 dB to spare on both links. It writes that neighbour into the path in place of the silent repeater and sends the packet there. Version 1 repeaters accept this, because they recognise repeats by the payload and don't look at the path. A repeater that failed to answer three times is dropped from the map until it is heard from again.

The map also helps to pick *better first routes*. If a flood arrives over a link that is usually weak (under 7 dB) and some neighbour joins both ends at least 3 dB better, the repeater adds that neighbour to the recorded path.

[`mcv2_neighbour_map.h`](../reference/cpp/mcv2_neighbour_map.h) has the encoding and the search for a detour, with tests.

## Cancel needless relays

While a flood waits in the send queue, count the further copies that arrive. Once enough neighbours have relayed it, drop it:

| Repeaters in range | Drop after |
|---|---|
| 5 or fewer | never |
| 6 to 10 | 3 further copies |
| more than 10 | 2 further copies |

A node with only a few neighbours may be somebody's only link, so it always relays. [Patch 0001](../patches) does this, and [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) asks for the same thing.

## Adapt to neighbours and traffic

Before relaying a flood, wait a random time of up to 0.6`t` for each repeater in range, but at least 2`t`. For group messages, multiply that by 1 + 2 × load. Today the limit is 2.5`t` everywhere.

Send receipts and routed packets first, then direct messages that flood, then group messages. Adverts can wait as well.

As the channel fills, relay fewer group floods: skip one with probability 1.5 × (load − 5%) / 95%. A repeater that heard the message straight from its sender always relays it, because it may be the only one that did. Group messages that have waited more than 6 s are dropped.

When the channel is busy, wait a random time that doubles up to 1 s, and keep waiting for as long as it stays busy. Today a node transmits regardless after 4 s, on top of whoever is talking.

Patches 0001 and 0002 cover the first three of these, except for the load factor and the 6 s limit.

## Retry timers

The sender's timer for a flood is 0.5 s + 16`t` today, whether the recipient is one hop away or seven. Make it 2 s + 45`t`, doubled for the second try. On a known route, wait 1 s + (7`t` + 0.3 s) for each link. Stretch both by 1 + 2 × load.

Once repeaters retry each hop themselves, a single failed attempt on a known route is reason enough to look for a new one.

## Better routes without a map

Relays hold back weak copies of a flood a little longer, so that strong copies usually go first. If a clearly better copy arrives while one is waiting, they relay the better one. The recipient waits 0.3 s + 1.5`t` for further copies and answers with the best route instead of the first.

## Security

Two things would help until version 2 arrives. Both come from reading the source. Neither has a patch or has been tested.

- Remember the timestamps of recent messages from each contact and discard repeats, as proposed in [#259](https://github.com/meshcore-dev/MeshCore/issues/259).
- Send receipts inside the encrypted route-return packet, which version 1 senders already understand, instead of as a bare hash. This costs about 14 bytes. The recipient has to repeat the route it returned last, so that the sender's route doesn't change.

## What to ship together

The table shows what each change does by itself when added to today's firmware, on a busy network (5 group messages a minute):

<!-- table: parts -->
| Added alone | Confirmed in 30 s, sparse | Dense | Never confirmed, sparse | Dense | Airtime, sparse | Dense |
|---|---:|---:|---:|---:|---:|---:|
| *Today's firmware* | 55% | 63% | 19% | 18% | 100% | 100% |
| All congestion changes and timers | 58% | 93% | 0.8% | 0% | 72% | 31% |
| Hop retries with neighbour map | 66% | 77% | 11% | 7.3% | 97% | 97% |
| Hop retries only | 62% | 75% | 17% | 10% | 96% | 95% |
| All congestion changes | 52% | 77% | 6.9% | 0.8% | 74% | 31% |
| Direct messages first, thin out group floods | 55% | 70% | 19% | 14% | 89% | 87% |
| Cancel needless relays | 56% | 69% | 20% | 14% | 95% | 88% |
| Prefer strong copies | 56% | 65% | 19% | 17% | 101% | 100% |
| Better first routes from the map | 55% | 66% | 18% | 15% | 100% | 99% |
| Retry timers | 53% | 59% | 9.8% | 9.1% | 101% | 102% |
| Channel sensing | 54% | 55% | 16% | 14% | 103% | 105% |
| Longer, scaled waits | 42% | 24% | 14% | 16% | 110% | 114% |
| **All of stage 1** | 63% | 94% | 0.4% | 0% | 65% | 25% |
<!-- end -->

Hop retries with the neighbour map come first. They help more than any other single step, and they need nothing else.

The congestion changes belong together as a second set: cancelling, scaled waits, channel sensing, priorities and timers. Scaled waits give repeaters time to hear each other's copies, but without cancelling they are just waits, and delivery gets much worse. Channel sensing alone slows dense networks down too, so turning on `set cad on` everywhere is not a fix.

## What was tried and dropped

- **Only a longer flood timer.** Today's timer is too short for messages that cross several repeaters, but the early second flood also works as a useful repeat. With nothing but the timer changed, confirmation within 30 seconds became 5 to 8 points rarer, with little gained in return.
- **Starting with a small flood** and widening it if nobody answers. It saved almost no airtime and delayed first contact.
- **Holding back weak copies for much longer.** No better than the short delay above.
- **Counting both directions of a link in version 2's route cost.** It looked right on paper and made no measurable difference in the model.
