"""Run one training round while nobody is using the agent."""
import subprocess, time
from gate import exam

def is_quiet(router, quiet_s):
    return time.monotonic() - router.last_call >= quiet_s

def run_when_idle(cmd, router, quiet_s=900, poll_s=2):
    """Start cmd after a quiet spell; stop it when a request arrives.
    Returns True only if training finished."""
    while not is_quiet(router, quiet_s):
        time.sleep(poll_s)
    started = router.last_call
    proc = subprocess.Popen(cmd)
    while proc.poll() is None:
        if router.last_call != started:      # somebody is back
            proc.terminate()                 # train.py saves on SIGTERM
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            return False
        time.sleep(poll_s)
    return proc.returncode == 0

def grade_and_promote(store, jobs, student, version):
    """Promote a version only if it passes AND is no worse than the one
    already serving. Otherwise nothing changes."""
    report = []
    for job in jobs.values():
        if job.pinned:
            continue
        r = exam(store, job, lambda j, t: student(j, t, version), version)
        old = store.live_version(job.name)
        if r["passed"] and old and old != version:
            was = exam(store, job, lambda j, t: student(j, t, old), old)
            r["passed"] = r["right"] >= was["right"]
        if r["passed"]:
            store.promote(job.name, version)
        report.append(r)
    return report
