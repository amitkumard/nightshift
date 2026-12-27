"""The whole loop on a laptop: no GPU, no API key, no downloads.
Big model  = hand-written rules. Small model = a word-count classifier
that really learns from the log. Swap in models.py for real ones."""
import math, os, random, sys, time
from collections import Counter, defaultdict
from gate import wilson_lower
from jobs import JOBS
from night import grade_and_promote, run_when_idle
from router import Router
from store import Store

R = random.Random(11)
SAY = {
  "schema_drift": ["column {c} not found", "type mismatch on {c}",
                   "unexpected new field {c}"],
  "late_data": ["source file not arrived", "partition missing after cutoff",
                "upstream feed delayed {n} min"],
  "permission": ["access denied on read", "token expired",
                 "403 from storage"],
  "resource": ["executor out of memory", "cluster start timeout",
               "disk full on worker {n}"],
  "bad_rows": ["null keys in {c}", "duplicate ids in {c}",
               "negative values in {c}"]}
TABLES = {"orders": 1, "revenue": 1, "inventory": 1,
          "clicks": 0, "surveys": 0, "sandbox": 0}

def alert(rng=R):
    cause = rng.choice(list(SAY))
    msg = rng.choice(SAY[cause]).format(
        c=rng.choice(["sku", "store_id", "price", "week"]),
        n=rng.randint(2, 90))
    return (f"table={rng.choice(list(TABLES))} mode="
            f"{rng.choice(['append', 'merge'])} tries={rng.randint(1, 4)} "
            f"rows={rng.choice(['none', 'partial'])} "
            f"region={rng.choice(['in', 'uk', 'us', 'es'])} :: {msg}")

def big(job, text):
    head, msg = text.split(" :: ")
    kv = dict(p.split("=") for p in head.split())
    cause = next(c for c, ms in SAY.items() for m in ms
                 if all(w in msg for w in m.split() if "{" not in w))
    if job.name == "triage":
        return {"cause": cause}
    if job.name == "severity":
        return {"severity": "high" if TABLES[kv["table"]] else "low"}
    # Rerunning a half-written append duplicates data: a rule about a
    # COMBINATION of facts, which a word counter cannot represent.
    if kv["mode"] == "append" and kv["rows"] == "partial":
        return {"step": "hold"}
    if cause in ("late_data", "resource") and int(kv["tries"]) < 3:
        return {"step": "rerun"}
    return {"step": "escalate"}

class WordCounter:
    """Naive Bayes: each word votes for a label, independently."""
    def __init__(self):
        self.versions = {}
    def fit(self, rows, version):
        words, labels = defaultdict(Counter), defaultdict(Counter)
        for job, text, truth in rows:
            y = truth[JOBS[job].field]
            labels[job][y] += 1
            words[job, y].update(text.split())
        self.versions[version] = words, labels
    def __call__(self, job, text, version):
        words, labels = self.versions[version]
        def score(y):
            c = words[job.name, y]
            total = sum(c.values()) + 500
            return math.log(labels[job.name][y] + 1) + sum(
                math.log((c[w] + 1) / total) for w in text.split())
        return {job.field: max(job.labels, key=score)}

def show(report):
    print(f"  {'job':<10}{'exam':>9}{'raw':>7}{'lower':>7}{'veto':>6}  result")
    for r in report:
        raw = r["right"] / r["n"] if r["n"] else 0
        print(f"  {r['job']:<10}{r['right']:>4}/{r['n']:<4}{raw:>7.0%}"
              f"{r['lower']:>7.0%}{r['vetoes']:>6}  "
              f"{'PROMOTED' if r['passed'] else 'not promoted'}")

def day(router, n):
    for _ in range(n):
        router.ask(R.choice(list(JOBS)), alert())

def share(store, since):
    c = dict(store.db.execute("SELECT served_by, COUNT(*) FROM calls "
                              "WHERE id>? GROUP BY 1", (since,)))
    return c.get("student", 0) / sum(c.values())

if __name__ == "__main__":
    if os.path.exists("demo.db"):
        os.remove("demo.db")
    store, small = Store("demo.db"), WordCounter()
    router = Router(store, JOBS, big, small, shadow=0.10, rng=R)
    for night, calls in enumerate((60, 240, 900), 1):
        mark = store.db.execute("SELECT COALESCE(MAX(id),0) FROM calls"
                                ).fetchone()[0]
        day(router, calls)
        print(f"Day {night}: {calls} calls, "
              f"{share(store, mark):.0%} served by the small model")
        ok = run_when_idle([sys.executable, "-c", "pass"], router,
                           quiet_s=0.2, poll_s=0.05)
        assert ok
        small.fit(store.rows("train"), f"v{night}")
        show(grade_and_promote(store, JOBS, small, f"v{night}"))
    mark = store.db.execute("SELECT MAX(id) FROM calls").fetchone()[0]
    day(router, 1000)
    print(f"Day 4: 1000 calls, {share(store, mark):.0%} "
          "served by the small model")
    # Drift: the business reclassifies a table; the small model is stale.
    TABLES.update(clicks=1, surveys=1)
    n = 0
    while store.live_version("severity") and n < 5000:
        router.ask("severity", alert()); n += 1
    print(f"Drift: 'severity' taken back after {n} calls")
    day(router, 900)
    small.fit(store.rows("train"), "v5")
    print("Night after the drift, trained on fresh labels only:")
    show(grade_and_promote(store, JOBS, small, "v5"))
