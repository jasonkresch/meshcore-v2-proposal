# Networks shaped like real ones

This page tells how the [recommended design of stage 1](stage-1.md) came about, step by step, with the results of each step. If you only want the outcome, read that page. "Never confirmed" and "airtime" are better when they are lower. The newer tables, on the other pages, only have figures that are better when they are higher.

It started with a mistake. Up to 26 December 2026, every result came from simulated networks in which all repeaters have about the same number of neighbours. Real networks don't look like that. On networks that do, the first design made some things **worse than today's firmware**. The first builds of the prototype firmware had that design.

## What real networks look like

These are summary figures from two public analyzers, read on 26 December 2026.

| | [Belgium and neighbours](https://analyzer.on8ar.eu) | [Greater Boston](https://analyzer.bostonme.sh) |
|---|---:|---:|
| Repeaters with known neighbours | 1,188 | 1,072 |
| Known neighbours of the best-connected one | | 54 |
| of the 21st | 28 | |
| of the 104th | 12 | |
| of a typical one | about 3 | |
| Different repeaters that relay an average flood | 23 | 54 |
| Share of relay airtime: group messages (text and data) | 34% | 37% |
| Requests, responses, logins, returned routes | 40% | 36% |
| Flooded adverts | 18% | 20% |
| Private messages | 9% | 7% |

The analyzers only know links that they have seen in packets, so the real numbers of neighbours are higher.

Two things follow. A few hubs hold these networks together, and most repeaters have few links. And chat is less than half of the traffic. Steps 1 to 5 left out the rest. [Step 6](#step-6-what-a-repeater-can-really-know) has it.

## Step 1: what that did to the first design

In the model, `terrain=6` lets some repeaters stand much better than others. With 5 neighbours on average, the distribution then matches the Belgian one closely (28 / 12 / 7 / 4 / 2 known neighbours there, about 22 / 13 / 8 / 5 / 3 in the model, at the same places in the ranking).

Averages can hide people who lose, so each person is compared with *the same person* on today's firmware. Some difference is pure chance. How much is shown by a second run of today's firmware with other random events.

<!-- table: hubs -->
| Network | Group messages reach: today / first / revised | People who lose over 5 points: by chance / first / revised | Confirmed in 30 s: today / first / revised | Never confirmed: today / first / revised | Group message takes: today / first / revised | Airtime against today: first / revised |
|---|---:|---:|---:|---:|---:|---:|
| Hubs, quiet (0.5 group messages a minute) | 79% / 74% / 86% | 6% / 34% / 6% | 45% / 39% / 59% | 36% / 18% / 15% | 4.1 / 7.8 / 4.8 s | 74% / 63% |
| Hubs, medium (2) | 73% / 67% / 80% | 2% / 41% / 0% | 44% / 34% / 47% | 40% / 21% / 18% | 4.6 / 9.0 / 5.6 s | 81% / 73% |
| Hubs, busy (5) | 63% / 55% / 69% | 0% / 56% / 0% | 35% / 24% / 34% | 49% / 27% / 26% | 5.4 / 10.6 / 7.5 s | 79% / 78% |
| Hubs, 15% of people below their own repeater | 73% / 66% / 79% | 1% / 42% / 0% | 48% / 34% / 51% | 37% / 20% / 16% | 4.8 / 9.1 / 5.8 s | 80% / 74% |
| Hubs, people answering in bursts | 71% / 64% / 75% | 4% / 54% / 0% | 36% / 30% / 39% | 47% / 27% / 25% | 4.6 / 9.2 / 6.5 s | 80% / 79% |
| Even, 4 neighbours | 90% / 93% / 93% | 5% / 1% / 1% | 56% / 55% / 65% | 14% / 5% / 4% | 4.2 / 5.0 / 4.3 s | 92% / 85% |
| Even, 8 neighbours, busy | 80% / 87% / 88% | 0% / 0% / 0% | 53% / 57% / 57% | 22% / 4% / 5% | 4.4 / 6.7 / 5.8 s | 73% / 88% |
| Even, 25 neighbours, busy | 81% / 92% / 93% | 0% / 0% / 0% | 67% / 92% / 73% | 15% / 0% / 0% | 4.0 / 4.2 / 7.9 s | 35% / 67% |
<!-- end -->

The first design fails for two reasons:

- **Hubs leave out relays that others need.** A hub hears many copies and stays silent, but the small repeaters around it may hear nobody else.
- **Hubs wait longest,** because the wait grows with the number of neighbours. Yet everybody is waiting for them.

## Step 2: ask whether the neighbours are covered

- **Leave out a relay only if every neighbour has probably heard the packet.** The neighbour maps say whom each neighbour hears, and how well. From the copies it has heard, the repeater works out the chance that a neighbour has missed the packet. If that is more than 5% for each link the neighbour has (at most 50%), it relays. A neighbour with one link can't be left to chance; one with ten will hear it from somebody else. A neighbour with older firmware sends no map, but always relays what it hears. As long as that hasn't been heard, it counts as not covered.
- **Hubs first.** The wait grows only with the number of neighbours that have *more* links than the repeater itself. Hubs go early, and the small ones around them find out that they can stay silent.
- **People count too.** The [rule for people who hear only one repeater](stage-1.md#home-repeaters) stays. It should also apply to those who hear others only now and then.
- **A shorter timer for floods,** 2 s + 25 packet lengths instead of 45.
- **Channel sensing on.**

Florian Sager's [#3019](https://github.com/meshcore-dev/MeshCore/pull/3019) already does something similar: a repeater measures its links with traces and stays silent only if its neighbours reach what it would reach. It also spares registered clients. The discussion there names many of the cases below. Any further work should start from it.

### Is it worth leaving out relays at all?

"Relay all" is the revised design without ever leaving out a relay:

<!-- table: airtime -->
| Network | Channel busy today | Group messages reach: today / relay all / leave out | Confirmed in 30 s | Never confirmed | Airtime against today: relay all / leave out |
|---|---:|---:|---:|---:|---:|
| Hubs, very quiet (0.1 group messages a minute) | 2% | 93% / 95% / 95% | 57% / 58% / 71% | 26% / 17% / 10% | 100% / 78% |
| Hubs, 0.5 a minute | 14% | 79% / 85% / 83% | 45% / 52% / 58% | 37% / 21% / 15% | 83% / 65% |
| Hubs, 2 a minute | 19% | 74% / 78% / 80% | 43% / 45% / 45% | 39% / 23% / 20% | 88% / 73% |
| Hubs, 5 a minute | 28% | 64% / 66% / 70% | 34% / 28% / 36% | 49% / 36% / 26% | 98% / 79% |
| Even, 8 neighbours, very quiet | 2% | 96% / 99% / 99% | 87% / 92% / 92% | 5% / 1% / 1% | 110% / 97% |
| Even, 25 neighbours, 5 a minute | 56% | 81% / 84% / 93% | 67% / 29% / 70% | 15% / 5% / 0% | 119% / 67% |
<!-- end -->

On a busy or dense network it clearly is. On a quiet one it matters much less, and relaying everything would do no great harm there. Real networks are often quiet: a high repeater near Atlanta [heard traffic 1.7% of the time](https://loomwave.org/rfc/case-study-meshcore.md), while the busiest ones in the UK are [receiving 23 to 24% of the day](https://meshcore.co.uk/blog/damaged-packets.html).

Low average use doesn't mean few collisions, though. In the model, about three quarters of what a radio receives overlaps with *another copy of the same flood*, even when the channel is busy only 2% of the time, because the relays all start within a second or two. If collisions did no harm, group messages would reach 99% of people instead of 93% on the very quiet network, and 90% instead of 74% at 2 messages a minute.

### Do more repeaters help?

The same area and the same traffic, but more repeaters at random places:

<!-- table: density -->
| Network | Channel busy today | Group messages reach: today / relay all / leave out | Confirmed in 30 s | Never confirmed | Airtime against today: relay all / leave out |
|---|---:|---:|---:|---:|---:|
| 75 repeaters | 14% | 75% / 78% / 79% | 50% / 48% / 58% | 34% / 23% / 16% | 93% / 75% |
| 150 repeaters | 19% | 74% / 78% / 80% | 43% / 45% / 45% | 39% / 23% / 20% | 88% / 73% |
| 300 repeaters | 29% | 72% / 74% / 78% | 38% / 37% / 46% | 43% / 22% / 17% | 86% / 63% |
<!-- end -->

Beyond the point where everybody is covered, more repeaters cost airtime and bring nothing. Real owners fill gaps instead of choosing random places, so this shows the effect of repeaters that nobody needed.

### How the model treats collisions

A receiver locks on to a preamble and stays with that packet. The packet survives if it is 3 dB stronger than everything else together. One that is 6 dB stronger can take over during the first 70% of the preamble. If it comes later, both are lost. [Measurements on the SX1276](https://arxiv.org/abs/1905.01679) suggest that the time for taking over is shorter, and sources give 1 to 6 dB for the difference in strength. With 1 dB, 6 dB, or only 15% of the preamble, the results shift by up to about 9 points, but the revised design stays ahead of today's firmware in all of them.

## Step 3: taking turns

All designs so far wait for a random time. They differ only in how long that can be:

<!-- table: window -->
| Wait before relaying | Group messages reach: hubs, quiet / hubs, busy / even and dense | Confirmed in 30 s | Never confirmed | Group message takes | Airtime against today |
|---|---:|---:|---:|---:|---:|
| *Today's firmware* | 80% / 70% / 81% | 47% / 42% / 65% | 38% / 42% / 17% | 4.1 / 4.8 / 4.1 s | 100% / 100% / 100% |
| Random, up to 1 packet length | 85% / 75% / 90% | 52% / 40% / 72% | 21% / 26% / 1% | 4.1 / 5.0 / 5.5 s | 72% / 82% / 74% |
| Up to 2.5, as today | 85% / 76% / 91% | 60% / 44% / 73% | 14% / 22% / 2% | 4.9 / 6.1 / 6.4 s | 64% / 76% / 75% |
| Up to 10 | 84% / 78% / 93% | 57% / 43% / 69% | 6% / 11% / 1% | 8.9 / 12.3 / 8.3 s | 54% / 66% / 67% |
| Grows with all neighbours (first design) | 84% / 75% / 94% | 45% / 32% / 62% | 12% / 19% / 1% | 8.6 / 11.1 / 11.3 s | 71% / 81% / 67% |
| Grows with the better-connected ones (revised design) | 89% / 76% / 93% | 59% / 48% / 74% | 14% / 19% / 1% | 4.9 / 6.0 / 7.7 s | 63% / 73% / 65% |
| **In turn, the most useful first, and flexible** | 87% / 79% / 95% | 71% / 51% / 76% | 5% / 13% / 1% | 4.9 / 6.8 / 9.6 s | 51% / 67% / 53% |
<!-- end -->

A short wait makes relays collide, and nobody hears enough copies to stay silent. A long one slows everything down, because every hop waits. The last row does better than any fixed length:

- **The most useful repeater goes first.** Each repeater counts how many others it could still reach that haven't heard the packet from the sender. From the neighbour maps, it also knows that number for its neighbours. It waits one packet length for each neighbour that could reach more, and up to one more at random.
- **It waits again if something changed.** If another copy arrived in the meantime, but some neighbours are still not covered, it waits once more, as somebody else may cover them too.

It needs only the maps that a repeater has anyway: its own and those of its direct neighbours. This is how it does on networks that weren't used for choosing it:

<!-- table: in_turn -->
| Network | Group messages reach: today / revised / in turn | Confirmed in 30 s | Never confirmed | Group message takes | Airtime against today: revised / in turn | People who lose over 5 points: revised / in turn |
|---|---:|---:|---:|---:|---:|---:|
| Hubs, quiet (0.5 group messages a minute) | 79% / 86% / 85% | 45% / 59% / 67% | 36% / 15% / 7% | 4.1 / 4.8 / 5.2 s | 63% / 51% | 6% / 3% |
| Hubs, medium (2) | 73% / 80% / 81% | 44% / 47% / 55% | 40% / 18% / 11% | 4.6 / 5.6 / 6.3 s | 73% / 61% | 0% / 1% |
| Hubs, busy (5) | 63% / 69% / 71% | 35% / 34% / 36% | 49% / 26% / 18% | 5.4 / 7.5 / 9.1 s | 78% / 72% | 0% / 0% |
| Hubs, 15% of people below their own repeater | 73% / 79% / 82% | 48% / 51% / 56% | 37% / 16% / 10% | 4.8 / 5.8 / 6.6 s | 74% / 62% | 0% / 1% |
| Hubs, people answering in bursts | 71% / 75% / 77% | 36% / 39% / 51% | 47% / 25% / 11% | 4.6 / 6.5 / 6.9 s | 79% / 63% | 0% / 1% |
| Even, 4 neighbours | 90% / 93% / 93% | 56% / 65% / 65% | 14% / 4% / 2% | 4.2 / 4.3 / 4.3 s | 85% / 81% | 1% / 1% |
| Even, 8 neighbours, busy | 80% / 88% / 90% | 53% / 57% / 57% | 22% / 5% / 3% | 4.4 / 5.8 / 7.0 s | 88% / 81% | 0% / 0% |
| Even, 25 neighbours, busy | 81% / 93% / 96% | 67% / 73% / 74% | 15% / 0% / 0% | 4.0 / 7.9 / 10.4 s | 67% / 57% | 0% / 0% |
| Hubs, medium, a quarter upgraded | 73% / 74% / 74% | 44% / 39% / 42% | 40% / 37% / 34% | 4.6 / 5.1 / 4.9 s | 100% / 96% | 0% / 0% |
| Hubs, medium, half upgraded | 73% / 76% / 76% | 44% / 40% / 44% | 40% / 32% / 29% | 4.6 / 5.3 / 5.4 s | 94% / 90% | 0% / 0% |
<!-- end -->

Two things get worse. Group messages take longer, above all in dense networks. And a few people lose more: up to 21 points on the network with bursts, against 7 with the revised design.

## Step 4: a home repeater for people who hear few

Those who lose have something in common: they hear two or three repeaters, and all of these stay silent, because the *repeaters* around them are covered. The maps don't show people. So the [rule for people who hear only one repeater](stage-1.md#home-repeaters) is too narrow. Instead, anybody who hears at most three repeaters well tells the best of them, and that one never leaves out a relay. These are new networks again:

<!-- table: guard -->
| Network | Group messages reach: today / in turn / home repeater for some / for everybody | Never confirmed | Airtime against today: in turn / some / everybody | People who lose over 5 points: by chance / in turn / some / everybody | Worst change, in points |
|---|---:|---:|---:|---:|---:|
| Hubs, quiet (0.5 group messages a minute) | 80% / 86% / 87% / 88% | 34% / 8% / 8% / 10% | 54% / 56% / 55% | 1% / 2% / 0% / 0% | -10 / -11 / -7 / -1 |
| Hubs, medium (2) | 75% / 81% / 83% / 82% | 38% / 11% / 12% / 11% | 64% / 65% / 65% | 2% / 1% / 0% / 0% | -14 / -18 / +1 / +2 |
| Hubs, people answering in bursts | 72% / 76% / 76% / 76% | 46% / 17% / 15% / 17% | 63% / 67% / 67% | 21% / 1% / 1% / 1% | -14 / -6 / -6 / -6 |
| Even, 25 neighbours, busy | 81% / 95% / 95% / 91% | 15% / 0% / 0% / 2% | 58% / 60% / 87% | 0% / 0% / 0% / 0% | -5 / +8 / +9 / +6 |
<!-- end -->

It costs a few percent of airtime, and nobody loses noticeably more than by chance. Giving a home repeater to everybody works as well, but where many people live, almost every repeater would be one.

## Step 5: the time in between

A design that is good once everybody has it can still be bad on the way there. Two more changes came from looking at that:

- **Updated companions among old repeaters** got fewer quick confirmations than with today's firmware, because the new timers count on hop retries. Now a companion uses them only if at least half of the repeaters it hears are new.
- **Updated repeaters among old companions** left out relays for people who can't ask for a home repeater. Now every repeater that hears such a person takes care of them, if few others do.

The result, on a network with hubs and medium traffic:

<!-- table: changeover -->
| Who has updated | Group messages reach | Worst served | Private: confirmed in 30 s | Never confirmed | Group message takes | Airtime | Lose over 5 points |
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

Writing the firmware showed where the model had been too kind, and that led to more changes:

- **The model told repeaters things they can't know,** for example who hears a person's own transmission. A packet straight from a person now gets a guess: half of the usual wait.
- **1-byte IDs.** With 25 neighbours, many of them share an ID, and treating those as unknown made repeaters wait and relay for nothing. Now such an ID counts as weak evidence, 60% certain.
- **People with old firmware.** Once relays were left out, repeaters could no longer tell from the silence of others that somebody depended on them. That is what the [roll call](stage-1.md#home-repeaters) is for.
- **Everything else on the air.** Steps 1 to 5 had only group and private messages. Adverts, logins, status and telemetry requests are now in the model too, in the proportions of the table at the top.

The [results on the stage 1 page](stage-1.md#what-it-brings) are from this step, again on networks that were not used before. They are smaller for group messages than in the steps above (72% → 74% with medium traffic, where step 5 had 74% → 82%), because the channel is about twice as full. Requests to repeaters, which steps 1 to 5 didn't have, gain the most (45% → 72% answered).

It also changed two smaller things. Growing pauses while the channel is busy, and longer waits for group messages on a busy channel, had looked harmless before. With all of the traffic, they make a busy network slower, so both were [dropped](stage-1.md#what-was-tried-and-dropped).

## Step 7: old and new repeaters side by side

Until draft 10, partly updated networks were simulated only with hubs, where most repeaters have few neighbours. In December 2026, dense and sparse networks were added, and people who write to each other again and again. Two rules turned out to be wrong for dense networks:

- **Waiting for a turn among old repeaters.** An old repeater relays after at most 2.5 packet lengths, whatever the others do. A new one waited for up to 8 turns, and then once more. It saved nothing, because the old ones had already relayed, and made everything slower. Now a repeater takes turns only if at least 80% of those around it are new.
- **Always relaying for an old neighbour** until it was heard relaying the packet itself. In a dense network, one old repeater among ten made all of its neighbours relay everything. Now a repeater estimates from the maps of others how well the old one hears them.

<!-- table: draft10 -->
| Draft 10 → now | Nobody updated | 25% of repeaters updated | 50% | 75% |
|---|---:|---:|---:|---:|
| With hubs: private messages confirmed in 30 s | 33% | 34% → 30% | 28% → 30% | 31% → 31% |
| With hubs: group messages reach | 67% | 69% → 68% | 70% → 71% | 71% → 71% |
| With hubs: channel in use | 25% | 25% → 26% | 27% → 26% | 27% → 26% |
| Dense: private messages confirmed in 30 s | 63% | 63% → 64% | 61% → 59% | 51% → 56% |
| Dense: group messages reach | 83% | 85% → 85% | 85% → 85% | 84% → 85% |
| Dense: channel in use | 51% | 56% → 56% | 61% → 60% | 65% → 62% |
| Sparse: private messages confirmed in 30 s | 40% | 39% → 39% | 38% → 38% | 37% → 41% |
| Sparse: group messages reach | 82% | 82% → 83% | 84% → 83% | 84% → 85% |
| Sparse: channel in use | 24% | 26% → 25% | 26% → 26% | 27% → 26% |
<!-- end -->

The dense networks were simulated again for draft 12, with neighbour lists of [at most 24 repeaters](large-networks.md#neighbour-lists-with-a-limit). The difference between draft 10 and now is smaller than it seemed before.

The same runs were used to choose the [rules for native packets](stage-2.md#when-to-use-native-packets).

## Step 8: networks that grow

Until draft 11, no simulated network had more than 300 repeaters. With 1,000, it became clear that the number of floods matters more than how each one is relayed, and that most lost floods are lost at their very start. [Large networks](large-networks.md) describes the results, and the automatic limit that came out of them.

## Where it is still worse than today

- **Group messages take longer,** by about 2 seconds with medium traffic, by 5 on the busy network, and by 6 with twice as many repeaters.
- **Overloaded networks** get fewer quick confirmations than today, although more in the end. See [what gets worse](stage-1.md#what-it-brings).
- **Some people can still lose:** those with old firmware who never or rarely transmit, and those whom no repeater hears. No repeater can know about them.

## Other cases that need care

Found by going through the firmware and the design. The prototype has all of these answers.

| Case | What could go wrong | Answer |
|---|---|---|
| A repeater that passes packets on over a [bridge](https://github.com/meshcore-dev/MeshCore/tree/main/src/helpers/bridges) | By default it bridges what it *sends*. If it leaves out a relay, the other side gets nothing | The bridge gets every packet. |
| Slow radio settings | Group relays were dropped after 6 seconds, whatever the setting. A long packet can take that long by itself | The limit is gone, and all waits grow with the airtime |
| Paths with 1-byte IDs | Two neighbours may share an ID, so a copy can't be told apart | It counts as a hint, not as proof. [Costs a little](operators.md#length-of-ids-in-paths), but does no harm |
| Somebody who fakes copies of a packet | A repeater could be tricked into staying silent. Today it can't | A copy counts only from a known neighbour with its usual signal. Home repeaters never stay silent. That makes it harder, not impossible. Jamming has the same effect and is easier. |
| Radios that hear but aren't heard, and never send anything | A repeater can't know that they depend on it | None. Their owner can ask for `relay.cancel off` |
| People with older firmware who rarely send anything | A repeater learns that they depend on it only when they transmit, and forgets it after a week or a restart | [Open](stage-1.md#home-repeaters) |
| Repeaters with older firmware | They could drop, change or misunderstand something new | Every kind of packet was given to [all 37 releases](stage-2.md#how-old-repeaters-treat-new-packets) |
| Privacy of silent radios | The home-repeater notice shows twice a day that somebody is there | The ID is random and changes at each start. The notice can be switched off. |
| Privacy of conversations | Version 2 shows 2 bytes of each key instead of 1, and a counter. That makes it easier to see who writes to whom, and how often | Counters that [follow the clock](v2-spec.md#6-counters) don't show how often. Hiding the IDs is an [open question](v2-spec.md#11-open-questions) |
| The same identity on two radios | Both count for themselves, so messages from the one that is behind are refused as repeats. Version 1 allows this | Counters that follow the clock solve it, if both clocks are right. Both radios need the new firmware |
| Repeaters that filter "group data" | Version 2 messages don't get through, and there is no way back to version 1 | Open. For private messages, `set v2 off` brings version 1 back by hand |
| Native packets at an old repeater | It drops them | [The receipts decide](stage-2.md#when-to-use-native-packets), and the next attempt is carried |
| Damaged copies of native packets | Repeaters recognise a native packet by its last 8 bytes, and can't check whether it is genuine. A damaged copy with the same 8 bytes can keep them from forwarding the real one | The next attempt has other bytes. Carried messages are not affected |
| A repeater that restarts often | It has to learn again who depends on it | It leaves out nothing for 15 hours, so it saves less, but does no harm |
| Key renewal and long messages | A fresh key takes 34 bytes, so a message of more than 127 characters has no room for it | The next shorter message carries it |
| Very short messages | 10 characters take 386 ms instead of 325 ms | Accepted |
| Long names | Adverts with a location have room for 21 bytes instead of 23, and 19 if the antenna is stated | Accepted. The altitude from GPS is left out if the name would not fit |
| New repeaters among old ones | They waited in turn for repeaters that do not wait themselves | [They take turns only among new ones](#step-7-old-and-new-repeaters-side-by-side) |
| "Heard by N repeaters" in apps | Fewer relays mean smaller numbers, which may look like worse reception | [Needs explaining in the apps](settings.md#what-the-apps-would-have-to-add) |
| Writing to a radio that is switched off | In the model, this takes less airtime than today: 179 s against 241 s for each message | Checked by simulation |

## What would make this solid

1. **Real links.** With the lists of who hears whom from several analyzers, the model could run on real topologies instead of similar ones. Published results would contain neither names nor places.
2. **Radios.** A model can show that something is a bad idea. It can't prove that something is a good one.
