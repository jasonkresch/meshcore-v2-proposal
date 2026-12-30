# Register of settings

This page lists every setting that the proposal adds or changes, and says **who has to do something about it**. The aim is that nobody has to: the defaults must be right for nearly everyone, because today's phone apps can't show new settings, and many owners will never look.

**Labels**

| Label | Meaning |
|---|---|
| 🟢 **Automatic** | No setting. The firmware decides by itself |
| 🟡 **Command** | The default suits nearly everyone. It can be changed with a text command and needs no new app: for repeaters and room servers through remote management or USB, for companions through their [command line](https://github.com/meshcore-dev/MeshCore/blob/main/docs/companion_cli.md) (since firmware 1.18), where the app offers it. Which apps do hasn't been checked |
| 🟠 **App: nice to have** | Works without the app. A change in the app would make it clearer or easier |
| 🔴 **App: required** | Can't be used until the apps support it. At present, nothing has this label |

Everything on this page is in the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype), unless it says *planned*. Nothing of it has been tested on radios yet.

## Rules for new settings

1. **A default that suits nearly everyone.** If the right value depends on the place, the firmware has to find it out.
2. **"Off" means today's behaviour,** and is safe in any network.
3. **Every setting has a text command,** so that it can be reached without a new app.
4. **Existing commands keep their form.** `get txdelay` still answers with a plain number, even if that number isn't used, because apps read it.
5. **Something that needs an app must not be needed for safety.** Until the apps support it, the firmware has to do the safe thing by itself.

## Repeaters

| Setting | Default | Label | What it does |
|---|---|---|---|
| Hop retries, number and timing | from the traffic | 🟢 Automatic | Sends a packet again if the next repeater stays silent |
| Detours | on | 🟢 Automatic | Goes around a silent repeater |
| Who relays first | from the maps | 🟢 Automatic | Replaces `txdelay` and `rxdelay` for floods |
| Home repeater | when a radio asks | 🟢 Automatic | Never leaves out a relay while somebody depends on it |
| First 15 hours after a start | | 🟢 Automatic | Leaves out nothing until it knows who depends on it |
| Bridge gets every packet | on | 🟢 Automatic | Also if the relay on the radio is left out |
| Passing on unknown versions | like group messages | 🟢 Automatic | Keeps the way open for later versions. `flood.max` and the flood limit apply |
| `relay.cancel` | `auto` | 🟡 Command | `auto`: leaves out a relay if every neighbour is covered. `off`: relays everything. `now`: `auto` without the first 15 hours, until the next start, for tests |
| `maps` | `on` | 🟡 Command | Tells neighbours whom you hear. `off` also switches off what depends on it. `send.map` sends one at once |
| `relay.timing` | `auto` | 🟡 Command | `manual` brings `txdelay` and `rxdelay` back |
| `cad` (exists) | **`on`**, was `off` | 🟡 Command | Channel sensing. Switched on once at the first start after the update, and then left as the owner sets it |
| `txdelay`, `rxdelay` (exist) | unchanged | 🟠 App: nice to have | Not used for floods while `relay.timing` is `auto`. An app that shows them should say so |
| `flood.auto` | `on` | 🟡 Command | [Passes on floods that have crossed fewer repeaters while the channel is busy](large-networks.md#the-automatic-limit). `off`: as today |
| `flood.busy` | `60` | 🟡 Command | At this use of the channel, in percent, a group message may have crossed 3 repeaters. Lower protects private messages more, higher lets group messages travel further |
| `flood.resend` | `on` | 🟡 Command | [Better start](large-networks.md#what-was-simulated): sends a flood once more if it came straight from its sender and no other repeater is heard passing it on |
| `flood.max`, `flood.max.unscoped`, `flood.max.advert` (exist) | unchanged | 🟡 Command | Stay as upper limits. The automatic limit can only be lower |
| `antenna.height`, `antenna.gain` | not stated | 🟡 Command, 🟠 App: nice to have | Metres above the ground, and dBi, sent in adverts for maps. **Please enter the height.** A device with GPS that shares its position sends its altitude by itself |
| `v2.native` | `on` | 🟡 Command | Lets private messages pass this repeater as [native version 2 packets](stage-2.md#when-to-use-native-packets). `off`: they are carried inside version 1 |
| `get maps`, `get detours`, `get relay.cancel`, `get flood.auto`, `get v2.native` | | 🟠 App: nice to have | Text for now. Good material for a screen that shows links, dependents, how busy the channel is, and which repeaters are ready |

## Companions

| Setting | Default | Label | What it does |
|---|---|---|---|
| Retry timers and attempts | by the repeaters around | 🟢 Automatic | New timers where at least half of the repeaters are new, else today's. The app gets the time to wait from the firmware, as today |
| Version 2 for private messages | per contact | 🟢 Automatic | As soon as both have it. No way back to version 1 without a signed advert |
| `flood.resend` | `on` | 🟡 Command | Better start for floods: [sends the same packet again](large-networks.md#what-was-simulated) if no repeater is heard passing it on, at most twice. Where there are no repeaters, `off` saves battery |
| Key renewal | per contact | 🟢 Automatic | [Fresh keys](v2-spec.md#7-key-renewal) soon after first contact, then every 30 days or 1,000 messages |
| Native version 2, only for private messages | learnt for each contact | 🟢 Automatic | [By the receipts](stage-2.md#when-to-use-native-packets). Without one, the next attempt is carried inside version 1 |
| `path.hash.mode` (exists) | unchanged, 1 byte | 🟡 Command | Length of the IDs in paths. Also applies to version 2 messages inside version 1. Firmware 1.13 and older [drops longer ones](operators.md#length-of-ids-in-paths) |
| **Secure group channel** | by its name | 🟢 Automatic | A channel whose name begins with `v2:` uses version 2, and with `v2s:` it is signed as well. The name is part of the link or QR code, so [today's apps can create and share one](v2-spec.md#10-groups) |
| `v2` | `on` | 🟡 Command | Sends private messages in version 2 |
| `v2.native` | `on` | 🟡 Command | `off`: never sends native version 2 packets |
| `v2.flood` | `auto` | 🟡 Command, 🟠 App: nice to have | How the first flood of a private message is sent. `v1`: always carried inside version 1, which every repeater passes on. `v2`: always native, which finds better routes, but ends at older repeaters. `auto`: whichever works for this contact |
| `v2.restart <name>` | | 🟡 Command | Begins anew with a contact, if messages can't be read any more |
| `home.repeater` | `auto` | 🟡 Command, 🟠 App: nice to have | Tells the best repeater that you depend on it. `off` for those who don't want to transmit unasked, about twice a day |
| `cad` | **`on`**, was `off` | 🟡 Command | Channel sensing |

Room servers and sensors have hop retries, channel sensing, the better start and the home repeater, all automatic. A room server that relays also has the limit for floods. Logins, requests and telemetry still use version 1 (*planned*).

## What the apps would have to add

| What | Label | Until then |
|---|---|---|
| **A switch "secure" and "signed" when creating a channel,** instead of a name that begins with `v2:` or `v2s:` | 🟠 App: nice to have | Type the prefix. Members with older firmware see nothing of such a channel, so the app should also show who is ready |
| **Choose how far a message goes,** for example only to the surroundings | 🟠 App: nice to have | Repeaters limit it by themselves when the channel is busy. Regions exist already |
| **Show that a message was secure,** for example with a lock | 🟠 App: nice to have | Companions with a screen show `[v2]` |
| **Notices about a contact:** its radio has started over with new keys, or has gone back to older firmware | 🟠 App: nice to have, but important for security | They appear in the chat with that contact, as a message that begins with "[Notice from your own radio]" |
| **"Heard by N repeaters"**: explain that fewer is normal now | 🟠 App: nice to have | May look like worse reception |
| **Dim `txdelay` and `rxdelay`** while the timing is automatic | 🟠 App: nice to have | The values can be changed, but do nothing |
| **Switches for `relay.cancel`, `maps`, `home.repeater` and `v2.native`** | 🟠 App: nice to have | Text commands |
| **Choice between version 1 and version 2 for the flood of a single message** | 🟠 App: nice to have | The firmware decides, or `set v2.flood` for all messages |
| **Height and gain of antennas on maps,** with lines of sight and areas without coverage | 🟠 App: nice to have | The fields are in the adverts. The companion hands them to the app only as part of the raw packet |
| **A map of links** from `get maps`, to help with planning | 🟠 App: nice to have | Text |

**Nothing needs a new app any more.** Earlier drafts said that secure channels did. Two workarounds changed that: the channel's name says that it is secure, and notices arrive as messages. Both do their job, but neither is pretty. A notice that looks like a message could also be imitated by the contact itself, so the companion protocol should get a proper way to send one. That is worth agreeing on with the app's developers early.
