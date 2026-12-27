# Index — consensus evidence, 2026-12-27

Pinned upstream: postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`
(read-only text anchors; upstream code was not executed).

| File | Contents |
|---|---|
| `REPORT.md` | Cited analysis: engine/adaptor shape, parameters, ledger close, proposals, avalanche convergence, consensus declaration, close timing, validation, limits |
| `INDEX.md` | This index |
| `harness/model.py` | Synthetic stdlib model of consensus decision arithmetic, 56 cases; JSON on stdout, log on stderr; does not execute postfiatd |
| `logs/harness.json` | Unedited harness JSON from the recorded run |
| `logs/harness.log` | Unedited harness log from the recorded run |
| `scripts/verify-upstream-pin.sh` | Verifies the pinned commit and greps the cited anchors; uses `$UPSTREAM_DIR` if set, otherwise sparse-fetches the pin |
| `clean-clone-transcript.txt` | Clean-clone rerun transcript; harness outputs byte-identical to `logs/` |
| `MANIFEST.sha256` | SHA-256 of the seven evidence files above (excluding itself) |

## Reproduce

```sh
python3 harness/model.py > /tmp/harness.json 2> /tmp/harness.log
cmp /tmp/harness.json logs/harness.json
cmp /tmp/harness.log logs/harness.log
bash scripts/verify-upstream-pin.sh
sha256sum -c MANIFEST.sha256
```

Harness result at recording: 56/56 cases passed, digest
`b7c69092d6c817c77a87770010d932a676acf9ba6a669586cfd54b8e120b8641`
(full SHA-256 of the canonical results list, printed in
`logs/harness.log`).
