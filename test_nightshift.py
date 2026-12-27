"""python test_nightshift.py"""
import json, os, random, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer
import models, export
from gate import exam, wilson_lower
from jobs import JOBS, Job
from night import grade_and_promote, run_when_idle
from router import Router
from store import Store, split_of

big = lambda j, t: {j.field: j.labels[0]}
wrong = lambda j, t, v=None: {j.field: j.labels[1]}
def boom(*a): raise ConnectionError
T = "alert %d: disk full"

def test_split_no_leak():
    assert split_of("row 1 bad") == split_of("ROW 999 bad")

def test_wilson():
    assert wilson_lower(34, 34) < .90 < wilson_lower(35, 35)
    assert abs(wilson_lower(18, 20) - .699) < .001

def test_fallback_when_student_dies_or_is_invalid():
    for bad in (boom, lambda *a: {"cause": "banana"}, lambda *a: "text"):
        s = Store(":memory:"); s.promote("triage", "v1")
        assert Router(s, JOBS, big, bad).ask("triage", "x") == \
            {"cause": "schema_drift"}
        assert s.db.execute("SELECT served_by FROM calls").fetchone()[0] == "teacher"

def test_failed_shadow_does_not_fail_user():
    s = Store(":memory:"); s.promote("triage", "v1")
    assert Router(s, JOBS, boom, wrong, shadow=1).ask("triage", "x")

def test_pinned_job_ignores_promotion():
    s = Store(":memory:"); s.promote("p", "v1")
    j = {"p": Job("p", "", "a", ("x", "y"), pinned=True)}
    assert Router(s, j, big, wrong).ask("p", "t") == {"a": "x"}

def test_drift_demotes_and_drops_old_labels():
    s = Store(":memory:"); r = Router(s, JOBS, big, wrong, shadow=1)
    r.ask("triage", "old"); s.promote("triage", "v1")
    for i in range(30): r.ask("triage", f"t{i}")
    assert s.live_version("triage") is None
    assert not s.rows("train", "triage") + s.rows("exam", "triage")

def test_veto_blocks_high_score():
    s = Store(":memory:"); j = JOBS["next_step"]
    words = [f"{a}{b}" for a in "abcdefghijklmnopqrst" for b in "abcdefghijklmnopqrstuvwxyz"]
    for w in words: s.log(j.name, w, "teacher", 0, {"step": "hold"})
    bad = s.rows("exam", j.name)[0][1]
    r = exam(s, j, lambda j, t: {"step": "rerun" if t == bad else "hold"}, "v")
    assert r["lower"] > .9 and r["vetoes"] == 1 and not r["passed"]

def test_worse_version_does_not_replace_live():
    s = Store(":memory:"); j = {"triage": JOBS["triage"]}
    ws = [f"{a}{b}" for a in "abcdefghijklmnopqrst" for b in "abcdefghijklmnopqrstuvwxyz"]
    for w in ws: s.log("triage", w, "teacher", 0, big(JOBS["triage"], w))
    miss = s.rows("exam", "triage")[0][1]
    st = lambda j, t, v: wrong(j, t) if v == "v2" and t == miss else big(j, t)
    grade_and_promote(s, j, st, "v1"); assert s.live_version("triage") == "v1"
    r = grade_and_promote(s, j, st, "v2")
    assert r[0]["lower"] > .9 and s.live_version("triage") == "v1"

def test_training_stops_when_request_arrives():
    r = Router(Store(":memory:"), JOBS, big, wrong)
    threading.Timer(.6, lambda: setattr(r, "last_call", time.monotonic())).start()
    t = time.time()
    assert run_when_idle([sys.executable, "-c", "import time;time.sleep(30)"],
                         r, quiet_s=.1, poll_s=.05) is False
    assert time.time() - t < 5

def test_export_has_no_exam_rows():
    s = Store(":memory:"); r = Router(s, JOBS, big, wrong)
    for w in "abcdefghijklmnopqrst": r.ask("triage", w)
    p = tempfile.mktemp(); n = export.export(s, p)
    got = {json.loads(l)["messages"][1]["content"] for l in open(p)}
    assert n and not got & {x[1] for x in s.rows("exam")}

def test_http_adapters():
    seen = []
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(b); m = {"content": '{"cause": "resource"}'}
            out = json.dumps({"choices": [{"message": m}], "message": m}).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(out)
        def log_message(self, *a): pass
    h = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=h.serve_forever, daemon=True).start()
    u = f"http://127.0.0.1:{h.server_port}"
    os.environ.update(TEACHER_URL=u, TEACHER_MODEL="m", TEACHER_KEY="k")
    j = JOBS["triage"]; assert models.teacher(j, "x") == {"cause": "resource"}
    post = models._post
    models._post = lambda url, b: post(url.replace("http://localhost:11434", u), b)
    assert models.student(j, "x", "v1") == {"cause": "resource"}
    models._post = post
    assert seen[1]["format"] == j.schema and seen[0]["messages"] == seen[1]["messages"]

if __name__ == "__main__":
    ts = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for t in ts: t()
    print(len(ts), "tests passed")
