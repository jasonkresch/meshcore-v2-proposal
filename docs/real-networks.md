# Networks shaped like real ones

**This page corrects the rest of the proposal.** Up to 26 December 2026, every result came from networks in which all repeaters have about the same number of neighbours. Real networks don't look like that. On networks that do look real, the first design of stage 1, which is also in the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype), makes some things **worse than today's firmware**. A revised design fixes that in the model. It isn't in the firmware yet.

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

Two things follow. A few hubs hold these networks together, and most repeaters have few links. And chat is less than half of the traffic. The model still leaves out the rest.

## What that does to stage 1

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

## The revised design

- **Leave out a relay only if every neighbour has probably heard the packet.** The neighbour maps say whom each neighbour hears, and how well. From the copies it has heard, the repeater works out the chance that a neighbour has missed the packet. If that is more than 5% for each link the neighbour has (at most 50%), it relays. A neighbour with one link can't be left to chance; one with ten will hear it from somebody else. A neighbour with older firmware sends no map, but always relays what it hears. As long as that hasn't been heard, it counts as not covered.
- **Hubs first.** The wait grows only with the number of neighbours that have *more* links than the repeater itself. Hubs go early, and the small ones around them find out that they can stay silent.
- **People count too.** The [rule for people who hear only one repeater](stage-1.md#people-who-hear-only-one-repeater) stays. It should also apply to those who hear others only now and then.
- **A shorter timer for floods,** 2 s + 25 packet lengths instead of 45.
- **Channel sensing on.**

## Where it is still worse than today

- **During the changeover, quick confirmations drop.** With a quarter or half of the nodes upgraded, 39% and 40% of messages are confirmed within 30 seconds on a hub network, against 44% today. Fewer are lost altogether (37% and 32%, against 40%).
- **Group messages take longer,** by about 1 to 4 seconds on average.
- **Dense, even networks gain less** than with the first design.

## Other cases that need care

Found by going through the firmware and the design, not by simulation unless it says so.

| Case | What happens | State |
|---|---|---|
| A repeater that passes packets on over a [bridge](https://github.com/meshcore-dev/MeshCore/tree/main/src/helpers/bridges) | By default it bridges what it *sends*. If it leaves out a relay, the other side gets nothing | Bug in the prototype. A bridge must never leave out a relay |
| Slow radio settings | Group relays are dropped after 6 seconds, whatever the setting. A long packet can take that long by itself | Bug in the prototype. The limit must grow with the airtime |
| Quiet copies and neighbour maps | A neighbour takes a quiet copy for a weak link | Bug in the prototype. Such copies must not be measured |
| Radios that hear but aren't heard, and never send anything | A repeater can't know that they depend on it | Open. Quiet copies help only nearby |
| Privacy of silent radios | The notice "I hear only you" shows twice a day that somebody is there, and the first 2 bytes of the key | The ID should be random. An option to turn it off is needed |
| Privacy of conversations | Version 2 shows 2 bytes of each key instead of 1, and a counter. That makes it easier to see who writes to whom, and how often | Open. IDs that change would solve it |
| The same identity on two radios | Both count for themselves, so messages from the one that is behind are refused as repeats | Open. Version 1 allows this |
| Very short messages | 10 characters take 386 ms instead of 325 ms | Accepted |
| Long names | Adverts with a location have room for 2 bytes less | Accepted |
| "Heard by N repeaters" in apps | Fewer relays mean smaller numbers, which may look like worse reception | Needs explaining |
| Repeaters that filter "group data" | Private messages in version 2 don't get through, and there is no way back to version 1 | Open |
| Somebody who fakes copies of a packet | A repeater can be tricked into staying silent. Today it can't | Open. Jamming has the same effect |
| Writing to a radio that is switched off | In the model, this takes less airtime than today: 179 s against 241 s for each message | Checked by simulation |

## What would make this solid

1. **Real links.** With the lists of who hears whom from several analyzers, the model could run on real topologies instead of similar ones. Published results would contain neither names nor places.
2. **Real traffic:** adverts, requests and logins, at the rates that the analyzers see.
3. **Radios.** A model can show that something is a bad idea. It can't prove that something is a good one.
