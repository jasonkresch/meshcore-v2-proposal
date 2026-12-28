# MeshCore: smarter routing, and a path to version 2

[MeshCore](https://github.com/meshcore-dev/MeshCore) runs on repeaters that sit on rooftops and hilltops, and on radios in people's pockets. Nobody can update all of those on the same day, so any improvement has to work alongside the old firmware for months or years.

This repository proposes a way to do that. It is mainly a set of routing improvements for busy networks, which were developed and checked on [thousands of simulated ones](simulator/README.md) that are shaped like real ones. They work next to today's firmware. On top of them comes a more secure version 2, which each area switches to once enough of its repeaters are ready.

> **This is a draft for discussion.** It is a community proposal, not a MeshCore project. It rests on reading the firmware source and on simulation. **None of it has been tried on radios**, and no cryptographer has reviewed the version 2 design. The analysis, code and text were produced with an AI model, Claude, by Anthropic.

The [proposal (PDF)](proposal/MeshCore-v2-migration-proposal.pdf) makes the whole case, with charts. This page is the short version.

**In short:**

- **More messages get through,** with less airtime. Repeaters try again when a packet is lost, find a way around silent neighbours, let the best-placed one go first, and stay silent themselves when nobody needs them.
- **Nobody is left behind.** The design was chosen by what happens to the worst-served people, not only by averages.
- **Private messages become secure** as soon as both people have updated, even through old repeaters.
- **Nothing to configure.** Repeaters and radios work out everything by themselves, and today's phone apps keep working.

| If you... | Read |
|---|---|
| run a repeater | [Guide for repeater owners](docs/operators.md): what changes for placing, updating and configuring them |
| write an app | [Register of settings](docs/settings.md): what is automatic, what has a command, and what needs the app |
| write firmware | [Stage 1](docs/stage-1.md), [stage 2](docs/stage-2.md), and the [version 2 specification](docs/v2-spec.md) |
| want to check the claims | [Networks shaped like real ones](docs/real-networks.md): how the design came about, and [where it could fail](docs/real-networks.md#other-cases-that-need-care) |

All of the design is also there as [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) for the RAK4631. It has been tested on a PC, together with the message code of v1.19, but **not yet on radios**. Use it only among your own, on a frequency that nobody else uses. The [test guide](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md) tells how to install it and what to try.

## What goes wrong today

MeshCore floods the first message to somebody, learns the route it took, and sends later messages along that route. For slow radios that share one channel, that's a sound design. It gets into trouble when conditions are less than ideal.

If a single hop on the route fails, the message is lost and no repeater notices. Every repeater that hears a flood repeats it, even if ten neighbours already have. Which one goes first is a matter of luck. And the first route that arrives is the one that gets used, however weak its links are.

Then there is security. Messages are encrypted with AES in ECB mode and carry a 2-byte integrity check. There is little protection against replayed packets, and a delivery receipt can confirm a guess about what a message said. Much of this has been discussed in public, starting with [#259](https://github.com/meshcore-dev/MeshCore/issues/259).

The delivery problems can mostly be fixed without changing a single packet. The security problems need a new packet format, and that runs into one more obstacle: repeaters throw away any packet with a version number they don't know. Fortunately, today's repeaters will carry a version 2 message without noticing, if it travels inside a version 1 packet.

## What it could bring

Results from simulated networks with a few hubs and many small repeaters, like the ones that [public analyzers show](docs/real-networks.md#what-real-networks-look-like). They have 150 repeaters and 60 people, and carry everything that real networks do: group and private messages, adverts, and requests to repeaters. "Quiet", "medium" and "busy" are 0.5, 2 and 5 group messages a minute, plus the rest in proportion.

![Six charts, each with one line for quiet, medium and busy networks, from today's firmware to stage 1 to version 2](docs/figures/by-traffic.png)

<details><summary>The same as a table</summary>

<!-- table: final -->
| Higher is better | Quiet: today | Stage 1 | Version 2 | Medium: today | Stage 1 | Version 2 | Busy: today | Stage 1 | Version 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| People reached by a group message | 88% | 91% | 91% | 72% | 74% | 76% | 54% | 54% | 54% |
| ... the worst-served tenth of people | 78% | 82% | 82% | 65% | 67% | 69% | 48% | 48% | 49% |
| Private messages confirmed within 30 s | 57% | 71% | 75% | 42% | 51% | 55% | 27% | 20% | 18% |
| Private messages confirmed in the end | 69% | 86% | 96% | 57% | 82% | 92% | 44% | 63% | 64% |
| Requests to repeaters answered | 60% | 86% | 96% | 45% | 72% | 84% | 26% | 49% | 55% |
| Airtime efficiency (100% = ideal) | 12% | 15% | 17% | 13% | 16% | 17% | 14% | 16% | 15% |
<!-- end -->

</details>

"Worst served" is the tenth of people who receive the fewest group messages. *Airtime efficiency* compares the airtime with what a planner would need who knows every link and never has to repeat anything. [How it is computed](simulator/README.md#airtime-efficiency).

![Share of all group messages that each person receives, from the worst to the best served](docs/figures/everybody.png)

Stage 1 accounts for most of the gain, so there is no reason to wait for version 2 before starting on it. Version 2 adds the security, and better routes. The price is time: with medium traffic, a group message takes about 2 seconds longer, because repeaters take turns.

**On the busy network, better routing isn't enough.** More private messages are confirmed there, and more requests answered, but fewer within 30 seconds than today, and group messages reach no more people. That network is overloaded with any firmware. Its channel is in use 36% of the time, more than in the busiest real networks that we found.

Real networks are messier than a model, so expect smaller gains in the field. The [simulator's README](simulator/README.md) lists what the model covers, what it leaves out, and which other simulators could check it. **It has been wrong before:** it first only knew evenly spread networks and [hid a serious flaw](docs/real-networks.md), and then left out most of the traffic.

## The upgrade path

| | Stage 1: compatible fixes | Stage 2: version 2, switched off | Stage 3: version 2, area by area |
|---|---|---|---|
| What ships | Hop retries, neighbour maps, taking turns, fewer needless relays, home repeaters | Reading version 2, secure private messages and group channels, passing on unknown versions | Nothing new. Areas switch on by themselves |
| Works with old nodes | Yes, from the first upgrade | Yes | Yes. Version 1 is still relayed |
| If you run a repeater | [Update, and leave the settings alone](docs/operators.md) | Update, and decide whether your repeater may take part in stage 3 | Nothing to do. You can opt out at any time |
| If you carry a radio | Fewer lost messages, nothing to learn | Private messages become secure once both of you have updated | Faster recovery after changes |
| Move on when | Field tests with old repeaters in the mix show a gain | The cryptography has been reviewed, and two independent implementations agree | Each area meets its own threshold |
| Details | [docs/stage-1.md](docs/stage-1.md) | [docs/stage-2.md](docs/stage-2.md) | [docs/v2-spec.md](docs/v2-spec.md) |

### Following one message through the stages

Ann writes to Ben. There are three repeaters between them, and the middle one has just lost power.

**Today**, the first repeater sends the message on and forgets about it. Nobody hears it. Ann's radio waits, tries the same dead route up to three more times, and then floods the whole network.

**In stage 1**, the first repeater notices that it never heard the message being passed on. It tries twice more, then looks at its neighbour map, finds another repeater that can reach the third one, and sends the message that way. The packet is still plain version 1. The third repeater, and Ben's radio, can be running old firmware.

**In stage 2**, the same thing happens, but Ann and Ben have both updated. The text is now sealed with version 2 inside a version 1 packet, which old repeaters pass on without looking inside. Ben's receipt proves that he got the message and tells an eavesdropper nothing.

**In stage 3**, the message travels as a version 2 packet from the start. Ben's radio also reports the detour back, so both sides use the working route next time. If the packet gets lost anyway, Ann's radio sends the message again inside version 1.

### How an area switches over

```mermaid
stateDiagram-v2
    direction LR
    Dormant --> Trial: 95% of repeaters ready for 7 days
    Trial --> On: version 2 adverts arrive 90% as often as version 1
    On --> Trial: below 75% for 7 days
    Trial --> Dormant: below 90% ready
    On --> Dormant: below 90% ready
```

Every node decides for itself, based on what it hears. There's no server, no vote and no agreed date. Repeaters only count if they are seen relaying real traffic, and before anything relies on version 2, a trial measures whether it actually gets through. In a small area, where a node hears fewer than about 15 repeaters, there is too little evidence to go by. Those areas mostly stay in the trial, and version 2 messages keep travelling inside version 1 packets, at a cost of one byte each. The [rules](docs/stage-2.md#when-an-area-switches-over) and the [model behind them](simulator/switching.c) are here.

Version 1 is never switched off automatically.

## Where each idea stands

Everything in this table is in the [prototype](https://github.com/jasonkresch/MeshCore/tree/v2-prototype), and has been tested on a PC, but not on radios.

| Idea | What it is for | Code |
|---|---|---|
| [Hop retries](docs/stage-1.md#hop-retries) | A lost packet is sent again where it got lost | by Florian Sager, unchanged ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) |
| [Neighbour maps and detours](docs/stage-1.md#neighbour-map) | A silent repeater is bypassed without a new flood | maps in [patch 0001](patches), detours in the prototype |
| [Taking turns](docs/stage-1.md#taking-turns) | The repeater that reaches the most others goes first | [patch 0001](patches) |
| [Leaving out needless relays](docs/stage-1.md#leaving-out-needless-relays) | Less airtime and fewer collisions, without forgetting anybody | [patch 0001](patches) |
| [Home repeaters](docs/stage-1.md#home-repeaters) | People who hear few repeaters don't lose out | [patches 0001 and 0006](patches) |
| [Private messages first](docs/stage-1.md#priorities-when-it-is-busy) | They get through when the channel is full | [patch 0002](patches) |
| [Retry timers](docs/stage-1.md#retry-timers) that know distance and traffic | Fewer messages stay unconfirmed. Only where the repeaters are new as well | prototype |
| [Capability bits](docs/stage-2.md#capability-bits), [passing on newer versions](docs/v2-spec.md#1-rules-for-every-version-after-1) | The groundwork for switching over | [patches 0003 to 0005](patches) |
| [Secure private messages](docs/v2-spec.md#9-inside-a-version-1-packet) inside version 1 packets | Encryption, receipts and replay protection as soon as both people have updated | prototype |
| [Key renewal](docs/v2-spec.md#7-key-renewal), [counters that follow the clock](docs/v2-spec.md#6-counters) | A stolen key no longer opens old messages. Two radios can share an identity | prototype |
| [Secure and signed group channels](docs/v2-spec.md#10-groups) | Modern encryption for groups, and proof of who wrote something. Works with today's apps | prototype |
| [Native version 2](docs/v2-spec.md#8-delivery), [switching over by area](docs/stage-2.md#when-an-area-switches-over) | Better routes, backup routes, faster recovery | prototype |

**Still to be written:** version 2 for logins, requests and telemetry, messages that wait for people who are offline, really erasing old keys from flash, and builds for other boards.

## What's in this repository

| Folder | Contents | State |
|---|---|---|
| [`proposal/`](proposal) | The full proposal as a PDF for sharing, and its source | Draft 8 |
| [`docs/`](docs) | Stages 1 and 2, the [guide for repeater owners](docs/operators.md), the [register of settings](docs/settings.md), the version 2 specification, and [review notes on its cryptography](docs/crypto-review.md) | Draft |
| [`patches/`](patches) | Six small patches for MeshCore's `dev` branch, and the whole prototype as one | Tested on a PC, and the six built for two boards. Not yet run on radios |
| [`reference/`](reference) | Version 2 in Python and C++, with test vectors, plus counters, key renewal, neighbour maps and the switch-over rules | Tested on a PC. Not reviewed |
| [`tests/`](tests) | Tests that run MeshCore's own packet code, including six old releases | Passing |
| [`simulator/`](simulator) | The network model, every experiment, and [all results](simulator/results) | Not yet compared with a real mesh |

To run the checks yourself:

```
git clone https://github.com/meshcore-dev/MeshCore.git
tests/run.sh MeshCore                                   # old firmware, and the patches
make -C reference/cpp test                              # C++ sample code
(cd reference/python && python3 -m unittest)            # Python sample code; needs: pip install cryptography
make -C simulator && simulator/meshsim mode=1 seed=1    # one simulated network
```

## How you can help

- If you run a repeater, tell us how many others it hears and how busy the channel is. Real numbers would replace the model's guesses.
- If you have a few spare radios, try the [prototype](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md), with some old firmware in the mix. Please use a frequency your local mesh doesn't.
- If you know one of the [simulators that run real firmware](simulator/README.md#other-simulators), run the prototype in it. That is the best check short of radios.
- If you write firmware, look for packets that old releases treat differently from what the tests here say, and for ways to trick the switch-over rules.
- If you know cryptography, [sections 3 to 7 of the specification](docs/v2-spec.md#3-keys) need a critical reader. The [review notes](docs/crypto-review.md) list every departure from a standard and every known weakness, to save you time.
- If you maintain MeshCore, three small reservations would keep this path open even if everything else changes: the [capability bits](docs/stage-2.md#capability-bits), the [carrier marker](docs/v2-spec.md#9-inside-a-version-1-packet), and the [rules for later versions](docs/v2-spec.md#1-rules-for-every-version-after-1).

Please don't open pull requests on MeshCore straight from this repository. The project asks for an issue first, for small changes, and for somebody who has read the code and tried it. [patches/README.md](patches/README.md#before-you-open-a-pull-request) has the details.

If you've found a security problem in MeshCore itself, please [report it privately](SECURITY.md).

## Where this comes from

It began with [@jasonkresch](https://github.com/jasonkresch) asking about MeshCore's use of ECB mode, its 2-byte integrity check and its back-off on busy channels. Later questions led to the idea of shipping version 2 switched off until enough repeaters support it, to the neighbour maps, to home repeaters for people who hear few others, to flexible waiting times, and to the networks shaped like real ones that exposed the flaws of the first design.

It builds on work by others:

- the security discussion in [#259](https://github.com/meshcore-dev/MeshCore/issues/259), and the version 2 drafts in [#1450](https://github.com/meshcore-dev/MeshCore/pull/1450) and [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677)
- hop retries in [#1342](https://github.com/meshcore-dev/MeshCore/issues/1342), [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980), and leaving out relays in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and [#3019](https://github.com/meshcore-dev/MeshCore/pull/3019)
- [UMSH](https://umsh.dev/docs/protocol/meshcore-comparison.html), a separate protocol that began as a "MeshCore 2.0" idea

The licence is [MIT](LICENSE), the same as MeshCore's.
