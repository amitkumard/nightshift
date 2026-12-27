"""The exam. A job is promoted on evidence, not on a lucky score."""
import math, time

def wilson_lower(right, n, z=1.96):
    """Low end of the 95% Wilson interval for a pass rate."""
    if n == 0:
        return 0.0
    p = right / n
    mid = p + z * z / (2 * n)
    pad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - pad) / (1 + z * z / n)

def exam(store, job, student, version):
    n = right = vetoes = 0
    for _, text, truth in store.rows("exam", job.name):
        out = student(job, text)
        n += 1
        if out == truth:
            right += 1
        elif not job.valid(out) or (truth[job.field],
                                    out[job.field]) in job.never:
            vetoes += 1
    lower = wilson_lower(right, n)
    passed = lower >= job.floor and vetoes == 0 and not job.pinned
    store.db.execute(
        "INSERT INTO exams(ts,version,job,n,right,vetoes,lower,passed) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (time.time(), version, job.name, n, right, vetoes, lower, passed))
    store.db.commit()
    return dict(job=job.name, n=n, right=right, vetoes=vetoes,
                lower=lower, passed=passed)
