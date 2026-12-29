# Large networks

Until draft 11 of the proposal, the simulated networks had 80 to 300 repeaters. Real networks have more than 1,000. This page describes simulations with 125 to 1,000 repeaters, made on 28 December 2026. They ask how far floods travel, what they cost, and how a network can grow without filling its channel.

The result is an [automatic limit for floods](#the-automatic-limit) and a [better start](#floods-dont-fade-with-distance) for them. Section 10 of the proposal describes both. Both are in the [prototype firmware](#in-the-firmware), but they have not been tried on radios.

## What was simulated

- **The network.** A few hubs with many neighbours, and many repeaters with few, as in the other simulations. All repeaters are connected, and nobody limits floods unless a table says so.
- **Two kinds of growth.** *Larger:* the network covers a larger area, with the same number of repeaters for each square kilometre. *Denser:* the area stays the same, and more and more repeaters and people move into it.
- **The traffic.** Each person sends the same amount, whatever the size of the network. "Little traffic" is one group message every two hours from each person, plus private messages, requests and adverts in the proportions seen in real networks. "Four times as much" is four times all of that.
- **Nearby** means within the distance that has about 50 repeaters in it. 80% of the pairs who write to each other are nearby, and 90% of the requests go to a repeater at most three hops away. These two figures are assumptions.
- **Better start.** Whoever starts a flood listens for a repeater passing it on. If none is heard, the same packet is sent again after about 5 seconds, or up to 10 on a busy channel, at most twice. Repeaters that receive the flood straight from its sender do the same, at most once. Since it is the same packet, repeaters that already have it ignore it, and nobody sees the message twice.
- **Regions** means that no flood goes further than 15 times the usual range of a link from the first repeater, as if every sender used a region of the right size. MeshCore already has regions.

## The automatic limit

Every repeater measures for how much of the last minute the channel was in use, by listening five times a second. The more it is in use, the fewer repeaters a flood may have crossed if this one is to pass it on. For group messages, the number is **1.8 divided by the channel use**:

| Channel in use | Group messages | Requests and logins | Private messages, receipts, returned routes | Adverts of repeaters |
|---|---:|---:|---:|---:|
| 10% | 18 repeaters | 36 | 54 | 4 |
| 20% | 9 | 18 | 27 | 2 |
| 30% | 6 | 12 | 18 | 1 |
| 60% | 3 | 6 | 9 | 0 |
| 90% | 2 | 4 | 6 | 0 |

- **A flood to one person finds a route,** and the messages after it can use that route. If it is dropped, it is sent again. A group message is flooded every time. That is why floods to one person may travel further.
- **Packets on a known route** are not floods, and are not limited.
- **The repeaters that hear the sender** always pass a flood on, unless all of their neighbours already have it. So "0" in the table means that only they do.
- **In a quiet network, nothing changes.** No flood gets as far as the limit.
- **Nothing new is needed in any packet.** The path says how many repeaters a flood has crossed, and the type of a packet is not encrypted.
- **Adverts of people** are treated like group messages. They are sent by hand, so there are few. The simulation has none.

The limit is similar to pull request [#1938](https://github.com/meshcore-dev/MeshCore/pull/1938), which lowers the hop limits of group messages and adverts while a repeater is busy.

### In the firmware

| Setting | Default | Meaning |
|---|---|---|
| `flood.auto` | `on` | The limit. `get` also shows the use of the channel, the present limit, and how many floods were not passed on |
| `flood.busy` | `60` | The use of the channel, in percent, at which a group message may have crossed 3 repeaters |
| `flood.resend` | `on` | The better start, for all kinds of nodes. `get` also shows how often a flood was sent again |

**Measuring the use of the channel is the part that needs a test on real radios.** In the simulation, every repeater notices every transmission that is strong enough to be read. A real radio can only ask its receiver:

- What it recognises as LoRa counts, even if the packet can't be read in the end, and so do its own transmissions.
- Signals 12 dB above the noise that it doesn't recognise are packets on top of each other, or not LoRa at all. They count at most as much as those it does recognise. So something that transmits all the time on the same frequency can double the number, but not stop floods altogether.
- Weak packets that destroy each other are not noticed. Then the number is too low, and floods go further than they should, as they do today.
- A repeater that sleeps between packets (`powersaving on`) counts only those that it could read. That is too low as well.
- A radio that takes noise for packets would measure too much. This has to be checked: on a quiet channel, `get flood.auto` should show a use close to 0%.

**The better start** follows the simulated rule: after 1 second plus 6 to 9 times the airtime of the packet, stretched by up to 2.6 on a busy channel. The repeated packet waits behind private messages. Where there is no repeater at all, every flood is sent three times. That costs little airtime, as nobody passes it on, but some battery.

**Tests on a PC** with the real packet code, with old and new nodes together: a group message or private message whose first packet is lost still arrives, nobody shows it twice, the repetition stops as soon as a repeater is heard, and in a row of 12 repeaters each kind of flood gets as far as the table says, at five levels of traffic.

## How strict should the limit be?

Low channel use is not a goal. Airtime that nobody uses is wasted. A limit is only worth it while more traffic would cause more losses than it prevents. So the rules were compared by **what gets lost**:

- **Group messages.** Half of the value of a message is in the people nearby, and half in all others.
- **Private messages.** One that is never confirmed counts in full, and one that takes longer than 30 seconds as a third.
- **Requests** without an answer count as a third of a private message.

How many lost group messages is one lost private message worth? That is an opinion. The comparison was made with 3, 10 and 30, for the traffic of an average person in the simulations. A group message counts as lost if it reaches nobody, and partly if it reaches some.

![Losses with different limits](figures/frontier.png)

45 rules were tried on 26 networks of 8 kinds, from quiet to very busy. The best ones were then compared on 26 new networks of the same kinds, so that the choice isn't just luck. These are the results of the second comparison. All rules include all four parts and a better start, unless the name says otherwise:

<!-- table: frontier -->
| Limit | Private messages confirmed | ... in 30 s | Requests answered | Group messages reach people nearby | ... everybody | Channel in use | ... at the busiest tenth | Losses if a private message counts 3 | 10 | 30 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Today's firmware | 56% | 46% | 51% | 64% | 63% | 37% | 58% | 0.40 | 0.91 | 2.36 |
| No limit | 92% | 61% | 77% | 81% | 78% | 44% | 69% | 0.19 | 0.41 | 1.02 |
| **The proposed limit** | 98% | 80% | 85% | 84% | 60% | 32% | 57% | 0.19 | 0.31 | 0.65 |
| ... requests like group messages | 98% | 80% | 81% | 87% | 66% | 31% | 56% | 0.18 | 0.32 | 0.72 |
| ... private messages like requests | 97% | 80% | 84% | 85% | 62% | 32% | 57% | 0.19 | 0.32 | 0.70 |
| ... requests like private messages | 97% | 77% | 85% | 82% | 57% | 34% | 59% | 0.21 | 0.34 | 0.71 |
| Draft 12, by hops | 100% | 85% | 78% | 84% | 57% | 28% | 51% | 0.21 | 0.35 | 0.76 |
| Draft 12, by distance | 99% | 85% | 63% | 92% | 45% | 18% | 38% | 0.25 | 0.48 | 1.12 |
| The best limit by distance | 98% | 76% | 81% | 89% | 72% | 27% | 53% | 0.16 | 0.31 | 0.74 |
| Part 1 only, no limit | 86% | 59% | 71% | 80% | 76% | 46% | 69% | 0.23 | 0.50 | 1.28 |
| **Part 1 only, the proposed limit** | 93% | 75% | 78% | 82% | 58% | 34% | 55% | 0.23 | 0.41 | 0.93 |
| The proposed limit, half of all radios updated | 82% | 64% | 70% | 75% | 66% | 36% | 59% | 0.27 | 0.55 | 1.36 |
<!-- end -->

- **No limit at all** loses fewer group messages, but about five times as many private messages.
- **The limits of draft 12 were too strict.** They kept the channel emptier than necessary, and lost group messages and requests for a small gain in private messages.
- **The proposed limit** has the lowest losses of all limits by hops if a private message counts 10 or 30 times as much as a group message, or nearly so. The optimum is flat: rules that are somewhat stricter or looser are nearly as good. If it counts only 3 times as much, having no limit is just as good.
- **How much channel use is right?** With the proposed limit, the busiest tenth of the repeaters hear the channel in use for a bit more than half of the time, on average over these networks. Beyond that, collisions cost more than the additional floods are worth.

In networks that are larger and busier still, with 1,000 repeaters:

<!-- table: frontier_large -->
| Limit | Private messages confirmed | ... in 30 s | Requests answered | Group messages reach people nearby | ... everybody | Channel in use | ... at the busiest tenth | Losses if a private message counts 3 | 10 | 30 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Today's firmware | 38% | 26% | 23% | 39% | 32% | 59% | 86% | 0.64 | 1.39 | 3.53 |
| No limit | 77% | 33% | 36% | 62% | 42% | 62% | 92% | 0.47 | 1.01 | 2.54 |
| **The proposed limit** | 93% | 66% | 57% | 69% | 18% | 49% | 80% | 0.41 | 0.72 | 1.60 |
| ... requests like group messages | 97% | 73% | 44% | 75% | 21% | 46% | 77% | 0.41 | 0.76 | 1.77 |
| ... private messages like requests | 93% | 69% | 53% | 72% | 19% | 47% | 78% | 0.41 | 0.74 | 1.68 |
| ... requests like private messages | 90% | 59% | 57% | 65% | 14% | 51% | 82% | 0.45 | 0.78 | 1.73 |
| Draft 12, by hops | 97% | 71% | 37% | 63% | 14% | 46% | 75% | 0.48 | 0.87 | 1.98 |
| Draft 12, by distance | 99% | 78% | 38% | 86% | 13% | 30% | 58% | 0.41 | 0.77 | 1.81 |
| The best limit by distance | 96% | 70% | 56% | 73% | 29% | 44% | 76% | 0.37 | 0.67 | 1.53 |
| Part 1 only, no limit | 65% | 37% | 32% | 58% | 41% | 64% | 92% | 0.51 | 1.10 | 2.79 |
| **Part 1 only, the proposed limit** | 89% | 70% | 50% | 67% | 17% | 50% | 79% | 0.44 | 0.80 | 1.82 |
| The proposed limit, half of all radios updated | 72% | 52% | 42% | 56% | 26% | 53% | 82% | 0.50 | 0.99 | 2.38 |
<!-- end -->

The programs are in [`simulator/frontier.py`](../simulator/frontier.py), and all results in [`frontier.csv`](../simulator/results/frontier.csv).

## Hops or distance?

Draft 12 proposed to limit floods by distance as soon as version 2 is in use. The distance was counted in repeaters: a flood went no further than the nearest 50 of them. That needed 5 more bytes in every flood, with a position.

That comparison was not fair. The limit by distance had been tested together with all four parts, and the one by hops only with part 1. Under equal conditions, and with the best rule of each kind:

- **Distance loses fewer group messages** (19% instead of 28%), because hops are a poor measure of how far away something is. Where hubs cover much ground, more than half of a network of 1,000 repeaters is within 5 hops.
- **Hops lose fewer private messages and requests** (11% instead of 14%).
- **So it depends on the opinion.** Distance is better if a lost private message counts as 3 group messages, both are equal at 10, and hops are better at 30.
- **In networks with 1,000 repeaters in a larger area, distance is clearly better** ([results](#what-helps-in-a-larger-network)). With little traffic, group messages reached 65% of all people instead of 33%, and as many private messages were confirmed. Only fewer requests were answered (74% instead of 85%).

The proposal uses hops as the first step. Both are far better than today, and a limit by hops works in every packet of today, with nothing to agree on. In the simulation, every repeater knew all positions, and how many others are around it, which it would not in practice.

**Distance can be added later without a new field in the packet.** The path starts with the ID of the first repeater, and the advert of that repeater contains its position. A repeater that knows this position could use the distance, and otherwise the hops. With IDs of 1 byte, several repeaters often have the same one, so this needs longer IDs. It has not been simulated.

## A network that grows gets worse for everybody

**A larger area.** Both "part 1" and "all parts" include a better start and the automatic limit.

<!-- table: growth -->
| Repeaters. Today → part 1 → all parts | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Little traffic,** 125 | 88% → 94% → 97% | 87% → 93% → 96% | 64% → 95% → 98% | 71% → 99% → 100% | 79% → 100% → 100% | 65% → 92% → 98% | 6% → 9% → 7% |
| 250 | 81% → 92% → 94% | 80% → 83% → 89% | 54% → 93% → 91% | 61% → 99% → 99% | 63% → 95% → 100% | 61% → 88% → 95% | 13% → 15% → 14% |
| 500 | 71% → 86% → 88% | 70% → 64% → 69% | 60% → 90% → 94% | 63% → 97% → 100% | 53% → 100% → 100% | 52% → 90% → 92% | 22% → 23% → 21% |
| 1000 | 56% → 77% → 79% | 53% → 32% → 33% | 52% → 86% → 90% | 59% → 95% → 99% | 50% → 58% → 90% | 47% → 79% → 85% | 34% → 29% → 27% |
| **Four times as much,** 125 | 75% → 86% → 90% | 75% → 80% → 85% | 61% → 79% → 85% | 67% → 96% → 99% | 58% → 92% → 100% | 58% → 88% → 95% | 21% → 24% → 21% |
| 250 | 58% → 75% → 76% | 56% → 50% → 50% | 48% → 75% → 72% | 56% → 95% → 99% | 39% → 75% → 91% | 47% → 74% → 83% | 35% → 33% → 32% |
| 500 | 44% → 62% → 63% | 39% → 22% → 21% | 36% → 61% → 64% | 45% → 89% → 95% | 25% → 53% → 73% | 31% → 60% → 66% | 44% → 38% → 36% |
| 1000 | 35% → 57% → 57% | 24% → 9% → 8% | 32% → 62% → 53% | 38% → 87% → 90% | 11% → 26% → 31% | 16% → 49% → 54% | 48% → 39% → 37% |
<!-- end -->

**The same area, denser:**

<!-- table: growth_denser -->
| Repeaters. Today → part 1 → all parts | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Little traffic,** 125 | 87% → 94% → 97% | 87% → 92% → 96% | 62% → 94% → 100% | 66% → 97% → 100% | 67% → 100% → 100% | 59% → 90% → 98% | 6% → 9% → 7% |
| 250 | 84% → 92% → 95% | 83% → 84% → 91% | 63% → 81% → 96% | 76% → 95% → 100% | 100% → 100% → 100% | 66% → 94% → 97% | 19% → 24% → 20% |
| 500 | 68% → 89% → 93% | 68% → 73% → 70% | 79% → 90% → 89% | 79% → 100% → 100% | 43% → 100% → 100% | 63% → 78% → 93% | 47% → 43% → 43% |
| 1000 | 52% → 86% → 89% | 51% → 39% → 40% | 54% → 91% → 94% | 65% → 100% → 100% | 17% → 67% → 100% | 33% → 66% → 75% | 80% → 67% → 67% |
| **Four times as much,** 125 | 74% → 83% → 88% | 73% → 77% → 82% | 60% → 89% → 91% | 64% → 98% → 100% | 62% → 100% → 100% | 65% → 89% → 98% | 22% → 25% → 22% |
| 250 | 59% → 74% → 77% | 57% → 49% → 50% | 62% → 80% → 80% | 68% → 96% → 99% | 38% → 100% → 100% | 45% → 73% → 84% | 47% → 47% → 46% |
| 500 | 39% → 69% → 70% | 34% → 24% → 22% | 41% → 75% → 68% | 49% → 95% → 97% | 30% → 60% → 70% | 22% → 48% → 53% | 77% → 66% → 66% |
| 1000 | 30% → 66% → 66% | 23% → 11% → 10% | 26% → 72% → 74% | 33% → 96% → 99% | 8% → 44% → 43% | 7% → 23% → 26% | 92% → 81% → 81% |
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
| **Part 1, better start, automatic limit** | 77% | 32% | 86% | 95% | 58% | 79% | 29% | 88% |
| **All four parts, better start, automatic limit** | 79% | 33% | 90% | 99% | 90% | 85% | 27% | 70% |
| ... the same, on half of the radios | 70% | 47% | 72% | 88% | 67% | 68% | 30% | 85% |
| All four parts, better start, best limit by distance | 91% | 65% | 88% | 100% | 100% | 74% | 22% | 56% |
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
| **Part 1, better start, automatic limit** | 57% | 9% | 62% | 87% | 26% | 49% | 39% | 83% |
| **All four parts, better start, automatic limit** | 57% | 8% | 53% | 90% | 31% | 54% | 37% | 73% |
| ... the same, on half of the radios | 49% | 12% | 48% | 71% | 21% | 42% | 40% | 82% |
| All four parts, better start, best limit by distance | 65% | 12% | 60% | 94% | 50% | 59% | 36% | 66% |
<!-- end -->

- **A better start** helps group messages most. It works with companions alone, while all repeaters keep today's firmware.
- **A limit** protects private messages, and the group messages of the people nearby.
- **Regions** do that too, and they exist today. But people in different regions can't find each other with a flood.
- **The price** is that group messages and adverts from far away reach fewer people while the channel is busy.
- **It works best if most repeaters have it,** because the others still pass everything on.
- **Distance is a better measure than hops in such a network.** See [above](#hops-or-distance).

## What helps in a denser one

<!-- table: denser -->
| 1,000 repeaters where 125 were before | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| Today's firmware, little traffic | 52% | 51% | 54% | 65% | 17% | 33% | 80% |
| All four parts, better start, no limit | 72% | 66% | 54% | 93% | 100% | 45% | 90% |
| **Part 1, better start, automatic limit** | 86% | 39% | 91% | 100% | 67% | 66% | 67% |
| **All four parts, better start, automatic limit** | 89% | 40% | 94% | 100% | 100% | 75% | 67% |
| All four parts, better start, best limit by distance | 94% | 49% | 100% | 100% | 100% | 55% | 52% |
| Today's firmware, four times as much | 30% | 23% | 26% | 33% | 8% | 7% | 92% |
| All four parts, better start, no limit | 55% | 26% | 27% | 77% | 11% | 6% | 93% |
| **Part 1, better start, automatic limit** | 66% | 11% | 72% | 96% | 44% | 23% | 81% |
| **All four parts, better start, automatic limit** | 66% | 10% | 74% | 99% | 43% | 26% | 81% |
| All four parts, better start, best limit by distance | 63% | 9% | 71% | 99% | 42% | 31% | 74% |
<!-- end -->

Other shapes of networks with 1,000 repeaters, with little traffic:

<!-- table: shapes -->
| 1,000 repeaters. Today → better start → and automatic limit | Group messages reach people nearby | ... everybody | Private messages nearby: confirmed in 30 s | ... confirmed | Private messages far away: confirmed | Requests answered | Channel in use |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hubs, 3 neighbours on average | 56% → 73% → 75% | 53% → 65% → 28% | 52% → 59% → 93% | 63% → 91% → 100% | 50% → 90% → 88% | 45% → 79% → 86% | 28% → 33% → 22% |
| Hubs, 10 | 52% → 74% → 83% | 50% → 70% → 34% | 67% → 76% → 94% | 73% → 97% → 100% | 42% → 79% → 88% | 40% → 69% → 76% | 48% → 57% → 39% |
| Evenly spread, 5 | 72% → 92% → 90% | 67% → 85% → 32% | 85% → 85% → 95% | 95% → 100% → 100% | 88% → 100% → 100% | 69% → 94% → 97% | 47% → 52% → 29% |
| Evenly spread, 10 | 69% → 91% → 94% | 66% → 80% → 35% | 78% → 71% → 99% | 94% → 100% → 100% | 82% → 100% → 91% | 67% → 87% → 97% | 65% → 75% → 44% |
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
- MeshCore issue [#3278](https://github.com/meshcore-dev/MeshCore/issues/3278) proposes to limit the airtime of floods and to drop those with many hops first. Pull request [#1938](https://github.com/meshcore-dev/MeshCore/pull/1938) comes close to the limit proposed here. It has been open since March 2026. [#4054](https://github.com/meshcore-dev/MeshCore/issues/4054) proposes floods with a radius.

## Limits of these results

- They come from a simulator. None of this was tried on radios.
- In real networks, an average flood was seen passing 23 to 54 different repeaters, against several hundred here. Observers don't see every relay, but part of the difference is probably real, because of regions, hop limits, and areas with weak links between them. So this is a bad case, not an average network.
- Real regions have fixed borders. A circle around each sender is better than what they can do.
- The limit was chosen with this simulator, for this mix of traffic. Real networks may have another optimum. That is why it can be set.
