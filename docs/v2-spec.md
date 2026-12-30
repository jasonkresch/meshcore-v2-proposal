# Version 2 specification (draft 9)

**This is a draft for discussion. No cryptographer has reviewed it. Please don't use it to protect real messages.**

This document describes the packets, keys and rules of version 2. There are two implementations in [`reference/`](../reference), one in Python and one in C++, and they agree on the [test vectors](../reference/vectors.txt). If you find a difference between this text and the vectors, please report it.

"Must" marks a rule that other nodes depend on. Values marked *proposed* need agreement from the MeshCore maintainers.

All of it except requests, logins and telemetry also exists as [firmware for testing](https://github.com/jasonkresch/MeshCore/tree/v2-prototype), which passes the same vectors. Writing it changed this draft in several places. The larger ones: counters follow the clock ([section 6](#6-counters)), key renewal is specified in full ([section 7](#7-key-renewal)), the hop field and the reports along a route have exact formats ([section 2](#2-packet-layout)), and groups have a section of their own ([section 10](#10-groups)). Draft 9 makes the tag an HMAC-SHA256 instead of CMAC-based S2V, so that every cryptographic function comes from a standard library ([section 4](#4-encryption)).

## 1. Rules for every version after 1

These let a repeater pass on packets it can't read. [Patch 0003](../patches) implements them.

1. The header byte, region codes, path length and path keep version 1's layout. Header bits 6-7 hold the version minus 1.
2. The **last 8 bytes** of a packet must identify it, and relays must not change them. Repeaters use only these bytes, plus the type, to recognize a repeat and to check the region code. Packets that are never relayed are exempt.
3. Anything between the path and those 8 bytes belongs to the version. Relays that know the version may update it.
4. A repeater that does not know the version adds or removes its own ID in the path, exactly as in version 1, and changes nothing else.
5. Floods of an unknown version count as group messages for `flood.max`, the flood limit and the order of sending.
6. A repeater that knows the version, but not the packet type, passes the packet on too. In version 2, it treats the hop field as described below. New types can then be added later without an update of every repeater.

Header bits 6-7 allow four versions. The last value, `0x03`, is kept for a format with a longer version number, held in the first byte after the path. Repeaters don't need to read it: they pass such packets on like any other version that they don't know.

Rule 2 is there because version 2 relays update a hop field. If other repeaters compared the whole packet, every updated copy would look new to them, and floods would multiply.

A repeater that passes a packet on without understanding it also leaves its link out of the route cost and its ID out of the list of hops passed. Routes through it then look better than they are. That is acceptable for a few stragglers, but it's why such repeaters [don't count as ready](stage-2.md#when-to-use-native-packets).

## 2. Packet layout

```
| header | region codes | path length | path      | hop field | fixed part ......................... |
| 1      | 0 or 4       | 1           | 2 per hop | 1 or more | to, from, counter, ciphertext, tag   |
```

| Field | Bytes | Contents |
|---|---|---|
| Header | 1 | bits 0-1 route type and bits 2-5 packet type; bits 6-7 = `01` |
| Region codes | 0 or 4 | as version 1, but computed over the type and the last 8 bytes |
| Path length | 1 | as version 1. Native packets use 2-byte IDs (`01` in bits 6-7) |
| Path | 2 per hop | flood: repeaters passed so far. Routed: repeaters still to come |
| Hop field | 1, 2, or 1 + 2 per hop passed | flood: route cost. Local flood: route cost, relays still allowed. Routed: number of hops passed (bits 0-5), then their IDs. Bit 7 of that number: somebody has changed the route |
| Fixed part | see below | never changed by relays |

The **route cost** is the expected number of transmissions so far, in eighths, and stops at 255. Each relay adds `1 / p`, where `p` is its estimate of the chance that a packet gets across the link it arrived on (never below 0.05). The firmware looks this up by the signal, in dB above the weakest one that can be decoded: 143 at −6 dB, 58 at −4, 29 at −2, 18 at 0, 13 at 2, 10 at 4, 9 from 6 dB.

### Packet types

| Type | Name | Fixed part |
|---|---|---|
| 0 | Message | to (2), from (2), counter (4), ciphertext, tag (8) |
| 1 | Group message | channel hint (2), from (2), counter (4), ciphertext, tag (8) |
| 2 | Receipt | counter (4), receipt tag (4) |
| 3 | Route return | as Message. The plaintext holds the routes |
| 4 | Route broken | reporting repeater (2), silent repeater (2), first 4 bytes of the affected packet's tag. Routed back to the sender |
| 5 | Reserved for adverts | not used. Adverts are sent in version 1, which everybody reads |
| 6 | Hop receipt | first 4 bytes of the packet's tag, status (1, 0 = has it). Sent to nodes in range only, never relayed |
| 7 | Local flood | the fixed part of a message, unchanged and still sealed as type 0. See [somebody has moved](#8-delivery) |
| 8-15 | Reserved | repeaters pass them on (rule 6) |

"To" and "from" are the first 2 bytes of the public keys. They are only hints, so a node tries every contact that matches.

Counters and times are little-endian, as in version 1.

### How far a flood goes

In a large network, repeaters have to [limit how far floods travel](large-networks.md#the-flood-limit) while the channel is busy. That needs no field of its own. The path says how many repeaters a packet has crossed, and the type says whether it is for one person (0) or for a group (1). A flood to one person may travel further.

- Requests and logins still use version 1, where repeaters see their type. If they move to version 2 one day, they count as messages to one person. A repeater can't tell them from texts then, because the kind is encrypted, and it should stay that way.
- Draft 7 of this document proposed 5 more bytes, with the kind of traffic, a limit set by the sender, and a position. A limit by hops [does not need them](large-networks.md#hops-or-distance).

### Plaintext

The first byte is part of the encrypted text. Its low half says what follows. In private messages and route returns, bit 4 is set if at least half of the repeaters that the sender hears know version 2. The other end uses this to [decide about native floods](stage-2.md#when-to-use-native-packets). Bits 5-7 are reserved: send 0, and ignore them.

| Value | Then |
|---|---|
| 0 | text (UTF-8). For groups |
| 1 | time sent (4), text. For private messages |
| 2, 3 | request, response: same contents as version 1 after its timestamp |
| 4 | route return: path length byte (as in the header, or `FF` to keep the present route), IDs, path length byte of the backup route (0 if there is none), IDs, counter of the message being confirmed (4, or `FFFFFFFF` for none) |
| 5 | signed text, see [section 10](#10-groups): Ed25519 signature (64), text |
| 6 | key renewal ([section 7](#7-key-renewal)): epoch (1, highest bit: "I have yours"), public key (32), then a first byte and content as in this table |
| 7 | group data: type (2), data. Same contents as version 1's group data packet |

There is no padding. A private message takes 21 bytes on top of its text, and a group message 17. Version 1 takes between 9 and 24, and 16.5 on average.

## 3. Keys

`shared` is the 32-byte X25519 result that version 1 already keeps for each contact.

```
salt   = SHA-256("MeshCore v2" | lower public key | higher public key)
output = HKDF-SHA256(salt, shared, info = "message" | sender's public key, 48 bytes)
         bytes 0-15   integrity key
         bytes 16-31  encryption key
         bytes 32-47  receipt key
```

"Lower" means first in byte order. Each direction has its own keys, so a message cannot be sent back to its author.

For a channel with a 16-byte secret:

```
salt   = SHA-256("MeshCore v2 group")
output = HKDF-SHA256(salt, secret, info = "group", 48 bytes)
         bytes 32-33  channel hint
```

If `shared` is all zeros, the other public key is invalid and must be refused ([RFC 7748](https://www.rfc-editor.org/rfc/rfc7748#section-6.1)).

After a [key renewal](#7-key-renewal), the result of that takes the place of `shared`.

## 4. Encryption

The tag is an HMAC over everything that must not change, and the encryption starts from the tag:

```
associated = header with its route bits set to 0 (1) | to (2) | from (2) | counter (4)
tag        = first 8 bytes of HMAC-SHA256(integrity key, associated | plaintext)
start      = tag (8) | counter (4) | from (2) | block number, big-endian from 0 (2)
ciphertext = AES-128-CTR(encryption key, start, plaintext)
```

For a group, the channel hint takes the place of "to". A local flood uses the header of a message. The associated part always has 9 bytes, so the input to the HMAC can only be split one way.

To open a packet, decrypt, compute the tag again, and compare all 8 bytes in constant time. If they differ, discard everything, including the decrypted text.

**Why this construction.** It is the SIV method of [Rogaway and Shrimpton](https://eprint.iacr.org/2006/221): a pseudorandom function of the header and the text gives the starting value of an ordinary counter-mode encryption. It forgives mistakes. If a counter is ever used twice, an observer learns only whether the two messages were identical. With the more common choices, ChaCha20-Poly1305 and AES-GCM, the same mistake can reveal text or allow forgeries, and radios that lose power at random moments do make this kind of mistake.

**Standard parts.** Every function is a NIST-approved one: AES-128 ([FIPS 197](https://csrc.nist.gov/pubs/fips/197/final)) and HMAC-SHA256, which MeshCore already uses, counter mode ([SP 800-38A](https://csrc.nist.gov/pubs/sp/800/38/a/final)), which the library that MeshCore uses already has, and a tag cut to 64 bits, which [SP 800-107](https://csrc.nist.gov/pubs/sp/800/107/r1/final) allows. The combination itself is not a NIST mode. What is our own is only the order of the inputs and the layout of the starting value. The [review notes](crypto-review.md) explain the choices, compare the alternatives, and list the known weaknesses.

The ChaCha20-Poly1305 design in [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677) could take the place of this section without changing the rest of the plan.

## 5. Receipts

```
receipt = counter (4) | first 4 bytes of HMAC-SHA256(receipt key of the message's direction, counter)
```

A receipt says nothing about the text, and only somebody with the key can make one. The sender keeps the counters of all its attempts at a message and accepts a receipt for any of them.

If exactly the same native packet arrives twice, the last repeater doesn't know that it got through, so the recipient answers with a hop receipt and nothing else. If another *attempt* at the message arrives, the sender missed the receipt, so the recipient sends one for the new counter.

## 6. Counters

**Sending.** Each counter is used once per contact, and once for all channels together. It is the time in seconds since 1 January 2024 (*proposed*), or the last counter + 1 if that is higher. So:

- A device that has lost its storage doesn't fall behind, because the clock is ahead of whatever it used before.
- Two radios with the same identity don't refuse each other's messages, as long as both clocks are right.
- The counter doesn't show how many messages two people have exchanged, only when this one was sent, which an observer knows anyway.
- A wrong clock does no harm by itself, because counters never go back.

The sender saves a limit 600 ahead in flash and may use counters up to that limit without another write, so it writes about once in ten minutes at most. After a restart it continues from the saved limit, or from the clock if that is higher, so it never repeats a counter. If flash can't be written, it stops sending when it reaches the limit. It must not fall back to version 1. It stops shortly before 2^32. A clock that says 2092 or later is taken for broken, so that it can't use up the counters.

**Receiving.** The recipient remembers the 6 highest counters it has accepted from a contact. It accepts a new one if it is higher than the lowest of those and not among them. That leaves room for messages that overtake each other on the way. The highest is saved with the contact. If a message makes the receiver do something, it saves first and acts second. After a restart, counters up to the saved one are refused.

**Trying again.** Every attempt at a message must use a new counter. Sealed again under the old one, it would be byte for byte the same packet, and every repeater that saw the first attempt would drop it as a repeat. The time and the text stay the same, though, and that is how the recipient recognizes another attempt: it shows the message once and confirms every attempt. This doesn't apply to hop retries, where one repeater sends the identical packet to the next.

[`mcv2_replay.h`](../reference/cpp/mcv2_replay.h) implements both sides.

## 7. Key renewal

With the keys of section 3 alone, whoever steals a device's long-term key can read everything that was ever recorded from it. Fresh keys now and then change that. It happens without the user doing anything, and without both radios being on at the same time.

A contact's keys belong to an *epoch*, which starts at 0 with the `shared` of section 3. After 127, the count goes on at 1.

1. **Offer.** Ann's radio makes a fresh X25519 key pair, saves it, and puts the public key into her next messages, in front of their ordinary content: `06`, epoch (1), public key (32). It does so soon after first contact, and later after 30 days or 1,000 messages. It never sends a packet just for this. If a message has no room for the 34 bytes, the next one will do. The same public key goes into the first three messages, and then into every fourth, until step 4.
2. **Answer.** Ben's radio makes its own pair and puts that public key into his next message or route return in the same way. The highest bit of the epoch byte says "I have yours". If both make an offer at once, each offer is the answer to the other one.
3. **New keys.** Both compute `shared' = HKDF-SHA256(salt = shared, secret = X25519(fresh keys), info = "MeshCore v2 epoch" | epoch, 32 bytes)` and derive the keys of section 3 from it. Because the old `shared` goes in too, an attacker needs both.
4. **Switch.** Each side seals the *first* try of a message with the new keys once it knows that the other can compute them, which means after a public key with "I have yours". **Any further try goes back to the present keys,** which the other side has for certain, and carries the offer again. Once anything has arrived under the new keys, or was confirmed under them, they become the present ones.
5. **Forget.** Each side erases its fresh private key at once, and the old keys after 64 more messages or 7 days.

Keys must be in flash before anything relies on them, or a restart at the wrong moment could leave the two sides with different ones.

**If the other side is offline,** or doesn't take part, nothing happens. Both go on with the present keys. A message that is on its way during the switch is tried with the old keys as well.

**If storage is lost,** the device only has its long-term key. It writes in epoch 0, with a new offer. The recipient accepts that if the counter is higher than the last one, tells the user that this contact has started over, and begins a new exchange. If the device that lost its storage doesn't write first, it can't read what arrives. Then it answers with a route return under the long-term key, with an offer in it, at most once in 10 minutes. Somebody who has stolen the long-term key could do all of this too. Then the user sees the notice, and older messages stay protected.

**Limits of the prototype.** It keeps renewed keys for up to 32 contacts. Others stay with the long-term keys. Flash storage keeps old copies of files until their pages are needed again, so erasing a key takes more than deleting a file. One way is to encrypt the stored keys with another key that sits in a flash page of its own, which can really be erased. The prototype doesn't do that yet, so somebody who takes a radio apart may still find recent keys.

[`mcv2_renewal.h`](../reference/cpp/mcv2_renewal.h) implements both sides, with tests.

## 8. Delivery

Times are for the default radio settings. `t` is the packet's airtime.

**Floods.** Native version 2 floods follow the same rules as in parts 1 and 2: repeaters [take turns](stage-1.md#relay-order), [leave out a relay](stage-1.md#leaving-out-relays) only if every neighbor is covered, and [home repeaters](stage-1.md#home-repeaters) never do. In addition, a repeater that received a weak copy waits up to 1.5`t` longer, so that good links go first.

**Finding a route.** Only the first flood of a message can be native. The sender floods the message, and each relay adds the cost of its link. A relay that hears a cheaper copy while its own is waiting sends the cheaper one. The recipient waits 0.6 s + 2`t` after the first copy, then answers with the cheapest route and the next cheapest that differs. It sends the answer back along the cheapest route. If the sender has to flood a second time, the answer is flooded too.

**Along a route.** Each repeater moves its ID from the path to the hops passed, and passes the packet on after a random 0 to 0.3`t`. Then it listens for the next one to do the same, and sends again if it doesn't, with the [waits of part 1](stage-1.md#hop-retries). A repeater that receives a packet it has already forwarded answers with a hop receipt, so that the one before it can stop. The last repeater sends a receipt twice, because nobody confirms that one.

**Detour.** After the last try without an answer, the repeater looks in its [neighbor maps](stage-1.md#neighbor-maps) for one that hears it and is heard by the hop after the silent one. That one must be [ready for native packets](stage-2.md#when-to-use-native-packets), or it would drop them. The repeater puts it in the path instead and tries again, with the hops passed as before. On arrival, the recipient sees which way the packet really came.

**Route broken.** Without a detour, the repeater reports back to the sender along the hops passed. The sender then sends the message again by itself, along the backup route if it has one, and as a flood otherwise. In a message sent along another route in this way, bit 7 of the hop field is set. The recipient then answers with a route return, along the way the message came, so that both sides use the working route from then on. The report is not authenticated. All it can do is change which route is tried next.

**Somebody has moved.** If the person at the end of a route doesn't answer, the last repeater turns the message into a *local flood*: type 7, with 2 relays left, and the hops passed as its path. Whoever receives it treats it like any other message that came by flood.

**The sender's timeouts** are those of [part 2](stage-1.md#timeouts), except that a known route gets 10`t` + 0.3 s for each link, because each hop may be retried.

**Limits.** The sender follows the project's rule that a message floods the network at most twice.

## 9. Inside a version 1 packet

Group messages always travel in a version 1 "group data" packet, and private messages do so wherever a [native packet](stage-2.md#when-to-use-native-packets) might not arrive. The proposal calls such a message **wrapped**. [Every release since 1.0.0](stage-2.md#how-old-repeaters-treat-new-packets) passes such packets on:

```
| v1 header, type 6 | region codes | path length | path | F2 | v2 header, route bits 0 | fixed part |
```

- `F2` is the *proposed* marker. Any channel hash can begin with it, so a node that knows such a channel checks version 1's MAC first.
- There is no hop field, because version 1 repeaters compare the whole payload and would take an updated copy for a new packet.
- The fixed part is identical in both forms, and is sealed in the same way.
- The path uses the length of IDs that is set on the sender's radio. It must not switch to longer ones by itself, because firmware 1.13 and older drops them.
- It costs 1 byte more than a native packet with IDs of the same length.
- The largest version 1 payload leaves room for 166 bytes of plaintext. That is enough for the 160 characters that MeshCore apps allow, with the time.
- Types 4, 6 and 7 never travel this way.
- Repeaters that treat group traffic differently ([patches 0001, 0002 and 0008](../patches)) should look at the inner type, so that private messages are not treated as group messages. The prototype does.

## 10. Groups

A version 2 channel has a 16-byte secret like any other, and is recognized by its **name**: `v2:` at the start means that everything in it uses version 2, and `v2s:` that messages are signed as well. The name travels with the key when a channel is shared as a link or QR code, so this works with today's apps, and everybody in the channel makes the same choice. In such a channel, version 1 messages are refused.

A message always goes out [inside version 1](#9-inside-a-version-1-packet). It has no receipt, so nobody would notice if a repeater with older firmware had dropped a native one. A recipient must accept both forms, so that this can change one day. "From" is the first 2 bytes of the author's public key. Unlike version 1, the packet doesn't carry a name. The recipient looks it up among its contacts, and shows the 2 bytes as `A1B2` if there is none.

**Signed messages.** Everybody in a channel has its key, so the key doesn't prove who has written something. A signature does. The author signs

```
"MeshCore v2 signed" | header with its route bits set to 0 (1) | channel hint (2) | from (2) | counter (4) | text
```

with the Ed25519 key of their adverts. The signature takes 64 bytes, which leaves room for 101 characters. The recipient checks it against the public keys of all contacts that match "from", and shows the name only if one fits, and `A1B2 (unknown)` otherwise.

**Repeats.** Each author counts for themselves, by the rules of section 6. From an author that hasn't been heard since the start, a recipient accepts a counter if it is higher than the highest one it had seen from anybody before its last start, and at most an hour behind the highest seen since.

**What a channel can't do.** Whoever has the secret can read everything, including old recordings, and nobody can be removed from a channel without making a new one.

## 11. Open questions

1. Is an 8-byte tag right? It allows one forgery in 2^64 tries, for 8 bytes in every message.
2. Is the [key renewal](#7-key-renewal) right, and how can old keys be erased for good?
3. What should a device do that has lost its record of the counters it has *received*?
4. Should "to" and "from" be hidden? They let an observer link messages. Hiding them costs either bytes or many trial decryptions.
5. How are lost or stolen keys revoked?
6. Do route costs measured by different radios compare well enough?
7. Requests, logins and telemetry still use version 1. They need rules of their own, because they give commands.
