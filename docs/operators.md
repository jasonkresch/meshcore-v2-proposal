# Guide for repeater owners

This is what changes for you if MeshCore adopts [stage 1](stage-1.md) of the proposal. **None of it is in a MeshCore release.** The [prototype](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) has an earlier version and should not run on a network that people use. The numbers come from simulations, not from the field.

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
| Every repeater relays every flood | A repeater relays only if somebody may need it. It is normal that `packets sent` goes down, by a third or more |
| Your own radio in the house needs luck, if the repeater on your roof hears many others | Your radio makes it its *home repeater*, and that one never leaves out a relay. There is nothing to pair |
| `set cad on` is optional | Channel sensing is on |
| If one repeater on a route fails, people have to wait until their radio floods | Its neighbours send packets around it |
| `neighbors` shows whom you hear | `get maps` also shows how well they hear *you* |

## Where to put repeaters

- **Height still beats number.** The best-connected repeaters do most of the work, and now they also go first.
- **Fill gaps.** Today, more repeaters in a covered area bring nothing and cost airtime. With stage 1 they help a little, but far less than one in the right place. In the model, they stood at random places in the same area:

<!-- table: density_best -->
| Same area, same traffic | Group messages reach: today | Stage 1 | Private, never confirmed: today | Stage 1 | Airtime an hour: today | Stage 1 |
|---|---:|---:|---:|---:|---:|---:|
| 75 repeaters | 74% | 78% | 39% | 16% | 8,174 s | 5,863 s |
| 150 | 74% | 82% | 41% | 10% | 16,867 s | 10,923 s |
| 300 | 73% | 84% | 41% | 6% | 33,901 s | 17,732 s |
<!-- end -->

- **A second repeater near an important one is a good spare.** It stays silent most of the time, uses little power, and takes over if the first one fails.
- **A repeater on your roof for your own radio** is still a good idea. To the rest of the network, it now costs less.
- **Two repeaters on one mast with directional antennas** work. Each one goes by its own neighbours, so neither stays silent for people that only it can reach.
- **Links that work in one direction only** deserve attention. If others hear you but you don't hear them, you can't know that they depend on you. Improve the antenna, or use `relay.cancel off`.

## In which order to update

On a network with hubs, where the rest still runs today's firmware:

<!-- table: changeover -->
| Who has updated | Group messages reach | Worst served | Private: confirmed in 30 s | Never confirmed | Group message takes | Airtime | Lose over 5 points |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nobody has updated | 74% | 66% | 43% | 41% | 4.8 s | 100% |  |
| Companions only | 74% | 64% | 42% | 39% | 4.7 s | 95% | 11% |
| A quarter of all, at random | 73% | 65% | 44% | 37% | 4.8 s | 95% | 12% |
| A quarter, the best-connected repeaters first | 75% | 66% | 42% | 31% | 6.1 s | 93% | 5% |
| Half | 76% | 66% | 46% | 31% | 5.3 s | 88% | 7% |
| Three quarters | 78% | 71% | 48% | 20% | 5.7 s | 80% | 0% |
| All repeaters, no companions | 79% | 73% | 56% | 20% | 6.8 s | 75% | 0% |
| **Everybody** | 82% | 74% | 56% | 10% | 6.1 s | 65% | 0% |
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
| You don't want to tell the neighbours whom you hear | `set maps off`. Your repeater then relays everything, and nobody can use it for a detour |
| You know exactly what you're doing with `txdelay` and `rxdelay` | `set relay.timing manual` |
| Your repeater should not take part in native version 2 (stage 3) | `set v2.native off` |

A **bridge** needs no setting. It gets every packet, even if the relay on the radio is left out.

## What to look at

| Command | Shows |
|---|---|
| `get maps` | each neighbour, how well you hear it and how well it hears you |
| `get relay.cancel` | the setting, how many radios call you their home repeater, and how many relays were left out |
| `get detours` | how many packets went around a silent repeater |

**Numbers that will look worse, but aren't:** apps that count how often a message was heard will show fewer repeats, because fewer are sent. The number of packets sent goes down as well.

## Short IDs are fine, longer ones a little better

A repeater has to know which neighbour sent a copy. Many networks still use 1-byte IDs in paths, and with 20 neighbours, two of them often share one. Then the copy counts for neither, and more relays are sent than necessary. That costs little:

<!-- table: short_ids -->
| Hubs, medium traffic | Group messages reach | Private: confirmed in 30 s | Never confirmed | Airtime |
|---|---:|---:|---:|---:|
| Today's firmware | 74% | 43% | 41% | 100% |
| Stage 1, longer IDs | 82% | 56% | 10% | 65% |
| Stage 1, 1-byte IDs | 80% | 55% | 11% | 66% |
<!-- end -->

The size of the IDs is chosen by whoever sends a message, so this is up to companions (`path.hash.mode`, since firmware 1.14). Repeaters choose it for their own adverts. Firmware 1.13 and older drops packets with longer IDs, so an area should agree before it changes. What you can do in any case: use a key whose first byte none of your neighbours has.
