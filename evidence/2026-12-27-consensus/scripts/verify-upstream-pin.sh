#!/usr/bin/env bash
# Anchors-only check: verifies the pinned upstream commit and that the
# source anchors cited in REPORT.md are present at that commit. It does
# not build or execute upstream code.
# If UPSTREAM_DIR points at a read-only text copy of the pinned tree,
# anchors are grepped there and no fetch happens; the pin itself is then
# taken as given by the caller. Otherwise the pin is fetched (sparse,
# depth 1) and HEAD is checked against it.
set -euo pipefail

PIN="0085a1ff885d6a446369cf73a4430f75af22be55"

if [ -n "${UPSTREAM_DIR:-}" ]; then
  cd "$UPSTREAM_DIR"
  echo "PIN ANCHORS FROM UPSTREAM_DIR (pin $PIN taken as given)"
else
  WORK="$(mktemp -d)"
  trap 'rm -rf "$WORK"' EXIT
  git init -q "$WORK/repo"
  git -C "$WORK/repo" remote add origin https://github.com/postfiatorg/postfiatd.git
  git -C "$WORK/repo" sparse-checkout init --cone
  git -C "$WORK/repo" sparse-checkout set src/xrpld/consensus src/xrpld/app/consensus
  git -C "$WORK/repo" fetch -q --depth 1 --filter=blob:none origin "$PIN"
  git -C "$WORK/repo" checkout -q FETCH_HEAD
  HEAD="$(git -C "$WORK/repo" rev-parse HEAD)"
  if [ "$HEAD" != "$PIN" ]; then
    echo "PIN MISMATCH: HEAD=$HEAD expected=$PIN" >&2
    exit 1
  fi
  echo "PIN VERIFIED: $PIN"
  cd "$WORK/repo"
fi

grep -nF 'minCONSENSUS_PCT = 67' src/xrpld/consensus/ConsensusParms.h | head -1
grep -nF 'proposeFRESHNESS = std::chrono::seconds{20}' src/xrpld/consensus/ConsensusParms.h | head -1
grep -nF 'avCT_CONSENSUS_PCT = 75' src/xrpld/consensus/ConsensusParms.h | head -1
grep -nF '{stuck, {200, 95, stuck}}' src/xrpld/consensus/ConsensusParms.h | head -1
grep -nF 'getNeededWeight(' src/xrpld/consensus/ConsensusParms.h | head -1
grep -nF 'enum class ConsensusMode' src/xrpld/consensus/ConsensusTypes.h | head -1
grep -nF 'enum class ConsensusPhase' src/xrpld/consensus/ConsensusTypes.h | head -1
grep -nF 'enum class ConsensusState' src/xrpld/consensus/ConsensusTypes.h | head -1
grep -nF 'class ConsensusProposal' src/xrpld/consensus/ConsensusProposal.h | head -1
grep -nF 'seqLeave = 0xffffffff' src/xrpld/consensus/ConsensusProposal.h | head -1
grep -nF 'ledgerPossibleTimeResolutions' src/xrpld/consensus/LedgerTiming.h | head -1
grep -nF 'effCloseTime(' src/xrpld/consensus/LedgerTiming.h | head -1
grep -nF 'class Consensus' src/xrpld/consensus/Consensus.h | head -1
grep -nF 'participantsNeeded(int participants, int percent)' src/xrpld/consensus/Consensus.h | head -1
grep -nF 'Consensus<Adaptor>::haveConsensus(' src/xrpld/consensus/Consensus.h | head -1
grep -nF 'Consensus<Adaptor>::updateOurPositions(' src/xrpld/consensus/Consensus.h | head -1
grep -nF 'proposersClosed + proposersValidated' src/xrpld/consensus/Consensus.cpp | head -1
grep -nF 'ConsensusState::MovedOn' src/xrpld/consensus/Consensus.cpp | head -1
grep -nF 'weight > requiredPct' src/xrpld/consensus/DisputedTx.h | head -1
grep -nF 'validationFRESHNESS = std::chrono::seconds{20}' src/xrpld/consensus/Validations.h | head -1
grep -nF 'enum class ValStatus' src/xrpld/consensus/Validations.h | head -1
grep -nF 'class RCLConsensus' src/xrpld/app/consensus/RCLConsensus.h | head -1
grep -nF 'RCLConsensus::Adaptor::propose' src/xrpld/app/consensus/RCLConsensus.cpp | head -1
grep -nF 'RCLConsensus::Adaptor::doAccept' src/xrpld/app/consensus/RCLConsensus.cpp | head -1
grep -nF 'RCLConsensus::Adaptor::validate' src/xrpld/app/consensus/RCLConsensus.cpp | head -1
grep -nF 'using RCLValidations = Validations<RCLValidationsAdaptor>' src/xrpld/app/consensus/RCLValidations.h | head -1

echo "UPSTREAM PIN CHECK PASS"
