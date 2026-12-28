# Large networks

Until draft 11 of the proposal, the simulated networks had 80 to 300 repeaters. Real networks have more than 1,000. This page describes simulations with 125 to 1,000 repeaters, made on 28 December 2026. They ask how far floods travel, what they cost, and what helps.

Nothing on this page is in the proposal or in the prototype firmware yet, except for "all four parts".

## What was simulated

- **The network.** A few hubs with many neighbours, and many repeaters with few, as in the other simulations. Larger networks cover a larger area, with the same number of repeaters for each square kilometre. All repeaters are connected, and nobody limits floods unless a table says so.
- **The traffic.** Each person sends the same amount, whatever the size of the network. "Little traffic" is one group message every two hours from each person, plus private messages, requests and adverts in the proportions seen in real networks. "Four times as much" is four times all of that.
- **Nearby** means within 10 times the usual range of a link. About 50 repeaters are that close. 80% of the pairs who write to each other are nearby, and 90% of the requests go to a repeater at most three hops away. These two figures are assumptions.
- **Better start.** Whoever starts a flood listens for a repeater passing it on. If none is heard, the same packet is sent again after about 5 seconds, or up to 10 on a busy channel, at most twice. Repeaters that receive the flood straight from its sender do the same, at most once. Since it is the same packet, repeaters that already have it ignore it, and nobody sees the message twice.
- **Regions** means that no flood goes further than 15 times the usual range of a link from the first repeater, as if every sender used a region of the right size. MeshCore already has regions.
- **Shorter distance when busy.** A repeater measures how much of the last minute the channel was in use. From 5% on, it stops passing on floods that come from very far away. The busier the channel, the shorter that distance, down to "nearby" at 20%. Repeaters' adverts are dropped first, then group messages and requests. Private messages, their receipts and returned routes are never dropped. In addition, private messages and requests look for the other end nearby first, then three times as far, then everywhere. **Fewer hops when busy** is the same rule with the number of hops, from no limit down to 5. For group messages, requests and adverts, that needs nothing new in the packet. Private messages and requests still look nearby first by distance. A distance needs the position of the first repeater in the packet, which MeshCore issue [#4054](https://github.com/meshcore-dev/MeshCore/issues/4054) proposes in a form that old repeaters pass on.

## A network that grows gets worse for everybody

"Proposed" stands for all four parts with a better start, and a shorter distance when the channel is busy.

<!-- table: growth -->
| Repeaters. Today → proposed | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Little traffic,** 125 | 88% → 97% | 87% → 95% | 64% → 99% | 71% → 100% | 79% → 100% | 65% → 95% | 6% → 6% |
| 250 | 81% → 97% | 80% → 84% | 54% → 92% | 61% → 100% | 63% → 95% | 61% → 90% | 13% → 11% |
| 500 | 71% → 95% | 70% → 61% | 60% → 98% | 63% → 99% | 53% → 100% | 52% → 80% | 22% → 13% |
| 1000 | 56% → 95% | 53% → 32% | 52% → 98% | 59% → 100% | 50% → 97% | 47% → 67% | 34% → 14% |
| **Four times as much,** 125 | 75% → 94% | 75% → 77% | 61% → 90% | 67% → 100% | 58% → 96% | 58% → 88% | 21% → 17% |
| 250 | 58% → 92% | 56% → 43% | 48% → 83% | 56% → 100% | 39% → 86% | 47% → 69% | 35% → 21% |
| 500 | 44% → 88% | 39% → 21% | 36% → 82% | 45% → 99% | 25% → 79% | 31% → 52% | 44% → 23% |
| 1000 | 35% → 82% | 24% → 9% | 32% → 75% | 38% → 97% | 11% → 66% | 16% → 43% | 48% → 26% |
<!-- end -->

With today's firmware, eight times as many repeaters mean more than five times as much traffic on the channel around each of them, although nobody sends more. Most of it comes from far away. None of the four parts of the proposal changes that.

In real networks, the busiest repeaters that have published figures receive packets [23 to 24% of the time](https://meshcore.co.uk/blog/damaged-packets.html). In these simulations, that is reached by 500 repeaters with little traffic, or by 125 with four times as much.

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

## What helps with 1,000 repeaters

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
| ... fewer hops when busy | 90% | 64% | 91% | 99% | 97% | 72% | 21% | 50% |
| **... shorter distance when busy** | 95% | 32% | 98% | 100% | 97% | 67% | 14% | 34% |
| ... the same, on half of the radios | 76% | 45% | 71% | 79% | 94% | 67% | 27% | 71% |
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
| ... fewer hops when busy | 72% | 19% | 59% | 94% | 59% | 46% | 34% | 56% |
| **... shorter distance when busy** | 82% | 9% | 75% | 97% | 66% | 43% | 26% | 42% |
| ... the same, on half of the radios | 56% | 12% | 49% | 71% | 49% | 31% | 40% | 75% |
<!-- end -->

- **Limiting the distance matters most.** The four parts alone hardly help group messages in such a network.
- **A better start is next.** It works with companions alone, while all repeaters keep today's firmware. Together with regions, that comes close to the best results here.
- **Hops are a poor measure of distance.** Hubs cover so much ground that more than half of a network of 1,000 repeaters is within 5 hops of anybody. A limit of 5 hops therefore saves less than a distance does. It has one advantage: a repeater can apply it without knowing any positions.
- **The price** is that group messages and adverts from far away reach fewer people when the channel is busy. In a network of 250 repeaters with four times the traffic, for example, group messages reach fewer people in the whole network than today, while they reach many more of those nearby.

The same with other shapes of networks, with little traffic:

<!-- table: shapes -->
| 1,000 repeaters. Today → better start → and shorter distance when busy | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hubs, 3 neighbours on average | 56% → 73% → 92% | 53% → 65% → 31% | 52% → 59% → 95% | 63% → 91% → 100% | 50% → 90% → 93% | 45% → 79% → 76% | 28% → 33% → 12% |
| Hubs, 10 | 52% → 74% → 97% | 50% → 70% → 31% | 67% → 76% → 97% | 73% → 97% → 100% | 42% → 79% → 100% | 40% → 69% → 48% | 48% → 57% → 20% |
| Evenly spread, 5 | 72% → 92% → 98% | 67% → 85% → 47% | 85% → 85% → 100% | 95% → 100% → 100% | 88% → 100% → 100% | 69% → 94% → 92% | 47% → 52% → 18% |
| Evenly spread, 10 | 69% → 91% → 99% | 66% → 80% → 38% | 78% → 71% → 96% | 94% → 100% → 100% | 82% → 100% → 100% | 67% → 87% → 92% | 65% → 75% → 29% |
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
| Parts 1 and 2: without → with better start | 92% → 97% | 89% → 95% | 61% → 54% | 99% → 100% | 93% → 96% | 9% → 8% |
| Parts 1 to 3: without → with better start | 91% → 97% | 88% → 95% | 60% → 59% | 98% → 100% | 92% → 96% | 9% → 8% |
| All four parts: without → with better start | 91% → 97% | 88% → 94% | 61% → 56% | 98% → 100% | 92% → 95% | 9% → 8% |
| **Sparse,** today | 82% | 76% | 40% | 77% | 54% | 22% |
| Today's repeaters, better start | 89% | 82% | 33% | 86% | 56% | 21% |
| Part 1: without → with better start | 84% → 92% | 78% → 84% | 47% → 36% | 83% → 93% | 61% → 65% | 22% → 22% |
| Parts 1 and 2: without → with better start | 85% → 92% | 79% → 86% | 42% → 41% | 92% → 98% | 81% → 88% | 23% → 23% |
| Parts 1 to 3: without → with better start | 85% → 92% | 80% → 85% | 38% → 40% | 93% → 98% | 81% → 88% | 24% → 23% |
| All four parts: without → with better start | 86% → 92% | 79% → 85% | 50% → 51% | 96% → 99% | 81% → 87% | 23% → 23% |
<!-- end -->

A better start gives today's repeaters a large part of what the proposal promises. The four parts still add to it, above all for private messages and requests. For group messages in these networks, parts 2 to 4 add little to part 1 with a better start.

The share confirmed within 30 seconds doesn't rise, and in dense networks it falls. Two reasons: more people have a known route, and with today's firmware messages on a route take longer than floods. And more floods get out, so the channel is fuller (66% instead of 60% in dense networks with all four parts). A better start should therefore come together with a limit on distance.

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

**The earlier results for dense networks were too good.** With 25 neighbours or more, parts 1 and 2 save much less airtime than the proposal says, because a repeater that is missing from a list has to be treated as one that may not have heard a packet. Where most repeaters have fewer than 24 neighbours, little changes.

Sending longer lists in two packets gets back a part of it. Listing the most dependent neighbours first, or stating the total number of neighbours, does not help.

## Others who have found the same

- MeshCore's phone app shows how many repeaters were heard passing on a channel message, and has a button to send it again if there were none.
- Several forks send a flood again if nobody is heard passing it on, among them [OffbandMesh](https://github.com/OffbandMesh/meshcore-firmware/issues/2247), [EmberMesh](https://github.com/embermesh-rs/embermesh/pull/9) and [Spectra-Cascadia](https://github.com/jade-on-mesh/spectra-cascadia). The last one does so only near the sender. OffbandMesh reports measurements on real radios, where 7 of 9 relayed floods were lost if other traffic had been heard during the wait before sending, and 5 of 25 if not.
- MeshCore issue [#3278](https://github.com/meshcore-dev/MeshCore/issues/3278) proposes to limit the airtime of floods and to drop those with many hops first. [#4054](https://github.com/meshcore-dev/MeshCore/issues/4054) proposes floods with a radius.

## Limits of these results

- They come from a simulator. None of this was tried on radios.
- In real networks, an average flood was seen passing 23 to 54 different repeaters, against several hundred here. Observers don't see every relay, but part of the difference is probably real, because of regions, hop limits, and areas with weak links between them. So this is a bad case, not an average network.
- Real regions have fixed borders. A circle around each sender is better than what they can do.
- All repeaters are assumed to know their position.
- The distances and the shares of channel use for the last rule were chosen from a few trials on other random networks. They are not tuned.
