import math
from statistics import mean, median, variance
from sqlalchemy import select
from .. import models as m
from ..evidence import write


def evaluate(samples, metric):
    """Per-Reel reach-normalized rates, independent groups, Welch-style interval."""
    arms = {"A": [], "B": []}
    for x in samples:
        metrics = x["metrics"]
        if x["arm"] in arms and metrics.get("reach", 0) > 0 and metric in metrics:
            arms[x["arm"]].append(metrics[metric] / metrics["reach"])
    a, b = arms.values()
    if min(len(a), len(b)) < 12:
        return None
    diff = mean(b) - mean(a)
    radius = 2.21 * math.sqrt(variance(a) / len(a) + variance(b) / len(b))
    return {
        "control_mean": mean(a),
        "variant_mean": mean(b),
        "difference": diff,
        "interval": [diff - radius, diff + radius],
        "sample_sizes": [len(a), len(b)],
        "recommendation": "Retest variant"
        if diff > radius
        else "Retest control"
        if -diff > radius
        else "Continue collecting evidence",
        "limitation": "Approximate interval; distribution and audience changes can confound results. Not proof of causality.",
    }


def learn(s, aid, experiment, window):
    if not experiment or window != 24:
        return
    plan = s.get(m.Experiment, experiment["id"])
    rows = s.scalars(select(m.Insight).where(m.Insight.account_id == aid))
    samples = [
        {**r.payload, "arm": r.payload["experiment"]["arm"]}
        for r in rows
        if r.payload.get("window") == window
        and r.payload.get("comparable", False)
        and (r.payload.get("experiment") or {}).get("id") == plan.id
    ]
    outcome = evaluate(samples, plan.payload["metric"])
    if outcome:
        write(
            s,
            m.Learning,
            aid,
            {**outcome, "experiment": plan.id, "metric": plan.payload["metric"], "window": window},
        )


def baseline(s, aid, window, metrics):
    """Missing denominators/metrics are omitted rather than converted to zeros."""
    rows = s.scalars(
        select(m.Insight.payload)
        .where(m.Insight.account_id == aid, m.Insight.payload["window"].as_integer() == window)
        .order_by(m.Insight.created_at.desc())
        .limit(60)
    )
    previous = [r["metrics"] for r in rows if r.get("comparable") and r["metrics"].get("reach", 0) > 0]
    result = {}
    for metric in ["saved", "shares", "comments", "likes", "ig_reels_avg_watch_time", "reels_skip_rate"]:
        if metric not in metrics or metrics.get("reach", 0) <= 0:
            continue
        rate = lambda r: (
            r[metric] / r["reach"] if metric in {"saved", "shares", "comments", "likes"} else r[metric]
        )
        values = [rate(r) for r in previous if metric in r]
        if len(values) >= 5:
            result[metric] = {
                "account_median": median(values),
                "observed": rate(metrics),
                "sample_size": len(values),
            }
    return result


def propose_experiment(s, a):
    if s.scalar(select(m.Experiment.id).where(m.Experiment.account_id == a.id).limit(1)):
        return
    rows = list(
        s.scalars(
            select(m.Insight.payload).where(
                m.Insight.account_id == a.id, m.Insight.payload["window"].as_integer() == 24
            )
        )
    )
    useful = [
        r
        for r in rows
        if r.get("comparable") and r["metrics"].get("reach", 0) > 0 and "saved" in r["metrics"]
    ]
    if len(useful) >= 12:
        write(
            s,
            m.Experiment,
            a.id,
            {
                "active": True,
                "variable": "hook",
                "control": "Open with a concrete question",
                "variant": "Open with the outcome, then explain it",
                "metric": "saved",
                "source": "analyst",
                "baseline_samples": len(useful),
            },
            key="initial-hook-test",
        )
