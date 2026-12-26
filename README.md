# MeshCore: a path to version 2

[MeshCore](https://github.com/meshcore-dev/MeshCore) runs on repeaters that sit on rooftops and hilltops, and on radios in people's pockets. Nobody can update all of those on the same day, so any improvement has to work alongside the old firmware for months or years.

This repository proposes a way to do that. It starts with fixes that work on today's network, then prepares for a more secure version 2, and finally lets each area switch over once enough of its repeaters are ready.

> **This is a draft for discussion.** It is a community proposal, not a MeshCore project. It rests on reading the firmware source and on simulation. **None of it has been tried on radios**, and no cryptographer has reviewed the version 2 design. The analysis, code and text were produced with an AI model, Claude, by Anthropic.

> **Correction, 26 December 2026.** The results below come from evenly spread networks. Real ones have a few hubs and many repeaters with only one or two links. On networks like that, the first design of stage 1, which is in the prototype firmware, **reaches fewer people than today's firmware**. A revised design does better than today there too, but it's only simulated so far. See [Networks shaped like real ones](docs/real-networks.md), which also lists the cases where version 2 is or could be worse.

The [proposal (PDF, 16 pages)](proposal/MeshCore-v2-migration-proposal.pdf) makes the whole case. This page is the short version.

There is also a [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) for the RAK4631, for testing on your own radios. It can be [installed from the browser](https://jasonkresch.github.io/MeshCore/). About 2,000 added lines ([see them](https://github.com/jasonkresch/MeshCore/compare/v2-base...v2-prototype)), a fifth of them comments, bring secure private messages, better retries, detours around silent repeaters and fewer needless relays. It also includes the hop retries of [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670). The table below shows [where each idea stands](#where-each-idea-stands).

## What goes wrong today

MeshCore floods the first message to somebody, learns the route it took, and sends later messages along that route. For slow radios that share one channel, that's a sound design. It gets into trouble when conditions are less than ideal.

If a single hop on the route fails, the message is lost and no repeater notices. Every repeater that hears a flood repeats it, even if ten neighbours already have. The random wait before relaying is the same whether there are two repeaters in range or thirty, and whether the channel is quiet or jammed. And the first route that arrives is the one that gets used, however weak its links are.

Then there is security. Messages are encrypted with AES in ECB mode and carry a 2-byte integrity check. There is little protection against replayed packets, and a delivery receipt can confirm a guess about what a message said. Much of this has been discussed in public, starting with [#259](https://github.com/meshcore-dev/MeshCore/issues/259).

The delivery problems can mostly be fixed without changing a single packet. The security problems need a new packet format, and that runs into one more obstacle: repeaters throw away any packet with a version number they don't know. Fortunately, today's repeaters will carry a version 2 message without noticing, if it travels inside a version 1 packet.

## What it could bring

![Share of direct messages confirmed within 30 seconds, for today's firmware, stage 1 and version 2](docs/figures/confirmed-in-30s.png)

These are the results for a busy, evenly spread network of 80 simulated repeaters. [Networks with hubs](docs/real-networks.md) give smaller gains:

<!-- table: main -->
|  | Sparse: today | Stage 1 | Version 2 | Dense: today | Stage 1 | Version 2 |
|---|---:|---:|---:|---:|---:|---:|
| Never confirmed to the sender | 19% | 0.4% | 0.2% | 18% | 0% | 0% |
| Confirmed within 30 s | 55% | 63% | 78% | 63% | 94% | 96% |
| People reached by a group message | 80% | 90% | 90% | 80% | 93% | 94% |
| Airtime of all nodes, against today | 100% | 65% | 63% | 100% | 25% | 23% |
<!-- end -->

MeshCore tightened its retry rules in December 2026. Under those, today's firmware leaves more messages unconfirmed, 27% in the sparse network against 1.6% for stage 1, and the ranking stays the same.

Stage 1 accounts for most of the gain in reliability and airtime, so there is no reason to wait for version 2 before starting on it. Version 2 adds the security, and it recovers faster when a repeater disappears or somebody moves. Real networks are messier than a model, so expect smaller gains in the field. The [simulator's README](simulator/README.md) lists what the model covers and what it leaves out.

## The upgrade path

| | Stage 1: compatible fixes | Stage 2: version 2, switched off | Stage 3: version 2, area by area |
|---|---|---|---|
| What ships | Hop retries, neighbour maps, fewer needless relays, better timers | Reading version 2, passing on unknown versions, capability bits in adverts | Nothing new. Areas switch on by themselves |
| Works with old nodes | Yes, from the first upgrade | Yes | Yes. Version 1 is still relayed |
| If you run a repeater | Update when it suits you. Each one helps | Update, and decide whether your repeater may take part in stage 3 | Nothing to do. You can opt out at any time |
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
    Dormant --> Trial: 60% of repeaters ready for 7 days
    Trial --> On: version 2 adverts arrive 90% as often as version 1
    On --> Trial: below 75% for 7 days
    Trial --> Dormant: below 50% ready
    On --> Dormant: below 50% ready
```

Every node decides for itself, based on what it hears. There's no server, no vote and no agreed date. Repeaters only count if they are seen relaying real traffic, and before anything relies on version 2, a trial measures whether it actually gets through. In a small area, where a node hears fewer than about 15 repeaters, there is too little evidence to go by. Those areas mostly stay in the trial, and version 2 messages keep travelling inside version 1 packets, at a cost of one byte each. The [rules](docs/stage-2.md#when-an-area-switches-over) and the [model behind them](simulator/switching.c) are here.

Version 1 is never switched off automatically.

## Where each idea stands

"Prototype" is the [test firmware for the RAK4631](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md). It has been tested on a PC, together with the message code of v1.19, but not yet on radios.

| Idea | What it is for | Simulated | Prototype |
|---|---|---|---|
| [Hop retries](docs/stage-1.md#hop-retries) | A lost packet is sent again where it got lost | yes | yes, by Florian Sager ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) |
| [Retry timers](docs/stage-1.md#retry-timers) that know distance and traffic, and a new route after the first failure | Most of the messages that hop retries can't save are confirmed in the end | yes | yes |
| [Neighbour maps and detours](docs/stage-1.md#neighbour-map) | A silent repeater is bypassed without a new flood | yes | yes |
| [Cancelling needless relays](docs/stage-1.md#cancel-needless-relays), [direct messages first, fewer group relays when busy, none that are stale](docs/stage-1.md#adapt-to-neighbours-and-traffic) | Less airtime | yes | yes, but harmful around hubs. [To be replaced](docs/real-networks.md#the-revised-design) |
| [Regard for people who hear only one repeater](docs/stage-1.md#people-who-hear-only-one-repeater): repeaters learn who depends on them, and send copies with just enough power | Without it, cancelling would harm people indoors and at the edge of the network | yes | yes |
| [Secure private messages](docs/v2-spec.md#9-inside-a-version-1-packet) inside version 1 packets | Encryption, receipts and replay protection as soon as both people have updated | yes | yes |
| [Capability bits](docs/stage-2.md#capability-bits), [passing on newer versions](docs/v2-spec.md#1-rules-for-every-version-after-1) | The groundwork for switching over | | yes |
| [Key renewal](docs/v2-spec.md#7-key-renewal), automatic and without both being online | A stolen key no longer opens old messages | | not yet |
| Secure group channels, native version 2, [switching over by area](docs/stage-2.md#when-an-area-switches-over) | The rest of version 2 | yes | not yet. The rules for switching exist as tested sample code |

## What's in this repository

| Folder | Contents | State |
|---|---|---|
| [`proposal/`](proposal) | The full proposal as a PDF for sharing, and its source | Draft 5 |
| [`docs/`](docs) | A guide to stages 1 and 2, the version 2 specification, and [review notes on its cryptography](docs/crypto-review.md) | Draft |
| [`patches/`](patches) | Five small patches for MeshCore's `dev` branch | Tested on a PC, and built for two boards. Not yet run on one |
| [`reference/`](reference) | Version 2 in Python and C++, with test vectors, plus counters, neighbour maps and the switch-over rules | Tested on a PC. Not reviewed |
| [`tests/`](tests) | Tests that run MeshCore's own packet code, including six old releases | Passing |
| [`simulator/`](simulator) | The network model, every experiment, and the raw results | Not yet compared with a real mesh |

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
- If you have a few spare radios, try the hop retries in [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670), or patches 0001 and 0002, with some old firmware in the mix. Please use a frequency your local mesh doesn't.
- If you write firmware, look for packets that old releases treat differently from what the tests here say, and for ways to trick the switch-over rules.
- If you know cryptography, [sections 3 to 7 of the specification](docs/v2-spec.md#3-keys) need a critical reader. The [review notes](docs/crypto-review.md) list every departure from a standard and every known weakness, to save you time.
- If you maintain MeshCore, three small reservations would keep this path open even if everything else changes: the [capability bits](docs/stage-2.md#capability-bits), the [carrier marker](docs/v2-spec.md#9-inside-a-version-1-packet), and the [rules for later versions](docs/v2-spec.md#1-rules-for-every-version-after-1).

Please don't open pull requests on MeshCore straight from this repository. The project asks for an issue first, for small changes, and for somebody who has read the code and tried it. [patches/README.md](patches/README.md#before-you-open-a-pull-request) has the details.

If you've found a security problem in MeshCore itself, please [report it privately](SECURITY.md).

## Where this comes from

It began with [@jasonkresch](https://github.com/jasonkresch) asking about MeshCore's use of ECB mode, its 2-byte integrity check and its back-off on busy channels. Later questions led to the idea of shipping version 2 switched off until enough repeaters support it, to the neighbour maps, and to the quiet copies for people who hear only one repeater.

It builds on work by others:

- the security discussion in [#259](https://github.com/meshcore-dev/MeshCore/issues/259), and the version 2 drafts in [#1450](https://github.com/meshcore-dev/MeshCore/pull/1450) and [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677)
- hop retries in [#1342](https://github.com/meshcore-dev/MeshCore/issues/1342), [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980), and relay cancelling in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178)
- [UMSH](https://umsh.dev/docs/protocol/meshcore-comparison.html), a separate protocol that began as a "MeshCore 2.0" idea

The licence is [MIT](LICENSE), the same as MeshCore's.
