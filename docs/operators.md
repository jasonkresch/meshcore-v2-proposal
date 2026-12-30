# Guide for repeater owners

This guide is for people who run a MeshCore repeater. It explains what would change for your repeater if MeshCore adopts parts 1 and 2 of the [proposal](../README.md#the-four-parts). These are the parts that concern repeaters. Part 1 changes the logic in each node, and part 2 adds new messages that repeaters send alongside version 1. Parts 3 and 4 mainly concern the people who write to each other. The only setting of parts 3 and 4 for repeaters is `v2.native`, which is described [below](#when-to-change-a-setting).

**None of this is in a MeshCore release.** The [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) contains all of it, but it hasn't been tested on radios yet. Don't use it on a network that other people rely on. All numbers on this page come from simulations.

## Summary

- **Update the firmware. No settings have to be changed.** The identity, name, password, frequency, regions and limits of your repeater are kept.
- **Delays that you have set by hand are no longer used for floods.** Repeaters decide the order of relaying by themselves.
- **Update repeaters with many neighbors first,** and update repeaters before companions.
- **Put new repeaters where coverage is missing.** An extra repeater in an area that is already covered causes less traffic than today, but it helps little.
- **Enter the height of your antenna** with `set antenna.height`, in meters above the ground. This helps everybody who plans the network.
- **Repeaters limit floods by themselves when the channel is busy.** In a quiet network, nothing changes. See [When the network gets too busy](#when-the-network-gets-too-busy).
- **A few situations need one command.** They are [listed below](#when-to-change-a-setting).

## What changes

The table below compares what owners do today with what the new firmware does.

| Today | With parts 1 and 2 |
|---|---|
| Owners of repeaters on high sites often [set a longer `txdelay`](https://meshcorelearning.org/tuning-repeater-settings/), so that local repeaters relay first | The repeater that can reach the most others relays first. This is automatic. `txdelay` and `rxdelay` are kept, but they are not used for floods, unless you set `relay.timing manual` |
| Owners switch off repeaters that aren't needed, or set them to `repeat off`, to save airtime | These repeaters can stay on. They don't relay while other repeaters reach all of their neighbors. They relay again if one of the others fails |
| Every repeater relays every flood | A repeater relays a flood only if somebody may need it. So your repeater sends fewer packets. This is expected |
| Every repeater relays every flood, so a radio indoors always hears its owner's repeater relay it | A repeater may leave out a relay. So a radio that hears only a few repeaters registers the best of them as its *home repeater*. A home repeater relays every flood |
| Channel sensing (`set cad on`) is optional | Channel sensing is on by default. The repeater listens before it transmits |
| If a repeater on a route fails, people wait until their radio sends the message as a flood | The neighbors of the failed repeater send the packet through another repeater |
| A repeater behaves in the same way from the first minute | **After every start, a repeater relays all floods for 15 hours,** until it knows which people depend on it |
| When the channel is busy, owners lower `flood.max` by hand | The repeater limits floods by itself when the channel is busy. `flood.max` still applies as an upper limit |
| `neighbors` shows the repeaters that you hear | `get maps` also shows how well they hear yours |

## Networks with older repeaters

You can update at any time. An updated repeater forwards everything that a repeater with the current firmware forwards. Repeaters with older firmware forward everything that updated repeaters send, with two exceptions. They ignore neighbor maps, and they drop native version 2 packets. Neither exception stops a message from arriving.

- **A neighbor with older firmware is not forgotten.** An updated repeater leaves out a relay only if all of its neighbors have received the packet. For a neighbor with older firmware, the repeater estimates this from the maps of the repeaters that hear that neighbor.
- **Your repeater takes turns only with other updated repeaters.** If fewer than 80% of the repeaters around it have been updated, it waits a random time before it relays, as repeaters do today.
- **Version 2 messages pass repeaters with older firmware,** because they are wrapped inside version 1 packets. This was tested with the code of [all 37 repeater releases](stage-2.md#how-old-repeaters-treat-new-packets) since March 2025.
- **People with older firmware who rarely transmit are the weak point.** A radio with older firmware can't tell your repeater that it depends on it. Your repeater learns this only when that radio transmits. It then remembers this for 7 days, and it forgets it after a restart. If you know of such a radio, use `set relay.cancel off`.

## Where to put repeaters

- **Height is more important than number.** The repeaters with the most neighbors do most of the work, and with the new firmware they also relay first.
- **Fill gaps in coverage.** An extra repeater in an area that is already covered helps a little, but much less than one in a place without coverage. The table below shows networks with hubs in which repeaters were added at random places in the same area. Higher is better in every column.

<!-- table: density_final -->
| Current firmware → parts 1 and 2 | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| 75 repeaters | 71% → 75% | 62% → 66% | 46% → 57% | 61% → 76% | 49% → 67% | 23% → 27% |
| 150 | 70% → 75% | 63% → 68% | 42% → 56% | 59% → 83% | 48% → 72% | 12% → 16% |
| 300 | 69% → 73% | 64% → 69% | 39% → 50% | 57% → 85% | 45% → 76% | 6% → 8% |
<!-- end -->

- **A second repeater near an important one is a good spare.** It relays little while the first one works, and it takes over if the first one fails.
- **A repeater on your roof for your own radio still makes sense.** It costs the rest of the network less than it does today.
- **Two repeaters on one mast with directional antennas work.** Each of them decides by its own neighbors.
- **Links that work in only one direction need attention.** If others hear your repeater but your repeater doesn't hear them, it can't know that they depend on it. Improve the antenna, or use `set relay.cancel off`.

## The height of your antenna

Adverts contain the position of a repeater, but not its height. With the height, a map application can show whether two repeaters that don't hear each other have a line of sight, where coverage is missing, and where another repeater would be most useful.

- `set antenna.height 12` states that the antenna is 12 m above the ground. `set antenna.gain 5` states a gain of 5 dBi. The value `0` or `off` removes the setting.
- A repeater with GPS that shares its position (`gps advert share`) sends its altitude above sea level automatically. The height above the ground is more useful, so please enter it if you know it.
- The two values take 2 bytes in the advert. An advert with a position, the capability bits and these values has room for a name of 19 bytes instead of 23.
- Repeaters don't use these values themselves. Map applications have to add support for them.

## In which order to update

The table below shows a network with hubs. The updated nodes have parts 1 and 2, and the other nodes have the current firmware. Higher is better in every column. The last column shows the percentage of people who received at most 5 percentage points fewer group messages than with the current firmware.

<!-- table: update -->
| Who has updated | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency | Nobody worse off |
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

The next table shows *which* repeaters should be updated first. Here, every companion has all four parts, and people write to the same contacts again and again. So the values can't be compared with the table above. The last two columns show how the percentage of group messages that people received changed, in percentage points, for people near updated repeaters and for people near repeaters with older firmware.

<!-- table: where -->
| Repeaters updated | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency | Group messages, change in points for people near updated repeaters | ... near repeaters with older firmware |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Networks with hubs,** nobody | 67% | 60% | 33% | 51% | 42% | 11% |  |  |
| 25%, at random | 70% | 62% | 32% | 55% | 47% | 11% | +4 | +3 |
| 25%, the best-connected first | 70% | 63% | 36% | 66% | 55% | 11% | +3 | +2 |
| 25%, the best-connected last | 70% | 62% | 32% | 56% | 48% | 11% | +3 | +3 |
| 25%, all on one side of the area | 69% | 63% | 34% | 57% | 50% | 12% | +3 | +2 |
| 50%, at random | 69% | 63% | 33% | 63% | 55% | 12% | +3 | +1 |
| 50%, the best-connected first | 72% | 64% | 40% | 78% | 63% | 13% | +5 | +5 |
| 50%, the best-connected last | 70% | 63% | 29% | 55% | 50% | 12% | +4 | +3 |
| 50%, all on one side of the area | 71% | 64% | 36% | 67% | 57% | 12% | +5 | +3 |
| 50%, in two opposite quarters | 72% | 66% | 38% | 68% | 55% | 12% | +6 | +5 |
| **Sparse networks,** nobody | 82% | 76% | 40% | 77% | 54% | 22% |  |  |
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

From these results:

1. **Update repeaters first.** They bring most of the improvement, even if no companion is updated.
2. **Update repeaters with many neighbors before the others.** With half of the repeaters updated, 78% of private messages were confirmed when the best-connected repeaters were updated first. When the order was random, the value was 63%, and when the best-connected repeaters were updated last, it was 55%. On sparse networks without hubs, the order made no clear difference.
3. **Update neighboring repeaters together,** if the owners can agree on it. A complete district is better than the same number of repeaters spread over the whole area. People inside the district get the full benefit, whatever the rest of the network does. People outside it were not worse off on average.
4. **In dense areas, don't stop halfway.** Where a repeater has 20 neighbors or more, more messages are confirmed in total from the first update. But while old and new firmware are mixed, fewer are confirmed within 30 seconds: as few as 58%, compared with 63% before. Group messages also take 1 to 3 seconds longer to arrive.
5. **Update companions at any time.** An updated companion among repeaters with older firmware neither gains nor loses much. It can use a home repeater and [version 2 for private messages](stage-2.md) at once.

## When the network gets too busy

A flood uses airtime everywhere it goes. Every group message, every advert and every first message to a new contact takes up airtime on every channel that it reaches. In [simulations with up to 1,000 repeaters](large-networks.md), adding repeaters made this worse, not better. The four parts of the proposal alone didn't solve it.

**With the new firmware,** each repeater [limits floods by itself](large-networks.md#the-flood-limit). It measures how much of the time the channel is in use. The busier the channel, the fewer repeaters a flood may already have crossed if your repeater is to relay it. In a quiet network, no flood gets as far as the limit, and nothing changes. Nothing has to be set by hand. The limit works best if most repeaters have it. `get flood.auto` shows how busy the channel is at your repeater, and how far group messages may travel at the moment.

**What you can do today,** with any firmware:

- **Agree on a region** with the other owners in your area. Ask people to select the region in their app as the default for everything they send. Messages to somebody outside the region then arrive only over a known route.
- **Set `flood.max.unscoped` to a small number,** for example 3 or 5. This limits the floods of people who haven't selected a region.
- **Send adverts rarely,** and keep `flood.max.advert` low.

Regions can still be used with the new firmware, where people want a fixed border.

**Signs of a network that is too busy:** apps often show that no repeater was heard passing on a message, and your repeater receives packets for more than a quarter of the time.

## When to change a setting

You can send these commands through the app's remote management, or over USB. All settings are listed in the [register of settings](settings.md).

| Situation | Command |
|---|---|
| Radios that only listen depend on your repeater, such as pagers, displays, or receivers without a transmitter | `set relay.cancel off` |
| Somebody with older firmware depends on your repeater and rarely transmits | `set relay.cancel off` |
| Others hear your repeater, but your repeater doesn't hear them | `set relay.cancel off` |
| In an emergency or event network, no relay should be left out | `set relay.cancel off` |
| You are testing and don't want to wait 15 hours after a start | `set relay.cancel now` |
| Your repeater shouldn't tell its neighbors which repeaters it hears | `set maps off`. Your repeater then relays everything, and it can't be used for detours |
| Group messages should travel further, even if more private messages get lost | `set flood.busy 80`, or `set flood.auto off` for no limit |
| Private messages matter most | `set flood.busy 40` |
| You want to set `txdelay` and `rxdelay` yourself | `set relay.timing manual` |
| Your repeater shouldn't forward native version 2 packets | `set v2.native off`. Private messages then pass your repeater wrapped in version 1 packets |

A **bridge** needs no setting. It receives every packet, even if the radio leaves out a relay. The two sides of a bridge can have different firmware.

## What to look at

| Command | What it shows |
|---|---|
| `get maps` | Each neighbor, how well you hear it, and how well it hears you |
| `get relay.cancel` | The setting, how many people depend on your repeater, how many relays were left out, and how long the repeater still relays everything after a start |
| `get detours` | How many packets were sent around a repeater that didn't respond |
| `get flood.auto` | How much of the last minute the channel was in use, how many repeaters a group message may have crossed at the moment, and how many floods were not relayed because of the limit |
| `get flood.resend` | How often a flood was sent again because no other repeater was heard relaying it |
| `get v2.native` | How many of the repeaters that yours has heard can [forward native version 2 packets](stage-2.md#when-to-use-native-packets) |
| `get antenna` | The height and gain that your adverts state |

Two numbers will be lower than today, although nothing is wrong: the number of packets that your repeater sends, and the number of repeaters that apps show under "heard by".

## Length of IDs in paths

The person who sends a message chooses the length of the repeater IDs in its path, with `path.hash.mode` on the companion (since firmware 1.14). Repeaters choose the length only for their own adverts.

**Firmware 1.13 and older drops every packet with IDs of 2 or 3 bytes.** In a [list by MeshMapper](https://meshmapper.net/global_leaderboard.php), read in December 2026, 89% of 86,207 repeaters had been seen using longer IDs. So up to 11% may still have older firmware. An area should check its own repeaters before its members change this setting.

With 1-byte IDs, two neighbors often have the same ID. A repeater then treats such an ID only as a hint, and it relays more often than necessary. The simulations show no clear advantage of longer IDs:

<!-- table: short_ids_final -->
| Hubs, medium traffic | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| Current firmware | 70% | 63% | 42% | 59% | 48% | 12% |
| Parts 1 and 2, 1-byte IDs | 75% | 68% | 56% | 83% | 72% | 16% |
| Parts 1 and 2, 2-byte IDs | 74% | 66% | 54% | 82% | 72% | 16% |
<!-- end -->

In any case, it helps to use a key whose first byte is different from the first byte of your neighbors' keys.
