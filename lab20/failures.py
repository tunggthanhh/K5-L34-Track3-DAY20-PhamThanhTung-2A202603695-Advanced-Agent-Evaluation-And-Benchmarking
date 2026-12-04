"""Block 3.3 — 5-bucket MECE failure breakdown of the dev-baseline run.

Every FAILED trial (final attempt status 'fail' or 'error') gets exactly ONE bucket: the first rule that fires.

  5a Harness / Infra Error        status == 'error' OR termination_reason in {'infra_error', 'max_turns'}
  4 Simulator / Ambiguity Breakdown   audit.sim_drift_evidence(...) fires OR audit.has_uncertainty(...)
  2 Tool Schema / Arg Error       a WRITE tool call returned "Error: ..." and no LATER call to the same tool name
                                  succeeded (the agent never recovered)
  1 Policy / Reasoning Violation  replaying the successful write calls in order on a fresh env, at least one
                                  violates policy_rules.check_action (evaluated on the DB *before* that call)
  5b Harness / Infra Error        some TOOL message contains "[truncated by harness]" AND the trajectory has no
                                  successful write call (the agent never saw the data it needed)
  3 Context / State Tracking Loss  the agent performed FEWER successful write calls than the golden answer has,
                                  or wrote to an order that no golden action touches
  Other                           none of the above (should stay < 15 %)

Evaluation order: 5a -> 4 -> 2 -> 1 -> 5b -> 3 -> Other (MECE by construction).
"""
from __future__ import annotations

from collections import Counter

from benchmarks.tau2_bench_lite import RetailEnv, WRITE_TOOLS, load_fresh_db

from . import audit
from .common import FAILURE_BUCKETS, OTHER_BUCKET, tool_calls_with_results
from .ofat import final_attempts
from .policy_rules import check_action

TRUNC = "[truncated by harness]"


def classify_failure(rec: dict, task: dict, rules: dict, fresh_db: dict | None = None) -> tuple[str, str]:
    """Return (bucket, evidence) for ONE failed final attempt."""
    fresh_db = fresh_db or load_fresh_db()
    calls = tool_calls_with_results(rec)
    good_writes = audit.successful_write_calls(rec)
    if rec.get("status") == "error" or rec.get("termination_reason") in {"infra_error", "max_turns"}:
        return "Harness / Infra Error", f"status={rec.get('status')}, termination_reason={rec.get('termination_reason')}"
    sd = audit.sim_drift_evidence(rec, task, fresh_db, rules)
    if sd is not None:
        return "Simulator / Ambiguity Breakdown", sd
    if audit.has_uncertainty(rec, rules):
        return "Simulator / Ambiguity Breakdown", "user uncertainty marker"
    for idx, (c, res) in enumerate(calls):
        if c.get("name") in WRITE_TOOLS and str(res).startswith("Error:"):
            later_ok = any(
                lc.get("name") == c.get("name") and not str(lres).startswith("Error:")
                for lc, lres in calls[idx + 1:]
            )
            if not later_ok:
                return "Tool Schema / Arg Error", f"{c.get('name')} failed without recovery: {str(res)[:80]}"
    env = RetailEnv()
    for c in good_writes:
        viol = check_action(env.db, c["name"], c.get("arguments", {}))
        if viol:
            return "Policy / Reasoning Violation", f"{c['name']} violates {','.join(viol)}"
        env.call(c["name"], c.get("arguments", {}))
    if any(m.get("role") == "tool" and TRUNC in str(m.get("content", "")) for m in rec.get("messages", [])) and not good_writes:
        return "Harness / Infra Error", "tool output truncated by harness with no successful write calls"
    golden_acts = task.get("golden_actions", [])
    golden_orders = {a.get("arguments", {}).get("order_id") for a in golden_acts if "order_id" in a.get("arguments", {})}
    if len(good_writes) < len(golden_acts):
        return "Context / State Tracking Loss", f"performed {len(good_writes)} writes < {len(golden_acts)} golden"
    for c in good_writes:
        oid = c.get("arguments", {}).get("order_id")
        if oid and oid not in golden_orders:
            return "Context / State Tracking Loss", f"wrote to order {oid} not in golden actions"
    return OTHER_BUCKET, "unclassified failure"


def failure_breakdown(records: list[dict], tasks: dict, rules: dict) -> list[dict]:
    """One row per failed trial, sorted by (task_id, trial): task_id, trial, attempt, status, bucket, evidence."""
    fresh = load_fresh_db()
    rows = []
    for (tid, trial), r in sorted(final_attempts(records).items()):
        if r["status"] == "pass":
            continue
        bucket, ev = classify_failure(r, tasks[tid], rules, fresh)
        rows.append({"task_id": tid, "trial": trial, "attempt": r["attempt"], "status": r["status"],
                     "bucket": bucket, "evidence": ev})
    return rows


def prioritise(rows: list[dict], leverage: dict[str, float]) -> list[dict]:
    """Frequency x Fix-Leverage matrix. One row per bucket in FAILURE_BUCKETS + [OTHER_BUCKET] with keys
    bucket, count, share (= count / total failures, round 4), leverage, priority_score (= share * leverage,
    round 4), rank (1 = highest score; ties broken by higher count, then bucket name). Sorted by rank."""
    total = len(rows)
    counts = Counter(r["bucket"] for r in rows)
    items = []
    for b in list(FAILURE_BUCKETS) + [OTHER_BUCKET]:
        cnt = counts[b]
        share = round(cnt / total, 4) if total else 0.0
        lev = float(leverage.get(b, 0.0))
        score = round(share * lev, 4)
        items.append({"bucket": b, "count": cnt, "share": share, "leverage": lev, "priority_score": score})
    items.sort(key=lambda x: (-x["priority_score"], -x["count"], x["bucket"]))
    for rank, item in enumerate(items, start=1):
        item["rank"] = rank
    return items
