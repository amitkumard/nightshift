"""Send each call to the cheapest model that has earned the job."""
import random, time

class Router:
    def __init__(self, store, jobs, teacher, student, shadow=0.05,
                 alarm=0.85, min_checks=30, rng=None):
        self.store, self.jobs = store, jobs
        self.teacher, self.student = teacher, student
        self.shadow, self.alarm = shadow, alarm
        self.min_checks = min_checks
        self.rng = rng or random.Random()
        self.last_call = time.monotonic()

    def ask(self, name, text):
        self.last_call = time.monotonic()
        job = self.jobs[name]
        version = None if job.pinned else self.store.live_version(name)
        if version is None:
            return self._teacher(job, text)
        try:
            out = self.student(job, text, version)
        except Exception:          # local server down, timeout, bad JSON
            out = None
        if not job.valid(out):
            return self._teacher(job, text)
        check = None
        if self.rng.random() < self.shadow:
            try:
                check = self.teacher(job, text)
            except Exception:      # a failed check must not fail the user
                check = None
        self.store.log(name, text, "student", out, check, out)
        if check is not None:
            self._watch(name)
        return out

    def _teacher(self, job, text):
        out = self.teacher(job, text)
        if not job.valid(out):
            raise ValueError(f"big model broke the {job.name} schema: {out}")
        self.store.log(job.name, text, "teacher", out, out)
        return out

    def _watch(self, name):
        """Take the job back if live agreement slips."""
        checks = self.store.recent_shadow(name)
        if len(checks) >= self.min_checks:
            agree = sum(t == s for t, s in checks) / len(checks)
            if agree < self.alarm:
                self.store.demote(name)
