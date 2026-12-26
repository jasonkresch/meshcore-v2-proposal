# Version 2 specification (draft 1)

**Draft for discussion. Not reviewed by a cryptographer. Do not use it to protect real messages.**

This describes the packets, keys and rules of version 2. [`reference/`](../reference) contains two implementations, in Python and C++, that agree on the [test vectors](../reference/vectors.txt). Where this text and the vectors differ, please report it.

"Must" marks a rule that other nodes depend on. Numbers marked *proposed* need agreement from the MeshCore maintainers.

## 1. Rules for every version after 1

These let a repeater pass on packets it cannot read. They are what [patch 0003](../patches) implements.

1. The header byte, region codes, path length and path keep version 1's layout. Header bits 6-7 hold the version minus 1.
2. The **last 8 bytes** of the packet must identify it, and relays must not change them. Repeaters use only these bytes, plus the type, to recognise a repeat and to check the region code.
3. Anything between the path and those 8 bytes belongs to the version. Relays that know the version may update it.
4. A repeater that does not know the version adds or removes its own ID in the path, exactly as in version 1, and changes nothing else.

Rule 2 exists because version 2 relays update a hop field. If older repeaters compared the whole packet, each updated copy would look new to them, and floods would multiply.

## 2. Packet layout

```
| header | region codes | path length | path      | hop field | fixed part ......................... |
| 1      | 0 or 4       | 1           | 2 per hop | 1 or more | to, from, counter, ciphertext, tag   |
```

| Field | Bytes | Contents |
|---|---|---|
| Header | 1 | bits 0-1 route type and bits 2-5 packet type; bits 6-7 = `01` |
| Region codes | 0 or 4 | as version 1, but computed over the type and the last 8 bytes |
| Path length | 1 | as version 1. Version 2 uses 2-byte IDs (`01` in bits 6-7) |
| Path | 2 per hop | flood: repeaters passed so far. Routed: repeaters still to come |
| Hop field | 1, or 1 + 2 per hop passed | flood: route cost. Routed: number of hops passed, then their IDs |
| Fixed part | see below | never changed by relays |

**Route cost** is the expected number of transmissions so far, in eighths, and stops at 255. Each relay adds `1 / p`, where `p` is its estimate that a packet gets across the link it arrived on (never below 0.05).

### Packet types

| Type | Name | Fixed part |
|---|---|---|
| 0 | Message | to (2), from (2), counter (4), ciphertext, tag (8) |
| 1 | Group message | channel hint (2), from (2), counter (4), ciphertext, tag (8) |
| 2 | Receipt | counter (4), receipt tag (4) |
| 3 | Route return | as Message. The plaintext holds the routes |
| 4 | Route broken | reporting repeater (2), silent repeater (2), first 4 bytes of the affected packet's tag |
| 5 | Advert | public key (32), time (4), advert data, signature (64) |
| 6 | Hop receipt | first 4 bytes of the packet's tag, status (1). Sent to nodes in range only, never relayed |

"To" and "from" are the first 2 bytes of the public keys. They are hints: a node tries every contact that matches.

Counters and times are little-endian, as in version 1.

### Plaintext

The first byte says what follows. It is part of the encrypted text.

| First byte | Then |
|---|---|
| 0 | text (UTF-8) |
| 1 | time sent (4), text. For messages that may be stored on the way |
| 2, 3 | request, response: same contents as version 1 after its timestamp |
| 4 | route return: number of hops, IDs, number of hops of the backup route (or 0), IDs, counter of the message being confirmed (4) |
| 5 | signed text: Ed25519 signature (64) over the associated data and text, then the text |

There is no padding. A message costs 17 bytes on top of its text, or 21 with the time. Version 1 costs 9 to 24, and 16.5 on average.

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

**Protecting past messages (optional).** Two contacts may include a fresh X25519 public key in a message from time to time. Once each has confirmed the other's, `shared` becomes the result of the fresh exchange combined with the long-term one, and the old temporary keys are erased. The details are open; see section 9.

## 4. Encryption

The construction is SIV mode ([RFC 5297](https://www.rfc-editor.org/rfc/rfc5297)) with AES-128 and the tag cut to 8 bytes.

```
associated = header with its route bits set to 0 (1) | to (2) | from (2) | counter (4)
tag        = first 8 bytes of S2V(integrity key, associated, plaintext)
start      = tag (8) | counter (4) | from (2) | block number, big-endian from 0 (2)
ciphertext = plaintext XOR AES-CTR(encryption key, start)
```

To open a packet, decrypt, compute the tag again, and compare all 8 bytes in constant time. If they differ, discard everything.

Why this mode:

- It uses only AES encryption, which most of these chips have in hardware.
- If a counter is ever used twice, an observer learns only whether the two messages were identical. With common alternatives, such as ChaCha20-Poly1305 or AES-GCM, the same mistake can reveal text or allow forgery.
- The ChaCha20-Poly1305 design in [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677) could replace this section without changing the rest of the plan.

## 5. Receipts

```
receipt = counter (4) | first 4 bytes of AES-CMAC(receipt key of the message's direction, counter)
```

A receipt says nothing about the text, and only somebody with the key can make one. A recipient that gets the same message again repeats the hop receipt, not the receipt.

## 6. Counters

- The **sender** uses each counter once per contact or channel. It saves a limit 64 ahead in flash and may use counters up to that limit without another write. After a restart it continues from the saved limit, so it may skip up to 64 but never repeats one. It stops at 2^32 - 128 and needs new keys.
- The **receiver** accepts each counter once, and refuses any that are 64 or more behind the highest one seen. It saves the highest with the contact. If a message makes it do something, it saves first and acts second.
- After a receiver restarts, counters up to the saved one are refused.

[`mcv2_replay.h`](../reference/cpp/mcv2_replay.h) implements both sides.

## 7. Delivery

Times are for the default radio settings. `t` is the packet's airtime.

**Finding a route.** The sender floods. Relays add their cost. A relay that hears a cheaper copy while its own is waiting sends the cheaper one. The recipient waits 0.6 s + 2`t` after the first copy, then answers with the cheapest route and the next cheapest that differs. It sends the answer back along the cheapest route. If the sender has to flood a second time, the answer is flooded too.

**Along a route.** Each repeater forwards after a random 0 to 0.3`t`. It then listens for the next one to do the same. After 1.3`t` + 0.4 s of silence, plus a random 0 to `t`, it sends again, up to twice, waiting longer each time. A repeater that receives a packet it has already forwarded answers with a hop receipt.

**Detour.** After three silent tries, the repeater looks in its [neighbour map](stage-1.md#neighbour-map) for one that hears it and is heard by the hop after the silent one. It puts that repeater in the path instead and tries again. A packet may take two detours per repeater. If the path has changed on arrival, the recipient answers with a route return, so both sides learn the working route.

**Route broken.** Without a detour, the repeater reports back to the sender, who uses the backup route next and floods after that. The report is not authenticated. It may only change which route is tried next.

**Person has moved.** If the last hop fails, that repeater floods the message with 2 hops left.

**Limits.** All of this stays within the project's rule that a message floods at most twice.

## 8. Inside a version 1 packet

Until an area is ready, version 2 travels in a version 1 "group data" packet, which every existing repeater forwards:

```
| v1 header, type 6 | region codes | path length | path | F2 | v2 header, route bits 0 | fixed part |
```

- `F2` is the *proposed* marker. Any channel hash can begin with it, so a node that knows such a channel checks version 1's MAC first.
- There is no hop field, because version 1 repeaters compare the whole payload.
- The fixed part is identical in both forms. A version 2 repeater could therefore convert a packet at the edge of a ready area without any keys. This has not been simulated.
- The cost is 1 byte.
- Repeaters that thin out group traffic ([patch 0002](../patches)) should look at the inner type, so that private messages are not treated as group messages.

## 9. Open questions

1. Is an 8-byte tag right? It allows one forgery in 2^64 tries, for 8 bytes in every message.
2. How should temporary keys be exchanged and confirmed when messages get lost?
3. Should "to" and "from" be hidden? They let an observer link messages. Hiding them costs either bytes or many trial decryptions.
4. How are lost or stolen keys revoked?
5. Do route costs measured by different radios compare well enough?
6. Should adverts in version 2 carry height and antenna data? See [stage 2](stage-2.md#capability-field).
