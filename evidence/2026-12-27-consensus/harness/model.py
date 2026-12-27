#!/usr/bin/env python3
"""Synthetic stdlib model of postfiatd consensus decision rules.

Re-implements, on synthetic inputs only, the arithmetic of
shouldCloseLedger / checkConsensus / avalanche getNeededWeight /
DisputedTx::updateVote / participantsNeeded / ledger close-time
rounding and resolution / ConsensusProposal sequence handling /
validation currency and sequence enforcement, as read at pinned
commit 0085a1ff885d6a446369cf73a4430f75af22be55. It does not execute
postfiatd and models no networking, signing, or ledger application.
JSON on stdout, human log on stderr. Deterministic.
"""
import hashlib
import json
import sys

# ConsensusParms.h:79,82-83,86-87,95-96,99,102,105,113-114,126-127,160,165,169
MIN_PCT = 67
IDLE_MS = 15000
MIN_CONSENSUS_MS = 1950
MAX_CONSENSUS_MS = 15000
MIN_CLOSE_MS = 2000
ABANDON_FACTOR = 10
ABANDON_MS = 120000
AV_MIN_TIME_MS = 5000
AV_CT_PCT = 75
AV_MIN_ROUNDS = 2
# ConsensusParms.h:149,152,154,156  state -> (time_pct, pct, next)
CUTOFFS = {"init": (0, 50, "mid"), "mid": (50, 65, "late"),
           "late": (85, 70, "stuck"), "stuck": (200, 95, "stuck")}
RESOLUTIONS = [10, 20, 30, 60, 90, 120]  # LedgerTiming.h:35-41


def should_close(any_tx, prev, closed, validated, prev_round,
                 since_prev, open_ms, idle=IDLE_MS):
    # Consensus.cpp:57-103 (times in ms)
    if prev_round < -1000 or prev_round > 600000 or since_prev > 600000:
        return True
    if closed + validated > prev // 2:
        return True
    if not any_tx:
        return since_prev >= idle
    if open_ms < MIN_CLOSE_MS:
        return False
    if open_ms < prev_round // 2:
        return False
    return True


def reached(agreeing, total, count_self, pct=MIN_PCT,
            reached_max=False, stalled=False):
    # Consensus.cpp:115-172
    if total == 0:
        return bool(reached_max)
    if stalled:
        return True
    if count_self:
        agreeing += 1
        total += 1
    return (agreeing * 100) // total >= pct


def check_consensus(prev, cur, agree, finished, prev_t, cur_t,
                    stalled=False, proposing=False):
    # Consensus.cpp:175-269
    if cur_t <= MIN_CONSENSUS_MS:
        return "No"
    if cur < (prev * 3 // 4) and cur_t < prev_t + MIN_CONSENSUS_MS:
        return "No"
    over_max = cur_t > MAX_CONSENSUS_MS
    if reached(agree, cur, proposing, MIN_PCT, over_max, stalled):
        return "Yes"
    if reached(finished, cur, False, MIN_PCT, over_max, False):
        return "MovedOn"
    limit = min(max(prev_t * ABANDON_FACTOR, MAX_CONSENSUS_MS), ABANDON_MS)
    if cur_t > limit:
        return "Expired"
    return "No"


def needed_weight(state, percent_time, rounds, minimum=AV_MIN_ROUNDS):
    # ConsensusParms.h:173-202
    _, pct, nxt = CUTOFFS[state]
    if nxt != state and rounds >= minimum:
        next_time, next_pct, _ = CUTOFFS[nxt]
        if percent_time >= next_time:
            return [next_pct, nxt]
    return [pct, None]


def dispute_vote(yays, nays, our, required, proposing):
    # DisputedTx.h:279-342; returns [changed, new_vote]
    if our and nays == 0:
        return [False, our]
    if not our and yays == 0:
        return [False, our]
    if proposing:
        weight = (yays * 100 + (100 if our else 0)) // (nays + yays + 1)
        new = weight > required
    else:
        new = yays > nays
    return [new != our, new]


def participants_needed(participants, percent):
    # Consensus.h:1484-1490
    result = ((participants * percent) + (percent // 2)) // 100
    return 1 if result == 0 else result


def round_close(t, resolution):
    # LedgerTiming.h:133-145; t=0 is the epoch sentinel
    if t == 0:
        return 0
    t2 = t + resolution // 2
    return t2 - (t2 % resolution)


def eff_close(t, resolution, prior):
    # LedgerTiming.h:156-169
    if t == 0:
        return 0
    return max(round_close(t, resolution), prior + 1)


def next_resolution(prev, agree, seq):
    # LedgerTiming.h:80-124 (increase every 8, decrease every 1)
    i = RESOLUTIONS.index(prev)
    if not agree and seq % 1 == 0 and i + 1 < len(RESOLUTIONS):
        return RESOLUTIONS[i + 1]
    if agree and seq % 8 == 0 and i > 0:
        return RESOLUTIONS[i - 1]
    return prev


def proposal_seq(actions):
    # ConsensusProposal.h:65,68,174-200: seqJoin=0, seqLeave=0xffffffff
    seq = 0
    for a in actions:
        if a == "change" and seq != 0xFFFFFFFF:
            seq += 1
        elif a == "bow":
            seq = 0xFFFFFFFF
    return seq


def is_current(now, sign, seen):
    # Validations.h:149-167; early/wall/local = 3m/5m/3m in seconds
    return (sign > now - 180 and sign < now + 300
            and (seen == 0 or seen < now + 180))


def seq_enforcer(events):
    # Validations.h:99-140; set expiry 10m; events are (now, seq)
    seq, when, out = 0, 0, []
    for now, s in events:
        if now > when + 600:
            seq = 0
        if s <= seq:
            out.append(False)
        else:
            seq, when = s, now
            out.append(True)
    return out


def converge_percent(round_ms, prev_ms):
    # Consensus.h:1383-1384
    return round_ms * 100 // max(prev_ms, AV_MIN_TIME_MS)


CASES = []


def case(name, got, want):
    CASES.append({"name": name, "got": got, "want": want,
                  "pass": got == want})


# shouldCloseLedger (Consensus.cpp:57-103)
case("close/normal", should_close(True, 10, 0, 0, 4000, 5000, 3000), True)
case("close/min-close", should_close(True, 10, 0, 0, 4000, 5000, 1999), False)
case("close/half-prev-round", should_close(True, 10, 0, 0, 8000, 5000, 3000), False)
case("close/idle-not-yet", should_close(False, 10, 0, 0, 4000, 14999, 3000), False)
case("close/idle-reached", should_close(False, 10, 0, 0, 4000, 15000, 3000), True)
case("close/others-majority", should_close(False, 10, 3, 3, 4000, 0, 0), True)
case("close/others-half-only", should_close(False, 10, 5, 0, 4000, 0, 0), False)
case("close/unexpected-times", should_close(True, 10, 0, 0, -2000, 0, 0), True)
# checkConsensusReached (Consensus.cpp:115-172)
case("reached/70pct", reached(7, 10, False), True)
case("reached/60pct", reached(6, 10, False), False)
case("reached/66-floor", reached(20, 30, False), False)
case("reached/count-self-fail", reached(1, 2, True), False)
case("reached/alone-after-max", reached(0, 0, False, reached_max=True), True)
case("reached/alone-before-max", reached(0, 0, False), False)
case("reached/stalled", reached(0, 10, False, stalled=True), True)
# checkConsensus (Consensus.cpp:175-269)
case("consensus/too-early", check_consensus(10, 10, 10, 0, 4000, 1950), "No")
case("consensus/yes", check_consensus(10, 10, 7, 0, 4000, 2000), "Yes")
case("consensus/no", check_consensus(10, 10, 6, 0, 4000, 2000), "No")
case("consensus/moved-on", check_consensus(10, 10, 0, 7, 4000, 2000), "MovedOn")
case("consensus/expired", check_consensus(10, 10, 0, 6, 4000, 41000), "Expired")
case("consensus/few-proposers-fast",
     check_consensus(20, 10, 10, 0, 4000, 3000), "No")
case("consensus/few-proposers-later",
     check_consensus(20, 10, 10, 0, 4000, 6000), "Yes")
case("consensus/stalled-yes",
     check_consensus(10, 10, 0, 0, 4000, 2000, stalled=True), "Yes")
# avalanche getNeededWeight (ConsensusParms.h:149-202)
case("avalanche/init-hold", needed_weight("init", 49, 2), [50, None])
case("avalanche/init-to-mid", needed_weight("init", 50, 2), [65, "mid"])
case("avalanche/min-rounds", needed_weight("init", 90, 1), [50, None])
case("avalanche/mid-to-late", needed_weight("mid", 85, 2), [70, "late"])
case("avalanche/late-hold", needed_weight("late", 199, 2), [70, None])
case("avalanche/late-to-stuck", needed_weight("late", 200, 2), [95, "stuck"])
case("avalanche/stuck-loops", needed_weight("stuck", 500, 9), [95, None])
# DisputedTx::updateVote (DisputedTx.h:279-342)
case("dispute/no-nays-early", dispute_vote(3, 0, True, 95, True), [False, True])
case("dispute/no-yays-early", dispute_vote(0, 3, False, 50, True), [False, False])
case("dispute/flip-yes", dispute_vote(3, 1, False, 50, True), [True, True])
case("dispute/flip-no", dispute_vote(1, 3, True, 50, True), [True, False])
case("dispute/weight-eq-required", dispute_vote(2, 2, False, 40, True),
     [False, False])
case("dispute/observing-majority", dispute_vote(3, 2, False, 95, False),
     [True, True])
# participantsNeeded (Consensus.h:1484-1490)
case("needed/5-at-70", participants_needed(5, 70), 3)
case("needed/4-at-75-ct", participants_needed(4, AV_CT_PCT), 3)
case("needed/floor-to-one", participants_needed(1, 50), 1)
# close-time rounding / resolution (LedgerTiming.h:35-169)
case("time/round-down", round_close(100, 30), 90)
case("time/round-midway-up", round_close(105, 30), 120)
case("time/eff-prior-plus-one", eff_close(100, 30, 95), 96)
case("time/eff-rounded", eff_close(200, 30, 100), 210)
case("time/resolution-finer-on-disagree", next_resolution(30, False, 5), 60)
case("time/resolution-coarser-on-agree-8", next_resolution(30, True, 8), 20)
case("time/resolution-hold", next_resolution(30, True, 7), 30)
# proposal sequence (ConsensusProposal.h:65-200)
case("proposal/join-then-change", proposal_seq(["change", "change"]), 2)
case("proposal/bow-out", proposal_seq(["change", "bow"]), 4294967295)
case("proposal/no-increment-after-bow",
     proposal_seq(["bow", "change"]), 4294967295)
# validation currency / sequence (Validations.h:99-167)
case("validation/current", is_current(1000, 1000, 1000), True)
case("validation/too-early-sign", is_current(1000, 800, 1000), False)
case("validation/stale-seen", is_current(1000, 1000, 1300), False)
case("validation/seq-increasing",
     seq_enforcer([(0, 5), (10, 6), (20, 6)]), [True, True, False])
case("validation/seq-reset-after-expiry",
     seq_enforcer([(0, 5), (700, 5)]), [True, True])
# convergePercent (Consensus.h:1383-1384)
case("converge/half-of-prev", converge_percent(2500, 5000), 50)
case("converge/min-time-floor", converge_percent(2500, 1000), 50)


def main():
    passed = sum(1 for c in CASES if c["pass"])
    canonical = json.dumps(CASES, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    overall = passed == len(CASES)
    for c in CASES:
        print(f"{'PASS' if c['pass'] else 'FAIL'} {c['name']} "
              f"got={c['got']!r} want={c['want']!r}", file=sys.stderr)
    print(f"HARNESS {'PASS' if overall else 'FAIL'}: "
          f"{passed}/{len(CASES)} cases passed", file=sys.stderr)
    print(f"digest: {digest}", file=sys.stderr)
    print("synthetic model only; postfiatd was not executed",
          file=sys.stderr)
    json.dump({"passed": passed, "total": len(CASES),
               "overall_pass": overall, "digest": digest,
               "synthetic": True, "cases": CASES},
              sys.stdout, indent=2, sort_keys=True)
    print()
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
