# Sample code for version 2

**This is a draft that no cryptographer has reviewed. Use it to study the design and to test other implementations, not to protect real messages.**

| File | Contents |
|---|---|
| `python/mcv2.py` | Keys, encryption, receipts and frames, written to be read side by side with [the specification](../docs/v2-spec.md) |
| `cpp/mcv2_frame.h` | The same for firmware. It uses the AES and SHA-256 classes that MeshCore already links, and no heap |
| `cpp/mcv2_replay.h` | Message counters that follow the clock and survive a restart |
| `cpp/mcv2_renewal.h` | Fresh keys now and then, exchanged inside ordinary messages |
| `cpp/mcv2_neighbour_map.h` | Encoding of neighbour maps, and the search for a detour |
| `cpp/mcv2_activation.h` | The rules for moving from "version 2 inside version 1" to native version 2 |
| `vectors.txt` | Test vectors. A new implementation should reproduce all of them |
| `cpp/host/` | Small AES, SHA-256 and X25519 classes so that the C++ tests run on a PC. Not meant for devices |

```
cd python && pip install cryptography && python3 -m unittest
cd cpp    && make test
```

The Python and C++ code were written separately from the specification and agree on all vectors. The integrity tag is also checked against the AES-SIV of an independent library. Still, both came from the same author, so they could share a misunderstanding. A third implementation by somebody else would be worth a lot.

`python3 make_vectors.py` writes the vectors again.

The [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype/src/helpers/v2) uses nearly the same C++ code, and adds native packets, switching over by area, and groups.
