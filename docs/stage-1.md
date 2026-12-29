# Stage 1: compatible fixes

*This document covers [parts 1 and 2 of the proposal](../README.md#the-four-parts). The file name and some links use the older name "stage 1".*

Everything here changes when a node transmits, how often, or which route it writes into a packet. Apart from two small packets that only go to direct neighbours, the packets stay as they are, so old and new nodes can work side by side from the first upgrade.

- **Part 1, better logic,** needs nothing from other nodes: [hop retries](#hop-retries) without detours, and [private messages first, with channel sensing](#priorities-when-it-is-busy). The [limit for floods and the better start](large-networks.md#the-automatic-limit) belong here too. They came later, so the tables on this page are without them.
- **Part 2, new messages next to version 1,** needs the [neighbour maps](#neighbour-map) and the notice to a [home repeater](#home-repeaters): detours, [turns](#taking-turns), [leaving out relays](#leaving-out-needless-relays), and the [timers](#retry-timers), because a companion sees from the maps whether the repeaters around it are new.

This is the design that the proposal recommends, and the one in the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype). **It has two goals: more messages get through on average, and nobody is noticeably worse off than today.** The second one ruled out several ideas that looked good on average. [Networks shaped like real ones](real-networks.md) tells how it came about.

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

On simulated networks that weren't used for choosing the design, and with everything that real networks carry: group and private messages, adverts, and requests to repeaters. **Higher is better in every column**, and each cell shows today's firmware and then stage 1.

<!-- table: vary -->
| Today → stage 1 | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hubs, quiet traffic** | 88% → 91% | 78% → 82% | 57% → 71% | 69% → 86% | 60% → 86% | 12% → 15% | 99% |
| **Hubs, medium traffic** | 72% → 74% | 65% → 67% | 42% → 51% | 57% → 82% | 45% → 72% | 13% → 16% | 99% |
| **Hubs, busy traffic** | 54% → 54% | 48% → 48% | 27% → 20% | 44% → 63% | 26% → 49% | 14% → 16% | 100% |
| 15% live below their own repeater | 72% → 74% | 64% → 67% | 47% → 57% | 63% → 87% | 48% → 75% | 14% → 17% | 100% |
| Answers in bursts | 68% → 71% | 60% → 63% | 41% → 47% | 59% → 83% | 50% → 74% | 12% → 16% | 100% |
| Half as many repeaters | 71% → 75% | 62% → 66% | 46% → 57% | 61% → 76% | 49% → 67% | 23% → 27% | 100% |
| Twice as many repeaters | 69% → 73% | 64% → 69% | 39% → 50% | 57% → 85% | 45% → 76% | 6% → 8% | 100% |
| Slow radio setting | 61% → 63% | 54% → 58% | 22% → 26% | 56% → 78% | 40% → 63% | 12% → 15% | 100% |
| Fast radio setting | 81% → 83% | 73% → 76% | 57% → 69% | 57% → 84% | 54% → 77% | 12% → 16% | 100% |
| 1 in 4 repeaters louder | 70% → 73% | 65% → 68% | 36% → 50% | 50% → 77% | 47% → 73% | 9% → 13% | 100% |
| 2-byte IDs | 70% → 74% | 63% → 66% | 42% → 54% | 59% → 82% | 48% → 72% | 12% → 16% | 100% |
| Evenly spread, 4 neighbours | 84% → 87% | 78% → 81% | 74% → 79% | 88% → 97% | 59% → 83% | 24% → 26% | 100% |
| Evenly spread, 8 | 85% → 91% | 80% → 87% | 79% → 84% | 91% → 100% | 64% → 92% | 15% → 18% | 100% |
| Evenly spread, 25 | 84% → 90% | 80% → 87% | 82% → 82% | 92% → 99% | 68% → 88% | 6% → 7% | 100% |
<!-- end -->

- *Group messages reach* is the share of people who receive a group message, and *worst served* the average over the tenth of people who receive the fewest.
- *Private, confirmed* is the share of private messages for which the sender gets a receipt, ever or within 30 seconds.
- *Requests answered* are logins, status and telemetry requests to repeaters.
- *Airtime efficiency* compares the airtime with what a planner would need who knows every link, never has to retry, and wants the same messages delivered to the same people: 100% would be ideal. The [simulator's README](../simulator/README.md#airtime-efficiency) explains it.
- *Nobody worse off* is the share of people who receive at least as many group messages as they do today, less 5 percentage points (75% → 71% still counts, 75% → 69% doesn't). Chance alone moves some people by more than that. Two runs of today's firmware differ as much for 15% of people on the quiet network, where so few messages are sent that each one counts, and for less than 1% on the others.

**What gets worse:** group messages take longer, because repeaters take turns: about 7 seconds instead of 5 with medium traffic, and 11 instead of 6.5 on the busy network. That one is overloaded with any firmware. Stage 1 still gets more messages confirmed and more requests answered there, but fewer confirmations come within 30 seconds, and group messages reach no more people than today. Its channel is in use 36% of the time. The busiest repeaters in the UK are [receiving 23 to 24% of the day](https://meshcore.co.uk/blog/damaged-packets.html), which is close to the medium level.

## Hop retries

After passing on a routed packet, a repeater listens for the next one to do the same. If it hears nothing, it sends the packet again.

- It counts as delivered once the same packet is heard with fewer hops left. On the last link, hearing the recipient's receipt will do. Repeaters with firmware 1.7.4 to 1.15 pass on only the first 4 bytes of an ACK, so an ACK is compared by those.
- The waits are those of [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670), which were tuned on hardware: 1.5 s + 2`t`, a little random, and longer for the second retry. Shorter ones looked better in earlier drafts, but in the model they make no difference once everything else is in place.
- Two retries at most. If the next repeater did pass the packet on and only the echo was lost, the retry does no harm, because version 1 already ignores packets it has seen.

There is no patch for this here, because #2670 and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already implement the idea, and #2670 has been tested on hardware.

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

Repeaters send this about twice an hour, at random intervals. Each one spends about 0.04% of its time on it, or a second and a half an hour. All results for stage 1 and version 2 include that. Flooding the same lists to everybody would take each repeater more than 40 times as long.

A map that a repeater has sent serves three purposes: detours, turns, and leaving out relays.

**Detours.** When all retries have failed, the repeater looks for a neighbour that hears it, and that is heard by the hop after the silent one, with more than 3 dB to spare on both links. It writes that neighbour into the path in place of the silent repeater and sends the packet there. Version 1 repeaters accept this, because they recognise repeats by the payload and don't look at the path. A repeater that failed to answer three times is dropped from the map until it is heard from again. A [native version 2 packet](stage-2.md#when-to-use-native-packets) is only sent over a repeater that can forward it.

**Lost clock.** A map must have a later time than the one before, so that an old recording is not used. A repeater without a clock starts in the past after a restart. Its maps are accepted again once its last one has expired, after 100 minutes.

**Bridges.** Maps and notices do not cross a bridge, because they describe radio links.

[`mcv2_neighbour_map.h`](../reference/cpp/mcv2_neighbour_map.h) has the encoding and the search for a detour, with tests.

**Which signals count.** Links are measured from maps, adverts and the relays of old repeaters. If one signal fits several neighbours because their short IDs are the same, it counts for none of them. Every repeater relays a flood once. So if two copies come from the same 1-byte ID by different ways, two repeaters share it, and the second one is added to the neighbours. This matters for a repeater with older firmware whose adverts do not arrive. A repeater keeps up to 40 neighbours. If it hears more than that, it goes back to relaying everything.

## Taking turns

When a flood arrives, every repeater that hears it wants to relay it. Today each one waits a random time of up to 2.5`t`. Which one goes first is a matter of luck.

Instead, each repeater works out how many others it could still reach: the repeaters that hear it and that the sender doesn't reach. From the maps, it knows the same number for its neighbours. It waits one `t` for each neighbour that could reach more, up to 8, plus a random time of up to 1`t`.

If another copy arrives during the wait, but some neighbours are still not covered, it waits once more, because somebody else may cover them too.

**This is done only if at least 80% of the repeaters around send maps.** Older ones don't wait for anybody, so waiting for them costs time and saves nothing. In simulated dense networks with half of the repeaters updated, an earlier version without this rule made messages slower than today.

Without maps, or if it isn't clear which neighbour sent the first copy, it waits a random time as today. A packet heard straight from a person gets half of the wait, because no repeater can know who else has heard that person.

So a repeater on a hill goes first, without anybody configuring it. This is the opposite of a common piece of advice today, to give high sites a longer `txdelay`. See the [guide for repeater owners](operators.md#what-changes).

## Leaving out needless relays

While a flood waits in the send queue, the repeater notes who has sent a copy: every repeater in the paths of the copies it hears. A neighbour is *covered* if it has probably received one of those, going by its own map. More exactly, the chance that it has missed them all must be below 5% for each link it has, and never above 50%. A neighbour with one link can't be left to chance; one with ten will hear the packet from somebody else.

The relay is left out only if **every** neighbour is covered. Otherwise it is sent. If the maps are missing, old or doubtful, it is sent as well.

- **Old repeaters** send no map, but they are in the maps of those who hear them. From that, the repeater estimates how well an old neighbour hears each sender, with an allowance of 3 dB because the directions differ. It counts as covered if the chance that it has missed all copies is below 15%, or if it has been heard relaying the packet itself. If nobody who sends maps hears it, it counts as not covered.
- **IDs of 1 byte are weak evidence.** Most networks use them in paths, and several repeaters can share one. So a copy with such an ID counts as 60% certain. In dense networks that makes a large difference.
- **A copy counts only if it is plausible:** it comes from a known neighbour, and its signal is within 10 dB of what is usual for that neighbour. That makes it harder to silence a repeater with forged copies, but not impossible: somebody who imitates a neighbour's signal can still do it for as far as one transmitter reaches.
- **Bridges** get every packet, whether or not the relay on the radio is left out.
- This applies to all floods: messages, requests, logins and adverts.

[#3019](https://github.com/meshcore-dev/MeshCore/pull/3019) by Florian Sager follows the same idea with other means, and the simpler rule of counting copies is in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and in the first version of patch 0001. Counting copies does harm around hubs and should not ship.

## Home repeaters

The maps show repeaters, not people. Somebody who hears two or three repeaters can be forgotten by all of them, because the *repeaters* around them are covered. Many people also have a repeater on their roof and a small radio in the house below that hears nothing else.

So each radio that isn't a repeater (companions, room servers, sensors) looks at how many repeaters it hears well, with at least 3 dB to spare. If there are at most three, it tells the best one: "you are my home repeater". A home repeater never leaves out a relay.

The notice is one packet of up to 8 bytes that nobody relays, sent about twice a day at random times: `B0`, an ID (2 bytes), the signal in dB above the weakest one that can be decoded (1), the length of the repeater's ID (1), and that ID (1 to 3). It counts for 36 hours. The ID is random and changes at each start, so that it doesn't show whose radio it is. The packet isn't signed. Forging one only makes a repeater relay as much as it does today.

Radios with older firmware can't tell. For them there is a **roll call**: every advert, and one in four of the other packets that a repeater hears straight from a person, is relayed by everybody who hears it. Each repeater then counts how many others do so within a minute. If there are at most two, that person hears few repeaters, and this one takes care of them for a week, and so do the others.

**After a restart,** a repeater doesn't know yet who depends on it, and leaves out nothing for the first 15 hours. By then, every radio with new firmware has had time to say so at least once.

**Open problem.** Somebody with older firmware who has not sent anything since the repeater started, or for more than a week, is not known to it. If this person depends on that repeater alone, group messages can be lost. A possible solution is to keep the list in flash, to remember people for 4 weeks instead of one, and to leave out relays only after the repeater has listened for 2 weeks in total. This is not implemented. Until then, the owner can use `set relay.cancel off`. The same applies to somebody who never transmits, or whose transmissions no repeater hears.

## Priorities when it is busy

Send receipts and routed packets first, then private messages that flood, then group messages. Adverts can wait as well.

As the channel fills, leave out needless relays of group messages sooner: with probability 1.5 × (load − 5%) / 95%, don't even wait for another copy, but only if every neighbour is covered already. A repeater that heard the message straight from its sender always relays it.

Channel sensing (`set cad on` today) is on, so that a node also notices packets that it can't follow. The rest stays as it is: it tries again after 0.12 to 0.36 s, and transmits after 4 s at the latest. Waiting for longer [had no clear advantage](#what-was-tried-and-dropped) in the model.

## Retry timers

On a known route, a companion waits 1 s + (7`t` + 0.3 s) for each link. After a flood, it waits 2 s + 25`t`, and twice that for the second one. Both are stretched by 1 + 2 × load. Today the timer for a flood is 0.5 s + 16`t`, whether the recipient is one hop away or seven.

Its attempts take turns: known route, flood, known route, flood. It floods a message at most twice, as the project's rules ask.

**This only helps if the repeaters retry each hop.** Among old repeaters, today's timers are the better ones. So a companion switches to the new ones when at least half of the repeaters it hears send maps, and back if they no longer do.

## Security

Two things would help until version 2 arrives. Both come from reading the source. Neither has a patch or has been tested.

- Remember the timestamps of recent messages from each contact and discard repeats, as proposed in [#259](https://github.com/meshcore-dev/MeshCore/issues/259).
- Send receipts inside the encrypted route-return packet, which version 1 senders already understand, instead of as a bare hash. This costs about 14 bytes. The recipient has to repeat the route it returned last, so that the sender's route doesn't change.

## What each part contributes

Each change added to today's firmware by itself, on a network with hubs and medium traffic. Higher is better in every column:

<!-- table: alone -->
| Added to today's firmware | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| *Nothing* | 70% | 63% | 42% | 59% | 48% | 12% |  |
| Hop retries ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) | 71% | 63% | 46% | 65% | 52% | 12% | 99% |
| Hop retries and detours | 69% | 62% | 43% | 56% | 54% | 12% | 95% |
| New retry timers | 70% | 63% | 37% | 66% | 54% | 12% | 94% |
| Taking turns, leaving out relays, home repeaters (patches 0001, 0006) | 73% | 67% | 57% | 74% | 55% | 15% | 100% |
| The same, private first, listening before sending (0001, 0002, 0006) | 76% | 69% | 60% | 82% | 57% | 16% | 100% |
| The same, on half of the nodes | 72% | 66% | 50% | 66% | 51% | 13% | 99% |
| Everything but the new timers | 74% | 67% | 60% | 78% | 65% | 15% | 100% |
| **All of Stage 1** | 75% | 68% | 56% | 83% | 72% | 16% | 100% |
<!-- end -->

**Leaving out relays, in turns, brings the most.** It makes room for everything else, also for private messages and requests. Hop retries help those as well, but less than we had expected, probably because most losses in this model happen in floods, which nobody retries. In #2670's test on hardware, over weak links, they raised delivery from 81 to 96 of 100. The new timers by themselves do more harm than good to quick confirmations. They belong together with the rest, which is why companions only use them where the repeaters are new.

## What was tried and dropped

All of these were simulated, and made things worse or no better.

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
- **Dropping group messages that have waited for long.** It helped the first design, which waited longer. With this one it has no measurable effect.
- **Shorter waits between hop retries** than those of #2670. No measurable gain with the other changes in place.
- **Growing pauses while the channel is busy.** Up to draft 7 this was part of the design. With all of the traffic of real networks, the picture is mixed: a few percentage points more private messages and requests get through with medium traffic, but on the busy network confirmations come later, and group messages take 3 seconds longer. So today's rule stays.
- **Never sending on top of somebody else,** however long the wait. No difference beyond chance.
- **Longer waits for group messages on a busy channel.** They only made them slower.
- **Shorter turns for private messages,** and **requests to repeaters behind private messages.** No gain. With shorter turns, more relays collide, and fewer messages are confirmed.
