# Guide for repeater owners

This is what changes for you if MeshCore adopts [stage 1](stage-1.md) of the proposal. **None of it is in a MeshCore release.** The [prototype](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) has all of it, but it hasn't been tried on radios yet and should not run on a network that people use. The numbers come from simulations, not from the field.

## The short version

- **Update, and leave the settings alone.** Your identity, name, password, frequency, regions and limits stay as they are.
- **Hand-tuned delays are no longer used.** Repeaters work out by themselves who goes first.
- **Update well-connected repeaters first,** and repeaters before companions.
- **Put new repeaters where coverage is missing.** Extra ones in a covered area do less harm than today, but still don't help.
- **A few special cases need one command.** They are [below](#when-to-change-a-setting).

## What changes

| Today | With stage 1 |
|---|---|
| High sites are often [given a longer `txdelay`](https://meshcorelearning.org/tuning-repeater-settings/), so that local repeaters go first | **The opposite happens, by itself.** The repeater that can reach the most others goes first. `txdelay` and `rxdelay` are kept but not used, unless you set `relay.timing manual` |
| Redundant repeaters are switched off or set to `repeat off`, to save airtime | They can stay on. They stay silent as long as others cover their neighbours, and step in when one of those fails |
| Every repeater relays every flood | A repeater relays only if somebody may need it. It is normal that `packets sent` goes down, above all if others stand close by |
| Your own radio in the house needs luck, if the repeater on your roof hears many others | Your radio makes it its *home repeater*, and that one never leaves out a relay. There is nothing to pair |
| `set cad on` is optional | Channel sensing is on |
| If one repeater on a route fails, people have to wait until their radio floods | Its neighbours send packets around it |
| A repeater does the same from its first minute on | **For 15 hours after every start it relays everything,** until it knows who depends on it. So a repeater that restarts often saves less |
| `neighbors` shows whom you hear | `get maps` also shows how well they hear *you* |

## Where to put repeaters

- **Height still beats number.** The best-connected repeaters do most of the work, and now they also go first.
- **Fill gaps.** Today, more repeaters in a covered area bring nothing and cost airtime. With stage 1 they help a little, but far less than one in the right place. In the model, they stood at random places in the same area. Higher is better in every column:

<!-- table: density_final -->
| Today → stage 1 | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| 75 repeaters | 71% → 75% | 62% → 66% | 46% → 57% | 61% → 76% | 49% → 67% | 23% → 27% |
| 150 | 70% → 75% | 63% → 68% | 42% → 56% | 59% → 83% | 48% → 72% | 12% → 16% |
| 300 | 69% → 75% | 64% → 70% | 39% → 47% | 57% → 91% | 45% → 76% | 6% → 8% |
<!-- end -->

- **A second repeater near an important one is a good spare.** Once it knows its neighbours, it stays silent most of the time, uses little power, and takes over if the first one fails.
- **A repeater on your roof for your own radio** is still a good idea. To the rest of the network, it now costs less.
- **Two repeaters on one mast with directional antennas** work. Each one goes by its own neighbours, so neither stays silent for people that only it can reach.
- **Links that work in one direction only** deserve attention. If others hear you but you don't hear them, you can't know that they depend on you. Improve the antenna, or use `relay.cancel off`.

## In which order to update

On a network with hubs, where the rest still runs today's firmware. Higher is better in every column:

<!-- table: update -->
| Who has updated | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nobody | 70% | 63% | 42% | 59% | 48% | 12% |  |
| Companions only | 71% | 64% | 45% | 64% | 47% | 12% | 99% |
| A quarter of all, at random | 70% | 63% | 44% | 65% | 51% | 12% | 98% |
| A quarter, the best-connected repeaters first | 72% | 64% | 46% | 65% | 55% | 12% | 99% |
| Half | 72% | 64% | 43% | 63% | 56% | 13% | 99% |
| Three quarters | 72% | 64% | 46% | 73% | 62% | 14% | 99% |
| All repeaters, no companions | 74% | 67% | 57% | 77% | 62% | 15% | 100% |
| **Everybody** | 75% | 68% | 56% | 83% | 72% | 16% | 100% |
<!-- end -->

1. **Repeaters first.** They bring most of the gain, even if all companions stay as they are.
2. **Well-connected ones before the others.** Fewer messages get lost from the first quarter on. Group messages take a little longer in the meantime.
3. **Companions whenever people like.** Updated companions among old repeaters neither gain nor lose much. They become useful as home-repeater users and for [secure private messages](stage-2.md) right away.

## When to change a setting

You send these commands like any others, through the app's remote management or over USB. All settings are in the [register](settings.md).

| Your situation | Command |
|---|---|
| Radios that only listen depend on your repeater: pagers, displays, receivers without a transmitter | `set relay.cancel off` |
| Others hear you, but you can't hear them | `set relay.cancel off` |
| Emergency or event networks where nothing may be left out | `set relay.cancel off` |
| You are testing, and don't want to wait 15 hours until relays are left out | `set relay.cancel now` |
| You don't want to tell the neighbours whom you hear | `set maps off`. Your repeater then relays everything, and nobody can use it for a detour |
| You know exactly what you're doing with `txdelay` and `rxdelay` | `set relay.timing manual` |
| Your repeater should not take part in native version 2 (stage 3) | `set v2.native off` |

A **bridge** needs no setting. It gets every packet, even if the relay on the radio is left out.

## What to look at

| Command | Shows |
|---|---|
| `get maps` | each neighbour, how well you hear it and how well it hears you |
| `get relay.cancel` | the setting, how many people depend on you, how many relays were left out, and how long it still relays everything after a start |
| `get detours` | how many packets went around a silent repeater |
| `get v2.native` | how many repeaters around you are ready for version 2, and what that means for your [area](stage-2.md#when-an-area-switches-over) |

**Numbers that will look worse, but aren't:** apps that count how often a message was heard will show fewer repeats, because fewer are sent. The number of packets sent goes down as well.

## Short IDs are fine, longer ones a little better

A repeater has to know which neighbour sent a copy. Many networks still use 1-byte IDs in paths, and with 20 neighbours, two of them often share one. So a repeater takes such an ID as a hint, not as proof, and sends more relays than necessary. Higher is better in every column:

<!-- table: short_ids_final -->
| Hubs, medium traffic | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| Today's firmware | 70% | 63% | 42% | 59% | 48% | 12% |
| Stage 1, 1-byte IDs | 75% | 68% | 56% | 83% | 72% | 16% |
| Stage 1, 2-byte IDs | 74% | 66% | 54% | 82% | 72% | 16% |
<!-- end -->

The size of the IDs is chosen by whoever sends a message, so this is up to companions (`path.hash.mode`, since firmware 1.14). Repeaters choose it for their own adverts. Firmware 1.13 and older drops packets with longer IDs, so an area should agree before it changes. What you can do in any case: use a key whose first byte none of your neighbours has.
