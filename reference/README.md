# Sample code for version 2

**Draft. Not reviewed by a cryptographer. For study and test vectors, not for protecting real messages.**

| File | Contents |
|---|---|
| `python/mcv2.py` | Keys, encryption, receipts and frames, written to be read next to [the specification](../docs/v2-spec.md) |
| `cpp/mcv2_frame.h` | The same for firmware. Uses the AES and SHA-256 classes MeshCore already links. No heap |
| `cpp/mcv2_replay.h` | Message counters that survive a restart |
| `cpp/mcv2_neighbour_map.h` | Encoding of neighbour maps, and the search for a detour |
| `cpp/mcv2_activation.h` | When a node may switch from "version 2 inside version 1" to native version 2 |
| `vectors.txt` | Test vectors. A new implementation should reproduce all of them |
| `cpp/host/` | Small AES and SHA-256 so the C++ tests run on a PC. Not for devices |

```
cd python && pip install cryptography && python3 -m unittest
cd cpp    && make test
```

The two versions were written separately from the specification and agree on all vectors. The integrity tag is also checked against the AES-SIV of an independent library. One author wrote both, so they could share a misunderstanding: a third implementation by somebody else would be worth having.

`python3 make_vectors.py` writes the vectors again.
