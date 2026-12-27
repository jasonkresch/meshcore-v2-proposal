# Stage 1: compatible fixes

Everything here changes when a node transmits, how often, or which route it writes into a packet. Apart from two small packets that only go to direct neighbours, the packets stay as they are, so old and new nodes can work side by side from the first upgrade.

This is the design that the proposal recommends. **It has two goals: fewer lost messages on average, and nobody noticeably worse off than today.** The second one ruled out several ideas that looked good on average. [Networks shaped like real ones](real-networks.md) tells how it came about, with the results for each step. The [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) has an older version of it.

If you run a repeater, the [guide for repeater owners](operators.md) is the shorter read. All settings are in the [register of settings](settings.md).

Throughout, `t` is the airtime of the packet, and "load" is the share of the last minute that was taken up by packets the node heard.

## The design in short

1. **Hop retries.** A repeater that doesn't hear the next one pass a packet on sends it again, up to twice.
2. **Neighbour maps.** Repeaters tell their neighbours whom they hear. If the next repeater stays silent, the packet takes a detour.
3. **Taking turns.** When a flood arrives, the repeater that can reach the most others goes first.
4. **Leaving out needless relays.** A repeater stays silent only if it knows that every neighbour has probably heard the packet.
5. **Home repeaters.** Whoever hears few repeaters tells the best of them, and that one never stays silent.
6. **Private messages first** when the channel is busy.
7. **Better retry timers** in people's radios, once the repeaters around them are new as well.

All of it works without any settings.

## What it brings

On simulated networks that weren't used for choosing the design:

<!-- table: best -->
| Today → recommended | Group messages reach | Worst served | Private: confirmed in 30 s | Never confirmed | Group message takes | Airtime | Lose over 5 points |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hubs, very quiet (0.1 group messages a minute) | 93% → 95% | 82% → 86% | 61% → 72% | 25% → 9% | 3.7 → 4.0 s | 73% | 11% |
| Hubs, quiet (0.5) | 80% → 89% | 70% → 77% | 49% → 71% | 36% → 10% | 4.3 → 5.1 s | 56% | 2% |
| **Hubs, medium (2)** | 74% → 82% | 66% → 74% | 43% → 56% | 41% → 10% | 4.8 → 6.1 s | 65% | 0% |
| Hubs, busy (5) | 64% → 72% | 56% → 65% | 36% → 38% | 47% → 19% | 5.4 → 8.5 s | 73% | 0% |
| 15% of people below their own repeater | 75% → 82% | 68% → 76% | 45% → 58% | 37% → 10% | 4.9 → 6.4 s | 63% | 0% |
| People answering in bursts | 72% → 77% | 64% → 68% | 35% → 51% | 47% → 13% | 4.8 → 6.9 s | 66% | 0% |
| Half as many repeaters | 74% → 78% | 64% → 69% | 45% → 59% | 39% → 16% | 4.2 → 4.5 s | 72% | 0% |
| Twice as many repeaters | 73% → 84% | 66% → 76% | 38% → 45% | 41% → 6% | 5.3 → 10.3 s | 52% | 0% |
| Slower setting, as in Europe | 68% → 75% | 59% → 67% | 29% → 35% | 43% → 14% | 7.0 → 9.6 s | 66% | 0% |
| 1 in 4 repeaters 8 dB louder | 73% → 80% | 65% → 76% | 43% → 60% | 43% → 12% | 4.2 → 5.9 s | 55% | 0% |
| Evenly spread, 4 neighbours | 88% → 93% | 81% → 86% | 52% → 62% | 17% → 2% | 4.2 → 4.4 s | 83% | 0% |
| Evenly spread, 8 neighbours, busy | 80% → 91% | 76% → 88% | 53% → 52% | 22% → 2% | 4.5 → 7.7 s | 85% | 0% |
| Evenly spread, 25 neighbours, busy | 81% → 95% | 77% → 93% | 65% → 65% | 15% → 1% | 4.2 → 11.1 s | 59% | 0% |
<!-- end -->

"Worst served" is the average over the tenth of people who receive the fewest group messages. "Lose over 5 points" compares each person with the same person on today's firmware. By chance alone, that happens to 1% to 18% of people, depending on the network. Two runs of today's firmware differ by as much.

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

A map that a repeater has sent serves three purposes: detours, turns, and leaving out relays.

**Detours.** When all retries have failed, the repeater looks for a neighbour that hears it, and that is heard by the hop after the silent one, with more than 3 dB to spare on both links. It writes that neighbour into the path in place of the silent repeater and sends the packet there. Version 1 repeaters accept this, because they recognise repeats by the payload and don't look at the path. A repeater that failed to answer three times is dropped from the map until it is heard from again.

[`mcv2_neighbour_map.h`](../reference/cpp/mcv2_neighbour_map.h) has the encoding and the search for a detour, with tests.

**Which signals count.** Links are measured from maps, adverts and the relays of old repeaters. If one signal fits several neighbours because their short IDs are the same, it counts for none of them.

## Taking turns

When a flood arrives, every repeater that hears it wants to relay it. Today each one waits a random time of up to 2.5`t`. Which one goes first is a matter of luck.

Instead, each repeater works out how many others it could still reach: the repeaters that hear it and that the sender doesn't reach. From the maps, it knows the same number for its neighbours. It waits one `t` for each neighbour that could reach more, up to 8, plus a random time of up to 1`t`. For group messages, that is multiplied by 1 + 2 × load.

If another copy arrives during the wait, but some neighbours are still not covered, it waits once more, because somebody else may cover them too.

So a repeater on a hill goes first, without anybody configuring it. This is the opposite of a common piece of advice today, to give high sites a longer `txdelay`. See the [guide for repeater owners](operators.md#what-changes).

## Leaving out needless relays

While a flood waits in the send queue, the repeater notes who has sent a copy: every repeater in the paths of the copies it hears. A neighbour is *covered* if it has probably received one of those, going by its own map. More exactly, the chance that it has missed them all must be below 5% for each link it has, and never above 50%. A neighbour with one link can't be left to chance; one with ten will hear the packet from somebody else.

The relay is left out only if **every** neighbour is covered. Otherwise it is sent. If the maps are missing, old or doubtful, it is sent as well.

- **Old repeaters** send no map, but they relay every flood they hear. As long as an old neighbour hasn't been heard relaying the packet, it counts as not covered.
- **A copy counts only if it is plausible:** it comes from a known neighbour, and its signal is within 10 dB of what is usual for that neighbour. That makes it harder to silence a repeater with forged copies.
- **Bridges** get every packet, whether or not the relay on the radio is left out.
- This applies to all floods: messages, requests, logins and adverts.

[#3019](https://github.com/meshcore-dev/MeshCore/pull/3019) by Florian Sager follows the same idea with other means, and the simpler rule of counting copies is in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and in [patch 0001](../patches). Counting copies does harm around hubs and should not ship.

## Home repeaters

The maps show repeaters, not people. Somebody who hears two or three repeaters can be forgotten by all of them, because the *repeaters* around them are covered. Many people also have a repeater on their roof and a small radio in the house below that hears nothing else.

So each radio that isn't a repeater (companions, room servers, sensors) looks at how many repeaters it hears well, with at least 3 dB to spare. If there are at most three, it tells the best one: "you are my home repeater". A home repeater never leaves out a relay.

The notice is one packet of up to 8 bytes that nobody relays, sent about twice a day at random times: `B0`, an ID (2 bytes), the signal in dB above the weakest one that can be decoded (1), the length of the repeater's ID (1), and that ID (1 to 3). It counts for 36 hours. The ID is random and changes at each start, so that it doesn't show whose radio it is. The packet isn't signed. Forging one only makes a repeater relay as much as it does today.

Radios with older firmware can't tell. When a repeater hears a person's own transmission, it counts how many others relay it at first hand within a minute. If there are at most two, this repeater takes care of that person for a week, and so do the others.

Who can't be helped this way: somebody with old firmware who never transmits, or whose transmissions no repeater hears. For those cases, the owner can turn the leaving out of relays off.

## Priorities when it is busy

Send receipts and routed packets first, then private messages that flood, then group messages. Adverts can wait as well.

As the channel fills, relay fewer group floods: skip one with probability 1.5 × (load − 5%) / 95%, but only if every neighbour is covered. A repeater that heard the message straight from its sender always relays it. A group message that has waited for 6 s or 20`t`, whichever is longer, is dropped unless a neighbour probably hasn't heard it.

Channel sensing (`set cad on` today) is on. When the channel is busy, wait a random time that doubles up to 1 s, and keep waiting for as long as it stays busy. Today a node transmits regardless after 4 s, on top of whoever is talking.

## Retry timers

On a known route, a companion waits 1 s + (7`t` + 0.3 s) for each link. After a flood, it waits 2 s + 25`t`, and twice that for the second one. Both are stretched by 1 + 2 × load. Today the timer for a flood is 0.5 s + 16`t`, whether the recipient is one hop away or seven.

Its attempts take turns: known route, flood, known route, flood. It floods a message at most twice, as the project's rules ask.

**This only helps if the repeaters retry each hop.** Among old repeaters, today's timers are the better ones. So a companion switches to the new ones when at least half of the repeaters it hears send maps, and back if they no longer do.

## Security

Two things would help until version 2 arrives. Both come from reading the source. Neither has a patch or has been tested.

- Remember the timestamps of recent messages from each contact and discard repeats, as proposed in [#259](https://github.com/meshcore-dev/MeshCore/issues/259).
- Send receipts inside the encrypted route-return packet, which version 1 senders already understand, instead of as a bare hash. This costs about 14 bytes. The recipient has to repeat the route it returned last, so that the sender's route doesn't change.

## What each part contributes

These two tables come from evenly spread networks and from earlier versions of the design, so the numbers differ from those above. They still show which parts belong together. This is what each change does by itself when added to today's firmware, on a busy network (5 group messages a minute):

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

Hop retries come first. They help more than any other single step, and they need nothing else. The rest belongs together: longer waits give repeaters time to hear each other's copies, but without leaving out relays they are just waits, and delivery gets much worse. Channel sensing alone slows dense networks down too, so turning on `set cad on` everywhere is not a fix.

The prototype, step by step:

<!-- table: prototype -->
| Busy network | Confirmed in 30 s, sparse | Dense | Never confirmed, sparse | Dense | Airtime, sparse | Dense |
|---|---:|---:|---:|---:|---:|---:|
| *Today's firmware* | 55% | 63% | 19% | 18% | 100% | 100% |
| Hop retries, cancelling, priorities | 57% | 78% | 8.9% | 2.2% | 76% | 48% |
| + retry timers | 58% | 83% | 1.6% | 0.2% | 74% | 45% |
| + detours from neighbour maps | 59% | 85% | 0.7% | 0.1% | 75% | 44% |
| + dropping stale group relays: **the prototype** | 58% | 91% | 2.2% | 0.2% | 74% | 34% |
| The prototype with `set cad on` | 59% | 93% | 1.2% | 0.1% | 69% | 30% |
| *All of stage 1* | 63% | 94% | 0.4% | 0% | 65% | 25% |
<!-- end -->

## What was tried and dropped

- **Only a longer flood timer.** Today's timer is too short for messages that cross several repeaters, but the early second flood also works as a useful repeat. With nothing but the timer changed, confirmation within 30 seconds became 5 to 8 points rarer, with little gained in return.
- **Starting with a small flood** and widening it if nobody answers. It saved almost no airtime and delayed first contact.
- **Holding back weak copies for much longer.** No better than the short delay above.
- **Counting both directions of a link in version 2's route cost.** It looked right on paper and made no measurable difference in the model.
- **Counting copies** to decide about a relay. Good on evenly spread networks, harmful around hubs.
- **Longer waits for repeaters with many neighbours.** Everybody waited for the hubs.
- **Quiet copies.** Instead of staying silent, a repeater sent a copy with the least power, for radios close by. That took as much transmit time as relaying everything, and reached fewer people than home repeaters do.
- **Leaving out relays only while the channel is busy.** It brought little, because relays collide with each other even when the channel is quiet on average.
- **Better first routes from the map,** and **preferring strong copies** in version 1. Nothing measurable in combination with the rest. In native version 2, preferring strong copies does help.
- **New timers in companions among old repeaters.** Fewer messages were confirmed quickly than with today's.
