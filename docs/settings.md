# Register of settings

This page lists every setting that the proposal adds or changes, and says **who has to do something about it**. The aim is that nobody has to: the defaults must be right for nearly everyone, because today's phone apps can't show new settings, and many owners will never look.

**Labels**

| Label | Meaning |
|---|---|
| 🟢 **Automatic** | No setting. The firmware decides by itself |
| 🟡 **Command** | The default suits nearly everyone. It can be changed with a text command and needs no new app: for repeaters and room servers through remote management or USB, for companions through their [command line](https://github.com/meshcore-dev/MeshCore/blob/main/docs/companion_cli.md) (since firmware 1.18), where the app offers it. Which apps do hasn't been checked |
| 🟠 **App: nice to have** | Works without the app. A change in the app would make it clearer or easier |
| 🔴 **App: required** | Can't be used until the apps support it |

**State:** *prototype* = in the [test firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype). *Older version* = there, but not as described here. *Planned* = not written yet.

## Rules for new settings

1. **A default that suits nearly everyone.** If the right value depends on the place, the firmware has to find it out.
2. **"Off" means today's behaviour,** and is safe in any network.
3. **Every setting has a text command,** so that it can be reached without a new app.
4. **Existing commands keep their form.** `get txdelay` still answers with a plain number, even if that number isn't used, because apps read it.
5. **Something that needs an app must not be needed for safety.** Until the apps support it, the firmware has to do the safe thing by itself.

## Repeaters

| Setting | Default | Label | What it does | State |
|---|---|---|---|---|
| Hop retries, number and timing | from the traffic | 🟢 Automatic | Sends a packet again if the next repeater stays silent | prototype |
| Detours | on | 🟢 Automatic | Goes around a silent repeater | prototype |
| Who relays first | from the maps | 🟢 Automatic | Replaces `txdelay` and `rxdelay` for floods | planned |
| Home repeater | when a radio asks | 🟢 Automatic | Never leaves out a relay while somebody depends on it | older version |
| Bridge gets every packet | on | 🟢 Automatic | Also if the relay on the radio is left out | planned |
| Limits for waiting | from the packet length | 🟢 Automatic | Right for slow and fast radio settings alike | older version |
| `relay.cancel` | `auto` | 🟡 Command | `auto`: leaves out a relay if every neighbour is covered. `off`: relays everything | older version, also with `on` and `quiet`, which are to be removed |
| `maps` | `on` | 🟡 Command | Tells neighbours whom you hear. `off` also switches off what depends on it | planned. Today it's always on |
| `relay.timing` | `auto` | 🟡 Command | `manual` brings `txdelay` and `rxdelay` back | planned |
| `cad` (exists) | **`on`**, was `off` | 🟡 Command | Channel sensing. Switched on once when the firmware is updated, and then left as the owner sets it | planned. The prototype keeps `off` |
| `txdelay`, `rxdelay` (exist) | unchanged | 🟠 App: nice to have | Not used while `relay.timing` is `auto`. An app that shows them should say so | planned |
| `v2.native` | `on` | 🟡 Command | Lets this repeater take part in stage 3 | planned |
| `get maps`, `get detours`, `get relay.cancel` | | 🟠 App: nice to have | Text for now. Good material for a screen that shows links and dependents | prototype |

## Companions

| Setting | Default | Label | What it does | State |
|---|---|---|---|---|
| Retry timers and attempts | by the repeaters around | 🟢 Automatic | New timers where at least half of the repeaters are new, else today's. The app gets the time to wait from the firmware, as today | older version |
| Version 2 for private messages | per contact | 🟢 Automatic | As soon as both have it. No way back to version 1 without a signed advert | prototype |
| Key renewal | per contact | 🟢 Automatic | [Fresh keys](v2-spec.md#7-key-renewal) now and then | planned |
| Native version 2 | by area | 🟢 Automatic | [Stage 3](stage-2.md#when-an-area-switches-over) | planned |
| `v2` | `on` | 🟡 Command | Sends private messages in version 2 | prototype |
| `home.repeater` | `auto` | 🟡 Command, 🟠 App: nice to have | Tells the best repeater that you depend on it. `off` for those who don't want to transmit unasked, about twice a day | older version, always on |
| `cad` | **`on`** | 🟡 Command | Channel sensing | planned |

## What the apps would have to add

| What | Label | Until then |
|---|---|---|
| **Secure group channels:** create one, share its key (32 bytes and a type) as a link or QR code, see which members are ready | 🔴 App: required | Groups stay in version 1. Nothing breaks |
| **Signed group messages:** switch it on for a channel, and show who really wrote something | 🔴 App: required | As today, anybody in a channel can use any name |
| **Show that a message was secure,** for example with a lock | 🟠 App: nice to have | Companions with a screen show `[v2]` |
| **"This contact has started over"**: the other radio has lost its keys and begins anew | 🟠 App: nice to have, but important for security | Shown on the radio's screen. Without one, only the command line shows it |
| **"This contact has gone back to old firmware"** | 🟠 App: nice to have | As above |
| **"Heard by N repeaters"**: explain that fewer is normal now | 🟠 App: nice to have | May look like worse reception |
| **Dim `txdelay` and `rxdelay`** while the timing is automatic | 🟠 App: nice to have | The values can be changed, but do nothing |
| **Switches for `relay.cancel`, `maps`, `home.repeater` and `v2.native`** | 🟠 App: nice to have | Text commands |
| **A map of links** from `get maps`, to help with planning | 🟠 App: nice to have | Text |

Only the first two need an app before they can be used at all, and both belong to the last part of version 2.

A message for the user that no app shows is a weak spot. Two of the notices above matter for security. The device screen helps those who have one. For everybody else, the companion protocol needs a way to send a notice that belongs to a chat. That is worth agreeing on with the app's developers early.
