# Networks shaped like real ones

This document describes, step by step, how the design of [parts 1 and 2](stage-1.md) was found, with the results of each step. It is written for people who want to check the results or understand why the design looks the way it does. If you only want the final design, read the [document on parts 1 and 2](stage-1.md) instead.

Most tables on this page come from earlier stages of the work. Some of their columns are better when they are lower: "never confirmed" and "airtime". The newer tables in the other documents only have columns that are better when they are higher.

The work started with a mistake. Up to December 26, 2026, every result came from simulated networks in which all repeaters have about the same number of neighbors. Real networks don't look like that. On networks that look like real ones, the first design made some things **worse than the current firmware**. The first builds of the prototype firmware had that design.

## What real networks look like

The table below shows summary figures from two public analyzers, read on December 26, 2026.

| | [Belgium and neighboring countries](https://analyzer.on8ar.eu) | [Greater Boston](https://analyzer.bostonme.sh) |
|---|---:|---:|
| Repeaters with known neighbors | 1,188 | 1,072 |
| Known neighbors of the best-connected repeater | | 54 |
| Known neighbors of the 21st best-connected repeater | 28 | |
| Known neighbors of the 104th | 12 | |
| Known neighbors of a typical repeater | About 3 | |
| Different repeaters that relay an average flood | 23 | 54 |
| Percentage of relay airtime: group messages (text and data) | 34% | 37% |
| Requests, responses, logins, returned routes | 40% | 36% |
| Flooded adverts | 18% | 20% |
| Private messages | 9% | 7% |

The analyzers only know the links that they have seen in packets, so the real numbers of neighbors are higher.

Two things follow from these figures. First, a few hubs hold these networks together, and most repeaters have few links. Second, chat is less than half of the traffic. Steps 1 to 5 below left out the rest of the traffic. [Step 6](#step-6-what-a-repeater-can-really-know) added it.

## Step 1: what that did to the first design

In the simulator, the setting `terrain=6` lets some repeaters stand in much better places than others. With 5 neighbors on average, the numbers of neighbors then match the Belgian figures closely. At the same places in the ranking, the Belgian repeaters have 28, 12, 7, 4 and 2 known neighbors, and the simulated ones have about 22, 13, 8, 5 and 3.

An average can hide people who are worse off. So each person was compared with *the same person* in the same network with the current firmware. Part of any difference is pure chance. To measure how much, the current firmware was run a second time, with different random events.

<!-- table: hubs -->
| Network | Group messages reach: today / first / revised | People who lose over 5 points: by chance / first / revised | Confirmed within 30 s: today / first / revised | Never confirmed: today / first / revised | Group message takes: today / first / revised | Airtime compared with today: first / revised |
|---|---:|---:|---:|---:|---:|---:|
| Hubs, quiet (0.5 group messages a minute) | 79% / 74% / 86% | 6% / 34% / 6% | 45% / 39% / 59% | 36% / 18% / 15% | 4.1 / 7.8 / 4.8 s | 74% / 63% |
| Hubs, medium (2) | 73% / 67% / 80% | 2% / 41% / 0% | 44% / 34% / 47% | 40% / 21% / 18% | 4.6 / 9.0 / 5.6 s | 81% / 73% |
| Hubs, busy (5) | 63% / 55% / 69% | 0% / 56% / 0% | 35% / 24% / 34% | 49% / 27% / 26% | 5.4 / 10.6 / 7.5 s | 79% / 78% |
| Hubs, 15% of people below their own repeater | 73% / 66% / 79% | 1% / 42% / 0% | 48% / 34% / 51% | 37% / 20% / 16% | 4.8 / 9.1 / 5.8 s | 80% / 74% |
| Hubs, people answering in bursts | 71% / 64% / 75% | 4% / 54% / 0% | 36% / 30% / 39% | 47% / 27% / 25% | 4.6 / 9.2 / 6.5 s | 80% / 79% |
| Even, 4 neighbors | 90% / 93% / 93% | 5% / 1% / 1% | 56% / 55% / 65% | 14% / 5% / 4% | 4.2 / 5.0 / 4.3 s | 92% / 85% |
| Even, 8 neighbors, busy | 80% / 87% / 88% | 0% / 0% / 0% | 53% / 57% / 57% | 22% / 4% / 5% | 4.4 / 6.7 / 5.8 s | 73% / 88% |
| Even, 25 neighbors, busy | 81% / 92% / 93% | 0% / 0% / 0% | 67% / 92% / 73% | 15% / 0% / 0% | 4.0 / 4.2 / 7.9 s | 35% / 67% |
<!-- end -->

The first design failed for two reasons:

- **Hubs left out relays that other repeaters needed.** A hub hears many copies of a flood and stays silent, but the small repeaters around it may hear nobody else.
- **Hubs waited longest,** because the wait grew with the number of neighbors. Yet everybody was waiting for the hubs.

## Step 2: ask whether the neighbors are covered

The revised design changed five things:

- **A repeater leaves out a relay only if every neighbor has probably received the packet.** The neighbor maps say which repeaters each neighbor hears, and how well. From the copies that it has heard, the repeater works out the chance that a neighbor has missed the packet. If this chance is more than 5% for each link that the neighbor has (and at most 50%), the repeater relays. A neighbor with only one link can't be left to chance. A neighbor with ten links will hear the packet from somebody else. A neighbor with older firmware sends no map, but it always relays what it hears. So until the repeater has heard it relay the packet, it counts as not covered.
- **Hubs relay first.** The wait grows only with the number of neighbors that have *more* links than the repeater itself. So hubs relay early, and the small repeaters around them find out that they can stay silent.
- **People count too.** The [rule for people who hear only one repeater](stage-1.md#home-repeaters) stays. It should also apply to people who hear other repeaters only now and then.
- **A shorter timeout for floods:** 2 s + 25 packet lengths instead of 45.
- **Channel sensing is on.**

Florian Sager's pull request [#3019](https://github.com/meshcore-dev/MeshCore/pull/3019) already does something similar. A repeater measures its links with traces, and it stays silent only if its neighbors reach what it would reach. It also spares registered clients. The discussion there names many of the cases below. Any further work should start from it.

### Is it worth leaving out relays at all?

In the table below, "relay all" is the revised design without ever leaving out a relay.

<!-- table: airtime -->
| Network | Channel use today | Group messages reach: today / relay all / leave out | Confirmed within 30 s | Never confirmed | Airtime compared with today: relay all / leave out |
|---|---:|---:|---:|---:|---:|
| Hubs, very quiet (0.1 group messages a minute) | 2% | 93% / 95% / 95% | 57% / 58% / 71% | 26% / 17% / 10% | 100% / 78% |
| Hubs, 0.5 a minute | 14% | 79% / 85% / 83% | 45% / 52% / 58% | 37% / 21% / 15% | 83% / 65% |
| Hubs, 2 a minute | 19% | 74% / 78% / 80% | 43% / 45% / 45% | 39% / 23% / 20% | 88% / 73% |
| Hubs, 5 a minute | 28% | 64% / 66% / 70% | 34% / 28% / 36% | 49% / 36% / 26% | 98% / 79% |
| Even, 8 neighbors, very quiet | 2% | 96% / 99% / 99% | 87% / 92% / 92% | 5% / 1% / 1% | 110% / 97% |
| Even, 25 neighbors, 5 a minute | 56% | 81% / 84% / 93% | 67% / 29% / 70% | 15% / 5% / 0% | 119% / 67% |
<!-- end -->

On a busy or dense network, leaving out relays is clearly worth it. On a quiet network, it matters much less, and relaying everything would do no great harm there. Real networks are often quiet. A high repeater near Atlanta [heard traffic 1.7% of the time](https://loomwave.org/rfc/case-study-meshcore.md), while the busiest repeaters in the United Kingdom [spend 23 to 24% of the day receiving](https://meshcore.co.uk/blog/damaged-packets.html).

But a low channel use on average doesn't mean few collisions. In the model, about three quarters of what a radio receives overlaps with *another copy of the same flood*, even when the channel is busy only 2% of the time. This is because the relays of a flood all start within a second or two. If collisions did no harm, group messages would reach 99% of people instead of 93% on the very quiet network, and 90% instead of 74% with 2 messages a minute.

### Do more repeaters help?

The table below shows the same area and the same traffic, with more repeaters at random places.

<!-- table: density -->
| Network | Channel use today | Group messages reach: today / relay all / leave out | Confirmed within 30 s | Never confirmed | Airtime compared with today: relay all / leave out |
|---|---:|---:|---:|---:|---:|
| 75 repeaters | 14% | 75% / 78% / 79% | 50% / 48% / 58% | 34% / 23% / 16% | 93% / 75% |
| 150 repeaters | 19% | 74% / 78% / 80% | 43% / 45% / 45% | 39% / 23% / 20% | 88% / 73% |
| 300 repeaters | 29% | 72% / 74% / 78% | 38% / 37% / 46% | 43% / 22% / 17% | 86% / 63% |
<!-- end -->

Once everybody is covered, more repeaters cost airtime and bring nothing. Real owners fill gaps instead of choosing random places, so this table shows the effect of repeaters that nobody needed.

### How the model treats collisions

A receiver locks on to the preamble of a packet and stays with that packet. The packet survives if it is 3 dB stronger than everything else together. A packet that is 6 dB stronger can take over during the first 70% of the preamble. If it comes later, both packets are lost. [Measurements on the SX1276](https://arxiv.org/abs/1905.01679) suggest that the time for taking over is shorter, and sources give 1 to 6 dB for the difference in strength. With 1 dB, with 6 dB, or with only 15% of the preamble, the results shift by up to about 9 percentage points. In all of these cases, the revised design stays ahead of the current firmware.

## Step 3: taking turns

All designs up to this point waited a random time before relaying. They differed only in how long that wait could be:

<!-- table: window -->
| Wait before relaying | Group messages reach: hubs, quiet / hubs, busy / even and dense | Confirmed within 30 s | Never confirmed | Group message takes | Airtime compared with today |
|---|---:|---:|---:|---:|---:|
| *Current firmware* | 80% / 70% / 81% | 47% / 42% / 65% | 38% / 42% / 17% | 4.1 / 4.8 / 4.1 s | 100% / 100% / 100% |
| Random, up to 1 packet length | 85% / 75% / 90% | 52% / 40% / 72% | 21% / 26% / 1% | 4.1 / 5.0 / 5.5 s | 72% / 82% / 74% |
| Up to 2.5, as today | 85% / 76% / 91% | 60% / 44% / 73% | 14% / 22% / 2% | 4.9 / 6.1 / 6.4 s | 64% / 76% / 75% |
| Up to 10 | 84% / 78% / 93% | 57% / 43% / 69% | 6% / 11% / 1% | 8.9 / 12.3 / 8.3 s | 54% / 66% / 67% |
| Grows with all neighbors (first design) | 84% / 75% / 94% | 45% / 32% / 62% | 12% / 19% / 1% | 8.6 / 11.1 / 11.3 s | 71% / 81% / 67% |
| Grows with the better-connected ones (revised design) | 89% / 76% / 93% | 59% / 48% / 74% | 14% / 19% / 1% | 4.9 / 6.0 / 7.7 s | 63% / 73% / 65% |
| **In turn, the most useful first, and flexible** | 87% / 79% / 95% | 71% / 51% / 76% | 5% / 13% / 1% | 4.9 / 6.8 / 9.6 s | 51% / 67% / 53% |
<!-- end -->

A short wait makes relays collide, and nobody hears enough copies to stay silent. A long wait slows everything down, because every hop waits. The last row does better than any fixed length. It works as follows:

- **The most useful repeater relays first.** Each repeater counts how many other repeaters it could still reach that haven't heard the packet from the sender. From the neighbor maps, it also knows this number for its neighbors. It waits one packet length for each neighbor that could reach more, plus up to one more packet length at random.
- **It waits again if something changed.** If another copy arrived in the meantime, but some neighbors are still not covered, it waits once more, because another repeater may cover them too.

This needs only the maps that a repeater has anyway: its own, and those of its direct neighbors. The table below shows the results on networks that weren't used for choosing this design.

<!-- table: in_turn -->
| Network | Group messages reach: today / revised / in turn | Confirmed within 30 s | Never confirmed | Group message takes | Airtime compared with today: revised / in turn | People who lose over 5 points: revised / in turn |
|---|---:|---:|---:|---:|---:|---:|
| Hubs, quiet (0.5 group messages a minute) | 79% / 86% / 85% | 45% / 59% / 67% | 36% / 15% / 7% | 4.1 / 4.8 / 5.2 s | 63% / 51% | 6% / 3% |
| Hubs, medium (2) | 73% / 80% / 81% | 44% / 47% / 55% | 40% / 18% / 11% | 4.6 / 5.6 / 6.3 s | 73% / 61% | 0% / 1% |
| Hubs, busy (5) | 63% / 69% / 71% | 35% / 34% / 36% | 49% / 26% / 18% | 5.4 / 7.5 / 9.1 s | 78% / 72% | 0% / 0% |
| Hubs, 15% of people below their own repeater | 73% / 79% / 82% | 48% / 51% / 56% | 37% / 16% / 10% | 4.8 / 5.8 / 6.6 s | 74% / 62% | 0% / 1% |
| Hubs, people answering in bursts | 71% / 75% / 77% | 36% / 39% / 51% | 47% / 25% / 11% | 4.6 / 6.5 / 6.9 s | 79% / 63% | 0% / 1% |
| Even, 4 neighbors | 90% / 93% / 93% | 56% / 65% / 65% | 14% / 4% / 2% | 4.2 / 4.3 / 4.3 s | 85% / 81% | 1% / 1% |
| Even, 8 neighbors, busy | 80% / 88% / 90% | 53% / 57% / 57% | 22% / 5% / 3% | 4.4 / 5.8 / 7.0 s | 88% / 81% | 0% / 0% |
| Even, 25 neighbors, busy | 81% / 93% / 96% | 67% / 73% / 74% | 15% / 0% / 0% | 4.0 / 7.9 / 10.4 s | 67% / 57% | 0% / 0% |
| Hubs, medium, a quarter upgraded | 73% / 74% / 74% | 44% / 39% / 42% | 40% / 37% / 34% | 4.6 / 5.1 / 4.9 s | 100% / 96% | 0% / 0% |
| Hubs, medium, half upgraded | 73% / 76% / 76% | 44% / 40% / 44% | 40% / 32% / 29% | 4.6 / 5.3 / 5.4 s | 94% / 90% | 0% / 0% |
<!-- end -->

Two things get worse. Group messages take longer to arrive, above all in dense networks. And a few people are worse off: up to 21 percentage points on the network with bursts, compared with 7 with the revised design.

## Step 4: a home repeater for people who hear few

The people who were worse off had something in common. They heard two or three repeaters, and all of these stayed silent, because the *repeaters* around them were covered. The maps don't show people. So the [rule for people who hear only one repeater](stage-1.md#home-repeaters) was too narrow. Instead, anybody who hears three repeaters or fewer tells the best of them, and that repeater never leaves out a relay. The table below again uses networks that weren't used before.

<!-- table: guard -->
| Network | Group messages reach: today / in turn / home repeater for some / for everybody | Never confirmed | Airtime compared with today: in turn / some / everybody | People who lose over 5 points: by chance / in turn / some / everybody | Worst change, in points |
|---|---:|---:|---:|---:|---:|
| Hubs, quiet (0.5 group messages a minute) | 80% / 86% / 87% / 88% | 34% / 8% / 8% / 10% | 54% / 56% / 55% | 1% / 2% / 0% / 0% | -10 / -11 / -7 / -1 |
| Hubs, medium (2) | 75% / 81% / 83% / 82% | 38% / 11% / 12% / 11% | 64% / 65% / 65% | 2% / 1% / 0% / 0% | -14 / -18 / +1 / +2 |
| Hubs, people answering in bursts | 72% / 76% / 76% / 76% | 46% / 17% / 15% / 17% | 63% / 67% / 67% | 21% / 1% / 1% / 1% | -14 / -6 / -6 / -6 |
| Even, 25 neighbors, busy | 81% / 95% / 95% / 91% | 15% / 0% / 0% / 2% | 58% / 60% / 87% | 0% / 0% / 0% / 0% | -5 / +8 / +9 / +6 |
<!-- end -->

This costs a few percent of airtime, and nobody is noticeably worse off than by chance. Making a home repeater for everybody works as well, but where many people live, almost every repeater would become one.

## Step 5: the time in between

A design that works well once everybody has it can still work badly while people are updating. Looking at that time led to two more changes:

- **Updated companions among repeaters with older firmware** got fewer quick confirmations than with the current firmware, because the new timeouts count on hop retries. Now a companion uses the new timeouts only if at least half of the repeaters that it hears have been updated.
- **Updated repeaters among companions with older firmware** left out relays for people who can't ask for a home repeater. Now every repeater that hears such a person takes care of that person, if few other repeaters do.

The table below shows the result on a network with hubs and medium traffic.

<!-- table: changeover -->
| Who has updated | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Never confirmed | Group message takes | Airtime | Lose over 5 points |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nobody has updated | 74% | 66% | 43% | 41% | 4.8 s | 100% |  |
| Companions only | 74% | 64% | 42% | 39% | 4.7 s | 95% | 11% |
| A quarter of all, at random | 73% | 65% | 44% | 37% | 4.8 s | 95% | 12% |
| A quarter, the best-connected repeaters first | 75% | 66% | 42% | 31% | 6.1 s | 93% | 5% |
| Half | 76% | 66% | 46% | 31% | 5.3 s | 88% | 7% |
| Three quarters | 78% | 71% | 48% | 20% | 5.7 s | 80% | 0% |
| All repeaters, no companions | 79% | 73% | 56% | 20% | 6.8 s | 75% | 0% |
| **Everybody** | 82% | 74% | 56% | 10% | 6.1 s | 65% | 0% |
<!-- end -->

## Step 6: what a repeater can really know

Writing the firmware showed where the model had been too generous, and this led to more changes:

- **The model told repeaters things that they can't know,** for example who hears a person's own transmission. For a packet directly from a person, a repeater now makes a guess: it waits half of the usual time.
- **1-byte IDs.** With 25 neighbors, many of them have the same ID. Treating those as unknown made repeaters wait and relay for nothing. Now such an ID counts as weak evidence, 60% certain.
- **People with older firmware.** Once relays were left out, repeaters could no longer tell from the silence of others that somebody depended on them. The [roll call](stage-1.md#home-repeaters) is for this.
- **All other traffic.** Steps 1 to 5 had only group messages and private messages. Adverts, logins, status requests and telemetry requests are now in the model too, in the proportions of the table at the top of this page.

The [results in the document on parts 1 and 2](stage-1.md#what-it-brings) come from this step, again on networks that weren't used before. The gains for group messages are smaller than in the steps above (72% → 74% with medium traffic, where step 5 had 74% → 82%), because the channel is about twice as full. Requests to repeaters, which steps 1 to 5 didn't have, gain the most (45% → 72% answered).

This step also changed two smaller things. Growing pauses while the channel is busy, and longer waits for group messages on a busy channel, had looked harmless before. With all of the traffic, they made a busy network slower, so both were [dropped](stage-1.md#what-was-tried-and-dropped).

## Step 7: old and new repeaters side by side

Up to draft 10, networks in which only some repeaters had been updated were simulated only with hubs, where most repeaters have few neighbors. In December 2026, dense and sparse networks were added, as well as people who write to each other again and again. Two rules turned out to be wrong for dense networks:

- **Waiting for a turn among repeaters with older firmware.** A repeater with older firmware relays after at most 2.5 packet lengths, whatever the others do. An updated repeater waited for up to 8 turns, and then once more. This saved nothing, because the older repeaters had already relayed, and it made everything slower. Now a repeater takes turns only if at least 80% of the repeaters around it have been updated.
- **Always relaying for a neighbor with older firmware** until it was heard relaying the packet itself. In a dense network, one older repeater among ten made all of its neighbors relay everything. Now a repeater estimates from the maps of other repeaters how well the older repeater hears them.

<!-- table: draft10 -->
| Draft 10 → now | Nobody updated | 25% of repeaters updated | 50% | 75% |
|---|---:|---:|---:|---:|
| Networks with hubs: private messages confirmed within 30 s | 33% | 34% → 30% | 28% → 30% | 31% → 31% |
| Networks with hubs: group messages reach | 67% | 69% → 68% | 70% → 71% | 71% → 71% |
| Networks with hubs: channel in use | 25% | 25% → 26% | 27% → 26% | 27% → 26% |
| Dense networks: private messages confirmed within 30 s | 63% | 63% → 64% | 61% → 59% | 51% → 56% |
| Dense networks: group messages reach | 83% | 85% → 85% | 85% → 85% | 84% → 85% |
| Dense networks: channel in use | 51% | 56% → 56% | 61% → 60% | 65% → 62% |
| Sparse networks: private messages confirmed within 30 s | 40% | 39% → 39% | 38% → 38% | 37% → 41% |
| Sparse networks: group messages reach | 82% | 82% → 83% | 84% → 83% | 84% → 85% |
| Sparse networks: channel in use | 24% | 26% → 25% | 26% → 26% | 27% → 26% |
<!-- end -->

The dense networks were simulated again for draft 12, with neighbor lists of [at most 24 repeaters](large-networks.md#neighbor-lists-with-a-limit). The difference between draft 10 and the current design is smaller than it seemed before.

The same runs were used to choose the [rules for native packets](stage-2.md#when-to-use-native-packets).

## Step 8: networks that grow

Up to draft 11, no simulated network had more than 300 repeaters. With 1,000 repeaters, it became clear that the number of floods matters more than how each flood is relayed, and that most lost floods are lost at their very start. [Large networks](large-networks.md) describes the results, and the flood limit and flood resend that came out of them.

## Where it is still worse than today

- **Group messages take longer to arrive:** about 2 seconds longer with medium traffic, 5 seconds longer on the busy network, and 6 seconds longer with twice as many repeaters.
- **On overloaded networks,** fewer private messages are confirmed quickly than today, although more are confirmed in the end. See [what gets worse](stage-1.md#what-it-brings).
- **Some people can still be worse off:** people with older firmware who never or rarely transmit, and people whom no repeater hears. No repeater can know about them.

## Other cases that need care

These cases were found by going through the firmware and the design. The prototype contains all of the answers in the table below.

| Case | What could go wrong | Answer |
|---|---|---|
| A repeater that passes packets on over a [bridge](https://github.com/meshcore-dev/MeshCore/tree/main/src/helpers/bridges) | By default, a bridge passes on what the repeater *sends*. If the repeater leaves out a relay, the other side gets nothing | The bridge receives every packet |
| Slow radio settings | Relays of group messages were dropped after 6 seconds, whatever the setting. A long packet can take that long by itself | This limit was removed, and all waits grow with the airtime |
| Paths with 1-byte IDs | Two neighbors may have the same ID, so a repeater can't tell their copies apart | Such an ID counts as a hint, not as proof. This [costs a little](operators.md#length-of-ids-in-paths), but does no harm |
| Somebody who sends fake copies of a packet | A repeater could be tricked into staying silent. Today, it can't | A copy counts only if it comes from a known neighbor with its usual signal. Home repeaters never stay silent. This makes the trick harder, but not impossible. Jamming has the same effect and is easier |
| Radios that hear but aren't heard, and never transmit | A repeater can't know that they depend on it | None. Their owner can ask the repeater owner for `relay.cancel off` |
| People with older firmware who rarely transmit | A repeater learns that they depend on it only when they transmit, and it forgets this after a week or after a restart | [Open](stage-1.md#home-repeaters) |
| Repeaters with older firmware | They could drop, change or misread something new | Every kind of packet was given to [all 37 releases](stage-2.md#how-old-repeaters-treat-new-packets) |
| Privacy of radios that rarely transmit | The home repeater notice shows twice a day that somebody is there | The ID in the notice is random and changes at each start. The notice can be turned off |
| Privacy of conversations | Version 2 shows 2 bytes of each key instead of 1, and a counter. This makes it easier to see who writes to whom, and how often | Counters that [follow the clock](v2-spec.md#6-counters) don't show how often. Hiding the IDs is an [open question](v2-spec.md#11-open-questions) |
| The same identity on two radios | Each radio counts for itself, so messages from the radio whose counter is behind are refused as repeats. Version 1 allows this | Counters that follow the clock solve it, if both clocks are right. Both radios need the new firmware |
| Repeaters that filter out "group data" packets | Version 2 messages don't get through, and there is no automatic way back to version 1 | Open. For private messages, `set v2 off` brings back version 1 by hand |
| Native packets at a repeater with older firmware | The repeater drops them | [The receipts decide](stage-2.md#when-to-use-native-packets), and the next attempt is wrapped |
| Fake copies of native packets | A repeater recognizes a native packet by its last 8 bytes, and it can't check whether the packet is genuine. An attacker who quickly sends a fake copy with the same last 8 bytes can make repeaters drop the real packet as one that they have already seen | The recipient rejects the fake copy. The next attempt has different last bytes. Wrapped messages are not affected |
| A repeater that restarts often | It has to learn again who depends on it | It leaves out no relays for 15 hours. So it saves less airtime, but it does no harm |
| Key renewal and long messages | A new key takes 34 bytes, so a message of more than 127 characters has no room for it | The next shorter message carries the key |
| Very short messages | A message of 10 characters takes 386 ms instead of 325 ms | Accepted |
| Long names | An advert with a position has room for a name of 21 bytes instead of 23, and 19 bytes if the antenna is stated | Accepted. The altitude from GPS is left out if the name wouldn't fit |
| Updated repeaters among repeaters with older firmware | They waited their turn for repeaters that don't wait themselves | [They take turns only among updated repeaters](#step-7-old-and-new-repeaters-side-by-side) |
| "Heard by N repeaters" in apps | Fewer relays mean smaller numbers, which may look like worse reception | [The apps should explain this](settings.md#what-the-apps-would-have-to-add) |
| Writing to a radio that is switched off | This could waste airtime | In the model, it takes less airtime than today: 179 s for each message, compared with 241 s |

## What would make this solid

1. **Real links.** With lists of which repeaters hear which others from several analyzers, the model could run on real network layouts instead of similar ones. Published results would contain neither names nor places.
2. **Tests with radios.** A model can show that something is a bad idea. It can't prove that something is a good idea.
