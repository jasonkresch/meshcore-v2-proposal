# Guide for repeater owners

This guide describes what changes for you if MeshCore adopts [parts 1 and 2](../README.md#the-four-parts) of the proposal, which concern repeaters. In the tables, "stage 1" means both together. **None of this is in a MeshCore release.** The [prototype](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) contains all of it, but it has not been tested on radios. Do not use it on a network that other people rely on. All numbers come from simulations.

## Summary

- **Update the firmware. No settings have to be changed.** Identity, name, password, frequency, regions and limits are kept.
- **Delays that you have set by hand are no longer used for floods.** Repeaters determine the order themselves.
- **Update repeaters with many neighbours first,** and repeaters before companions.
- **Put new repeaters where coverage is missing.** Additional repeaters in a covered area add less traffic than today, but they help little.
- **Enter the height of your antenna** with `set antenna.height`, in metres above the ground. It helps everybody who plans the network.
- **If your network has too much traffic, [limit how far floods travel](#when-the-network-gets-too-busy).** That is possible today.
- **A few situations need one command.** They are [listed below](#when-to-change-a-setting).

## What changes

| Today | With stage 1 |
|---|---|
| Repeaters at high sites are often [given a longer `txdelay`](https://meshcorelearning.org/tuning-repeater-settings/), so that local repeaters relay first | The repeater that can reach the most others relays first. This is automatic. `txdelay` and `rxdelay` are kept but not used for floods, unless you set `relay.timing manual` |
| Repeaters that are not needed are switched off or set to `repeat off`, to save airtime | They can stay on. They do not relay while others reach their neighbours, and they relay if one of the others fails |
| Every repeater relays every flood | A repeater relays only if somebody may need it. The number of packets sent goes down. This is expected |
| A radio indoors may not receive messages from the repeater on the roof, if that repeater hears many others | The radio registers the repeater as its *home repeater* automatically. A home repeater relays every flood |
| `set cad on` is optional | Channel sensing is on |
| If a repeater on a route fails, people wait until their radio floods the message | Its neighbours send the packet through another repeater |
| A repeater behaves the same from the first minute | **After every start, it relays all floods for 15 hours,** until it knows who depends on it |
| `neighbors` shows the repeaters that you hear | `get maps` also shows how well they hear yours |

## Networks with older repeaters

You can update at any time. Updated repeaters forward everything that they forward today, and older repeaters forward everything that updated ones send, with two exceptions that do not affect messages: they ignore neighbour maps, and they ignore native version 2 packets.

- **An older neighbour is not forgotten.** An updated repeater leaves out a relay only if every neighbour has received the packet. For an older neighbour, this is estimated from the maps of the repeaters that hear it.
- **Your repeater takes turns only among updated ones.** If fewer than 80% of the repeaters around it have been updated, it waits a random time before it relays, as today.
- **Version 2 messages pass older repeaters,** because they are carried inside version 1 packets. This was tested with the code of [all 37 repeater releases](stage-2.md#how-old-repeaters-treat-new-packets) since March 2025.
- **People with older firmware who rarely send anything** are the weak point. A radio with older firmware cannot say that it depends on your repeater. Your repeater learns this only when that radio transmits, remembers it for 7 days, and forgets it after a restart. If you know of such a radio, use `set relay.cancel off`.

## Where to put repeaters

- **Height is more important than number.** The repeaters with the most neighbours do most of the work, and now they also relay first.
- **Fill gaps.** Additional repeaters in a covered area help a little, but much less than one in a place without coverage. In the model, they were placed at random in the same area. Higher is better in every column:

<!-- table: density_final -->
| Today → stage 1 | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| 75 repeaters | 71% → 75% | 62% → 66% | 46% → 57% | 61% → 76% | 49% → 67% | 23% → 27% |
| 150 | 70% → 75% | 63% → 68% | 42% → 56% | 59% → 83% | 48% → 72% | 12% → 16% |
| 300 | 69% → 73% | 64% → 69% | 39% → 50% | 57% → 85% | 45% → 76% | 6% → 8% |
<!-- end -->

- **A second repeater near an important one is a good spare.** It relays little while the first one works, and takes over if it fails.
- **A repeater on your roof for your own radio** still makes sense. It costs the rest of the network less than today.
- **Two repeaters on one mast with directional antennas** work. Each one decides by its own neighbours.
- **Links that work in one direction only** need attention. If others hear your repeater but it does not hear them, it cannot know that they depend on it. Improve the antenna, or use `relay.cancel off`.

## The height of your antenna

Adverts contain the position of a repeater, but until now not its height. With the height, a map can show whether two repeaters that do not hear each other have a line of sight, where there is no coverage, and where another repeater would be most useful.

- `set antenna.height 12` states 12 m above the ground, `set antenna.gain 5` a gain of 5 dBi. `0` and `off` remove them.
- A repeater with GPS that shares its position (`gps advert share`) sends its altitude above sea level by itself. The height above the ground is more exact, so enter it if you know it.
- The two values take 2 bytes. With a position, the name can then have 19 bytes in adverts.
- Repeaters do not use the values. Map applications have to add support for them.

## In which order to update

The table shows a network with hubs, in which the remaining nodes use today's firmware. Higher is better in every column:

<!-- table: update -->
| Who has updated | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nobody | 70% | 63% | 42% | 59% | 48% | 12% |  |
| Companions only | 71% | 64% | 45% | 64% | 47% | 12% | 99% |
| A quarter of all, at random | 71% | 64% | 49% | 64% | 50% | 12% | 99% |
| A quarter, the best-connected repeaters first | 71% | 64% | 48% | 68% | 53% | 12% | 99% |
| Half | 71% | 64% | 49% | 65% | 55% | 13% | 100% |
| Three quarters | 73% | 66% | 52% | 70% | 60% | 14% | 99% |
| All repeaters, no companions | 74% | 67% | 57% | 77% | 62% | 15% | 100% |
| **Everybody** | 75% | 68% | 56% | 83% | 72% | 16% | 100% |
<!-- end -->

The next table asks *which* repeaters should be updated first. Here, all companions have new firmware, and people write to the same contacts again and again, so the numbers can't be compared with those above:

<!-- table: where -->
| Repeaters updated | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Group messages, change for people among new repeaters | ... among old ones |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **With hubs,** nobody | 67% | 60% | 33% | 51% | 42% | 11% |  |  |
| 25%, at random | 70% | 62% | 32% | 55% | 47% | 11% | +4 | +3 |
| 25%, the best-connected first | 70% | 63% | 36% | 66% | 55% | 11% | +3 | +2 |
| 25%, the best-connected last | 70% | 62% | 32% | 56% | 48% | 11% | +3 | +3 |
| 25%, all on one side of the area | 69% | 63% | 34% | 57% | 50% | 12% | +3 | +2 |
| 50%, at random | 69% | 63% | 33% | 63% | 55% | 12% | +3 | +1 |
| 50%, the best-connected first | 72% | 64% | 40% | 78% | 63% | 13% | +5 | +5 |
| 50%, the best-connected last | 70% | 63% | 29% | 55% | 50% | 12% | +4 | +3 |
| 50%, all on one side of the area | 71% | 64% | 36% | 67% | 57% | 12% | +5 | +3 |
| 50%, in two opposite quarters | 72% | 66% | 38% | 68% | 55% | 12% | +6 | +5 |
| **Sparse,** nobody | 82% | 76% | 40% | 77% | 54% | 22% |  |  |
| 25%, at random | 83% | 77% | 39% | 81% | 61% | 21% | +2 | +1 |
| 25%, the best-connected first | 83% | 77% | 39% | 79% | 62% | 22% | +2 | +1 |
| 25%, the best-connected last | 83% | 76% | 38% | 79% | 61% | 21% | +2 | +1 |
| 25%, all on one side of the area | 85% | 79% | 38% | 81% | 60% | 22% | +3 | +3 |
| 50%, at random | 84% | 77% | 41% | 86% | 70% | 22% | +3 | +2 |
| 50%, the best-connected first | 85% | 79% | 41% | 86% | 71% | 23% | +3 | +3 |
| 50%, the best-connected last | 83% | 77% | 37% | 84% | 68% | 22% | +1 | +1 |
| 50%, all on one side of the area | 85% | 79% | 41% | 87% | 68% | 23% | +3 | +3 |
| 50%, in two opposite quarters | 84% | 78% | 38% | 87% | 68% | 22% | +2 | +2 |
<!-- end -->

1. **Repeaters first.** They bring most of the improvement, even if no companion is updated.
2. **Repeaters with many neighbours before the others.** With half of the repeaters updated, 78% of private messages were confirmed if the best-connected ones came first, 63% if the order was random, and 55% if the best-connected ones came last. In sparse networks without hubs, the order makes no clear difference.
3. **Neighbouring repeaters together,** if you can agree on it. A complete district is better than the same number of repeaters spread over the whole area. People inside it get the full benefit, whatever the rest of the network does, and people outside were not worse off on average.
4. **In dense areas, don't stop halfway.** Where a repeater has 20 neighbours or more, more messages are confirmed in total from the first update, but fewer within 30 seconds while old and new are mixed (as few as 58%, against 63% before). Group messages take 1 to 3 seconds longer.
5. **Companions at any time.** An updated companion among old repeaters neither gains nor loses much. It can use a home repeater and [version 2 for private messages](stage-2.md) immediately.

## When the network gets too busy

Every group message, advert and first contact uses airtime on all channels that it reaches. In [simulations with up to 1,000 repeaters](large-networks.md), more repeaters made this worse and not better. A limit on how far floods travel helped more than all four parts of the proposal together.

**What you can do today,** with any firmware:

- **Agree on a region** with the other owners in your area, and ask people to select it in the app as the default for everything they send. Messages to somebody outside the region then only arrive over a known route.
- **Set `flood.max.unscoped` to a small number,** for example 3 or 5, for people who have not selected a region.
- **Send adverts rarely,** and keep `flood.max.advert` low.
- **Signs of a network that is too busy:** apps often show that no repeater was heard passing on a message, and your repeater receives packets for more than a quarter of the time.

**With the new firmware,** repeaters [limit floods by themselves](large-networks.md#the-automatic-limit), depending on how busy the channel is. In a quiet network this changes nothing, and nothing has to be set by hand. It works best if most repeaters have it. Regions can still be used where people want a fixed border. `get flood.auto` shows how busy the channel is at your repeater.

## When to change a setting

The commands can be sent through the app's remote management or over USB. All settings are in the [register](settings.md).

| Situation | Command |
|---|---|
| Radios that only listen depend on your repeater, such as pagers, displays or receivers without a transmitter | `set relay.cancel off` |
| Somebody with older firmware depends on your repeater and rarely sends anything | `set relay.cancel off` |
| Others hear your repeater, but it does not hear them | `set relay.cancel off` |
| Emergency or event networks in which no relay should be left out | `set relay.cancel off` |
| You are testing and do not want to wait 15 hours | `set relay.cancel now` |
| Your repeater should not tell its neighbours which repeaters it hears | `set maps off`. It then relays everything, and cannot be used for detours |
| Group messages should travel further, even if more private messages get lost | `set flood.busy 80`, or `set flood.auto off` for no limit |
| Private messages matter most | `set flood.busy 40` |
| You want to set `txdelay` and `rxdelay` yourself | `set relay.timing manual` |
| Your repeater should not pass on native version 2 packets | `set v2.native off`. Private messages then pass it inside version 1 packets |

A **bridge** needs no setting. It receives every packet, even if the relay on the radio is left out. The two sides can have different firmware.

## What to look at

| Command | Shows |
|---|---|
| `get maps` | each neighbour, how well you hear it and how well it hears you |
| `get relay.cancel` | the setting, how many people depend on your repeater, how many relays were left out, and how long it still relays everything after a start |
| `get detours` | how many packets were sent around a repeater that did not respond |
| `get flood.auto` | how much of the last minute the channel was in use, how many repeaters a group message may have crossed at present, and how many floods were not passed on |
| `get flood.resend` | how often a flood was sent once more because no other repeater was heard passing it on |
| `get v2.native` | how many of the repeaters that yours has heard are [ready for native version 2](stage-2.md#when-to-use-native-packets) |
| `get antenna` | the height and gain that your adverts state |

Two numbers will be lower than today, although nothing is wrong: the number of packets sent, and the number of repeaters that apps show under "heard by".

## Length of IDs in paths

The person who sends a message chooses the length of the IDs in its path (`path.hash.mode` on the companion, since firmware 1.14). Repeaters choose it only for their own adverts.

**Firmware 1.13 and older drops every packet with IDs of 2 or 3 bytes.** In a [list by MeshMapper](https://meshmapper.net/global_leaderboard.php), read in December 2026, 89% of 86,207 repeaters had been observed with longer IDs. Up to 11% may therefore still have older firmware. An area should check its own repeaters before its members change this setting.

With 1-byte IDs, two neighbours often have the same ID. A repeater then treats such an ID as a hint and sends more relays than necessary. The simulations show no clear advantage of longer IDs:

<!-- table: short_ids_final -->
| Hubs, medium traffic | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| Today's firmware | 70% | 63% | 42% | 59% | 48% | 12% |
| Stage 1, 1-byte IDs | 75% | 68% | 56% | 83% | 72% | 16% |
| Stage 1, 2-byte IDs | 74% | 66% | 54% | 82% | 72% | 16% |
<!-- end -->

It helps in any case to use a key whose first byte none of your neighbours has.
