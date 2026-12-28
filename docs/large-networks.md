# Large networks

Until draft 11 of the proposal, the simulated networks had 80 to 300 repeaters. Real networks have more than 1,000. This page describes simulations with 125 to 1,000 repeaters, made on 28 December 2026. They ask how far floods travel, what they cost, and how a network can grow without filling its channel.

The result is an [automatic limit for floods](#the-automatic-limit) and a [better start](#floods-dont-fade-with-distance) for them. Section 10 of the proposal describes both. **Neither is in the prototype firmware yet.**

## What was simulated

- **The network.** A few hubs with many neighbours, and many repeaters with few, as in the other simulations. All repeaters are connected, and nobody limits floods unless a table says so.
- **Two kinds of growth.** *Larger:* the network covers a larger area, with the same number of repeaters for each square kilometre. *Denser:* the area stays the same, and more and more repeaters and people move into it.
- **The traffic.** Each person sends the same amount, whatever the size of the network. "Little traffic" is one group message every two hours from each person, plus private messages, requests and adverts in the proportions seen in real networks. "Four times as much" is four times all of that.
- **Nearby** means within the distance that has about 50 repeaters in it. 80% of the pairs who write to each other are nearby, and 90% of the requests go to a repeater at most three hops away. These two figures are assumptions.
- **Better start.** Whoever starts a flood listens for a repeater passing it on. If none is heard, the same packet is sent again after about 5 seconds, or up to 10 on a busy channel, at most twice. Repeaters that receive the flood straight from its sender do the same, at most once. Since it is the same packet, repeaters that already have it ignore it, and nobody sees the message twice.
- **Regions** means that no flood goes further than 15 times the usual range of a link from the first repeater, as if every sender used a region of the right size. MeshCore already has regions.

## The automatic limit

Every repeater measures for how much of the last minute the channel was in use, by listening five times a second. From that it works out its **reach**: how far a flood may have come if the repeater is to pass it on.

| Channel in use | Reach by distance, if the packet says where it started | Reach by hops, if not |
|---|---|---|
| 5% | 5 times the distance that has 50 repeaters in it | 15 |
| 10% | 2.5 times | 7 |
| 15% | 1.7 times | 5 |
| 25 to 40% | that distance | 3 |
| 60% | two thirds of it | 2 |
| 80% | half of it | 1 |

- **Adverts of repeaters** have half of this reach. **Group messages and requests** have all of it. **Private messages, receipts and returned routes** have 8 times as much. Packets on a known route are not limited.
- **The repeaters that hear the sender** always pass a flood on, unless all of their neighbours already have it.
- **Private messages and requests first look nearby:** the first flood goes no further than the reach that the sender's own radio has worked out, the second one three times as far, and any later one has no limit from the sender. This is only possible by distance.
- **The distance is counted in repeaters, not in kilometres.** That is why it adjusts itself to the density.

## A network that grows gets worse for everybody

**A larger area.** "By hops" is part 1 with a better start and the limit by hops. "By distance" is all four parts with a better start and the limit by distance.

<!-- table: growth -->
| Repeaters. Today → by hops → by distance | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Little traffic,** 125 | 88% → 94% → 97% | 87% → 92% → 92% | 64% → 92% → 96% | 71% → 99% → 100% | 79% → 100% → 100% | 65% → 93% → 95% | 6% → 8% → 6% |
| 250 | 81% → 90% → 97% | 80% → 79% → 70% | 54% → 93% → 99% | 61% → 100% → 100% | 63% → 94% → 100% | 61% → 87% → 89% | 13% → 13% → 9% |
| 500 | 71% → 84% → 94% | 70% → 55% → 42% | 60% → 88% → 99% | 63% → 93% → 100% | 53% → 94% → 100% | 52% → 77% → 73% | 22% → 20% → 10% |
| 1000 | 56% → 75% → 93% | 53% → 25% → 21% | 52% → 88% → 97% | 59% → 99% → 100% | 50% → 94% → 91% | 47% → 66% → 61% | 34% → 25% → 11% |
| **Four times as much,** 125 | 75% → 85% → 92% | 75% → 76% → 67% | 61% → 78% → 88% | 67% → 96% → 100% | 58% → 94% → 96% | 58% → 83% → 84% | 21% → 21% → 16% |
| 250 | 58% → 73% → 86% | 56% → 44% → 34% | 48% → 73% → 82% | 56% → 97% → 100% | 39% → 87% → 84% | 47% → 67% → 62% | 35% → 28% → 19% |
| 500 | 44% → 60% → 83% | 39% → 19% → 18% | 36% → 73% → 84% | 45% → 95% → 99% | 25% → 90% → 77% | 31% → 47% → 50% | 44% → 33% → 20% |
| 1000 | 35% → 48% → 77% | 24% → 6% → 7% | 32% → 64% → 76% | 38% → 90% → 99% | 11% → 66% → 61% | 16% → 29% → 38% | 48% → 37% → 23% |
<!-- end -->

**The same area, denser:**

<!-- table: growth_denser -->
| Repeaters. Today → by hops → by distance | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Little traffic,** 125 | 87% → 94% → 97% | 87% → 92% → 91% | 62% → 90% → 93% | 66% → 97% → 100% | 67% → 100% → 100% | 59% → 89% → 93% | 6% → 8% → 6% |
| 250 | 84% → 94% → 98% | 83% → 85% → 74% | 63% → 84% → 98% | 76% → 98% → 100% | 100% → 100% → 100% | 66% → 85% → 76% | 19% → 20% → 12% |
| 500 | 68% → 88% → 98% | 68% → 64% → 42% | 79% → 100% → 100% | 79% → 100% → 100% | 43% → 100% → 100% | 63% → 77% → 50% | 47% → 40% → 21% |
| 1000 | 52% → 79% → 98% | 51% → 33% → 26% | 54% → 86% → 98% | 65% → 98% → 100% | 17% → 100% → 100% | 33% → 47% → 36% | 80% → 64% → 35% |
| **Four times as much,** 125 | 74% → 82% → 91% | 73% → 73% → 69% | 60% → 81% → 86% | 64% → 94% → 100% | 62% → 100% → 100% | 65% → 79% → 81% | 22% → 22% → 17% |
| 250 | 59% → 74% → 89% | 57% → 46% → 38% | 62% → 78% → 90% | 68% → 96% → 100% | 38% → 100% → 100% | 45% → 61% → 52% | 47% → 42% → 27% |
| 500 | 39% → 62% → 89% | 34% → 21% → 21% | 41% → 83% → 87% | 49% → 98% → 99% | 30% → 100% → 90% | 22% → 29% → 32% | 77% → 63% → 41% |
| 1000 | 30% → 48% → 85% | 23% → 6% → 12% | 26% → 63% → 84% | 33% → 96% → 99% | 8% → 63% → 71% | 7% → 10% → 17% | 92% → 83% → 60% |
<!-- end -->

With today's firmware, eight times as many repeaters mean more than five times as much traffic on the channel around each of them, although nobody sends more. Most of it comes from far away. In a denser area it is worse, because every repeater also hears more of the others. None of the four parts of the proposal changes that by itself.

In real networks, the busiest repeaters that have published figures receive packets [23 to 24% of the time](https://meshcore.co.uk/blog/damaged-packets.html).

## Floods don't fade with distance

<!-- table: by_hops -->
| Today's firmware | Reach at most 2 hops away | 3 to 5 | 6 to 10 | 11 to 20 | Messages that hardly anybody gets | ... that nearly everybody gets | Repeaters that relay a message | Flood airtime spent on messages from far away |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Little traffic, 500 repeaters | 72% | 70% | 70% | 60% | 26% | 72% | 356 | 88% |
| Little traffic, 1000 repeaters | 55% | 53% | 52% | 42% | 43% | 53% | 535 | 93% |
| Four times as much, 500 repeaters | 42% | 39% | 37% | 23% | 55% | 31% | 194 | 85% |
| Four times as much, 1000 repeaters | 34% | 25% | 20% | 16% | 66% | 10% | 234 | 90% |
<!-- end -->

With little traffic, a group message reaches people 10 hops away about as often as those next door. It either gets out and then reaches nearly everybody, or it gets lost right at the start and reaches nobody. Later losses hardly matter, because every repeater gets several copies. Only when the channel is in use about half of the time do floods get weaker on their way.

So there is no natural limit to rely on. The hop retries of part 1 don't make floods travel further, because they are only for packets with a route. A better start does make more floods get out, and that costs airtime everywhere.

## What helps in a larger network

Little traffic:

<!-- table: large_quiet -->
| 1,000 repeaters | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use | Airtime against today |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Today's firmware | 56% | 53% | 52% | 59% | 50% | 47% | 34% | 100% |
| All four parts | 57% | 56% | 45% | 64% | 59% | 59% | 35% | 86% |
| Today's repeaters, better start | 69% | 64% | 74% | 83% | 74% | 47% | 38% | 113% |
| Part 1, better start | 72% | 65% | 66% | 85% | 67% | 61% | 43% | 123% |
| All four parts, better start | 73% | 68% | 67% | 92% | 90% | 73% | 41% | 104% |
| Today's firmware, regions | 87% | 12% | 66% | 72% | 3% | 35% | 8% | 21% |
| Today's repeaters, better start, regions | 93% | 13% | 91% | 98% | 0% | 38% | 9% | 22% |
| All four parts, better start, regions | 96% | 13% | 96% | 100% | 3% | 48% | 9% | 18% |
| All four parts, better start, at most 8 hops | 88% | 52% | 82% | 99% | 59% | 74% | 29% | 67% |
| ... at most 5 hops | 89% | 43% | 89% | 97% | 29% | 69% | 21% | 45% |
| ... shorter distance when busy, but always 10 times the range of a link | 95% | 32% | 98% | 100% | 97% | 67% | 14% | 34% |
| **Part 1, better start, automatic limit by hops** | 75% | 25% | 88% | 99% | 94% | 66% | 25% | 72% |
| **All four parts, better start, automatic limit by distance** | 93% | 21% | 97% | 100% | 91% | 61% | 11% | 27% |
| ... the same, on half of the radios | 74% | 42% | 77% | 85% | 77% | 68% | 27% | 70% |
<!-- end -->

Four times as much:

<!-- table: large_medium -->
| 1,000 repeaters | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use | Airtime against today |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Today's firmware | 35% | 24% | 32% | 38% | 11% | 16% | 48% | 100% |
| All four parts | 35% | 23% | 25% | 49% | 24% | 22% | 49% | 93% |
| Today's repeaters, better start | 46% | 25% | 40% | 63% | 17% | 17% | 50% | 107% |
| Part 1, better start | 52% | 27% | 43% | 66% | 14% | 24% | 53% | 111% |
| All four parts, better start | 52% | 27% | 33% | 73% | 26% | 28% | 51% | 101% |
| Today's firmware, regions | 69% | 9% | 47% | 57% | 1% | 28% | 23% | 40% |
| Today's repeaters, better start, regions | 84% | 11% | 69% | 91% | 4% | 29% | 24% | 44% |
| All four parts, better start, regions | 88% | 12% | 72% | 97% | 3% | 43% | 26% | 40% |
| All four parts, better start, at most 8 hops | 70% | 20% | 53% | 88% | 18% | 41% | 40% | 68% |
| ... at most 5 hops | 74% | 17% | 63% | 93% | 14% | 42% | 33% | 49% |
| ... shorter distance when busy, but always 10 times the range of a link | 82% | 9% | 75% | 97% | 66% | 43% | 26% | 42% |
| **Part 1, better start, automatic limit by hops** | 48% | 6% | 64% | 90% | 66% | 29% | 37% | 74% |
| **All four parts, better start, automatic limit by distance** | 77% | 7% | 76% | 99% | 61% | 38% | 23% | 38% |
| ... the same, on half of the radios | 52% | 12% | 50% | 73% | 43% | 35% | 38% | 72% |
<!-- end -->

- **Limiting the distance matters most.** The four parts alone hardly help group messages in such a network.
- **A better start is next.** It works with companions alone, while all repeaters keep today's firmware. Together with regions, that comes close to the best results here.
- **Hops are a poor measure of distance.** Hubs cover so much ground that more than half of a network of 1,000 repeaters is within 5 hops of anybody. A limit by hops therefore saves less than one by distance. It has one advantage: a repeater can apply it without knowing any positions.
- **The price** is that group messages and adverts from far away reach fewer people, and that fewer requests to repeaters further away are answered. In the denser area with 500 repeaters, 50% of all requests were answered with the limit by distance, and 63% today. Requests may need a longer reach than group messages.
- **It works best if most repeaters have it,** because the others still pass everything on.

## What helps in a denser one

<!-- table: denser -->
| 1,000 repeaters where 125 were before | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| Today's firmware, little traffic | 52% | 51% | 54% | 65% | 17% | 33% | 80% |
| All four parts, better start, no limit | 72% | 66% | 54% | 93% | 100% | 45% | 90% |
| ... limit by a distance that is always the same | 88% | 59% | 67% | 98% | 100% | 50% | 80% |
| **Part 1, better start, automatic limit by hops** | 79% | 33% | 86% | 98% | 100% | 47% | 64% |
| **All four parts, better start, automatic limit by distance** | 98% | 26% | 98% | 100% | 100% | 36% | 35% |
| Today's firmware, four times as much | 30% | 23% | 26% | 33% | 8% | 7% | 92% |
| All four parts, better start, no limit | 55% | 26% | 27% | 77% | 11% | 6% | 93% |
| ... limit by a distance that is always the same | 60% | 23% | 34% | 83% | 22% | 11% | 92% |
| **Part 1, better start, automatic limit by hops** | 48% | 6% | 63% | 96% | 63% | 10% | 83% |
| **All four parts, better start, automatic limit by distance** | 85% | 12% | 84% | 99% | 71% | 17% | 60% |
<!-- end -->

- **A distance that is always the same is not enough.** In the first version of the rule, the limit never went below 10 times the range of a link. That worked in a larger network. In a denser one, more and more repeaters are within that distance.
- **What is measured matters too.** That version counted only the packets that a repeater could read. On a crowded channel, most of the time is taken up by collisions, so it saw less than half of the traffic.
- **Private messages can fill a channel as well.** They need a limit too, although a much higher one.

Other shapes of networks with 1,000 repeaters, with little traffic:

<!-- table: shapes -->
| 1,000 repeaters. Today → better start → and automatic limit | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hubs, 3 neighbours on average | 56% → 73% → 90% | 53% → 65% → 20% | 52% → 59% → 97% | 63% → 91% → 100% | 50% → 90% → 94% | 45% → 79% → 75% | 28% → 33% → 9% |
| Hubs, 10 | 52% → 74% → 94% | 50% → 70% → 22% | 67% → 76% → 99% | 73% → 97% → 100% | 42% → 79% → 100% | 40% → 69% → 44% | 48% → 57% → 16% |
| Evenly spread, 5 | 72% → 92% → 97% | 67% → 85% → 31% | 85% → 85% → 98% | 95% → 100% → 100% | 88% → 100% → 100% | 69% → 94% → 91% | 47% → 52% → 13% |
| Evenly spread, 10 | 69% → 91% → 97% | 66% → 80% → 28% | 78% → 71% → 97% | 94% → 100% → 100% | 82% → 100% → 100% | 67% → 87% → 87% | 65% → 75% → 20% |
<!-- end -->

## The four parts with a better start

On the networks used in the proposal, with 80 or 150 repeaters:

<!-- table: start -->
| Higher is better | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| **With hubs,** today | 67% | 60% | 33% | 51% | 42% | 11% |
| Today's repeaters, better start | 82% | 74% | 34% | 78% | 45% | 11% |
| Part 1: without → with better start | 70% → 86% | 64% → 79% | 36% → 36% | 59% → 87% | 53% → 61% | 11% → 11% |
| Parts 1 and 2: without → with better start | 73% → 86% | 66% → 77% | 35% → 30% | 79% → 95% | 72% → 85% | 15% → 14% |
| Parts 1 to 3: without → with better start | 73% → 87% | 66% → 79% | 33% → 32% | 79% → 95% | 68% → 83% | 15% → 14% |
| All four parts: without → with better start | 72% → 86% | 65% → 79% | 42% → 37% | 86% → 96% | 70% → 85% | 14% → 13% |
| **Dense,** today | 83% | 80% | 63% | 82% | 63% | 6% |
| Today's repeaters, better start | 93% | 91% | 59% | 93% | 63% | 6% |
| Part 1: without → with better start | 85% → 95% | 81% → 93% | 63% → 54% | 91% → 95% | 74% → 78% | 6% → 6% |
| Parts 1 and 2: without → with better start | 88% → 96% | 83% → 94% | 62% → 56% | 96% → 99% | 84% → 93% | 7% → 7% |
| Parts 1 to 3: without → with better start | 88% → 96% | 86% → 93% | 60% → 55% | 96% → 99% | 86% → 94% | 7% → 7% |
| All four parts: without → with better start | 87% → 96% | 84% → 92% | 62% → 54% | 98% → 100% | 86% → 91% | 7% → 6% |
| **Sparse,** today | 82% | 76% | 40% | 77% | 54% | 22% |
| Today's repeaters, better start | 89% | 82% | 33% | 86% | 56% | 21% |
| Part 1: without → with better start | 84% → 92% | 78% → 84% | 47% → 36% | 83% → 93% | 61% → 65% | 22% → 22% |
| Parts 1 and 2: without → with better start | 85% → 92% | 79% → 86% | 42% → 41% | 92% → 98% | 81% → 88% | 23% → 23% |
| Parts 1 to 3: without → with better start | 85% → 92% | 80% → 85% | 38% → 40% | 93% → 98% | 81% → 88% | 24% → 23% |
| All four parts: without → with better start | 86% → 92% | 79% → 85% | 50% → 51% | 96% → 99% | 81% → 87% | 23% → 23% |
<!-- end -->

A better start gives today's repeaters a large part of what the proposal promises. The four parts still add to it, above all for private messages and requests. For group messages in these networks, parts 2 to 4 add little to part 1 with a better start.

The share confirmed within 30 seconds doesn't rise, and in dense networks it falls. Two reasons: more people have a known route, and with today's firmware messages on a route take longer than floods. And more floods get out, so the channel is fuller (71% instead of 64% in dense networks with all four parts). A better start should therefore come together with a limit on distance.

## Neighbour lists with a limit

A neighbour list has room for 24 repeaters. The simulator had applied this limit to the size of the packet, but let repeaters use the whole list. With the limit applied:

<!-- table: lists -->
| Parts 1 and 2. What a list holds | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Airtime against today |
|---|---:|---:|---:|---:|---:|---:|---:|
| **25 neighbours on average,** today | 79% | 75% | 62% | 82% | 62% | 5% | 100% |
| no limit (earlier results) | 87% | 83% | 58% | 97% | 90% | 7% | 80% |
| the 24 strongest (the firmware) | 84% | 80% | 59% | 95% | 83% | 6% | 92% |
| up to 48, in two packets | 87% | 82% | 52% | 97% | 89% | 7% | 88% |
| 24, the most dependent first, and the total | 84% | 82% | 52% | 96% | 86% | 6% | 94% |
| **40 neighbours,** today | 78% | 70% | 65% | 84% | 60% | 4% | 100% |
| no limit (earlier results) | 89% | 85% | 67% | 98% | 90% | 6% | 66% |
| the 24 strongest (the firmware) | 81% | 76% | 57% | 93% | 74% | 4% | 94% |
| up to 48, in two packets | 86% | 84% | 59% | 97% | 85% | 5% | 76% |
| 24, the most dependent first, and the total | 80% | 76% | 45% | 93% | 76% | 4% | 94% |
| **With hubs, 10 neighbours,** today | 64% | 58% | 38% | 58% | 47% | 6% | 100% |
| no limit (earlier results) | 71% | 66% | 35% | 85% | 77% | 10% | 72% |
| the 24 strongest (the firmware) | 73% | 66% | 35% | 82% | 76% | 10% | 74% |
| up to 48, in two packets | 72% | 65% | 35% | 82% | 75% | 10% | 75% |
| 24, the most dependent first, and the total | 70% | 64% | 32% | 80% | 74% | 9% | 77% |
<!-- end -->

**The earlier results for dense networks were too good.** With 25 neighbours or more, parts 1 and 2 save much less airtime than draft 11 of the proposal said, because a repeater that is missing from a list has to be treated as one that may not have heard a packet. Where most repeaters have fewer than 24 neighbours, little changes. Since draft 12, all dense networks are simulated with the limit.

Sending longer lists in two packets gets back a part of it. Listing the most dependent neighbours first, or stating the total number of neighbours, does not help.

## Others who have found the same

- MeshCore's phone app shows how many repeaters were heard passing on a channel message, and has a button to send it again if there were none.
- Several forks send a flood again if nobody is heard passing it on, among them [OffbandMesh](https://github.com/OffbandMesh/meshcore-firmware/issues/2247), [EmberMesh](https://github.com/embermesh-rs/embermesh/pull/9) and [Spectra-Cascadia](https://github.com/jade-on-mesh/spectra-cascadia). The last one does so only near the sender. OffbandMesh reports measurements on real radios, where 7 of 9 relayed floods were lost if other traffic had been heard during the wait before sending, and 5 of 25 if not.
- MeshCore issue [#3278](https://github.com/meshcore-dev/MeshCore/issues/3278) proposes to limit the airtime of floods and to drop those with many hops first. Pull request [#1938](https://github.com/meshcore-dev/MeshCore/pull/1938) lowers the hop limits of group messages and adverts while a repeater is busy. It has been open since March 2026. [#4054](https://github.com/meshcore-dev/MeshCore/issues/4054) proposes floods with a radius.

## Limits of these results

- They come from a simulator. None of this was tried on radios.
- In real networks, an average flood was seen passing 23 to 54 different repeaters, against several hundred here. Observers don't see every relay, but part of the difference is probably real, because of regions, hop limits, and areas with weak links between them. So this is a bad case, not an average network.
- Real regions have fixed borders. A circle around each sender is better than what they can do.
- All repeaters are assumed to know their position, and the distance that has 50 others in it. In practice, adverts from the outer ones would not always arrive, because adverts are limited too. A repeater would then have to estimate the distance from the closer ones.
- The values in the table of the automatic limit were chosen from a few trials on other random networks. They are not tuned.
