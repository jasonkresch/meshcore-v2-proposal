# Review notes on the version 2 cryptography

These notes list every choice, every departure from a standard, and every weakness that is known, so that a reviewer does not have to dig for them. **They come from the same author as the design** (an AI model, with questions and corrections from [@jasonkresch](https://github.com/jasonkresch), who works in cryptography). They don't replace an independent review, and until there has been one, nobody should rely on this code.

The design itself is in [sections 3 to 7](v2-spec.md#3-keys) and [section 10](v2-spec.md#10-groups) of the specification. The firmware's version of it is in three files: [`V2Frame.h`](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/src/helpers/v2/V2Frame.h) (keys, encryption, receipts), [`V2Renewal.h`](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/src/helpers/v2/V2Renewal.h) (fresh keys) and [`V2Group.h`](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/src/helpers/v2/V2Group.h) (signed group messages), together about 430 lines.

## What comes from where

| Part | Standard | Code |
|---|---|---|
| AES-128 | FIPS 197 | the Crypto library that MeshCore already uses |
| Counter mode | NIST SP 800-38A | library |
| SHA-256, HKDF | FIPS 180-4, RFC 5869 | library |
| Doubling in GF(2^128) | as in EAX | library. This is a shift and an XOR. There is no general multiplication as in GCM |
| Comparing tags in constant time, wiping memory | | library |
| CMAC | RFC 4493 | **ours**, about 20 lines, because the library has none that can be used by itself |
| S2V, the core of SIV | RFC 5297 | **ours**, about 20 lines, because the library has no SIV |
| X25519 with Ed25519 keys | RFC 7748 | MeshCore's present code, unchanged |
| X25519 with fresh keys | RFC 7748 | library |
| Ed25519 signatures | RFC 8032 | MeshCore's present code, unchanged |
| Random numbers for fresh keys | | radio noise at the start, then a chain of SHA-256: each step gives 32 bytes and a new state, so earlier keys can't be worked out from a later state |

An earlier version had its own HKDF, counter mode and comparison. There was no good reason for that.

## How it is tested

- **Published vectors.** RFC 4493, RFC 5297, RFC 5869 and RFC 7748, and 848 vectors of [Project Wycheproof](https://github.com/C2SP/wycheproof): 330 for AES-CMAC, AES-SIV and HKDF, 189 of which are forgeries or damaged on purpose, and 518 for X25519, many with public keys chosen to do harm. For SIV they exercise all of RFC 5297: our S2V, and the library's counter mode started the way the RFC says.
- **On the device.** Each companion checks the RFC examples and a complete message when it starts, with the compiler and hardware it really runs on. If anything differs, version 2 stays off.
- **With the real library.** The same tests run on a PC against stand-ins, and in the build against the very library that goes into the firmware. The build hasn't run yet since key renewal and groups were added, so for X25519 only the stand-in has been tested so far.
- **Two implementations.** The Python version uses a different library, and both agree on [20 vectors](../reference/vectors.txt).
- **Losses and restarts.** In 300 simulated conversations in which one message in three gets lost, both sides always ended up with the same fresh keys, and every further try could be read. The firmware's own tests add restarts at every step.
- **Misuse.** Every changed bit, every shortened frame, a wrong type, and a message sent back to its author are refused, and nothing of the decrypted text is left behind.

## Departures from the standards

**The tag is cut from 16 to 8 bytes.** RFC 5297 doesn't provide for that. A full tag would leave room for 153 characters instead of the 160 that apps allow, and would add 8 bytes to every message on a very slow channel. One guess in 2^64 succeeds. At one packet per 0.3 s, that takes far longer than anybody has.

**The counter mode doesn't start as in RFC 5297.** There, the start is the whole tag with two bits cleared. Only half of it is sent here, so the start is `tag (8) | counter (4) | sender (2) | block number (2)`. As long as counters never repeat, no start ever repeats either. If one does repeat, the tag still differs when time or text differ, except by chance. In the standard, such a chance becomes likely after about 2^63 messages under one key. Here it would take about 2^32 messages *with the same counter*, which no radio can send.

In the terms of the [SIV paper](https://eprint.iacr.org/2006/221) by Rogaway and Shrimpton, this is their general construction, with CMAC-based S2V cut to 64 bits as the pseudorandom function, and counter mode with a 64-bit synthetic IV and a nonce as the encryption. But it's not a drop-in standard mode, and that is **the first thing a reviewer should look at**.

**Receipts have a 4-byte tag.** NIST recommends 8 or more unless guessing is limited. Here a guess costs an attacker a transmission and is only checked while the sender waits for that very receipt.

### Why not a ready-made mode?

| Mode | For it | Against it |
|---|---|---|
| EAX or CCM, 8-byte tag | Standard with short tags, and the library has EAX. No cryptographic code of our own | If a counter is ever used twice, the XOR of two texts is exposed. Radios that lose power and storage do make such mistakes |
| GCM, ChaCha20-Poly1305 | Widely used | The same problem, and forgeries become possible as well |
| AES-GCM-SIV | Forgives repeats | Only defined with a 16-byte tag. Not in the library |
| AES-SIV as in RFC 5297 | Forgives repeats | 16-byte tag |

Reasonable people could choose EAX instead. It would change the message format, so the choice should be made before anybody relies on it.

## Known weaknesses

1. **Past messages are protected only since the last renewal.** Fresh keys come after 30 days or 1,000 messages, not with every message as in Signal, because each one costs 34 bytes. Whoever steals a radio can read what was recorded since then, and what the radio itself still stores.
2. **Erased keys may still be in flash.** The file is overwritten, but the chip keeps the old page until it needs it again. See [section 7](v2-spec.md#7-key-renewal).
3. **A stolen long-term key still works both ways.** Whoever has yours can also pretend to *you* to be any of your contacts, by claiming to have lost their storage. The radio then tells you that this contact has started over. That is a property of key agreement with long-term keys on both sides.
4. **Fresh keys are only as good as the first contact.** They are exchanged under the long-term keys, so somebody who has one of those *before* the exchange, and can change packets on the way, could sit in between.
5. **One key pair for two purposes.** MeshCore uses the same key for Ed25519 signatures and X25519 agreement. For key agreement with an HKDF-like derivation, there is a [proof](https://eprint.iacr.org/2021/509) that the two don't endanger each other. Version 1 also uses the agreed secret directly as an AES and HMAC key, while version 2 only feeds it to HKDF.
6. **What an observer still sees.** The first 2 bytes of both public keys, the length of the text, and the counter, which is the time of sending. A message with a fresh key in it is 34 bytes longer.
7. **Timing.** Tags are compared in constant time, and no branch depends on a secret. The library's AES uses lookup tables in software. The time those take can depend on the data on chips that cache flash, which matters to somebody who can measure the chip itself, not to somebody on the radio. ESP32 boards use AES hardware.
8. **After a restart,** another attempt at a message can be shown a second time, because the list of recent messages isn't saved. A message that arrives late, after 6 newer ones, is refused.
9. **After a contact is removed and added again,** the record of its received counters is gone, and old recordings of its messages are accepted once more, as far as their keys still exist.
10. **Groups have none of this.** A channel has one key for everybody and for always. Signed channels prove who wrote something, others don't.
11. **Repeater logins, requests, commands and telemetry** still use version 1.
12. **Reports of a broken route aren't authenticated.** They can make a sender try another route, nothing else.

## Questions for a reviewer

1. Is the shortened SIV construction sound, and is it worth its advantage over EAX?
2. Is 8 bytes the right length, given one key per direction and contact?
3. Is it acceptable to derive version 2 keys from a secret that version 1 uses directly?
4. Is the [key renewal](v2-spec.md#7-key-renewal) right, above all its way back after lost storage, and that further tries return to the present keys?
5. Is it all right that signed messages are signed with the key that also signs adverts, set apart only by the words in front?
