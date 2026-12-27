# postfiatd consensus engine — proposal, convergence, ledger close timing, validation

Pinned upstream: postfiatd commit
`0085a1ff885d6a446369cf73a4430f75af22be55`, read as text only; upstream
code was not built or executed. Every claim below cites an exact
`path:line` in that tree. The synthetic harness (`harness/model.py`,
56 cases, logs in `logs/`) re-implements the cited decision arithmetic
on synthetic inputs; it does not execute postfiatd and models no
networking, signing, or ledger application.

## 1. Shape: generic engine plus RCL adaptor

- The generic algorithm is `template <class Adaptor> class Consensus`
  (`src/xrpld/consensus/Consensus.h:298`); it reaches consensus on two
  things, the transaction set and the ledger close time
  (`src/xrpld/consensus/Consensus.h:115-118`).
- The documented flow is `startRound` into the open phase, `timerEntry`
  closing the ledger into establish, then accept, where the new ledger
  is built and shared before the next `startRound`
  (`src/xrpld/consensus/Consensus.h:120-133`).
- The generic class is explicitly not thread-safe; the application must
  serialize access (`src/xrpld/consensus/Consensus.h:140-143`).
- `RCLConsensus` "manages the generic consensus algorithm for use by the
  RCL" (`src/xrpld/app/consensus/RCLConsensus.h:50-52`) and its nested
  `Adaptor` implements the interface the template requires
  (`src/xrpld/app/consensus/RCLConsensus.h:59`).
- Modes are `proposing`, `observing`, `wrongLedger`, `switchedLedger`
  (`src/xrpld/consensus/ConsensusTypes.h:61-72`); phases are `open`,
  `establish`, `accepted` (`src/xrpld/consensus/ConsensusTypes.h:109-119`);
  outcomes are `No`, `MovedOn`, `Expired`, `Yes`
  (`src/xrpld/consensus/ConsensusTypes.h:265-270`).

## 2. Parameters

All constants live in `struct ConsensusParms`
(`src/xrpld/consensus/ConsensusParms.h:38`):

- `minCONSENSUS_PCT = 67` (`src/xrpld/consensus/ConsensusParms.h:79`).
- `ledgerIDLE_INTERVAL` 15s (`src/xrpld/consensus/ConsensusParms.h:82-83`),
  `ledgerMIN_CONSENSUS` 1950ms (`src/xrpld/consensus/ConsensusParms.h:86-87`),
  `ledgerMAX_CONSENSUS` 15s (`src/xrpld/consensus/ConsensusParms.h:95-96`),
  `ledgerMIN_CLOSE` 2s (`src/xrpld/consensus/ConsensusParms.h:99`),
  `ledgerGRANULARITY` 1s (`src/xrpld/consensus/ConsensusParms.h:102`).
- Abandonment: factor 10 (`src/xrpld/consensus/ConsensusParms.h:105`)
  and cap `ledgerABANDON_CONSENSUS` 120s
  (`src/xrpld/consensus/ConsensusParms.h:113-114`).
- Proposal freshness 20s (`src/xrpld/consensus/ConsensusParms.h:69`) and
  forced re-proposal interval 12s
  (`src/xrpld/consensus/ConsensusParms.h:72`).
- Validation windows: wall 5m
  (`src/xrpld/consensus/ConsensusParms.h:51`), local 3m
  (`src/xrpld/consensus/ConsensusParms.h:59`), early 3m
  (`src/xrpld/consensus/ConsensusParms.h:66`).
- Avalanche: `avMIN_CONSENSUS_TIME` 5s
  (`src/xrpld/consensus/ConsensusParms.h:126-127`), close-time agreement
  `avCT_CONSENSUS_PCT = 75` (`src/xrpld/consensus/ConsensusParms.h:160`),
  `avMIN_ROUNDS = 2` (`src/xrpld/consensus/ConsensusParms.h:165`),
  `avSTALLED_ROUNDS = 4` (`src/xrpld/consensus/ConsensusParms.h:169`).

## 3. When the open ledger closes

`shouldCloseLedger` is declared at
`src/xrpld/consensus/Consensus.h:63` and defined in
`src/xrpld/consensus/Consensus.cpp:29-103`. In order:

1. Unexpected times (previous round under -1s or over 10m, or over 10m
   since the previous close) close immediately
   (`src/xrpld/consensus/Consensus.cpp:57-65`).
2. If closed plus validated proposers exceed half the previous
   proposers, close (`src/xrpld/consensus/Consensus.cpp:67-72`).
3. With no transactions, close only at the idle interval
   (`src/xrpld/consensus/Consensus.cpp:75-80`).
4. Otherwise enforce `ledgerMIN_CLOSE` open time
   (`src/xrpld/consensus/Consensus.cpp:83-88`) and at least half the
   previous round time, so slower validators can slow the network
   (`src/xrpld/consensus/Consensus.cpp:90-98`), then close
   (`src/xrpld/consensus/Consensus.cpp:100-102`).

The harness `close/*` cases cover each branch boundary.

## 4. Proposals

- `ConsensusProposal` carries previous ledger, transaction-set position,
  close time, and node ID (`src/xrpld/consensus/ConsensusProposal.h:59`,
  constructor `src/xrpld/consensus/ConsensusProposal.h:79-91`).
- Sequence starts at `seqJoin = 0`
  (`src/xrpld/consensus/ConsensusProposal.h:65`) and leaving is
  `seqLeave = 0xffffffff` (`src/xrpld/consensus/ConsensusProposal.h:68`);
  `isInitial`/`isBowOut` test exactly those values
  (`src/xrpld/consensus/ConsensusProposal.h:147-156`).
- A proposal is stale when its time is at or before the cutoff
  (`src/xrpld/consensus/ConsensusProposal.h:161-164`).
- `changePosition` resets the cached signing hash, updates position and
  close time, and increments the sequence unless already bowed out
  (`src/xrpld/consensus/ConsensusProposal.h:174-186`); `bowOut` sets
  `seqLeave` (`src/xrpld/consensus/ConsensusProposal.h:194-200`).
- `signingHash()` is a `sha512Half` over the proposal fields
  (`src/xrpld/consensus/ConsensusProposal.h:236-248`).
- Closing moves the phase to establish
  (`src/xrpld/consensus/Consensus.h:1440`), obtains the initial position
  from the adaptor's `onClose`
  (`src/xrpld/consensus/Consensus.h:1445`), and proposes only in
  proposing mode (`src/xrpld/consensus/Consensus.h:1458-1459`).
- The RCL adaptor's `onClose` builds the initial set from open-ledger
  transactions plus pseudo-transactions and returns a `seqJoin`
  proposal (`src/xrpld/app/consensus/RCLConsensus.cpp:319`,
  `src/xrpld/app/consensus/RCLConsensus.cpp:413-421`).
- Broadcasting is a signed `TMProposeSet`: fields set from the proposal
  (`src/xrpld/app/consensus/RCLConsensus.cpp:220-228`), signature over
  `signingHash()` (`src/xrpld/app/consensus/RCLConsensus.cpp:240-241`),
  suppression ID registered, then overlay broadcast
  (`src/xrpld/app/consensus/RCLConsensus.cpp:251-255`). Without
  validator keys it warns and sends nothing
  (`src/xrpld/app/consensus/RCLConsensus.cpp:230-235`).
- Leaving consensus bows out, re-proposes the bow-out, and drops to
  observing (`src/xrpld/consensus/Consensus.h:1809-1823`).

## 5. Convergence: disputed transactions and avalanche

- `updateOurPositions` drops peer proposals stale against
  `now - proposeFRESHNESS`, un-voting their disputes
  (`src/xrpld/consensus/Consensus.h:1502-1523`), and re-proposes when
  our position is stale against `now - proposeINTERVAL` or the close
  time changed (`src/xrpld/consensus/Consensus.h:1642-1648`,
  `src/xrpld/consensus/Consensus.h:1680-1683`).
- `convergePercent_` is round time as a percentage of the previous
  round, floored by `avMIN_CONSENSUS_TIME`
  (`src/xrpld/consensus/Consensus.h:1383-1384`).
- Avalanche cutoffs: init 50% at 0% time
  (`src/xrpld/consensus/ConsensusParms.h:149`), mid 65% at 50%
  (`src/xrpld/consensus/ConsensusParms.h:152`), late 70% at 85%
  (`src/xrpld/consensus/ConsensusParms.h:154`), stuck 95% at 200%,
  looping on itself (`src/xrpld/consensus/ConsensusParms.h:156`).
- `getNeededWeight` advances only when the next state differs, at
  least `avMIN_ROUNDS` rounds ran, and the time percent is reached
  (`src/xrpld/consensus/ConsensusParms.h:173-202`).
- A proposing node's dispute vote flips when yes-weight (including its
  own full weight) strictly exceeds the required percent
  (`src/xrpld/consensus/DisputedTx.h:307-312`); an observing node
  follows simple majority (`src/xrpld/consensus/DisputedTx.h:314-318`).
  Unanimous-against-us early exits avoid pointless flips
  (`src/xrpld/consensus/DisputedTx.h:284-288`).
- A dispute counts as stalled only in the final avalanche state, after
  minimum rounds, with support above 67% or below 33%
  (`src/xrpld/consensus/DisputedTx.h:97-148`).

Harness `avalanche/*`, `dispute/*`, and `converge/*` cases pin these
boundaries, including weight exactly equal to the requirement not
flipping the vote.

## 6. Declaring consensus

- `haveConsensus` counts peers agreeing with our position
  (`src/xrpld/consensus/Consensus.h:1701-1714`), gets finished
  proposers from the adaptor
  (`src/xrpld/consensus/Consensus.h:1715-1716`), computes the stalled
  condition (close-time consensus, disputes exist, all stalled)
  (`src/xrpld/consensus/Consensus.h:1725-1733`), and delegates to
  `checkConsensus` (`src/xrpld/consensus/Consensus.h:1747-1758`).
- `checkConsensus` (declared `src/xrpld/consensus/Consensus.h:96`,
  defined `src/xrpld/consensus/Consensus.cpp:175-269`) returns `No`
  at or under `ledgerMIN_CONSENSUS`
  (`src/xrpld/consensus/Consensus.cpp:202-206`), and also `No` while
  under 3/4 of previous proposers are present and the round is faster
  than previous-plus-minimum
  (`src/xrpld/consensus/Consensus.cpp:208-217`).
- Agreement uses integer percent `(agreeing * 100) / total >= 67`
  (`src/xrpld/consensus/Consensus.cpp:161-164`), so 20/30 = 66 fails;
  the harness pins this floor. Counting self increments both sides
  (`src/xrpld/consensus/Consensus.cpp:152-159`).
- Alone (`total == 0`) consensus requires exceeding
  `ledgerMAX_CONSENSUS` (`src/xrpld/consensus/Consensus.cpp:129-140`);
  stalled disputes declare consensus regardless of agreement percent
  (`src/xrpld/consensus/Consensus.cpp:148-150`).
- Outcomes: `Yes` on our agreement
  (`src/xrpld/consensus/Consensus.cpp:234`), `MovedOn` when finished
  proposers reach the threshold without us
  (`src/xrpld/consensus/Consensus.cpp:239-251`), `Expired` past
  previous-time-times-10 clamped to [15s, 120s]
  (`src/xrpld/consensus/Consensus.cpp:254-264`).
- Even on `Expired`, the caller keeps trying until each avalanche
  level had `avMIN_ROUNDS` establish rounds
  (`src/xrpld/consensus/Consensus.h:1769-1790`).

## 7. Ledger close timing

- Possible resolutions are 10/20/30/60/90/120 seconds
  (`src/xrpld/consensus/LedgerTiming.h:35-41`); default is 30s
  (`src/xrpld/consensus/LedgerTiming.h:44`), genesis 10s
  (`src/xrpld/consensus/LedgerTiming.h:47`).
- Resolution coarsens every 8 ledgers after agreement and refines
  every ledger after disagreement
  (`src/xrpld/consensus/LedgerTiming.h:50-53`,
  `src/xrpld/consensus/LedgerTiming.h:102-121`).
- `roundCloseTime` rounds to the nearest resolution multiple, midway
  up, with epoch as a sentinel
  (`src/xrpld/consensus/LedgerTiming.h:133-145`); `effCloseTime`
  additionally enforces at least prior close plus one second
  (`src/xrpld/consensus/LedgerTiming.h:156-169`).
- Close-time votes are tallied per rounded bin over fresh peers
  (`src/xrpld/consensus/Consensus.h:1526-1531`); with no peers, our
  time is consensus (`src/xrpld/consensus/Consensus.h:1569-1574`).
- `participantsNeeded` rounds `(participants * percent + percent/2) /
  100`, minimum 1 (`src/xrpld/consensus/Consensus.h:1484-1490`), and
  its own comment notes 3-of-5 can satisfy a 70% request
  (`src/xrpld/consensus/Consensus.h:1475-1482`).
- Close-time consensus needs the avalanche needed-weight for adopting
  a time and `avCT_CONSENSUS_PCT` (75%) to declare it
  (`src/xrpld/consensus/Consensus.h:1592-1597`,
  `src/xrpld/consensus/Consensus.h:1623-1628`); ties go to the earliest
  bin (`src/xrpld/consensus/Consensus.h:1608-1613`).
- On accept, an agreed time goes through `effCloseTime` with
  `closeTimeCorrect = true`; agreed disagreement (epoch) becomes
  prior close plus one second with `closeTimeCorrect = false`
  (`src/xrpld/app/consensus/RCLConsensus.cpp:494-508`).

## 8. Validation

- `RCLValidations` is the generic `Validations` over the RCL adaptor
  (`src/xrpld/app/consensus/RCLValidations.h:241`).
- Validation timing parameters: set expiry 10m
  (`src/xrpld/consensus/Validations.h:79`), freshness 20s
  (`src/xrpld/consensus/Validations.h:89`).
- `isCurrent` requires sign time inside (now-3m, now+5m) and seen time
  under now+3m (`src/xrpld/consensus/Validations.h:149-167`).
- `SeqEnforcer` rejects non-increasing validation sequences, resetting
  after the 10m set expiry (`src/xrpld/consensus/Validations.h:99-140`).
- Received-validation statuses are `current`, `stale`, `badSeq`,
  `multiple`, `conflicting` (`src/xrpld/consensus/Validations.h:169-180`).
- Preferred-ledger selection comes from the validation trie
  (`src/xrpld/consensus/Validations.h:850-855`), and the adaptor's
  `getPrevLedger` returns that preferred ledger to the engine
  (`src/xrpld/app/consensus/RCLConsensus.cpp:297-316`).
- Trusted counts feed the engine: `proposersValidated` is
  `numTrustedForLedger` (`src/xrpld/app/consensus/RCLConsensus.cpp:281-284`)
  and `proposersFinished` is `getNodesAfter`
  (`src/xrpld/app/consensus/RCLConsensus.cpp:287-294`).
- `doAccept` builds the new LCL
  (`src/xrpld/app/consensus/RCLConsensus.cpp:542-550`) and validates
  only when validating, not `MovedOn`, and the sequence may be
  validated (`src/xrpld/app/consensus/RCLConsensus.cpp:601-604`).
- `validate` forces strictly increasing validation timestamps
  (`src/xrpld/app/consensus/RCLConsensus.cpp:820-824`), sets ledger
  hash, consensus hash, and sequence, flagging full validation only
  when proposing (`src/xrpld/app/consensus/RCLConsensus.cpp:838-847`),
  then broadcasts a `TMValidation`
  (`src/xrpld/app/consensus/RCLConsensus.cpp:926-928`). Without keys it
  warns and returns (`src/xrpld/app/consensus/RCLConsensus.cpp:826-831`).

## 9. Limits of this analysis

- Anchors are text at the pinned commit; nothing here executes or
  builds postfiatd, so runtime behaviour, timing under load, and
  network interaction are not measured.
- The harness mirrors decision arithmetic only. It does not model
  dispute creation from transaction-set comparison, peer-proposal
  ingestion, wrong-ledger recovery, censorship detection, negative-UNL
  or amendment/fee voting, or validation trie internals beyond the
  cited currency/sequence rules.
- Percentages are integer arithmetic in the source; boundary behaviour
  (66% floors, strict-greater dispute flips, rounded
  `participantsNeeded`) is exactly where the model cases concentrate.
