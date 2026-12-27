# postfiatd consensus engine analysis

Technical analysis of the consensus engine in postfiatd at pinned commit
`0085a1ff885d6a446369cf73a4430f75af22be55`: the generic `Consensus`
template and its `RCLConsensus` adaptor, proposal lifecycle, disputed
transaction convergence and avalanche thresholds, ledger close timing
and close-time agreement, and validation currency, sequencing, and
broadcast. Every source claim cites an exact `path:line` in the pinned
tree.

A stdlib-only Python model (`evidence/2026-12-27-consensus/harness/model.py`) re-implements the
close, consensus-declaration, avalanche, dispute-vote, close-time, and
validation decision arithmetic and checks it on synthetic inputs. It
does not execute postfiatd.

## Layout

- `evidence/2026-12-27-consensus/REPORT.md` — cited analysis
- `evidence/2026-12-27-consensus/INDEX.md` — file index and reproduction steps
- `evidence/2026-12-27-consensus/harness/model.py` — synthetic model, 56 cases
- `evidence/2026-12-27-consensus/logs/` — unedited harness output (JSON + log)
- `evidence/2026-12-27-consensus/scripts/verify-upstream-pin.sh` — anchor check
- `evidence/2026-12-27-consensus/MANIFEST.sha256` — checksums of the evidence set
- `ci-evidence.md` — what CI runs and what it proves

## Reproduce

```sh
python3 evidence/2026-12-27-consensus/harness/model.py
bash evidence/2026-12-27-consensus/scripts/verify-upstream-pin.sh
cd evidence/2026-12-27-consensus && sha256sum -c MANIFEST.sha256
```
