# MeshCore: a path to version 2

A proposal, with working material, for making [MeshCore](https://github.com/meshcore-dev/MeshCore) more reliable now and more secure later, **without a day on which everybody has to upgrade**.

> **Status: draft for discussion.** This is an independent community proposal, not a MeshCore project. Everything here comes from reading the firmware source and from simulation. **Nothing has been tested on radios**, and the cryptography has not been reviewed. The analysis, documents and code were produced with an AI model (Claude, by Anthropic).

Start with the [12-page proposal (PDF)](proposal/MeshCore-v2-migration-proposal.pdf), or read on for the short version.

## Why

MeshCore's core idea is sound: flood once, learn a route, then use it. The problems are in the details.

- **Delivery.** One lost hop loses the message. Every repeater repeats every flood. Waiting times ignore how busy the channel is. The first route to arrive is kept, even if it is fragile.
- **Security.** Weak encryption with a 2-byte check, receipts that can confirm a guess about a message's text, and little protection against replays.
- **Upgrading.** Repeaters throw away packets of a newer version, which makes every other protocol fix hard to roll out.

Most delivery problems can be fixed without changing a single packet. The security problems need a new format, but today's repeaters can already carry it.

## What it could bring

![Share of direct messages confirmed within 30 seconds, for today's firmware, stage 1 and version 2](docs/figures/confirmed-in-30s.png)

On a busy simulated network of 80 repeaters:

<!-- table: main -->
|  | Sparse: today | Stage 1 | Version 2 | Dense: today | Stage 1 | Version 2 |
|---|---:|---:|---:|---:|---:|---:|
| Never confirmed to the sender | 19% | 0.4% | 0.2% | 18% | 0% | 0% |
| Confirmed within 30 s | 55% | 65% | 80% | 63% | 94% | 97% |
| People reached by a group message | 80% | 90% | 91% | 80% | 93% | 94% |
| Airtime of all nodes, against today | 100% | 65% | 62% | 100% | 24% | 22% |
<!-- end -->

Under the stricter retry rules that MeshCore documented in December 2026, today's firmware leaves more messages unconfirmed (27% in the sparse network, against 2.4% for stage 1), and the order stays the same.

Most of the gain in reliability and airtime comes from stage 1. Version 2 adds security, and recovers faster when repeaters vanish or people move. Expect less in the field than in a model. [How this was simulated](simulator/README.md).

## The upgrade path

| | Stage 1: compatible fixes | Stage 2: version 2, switched off | Stage 3: version 2, area by area |
|---|---|---|---|
| **What ships** | Hop retries, neighbour map, fewer needless relays, better timers | Reading version 2, relaying unknown versions, capability bits in adverts | Nothing new. Areas switch on by themselves |
| **Works with old nodes** | Yes, from the first upgrade | Yes | Yes. Version 1 is still relayed |
| **Repeater owners** | Update when convenient. Each upgraded repeater helps | Update, and choose whether the repeater may take part in stage 3 | Nothing to do. Can opt out at any time |
| **People with a radio** | Fewer lost messages. Nothing to learn | Private messages become secure once both people have updated | Faster recovery after changes |
| **Security** | Small improvements | Strong for private messages, and for groups where everybody has updated | The same |
| **Next stage when** | Field tests with old repeaters in the mix show a gain | The cryptography is reviewed, and two independent implementations agree | Each area meets its own threshold |
| **Details** | [docs/stage-1.md](docs/stage-1.md) | [docs/stage-2.md](docs/stage-2.md) | [docs/v2-spec.md](docs/v2-spec.md) |

### One private message, at each stage

Ann writes to Ben. Three repeaters are between them, and the second one is out of order.

| | What happens |
|---|---|
| **Today** | The message stops at the first repeater, and nobody notices. Ann's radio waits, tries the same route up to three more times, then floods the whole network. |
| **Stage 1** | The first repeater hears no echo and sends again, twice. Its neighbour map shows another repeater that reaches the third one, so it sends the message that way. The packet is ordinary version 1, and all three can be a mix of old and new. |
| **Stage 2** | The same, but the text is sealed with version 2 inside a version 1 packet. Old repeaters pass it on unread. Ben's receipt proves that he got it, and tells listeners nothing. |
| **Stage 3** | The message travels as native version 2. Ben's radio reports the detour back, so both sides use the working route next time. If a native message is lost, the radio repeats it inside version 1. |

### How an area switches on

```mermaid
stateDiagram-v2
    direction LR
    Dormant --> Trial: 60% of repeaters ready for 7 days
    Trial --> On: test packets arrive 95% as often for 7 days
    On --> Trial: below 85%
    Trial --> Dormant: below 50% ready
    On --> Dormant: below 50% ready
```

Every node decides for its own area, from what it hears. There is no server, vote or common date. Only repeaters that really relay traffic are counted, and the trial measures whether version 2 gets through before anything depends on it. The [rules](docs/stage-2.md#the-threshold-for-an-area) and [sample code](reference/cpp/mcv2_activation.h) are here.

Version 1 is never switched off automatically.

## What is in this repository

| Folder | Contents | State |
|---|---|---|
| [`proposal/`](proposal) | The proposal as a PDF, for sharing | Draft 2 |
| [`docs/`](docs) | What each stage changes, in enough detail to implement it, and the version 2 specification | Draft |
| [`patches/`](patches) | Five small patches for MeshCore's `dev` branch | Core parts tested on a PC. Not built for a board or run on a radio |
| [`reference/`](reference) | Version 2 in Python and C++, test vectors, and sample code for counters, neighbour maps and switching on | Tested on a PC. Not reviewed |
| [`tests/`](tests) | Checks that run MeshCore's real packet code, including six old releases | Passing |
| [`simulator/`](simulator) | The model, all experiments, raw results and charts | Not checked against a real mesh |

Run the checks:

```
git clone https://github.com/meshcore-dev/MeshCore.git
tests/run.sh MeshCore                                   # old firmware and patches
make -C reference/cpp test                              # C++ sample code
(cd reference/python && python3 -m unittest)            # Python sample code; needs: pip install cryptography
make -C simulator && simulator/meshsim mode=1 seed=1    # one simulated network
```

## How to help

- **Repeater owners:** how many repeaters does yours hear, and how busy is the channel? Real values would replace the model's guesses.
- **Testers:** try hop retries ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) and patches 0001 and 0002 on a small test network that includes old repeaters. Use a frequency the local mesh does not use.
- **Developers:** look for packets that old firmware treats differently than claimed, and for ways to trick the switch-on rules.
- **Cryptographers:** please review [sections 3 to 6 of the specification](docs/v2-spec.md#3-keys).
- **MeshCore maintainers:** three small reservations would keep the path open, even if the rest changes: the [capability bits](docs/stage-2.md#capability-field), the [carrier marker](docs/v2-spec.md#8-inside-a-version-1-packet), and the [rules for every later version](docs/v2-spec.md#1-rules-for-every-version-after-1).

Please do not open pull requests on MeshCore straight from here. The project asks for an issue first, small changes, and a person who has read and tried the code. See [patches/README.md](patches/README.md#before-opening-a-pull-request).

Found a security problem in MeshCore itself? Please [report it privately](SECURITY.md).

## Earlier work this builds on

- Security discussion in [#259](https://github.com/meshcore-dev/MeshCore/issues/259), and version 2 drafts in [#1450](https://github.com/meshcore-dev/MeshCore/pull/1450) and [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677)
- Hop retries in [#1342](https://github.com/meshcore-dev/MeshCore/issues/1342), [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980), and cancelling relays in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178)
- [UMSH](https://umsh.dev/docs/protocol/meshcore-comparison.html), a separate protocol that began as a "MeshCore 2.0" idea

## Licence

[MIT](LICENSE), the same as MeshCore.
