# Stage 2: ship version 2 switched off

Nodes learn to read version 2 and to relay packets they cannot read. Private messages can use version 2 at once, carried inside version 1 packets. Nothing else changes until enough repeaters are ready.

## How old repeaters treat new packets

Tested by compiling the real packet code of v1.9.1, v1.11.0, v1.13.0, v1.14.1, v1.17.0 and v1.19.0. All six behave the same. Repeat it with [`tests/run.sh`](../tests).

| Packet | Flood | Routed |
|---|---|---|
| Marked with a newer version number | dropped | dropped |
| New packet type with a version 1 header | dropped | forwarded |
| **Version 2 message inside a version 1 group data packet** | **forwarded** | **forwarded** |
| Advert with capability bits | read correctly and forwarded | not tested |

## What ships

1. **Reading version 2**, both as such and inside version 1. See the [specification](v2-spec.md).
2. **Relaying newer versions unread**, from the route and the last 8 bytes only. [Patch 0003](../patches). A share of airtime should be set as a limit, so that unknown packets cannot crowd out the rest. The patch does not have this yet.
3. **Capability bits in adverts.** [Patch 0004](../patches).
4. **The carrier marker**, reserved so that nobody else uses it. [Patch 0005](../patches).

### Capability field

The first of the two spare 2-byte advert fields. Firmware since May 2025 reads past it. It uses 2 of the 32 bytes that adverts have for name, position and type.

| Bits | Meaning |
|---|---|
| 0-3 | newest packet version the node can read (0 = not stated) |
| 4 | relays packets of versions it cannot read |
| 5 | reads version 2 inside version 1 |
| 6 | owner allows native version 2 |
| 7-15 | reserved, zero |

The second spare field could hold height above ground and antenna gain, as an option for fixed repeaters. Apps could combine them with terrain maps to plan sites and suggest routes. Measured signal should always win over such a prediction.

## Each feature waits only for those it depends on

| Feature | Who must be ready | Turns on |
|---|---|---|
| Secure private messages and receipts | the two people | as soon as each has the other's version 2 advert. Works through old repeaters |
| Secure group channel | every member | when the channel's owner creates a version 2 channel. The app shows who is ready |
| Hop receipts and detours | two neighbouring repeaters | as soon as they hear each other's map |
| Native version 2 on a known route | every repeater on it | per route, from their adverts |
| Native version 2 floods | most repeaters in the area | per area, by the rules below |
| Ending version 1 | everyone | never automatically |

## The threshold for an area

![People reached by a native version 2 flood, by share of repeaters that can relay it](figures/native-threshold.png)

With 60% of repeaters ready, a native flood reaches 95% of people in a sparse area and 99% in a dense one, in the model. With all of them ready it is 99% in both. Below about 40%, sparse areas lose people quickly. So a trial starts at 60%.

The count alone is not enough. The model spreads upgrades evenly, but one old hilltop repeater can matter more than ten others. The trial measures the real network before anything depends on it.

```mermaid
stateDiagram-v2
    direction LR
    Dormant --> Trial: 60% of repeaters ready for 7 days
    Trial --> On: native adverts arrive 95% as often for 7 days
    On --> Trial: below 85%
    Trial --> Dormant: below 50% ready
    On --> Dormant: below 50% ready
```

Each node decides for itself, once a day, from what it hears. No server, vote or synchronised clock is involved.

| State | Private messages | Group messages | Adverts from repeaters |
|---|---|---|---|
| Dormant | v2 inside v1 | v1 | v1 |
| Trial | v2 inside v1 | v1 | one in four as native v2 |
| On | native v2 first, then inside v1 | native v2 on v2 channels, v1 on v1 channels | one in four as native v2 |

Rules that keep this honest:

- **Count repeaters that do work.** Readiness is the share of repeaters whose IDs appear in the paths of received packets in the past week, and that advertise bits 4 and 6. Made-up or abandoned repeaters carry no weight. If a ready and an unready repeater share an ID, neither counts. At least 3 must be seen.
- **Measure arrivals.** Repeaters send adverts anyway, about every 47 hours, so the trial adds no airtime. Old nodes miss one advert in four meanwhile. At least 50 native adverts must be counted, so small areas take longer than a week.
- **Fail safe.** A private message sent natively and not confirmed is repeated inside version 1. Group messages have no receipts, so they stay in version 1 until the area is on. A channel can still be set to version 1 packets if some members sit behind an old repeater.
- **Owners decide.** Clearing bit 6 keeps a repeater out of the count, and keeps the node itself dormant.
- **No way back.** After a contact has sent one valid version 2 message, version 1 messages in that contact's name are refused until the user resets the contact.

[`mcv2_activation.h`](../reference/cpp/mcv2_activation.h) implements these rules, with tests.

Version 1 traffic is relayed as before in every state.
