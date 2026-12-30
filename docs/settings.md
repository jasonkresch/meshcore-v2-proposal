# Register of settings

This page lists every setting that the proposal adds or changes. For each setting, it says **who has to do something about it**. It is written for app developers, firmware developers and repeater owners.

The aim is that nobody has to do anything. The defaults must be right for nearly everyone, because today's phone apps can't show new settings, and many owners will never look at them.

Everything on this page is in the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype), unless it says *planned*. None of it has been tested on radios yet.

## Labels

Each setting has one or more of these labels:

| Label | Meaning |
|---|---|
| 🟢 **Automatic** | There is no setting. The firmware decides by itself |
| 🟡 **Command** | The default suits nearly everyone. The setting can be changed with a text command, without a new app. For repeaters and room servers, the command is sent through remote management or over USB. For companions, it is sent through the companion's [command line](https://github.com/meshcore-dev/MeshCore/blob/main/docs/companion_cli.md) (since firmware 1.18), where the app offers it. Which apps offer it hasn't been checked |
| 🟠 **App: nice to have** | It works without a change in the app. A change in the app would make it clearer or easier to use |
| 🔴 **App: required** | It can't be used until the apps support it. At present, nothing has this label |

## Rules for new settings

1. **The default must suit nearly everyone.** If the right value depends on the place, the firmware has to find it out by itself.
2. **"Off" means the behavior of today's firmware,** and it is safe in any network.
3. **Every setting has a text command,** so that it can be changed without a new app.
4. **Existing commands keep their form.** For example, `get txdelay` still answers with a plain number, even if that number isn't used any more, because apps read it.
5. **Nothing that needs an app may be needed for safety.** Until the apps support something, the firmware has to do the safe thing by itself.

## Repeaters

| Setting | Default | Label | What it does |
|---|---|---|---|
| Hop retries: number and timing | Set from the traffic | 🟢 Automatic | Sends a packet again if the next repeater stays silent |
| Detours | On | 🟢 Automatic | Sends a packet around a repeater that stays silent |
| Relay order | Set from the maps | 🟢 Automatic | Decides which repeater relays a flood first. Replaces `txdelay` and `rxdelay` for floods |
| Home repeater | When a radio asks | 🟢 Automatic | A home repeater never leaves out a relay while somebody depends on it |
| The first 15 hours after a start | | 🟢 Automatic | The repeater leaves out no relays until it knows who depends on it |
| A bridge receives every packet | On | 🟢 Automatic | Also if the radio leaves out a relay |
| Forwarding packets of newer versions | Treated like group messages | 🟢 Automatic | Keeps the way open for later versions. `flood.max` and the flood limit apply to these packets |
| `relay.cancel` | `auto` | 🟡 Command | `auto`: leaves out a relay if all neighbors are covered. `off`: relays everything. `now`: like `auto`, but without the first 15 hours, until the next start. This is meant for tests |
| `maps` | `on` | 🟡 Command | Tells the neighbors which repeaters this repeater hears. `off` also turns off everything that depends on the maps. `send.map` sends a map at once |
| `relay.timing` | `auto` | 🟡 Command | `manual` brings back `txdelay` and `rxdelay` |
| `cad` (exists today) | **`on`**, was `off` | 🟡 Command | Channel sensing. The firmware turns it on once, at the first start after the update. After that, it stays as the owner sets it |
| `txdelay`, `rxdelay` (exist today) | Unchanged | 🟠 App: nice to have | Not used for floods while `relay.timing` is `auto`. An app that shows these values should say so |
| `flood.auto` | `on` | 🟡 Command | The [flood limit](large-networks.md#the-flood-limit): while the channel is busy, the repeater relays only floods that have crossed fewer repeaters. `off`: as today |
| `flood.busy` | `60` | 🟡 Command | The channel use, in percent, at which a group message may have crossed 3 repeaters. A lower value protects private messages more. A higher value lets group messages travel further |
| `flood.resend` | `on` | 🟡 Command | [Flood resend](large-networks.md#what-was-simulated): the repeater sends a flood once more if it came directly from its sender and no other repeater is heard relaying it |
| `flood.max`, `flood.max.unscoped`, `flood.max.advert` (exist today) | Unchanged | 🟡 Command | Stay as upper limits. The flood limit can only make them lower |
| `antenna.height`, `antenna.gain` | Not stated | 🟡 Command, 🟠 App: nice to have | The height of the antenna in meters above the ground, and its gain in dBi. Both are sent in adverts, for maps. **Please enter the height.** A device with GPS that shares its position sends its altitude automatically |
| `v2.native` | `on` | 🟡 Command | Lets private messages pass this repeater as [native version 2 packets](stage-2.md#when-to-use-native-packets). `off`: they pass wrapped in version 1 packets |
| `get maps`, `get detours`, `get relay.cancel`, `get flood.auto`, `get v2.native` | | 🟠 App: nice to have | These show text for now. They are good material for an app screen that shows links, the people who depend on the repeater, how busy the channel is, and which repeaters can forward native packets |

## Companions

| Setting | Default | Label | What it does |
|---|---|---|---|
| Timeouts and attempts | Set by the repeaters around | 🟢 Automatic | New timeouts where at least half of the repeaters have been updated, otherwise today's. The app gets the time to wait from the firmware, as it does today |
| Version 2 for private messages | For each contact | 🟢 Automatic | Used as soon as both radios have it. There is no way back to version 1 without a signed advert |
| `flood.resend` | `on` | 🟡 Command | Flood resend: [sends the same packet again](large-networks.md#what-was-simulated) if no repeater is heard relaying it, at most twice. Where there are no repeaters, `off` saves battery |
| Key renewal | For each contact | 🟢 Automatic | [New keys](v2-spec.md#7-key-renewal) soon after the first contact, then every 30 days or every 1,000 messages |
| Native version 2, only for private messages | Learned for each contact | 🟢 Automatic | [Decided by the receipts](stage-2.md#when-to-use-native-packets). If a native attempt isn't confirmed, the next attempt is wrapped in version 1 |
| `path.hash.mode` (exists today) | Unchanged, 1 byte | 🟡 Command | The length of the IDs in paths. This also applies to wrapped version 2 messages. Firmware 1.13 and older [drops longer IDs](operators.md#length-of-ids-in-paths) |
| **Secure group channel** | Set by its name | 🟢 Automatic | A channel whose name begins with `v2:` uses version 2. If the name begins with `v2s:`, its messages are also signed. The name is part of the link or QR code, so [today's apps can create and share such a channel](v2-spec.md#10-groups) |
| `v2` | `on` | 🟡 Command | Sends private messages in version 2 |
| `v2.native` | `on` | 🟡 Command | `off`: never sends native version 2 packets |
| `v2.flood` | `auto` | 🟡 Command, 🟠 App: nice to have | How the first flood of a private message is sent. `v1`: always wrapped in version 1, which every repeater forwards. `v2`: always native, which finds better routes, but stops at repeaters with older firmware. `auto`: whichever works for this contact |
| `v2.restart <name>` | | 🟡 Command | Starts over with a contact, if messages can't be read any more |
| `home.repeater` | `auto` | 🟡 Command, 🟠 App: nice to have | Tells the best repeater that this radio depends on it. `off` is for people who don't want their radio to transmit unasked, about twice a day |
| `cad` | **`on`**, was `off` | 🟡 Command | Channel sensing |

Room servers and sensors have hop retries, channel sensing, flood resend and home repeaters, all of them automatic. A room server that relays also has the flood limit. Logins, requests and telemetry still use version 1. Version 2 for these is *planned*.

## What the apps would have to add

| What | Label | Until then |
|---|---|---|
| **A "secure" and a "signed" switch when creating a channel,** instead of a name that begins with `v2:` or `v2s:` | 🟠 App: nice to have | People type the prefix. Members with older firmware see nothing of such a channel, so the app should also show which members can read it |
| **A choice of how far a message goes,** for example only to the people nearby | 🟠 App: nice to have | Repeaters limit floods by themselves when the channel is busy. Regions already exist |
| **A sign that a message was sent with version 2,** for example a lock | 🟠 App: nice to have | Companions with a screen show `[v2]` |
| **A sign that a group message was signed by a known contact,** for example a lock or a different color | 🟠 App: nice to have | In a signed channel, the companion shows the sender's name only if the signature matches a contact. Otherwise, it shows the first 2 bytes of the key, followed by "(unknown)" |
| **Notices about a contact:** its radio has started over with new keys, or it has gone back to older firmware | 🟠 App: nice to have, but important for security | The notices appear in the chat with that contact, as a message that begins with "[Notice from your own radio]" |
| **An explanation for "heard by N repeaters"**: a lower number is normal now | 🟠 App: nice to have | A lower number may look like worse reception |
| **Gray out `txdelay` and `rxdelay`** while the relay order is automatic | 🟠 App: nice to have | The values can be changed, but they have no effect |
| **Switches for `relay.cancel`, `maps`, `home.repeater` and `v2.native`** | 🟠 App: nice to have | Text commands |
| **A choice between version 1 and version 2 for the flood of a single message** | 🟠 App: nice to have | The firmware decides, or `set v2.flood` applies to all messages |
| **The height and gain of antennas on maps,** with lines of sight and areas without coverage | 🟠 App: nice to have | The fields are in the adverts. The companion passes them to the app only as part of the raw packet |
| **A map of links** from `get maps`, to help with planning | 🟠 App: nice to have | Text |

**Nothing needs a new app any more.** Earlier drafts said that secure channels did. Two workarounds changed that: the name of a channel says that it is secure, and notices arrive as messages. Both work, but neither is elegant. A notice that looks like a message could also be imitated by the contact itself, so the companion protocol should get a proper way to send notices. This is worth agreeing on with the app developers early.

A contact keeps its identity when its keys are renewed. Only the keys for messages change. The public key in its adverts stays the same, so apps can keep using that key, or its hash, to recognize the contact.
