# Version 2 specification (draft 3)

**This is a draft for discussion. No cryptographer has reviewed it. Please don't use it to protect real messages.**

This document describes the packets, keys and rules of version 2. There are two implementations in [`reference/`](../reference), one in Python and one in C++, and they agree on the [test vectors](../reference/vectors.txt). If you find a difference between this text and the vectors, please report it.

"Must" marks a rule that other nodes depend on. Values marked *proposed* need agreement from the MeshCore maintainers.

Private messages inside version 1 also exist as [firmware for testing](https://github.com/jasonkresch/MeshCore/tree/v2-prototype), which passes the same vectors. Writing it settled a few details in this draft: every new contact's counter starts from the clock ([section 6](#6-counters)), and a route return can leave the route as it is or confirm nothing ([section 2](#plaintext)).

## 1. Rules for every version after 1

These let a repeater pass on packets it can't read. [Patch 0003](../patches) implements them.

1. The header byte, region codes, path length and path keep version 1's layout. Header bits 6-7 hold the version minus 1.
2. The **last 8 bytes** of a packet must identify it, and relays must not change them. Repeaters use only these bytes, plus the type, to recognise a repeat and to check the region code. Packets that are never relayed are exempt.
3. Anything between the path and those 8 bytes belongs to the version. Relays that know the version may update it.
4. A repeater that does not know the version adds or removes its own ID in the path, exactly as in version 1, and changes nothing else.

Rule 2 is there because version 2 relays update a hop field. If other repeaters compared the whole packet, every updated copy would look new to them, and floods would multiply.

A repeater that passes a packet on without understanding it also leaves its link out of the route cost and its ID out of the list of hops passed. Routes through it then look better than they are. That is acceptable for a few stragglers, but it is why such repeaters [don't count as ready](stage-2.md#when-an-area-switches-over).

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

The **route cost** is the expected number of transmissions so far, in eighths, and stops at 255. Each relay adds `1 / p`, where `p` is its estimate of the chance that a packet gets across the link it arrived on (never below 0.05).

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

"To" and "from" are the first 2 bytes of the public keys. They are only hints, so a node tries every contact that matches. Unlike version 1, a group message doesn't carry the sender's name. The app looks it up from the sender's advert, and shows the 2-byte ID until it has one.

Counters and times are little-endian, as in version 1.

### Plaintext

The first byte is part of the encrypted text. Its low half says what follows. Its high half is 0 for the first attempt at a message, and otherwise says how many counters ago the first attempt was made (see [section 6](#6-counters)).

| Low half | Then |
|---|---|
| 0 | text (UTF-8) |
| 1 | time sent (4), text. For messages that may be stored on the way |
| 2, 3 | request, response: same contents as version 1 after its timestamp |
| 4 | route return: path length byte (as in the header, or `FF` to keep the present route), IDs, path length byte of the backup route (0 if there is none), IDs, counter of the message being confirmed (4, or `FFFFFFFF` for none) |
| 5 | signed text: Ed25519 signature (64) over the associated data and text, then the text |
| 6 | key renewal ([section 7](#7-key-renewal)): epoch (1), public key (32), then a first byte and content as in this table |

There is no padding. A message takes 17 bytes on top of its text, or 21 with the time. Version 1 takes between 9 and 24, and 16.5 on average.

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

Keys should be replaced from time to time, see [section 7](#7-key-renewal).

## 4. Encryption

The construction is SIV mode ([RFC 5297](https://www.rfc-editor.org/rfc/rfc5297)) with AES-128 and the tag cut to 8 bytes.

```
associated = header with its route bits set to 0 (1) | to (2) | from (2) | counter (4)
tag        = first 8 bytes of S2V(integrity key, associated, plaintext)
start      = tag (8) | counter (4) | from (2) | block number, big-endian from 0 (2)
ciphertext = plaintext XOR AES-CTR(encryption key, start)
```

To open a packet, decrypt, compute the tag again, and compare all 8 bytes in constant time. If they differ, discard everything.

SIV was chosen because it forgives mistakes. If a counter is ever used twice, an observer learns only whether the two messages were identical. With the more common choices, ChaCha20-Poly1305 and AES-GCM, the same mistake can reveal text or allow forgeries, and radios that lose power at random moments do make this kind of mistake. SIV also needs nothing but AES encryption, which most of these chips have in hardware.

The short tag and the way the counter mode starts are not as in RFC 5297. The [review notes](crypto-review.md) explain why, compare the alternatives, and list the known weaknesses.

The ChaCha20-Poly1305 design in [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677) could take the place of this section without changing the rest of the plan.

## 5. Receipts

```
receipt = counter (4) | first 4 bytes of AES-CMAC(receipt key of the message's direction, counter)
```

A receipt says nothing about the text, and only somebody with the key can make one. The sender keeps the counters of all its attempts at a message and accepts a receipt for any of them.

If exactly the same packet arrives twice, the last repeater missed the first hop receipt, so the recipient repeats that and nothing else. If another *attempt* at the message arrives, the sender missed the receipt, so the recipient sends one for the new counter.

## 6. Counters

**Sending.** Each counter is used once per contact or channel. The first one is the number of seconds since 1 January 2024 (*proposed*), so that it lies ahead of any that were used before the contact was removed or the storage was lost. The sender saves a limit 64 ahead in flash and may use counters up to that limit without another write. After a restart it continues from the saved limit, so it may skip up to 64 counters but never repeats one. If flash can't be written, it stops sending when it reaches the limit. It must not fall back to version 1. It stops at 2^32 - 128 and needs new keys.

**Receiving.** Each counter is accepted once, and any that are 64 or more behind the highest one seen are refused. The highest is saved with the contact. If a message makes the receiver do something, it saves first and acts second. After a restart, counters up to the saved one are refused.

**Trying again.** Every attempt at a message must use a new counter. Sealed again under the old one, it would be byte for byte the same packet, and every repeater that saw the first attempt would drop it as a repeat. The high half of the first plaintext byte says how many counters ago the first attempt was made, up to 15. The recipient then knows that it's the same message, shows it once, and confirms it again. This doesn't apply to hop retries, where one repeater sends the identical packet to the next.

**Lost counters.** A device whose identity was restored from a backup, but not its counters, would be ignored by its contacts if it started from 0. Starting from the clock avoids that, as long as the clock is right and there was less than one message a second. If the clock was wrong, the contacts have to remove it and add it again.

**Planned change: counters that follow the clock.** Instead of adding 1 each time, the sender would use the time in seconds since 1 January 2024, or the last counter + 1 if that is higher. That has three advantages. Two radios with the same identity no longer refuse each other's messages, as long as both clocks are right. A radio that has lost its storage is ahead of its old counters without any special case. And the counter no longer shows how many messages two people have exchanged, only when this one was sent, which an observer knows anyway. Two details have to change with it: the saved limit has to be an hour ahead instead of 64 counters, so that not every message needs a write to flash, and it is only used if the clock hasn't been set since the start. The recipient would recognise further attempts by the time and text of the message instead of "how many counters ago". Neither the sample code nor the prototype does this yet.

[`mcv2_replay.h`](../reference/cpp/mcv2_replay.h) implements both sides as they were before that change.

## 7. Key renewal

**Not implemented yet.** With the keys of section 3 alone, whoever steals a device's long-term key can read everything that was ever recorded from it. This section is a proposal for changing that. It works without the user doing anything, and without both radios being on at the same time.

A contact's keys belong to an *epoch*, which starts at 0 with the `shared` of section 3.

1. **Offer.** Ann's radio makes a fresh X25519 key pair and puts the public key into one of her next messages that has room for it: content type 6, epoch (1), public key (32), then ordinary content. It does so soon after first contact, and later after 30 days or 1,000 messages. It never sends a packet just for this, and repeats the same public key in later messages until step 4.
2. **Answer.** Ben's radio makes its own pair and puts that public key into his next message or route return in the same way. The highest bit of the epoch byte says "I have yours". If both make an offer at once, each offer is the answer to the other one.
3. **New keys.** Both compute `shared' = HKDF(salt = shared, secret = X25519(fresh keys), info = "MeshCore v2 epoch" | epoch)` and derive the keys of section 3 from it. Because the old `shared` goes in too, an attacker needs both.
4. **Switch.** Each side sends under the new keys once it knows that the other can compute them: after a public key with "I have yours", or after anything that arrives under the new keys. Until then it sends under the old ones, and accepts both.
5. **Forget.** Each side erases the old keys, and its fresh private key, when the other has used the new ones and 64 more messages or 7 days have passed.

**If the other side is offline,** nothing happens. Without an answer, both go on with the present keys, which either can still read, and the offer is repeated with a later message. A message that is on its way during the switch is tried with the old keys as well.

**If storage is lost,** the device only has its long-term key. It writes in epoch 0, with a new offer. The recipient accepts that if the counter is ahead of the last one of epoch 0, tells the user that this contact has started over, and begins a new exchange. Somebody who has stolen the long-term key could do the same. Then the user sees the notice, and older messages stay protected.

**Still open.** Flash storage keeps old copies of files until their pages are needed again, so erasing a key takes more than deleting a file. One way is to encrypt the stored keys with another key that sits in a flash page of its own, which can really be erased.

## 8. Delivery

Times are for the default radio settings. `t` is the packet's airtime.

**Floods.** Native version 2 floods follow the same rules as in stage 1: repeaters [take turns](stage-1.md#taking-turns), [leave out a relay](stage-1.md#leaving-out-needless-relays) only if every neighbour is covered, and [home repeaters](stage-1.md#home-repeaters) never do. In addition, a repeater that received a weak copy waits up to 0.6 windows longer, so that good links go first.

**Finding a route.** The sender floods the message, and each relay adds the cost of its link. A relay that hears a cheaper copy while its own is waiting sends the cheaper one. The recipient waits 0.6 s + 2`t` after the first copy, then answers with the cheapest route and the next cheapest that differs. It sends the answer back along the cheapest route. If the sender has to flood a second time, the answer is flooded too.

**Along a route.** Each repeater passes the packet on after a random 0 to 0.3`t`, then listens for the next one to do the same. After 1.3`t` + 0.4 s of silence, plus a random 0 to `t`, it sends again, up to twice, waiting longer each time. A repeater that receives a packet it has already forwarded answers with a hop receipt.

**Detour.** After three tries without an answer, the repeater looks in its [neighbour maps](stage-1.md#neighbour-map) for one that hears it and is heard by the hop after the silent one. It puts that repeater in the path instead and tries again. Each repeater may try two detours for a packet. If the path has changed on arrival, the recipient answers with a route return, so both sides learn the working route.

**Route broken.** Without a detour, the repeater reports back to the sender, who uses the backup route next and floods after that. The report is not authenticated. It may only change which route is tried next.

**Somebody has moved.** If the last hop fails, that repeater turns the packet into a flood with 2 hops left.

**The sender's timers** are those of [stage 1](stage-1.md#retry-timers), except that a known route gets 10`t` + 0.3 s for each link, because each hop may be retried.

**Limits.** The sender follows the project's rule that a message floods the network at most twice.

## 9. Inside a version 1 packet

Until an area is ready, version 2 travels in a version 1 "group data" packet, which every existing repeater passes on:

```
| v1 header, type 6 | region codes | path length | path | F2 | v2 header, route bits 0 | fixed part |
```

- `F2` is the *proposed* marker. Any channel hash can begin with it, so a node that knows such a channel checks version 1's MAC first.
- There is no hop field, because version 1 repeaters compare the whole payload and would take an updated copy for a new packet.
- The fixed part is identical in both forms. A version 2 repeater could therefore convert a packet at the edge of a ready area without any keys. This has not been simulated.
- It costs 1 byte more than a native packet.
- The largest version 1 payload leaves room for 166 bytes of plaintext. That is enough for the 160 characters that MeshCore apps allow, with the time.
- Repeaters that thin out group traffic ([patch 0002](../patches)) should look at the inner type, so that private messages are not treated as group messages.

## 10. Open questions

1. Is an 8-byte tag right? It allows one forgery in 2^64 tries, for 8 bytes in every message.
2. Is the [key renewal](#7-key-renewal) right, and how can old keys be erased for good?
3. What should a device do that has lost its record of the counters it has *received*?
4. Should "to" and "from" be hidden? They let an observer link messages. Hiding them costs either bytes or many trial decryptions.
5. How are lost or stolen keys revoked?
6. Do route costs measured by different radios compare well enough?
7. Should adverts in version 2 carry height and antenna data? See [stage 2](stage-2.md#capability-bits).
