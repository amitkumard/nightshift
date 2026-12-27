"""One SQLite file: every call, every exam, every promotion."""
import hashlib, json, re, sqlite3, time

DDL = """
CREATE TABLE IF NOT EXISTS calls(
  id INTEGER PRIMARY KEY, ts REAL, job TEXT, text TEXT, split TEXT,
  served_by TEXT, answer TEXT, teacher TEXT, student TEXT);
CREATE TABLE IF NOT EXISTS exams(
  id INTEGER PRIMARY KEY, ts REAL, version TEXT, job TEXT,
  n INT, right INT, vetoes INT, lower REAL, passed INT);
CREATE TABLE IF NOT EXISTS live(
  job TEXT PRIMARY KEY, version TEXT, since REAL);
CREATE TABLE IF NOT EXISTS cutoff(job TEXT PRIMARY KEY, ts REAL);
"""

def split_of(text):
    """Same alert shape -> same side, so near-duplicates cannot leak."""
    shape = re.sub(r"\d+", "#", text.lower())
    h = int(hashlib.sha256(shape.encode()).hexdigest(), 16)
    return "exam" if h % 3 == 0 else "train"

class Store:
    def __init__(self, path="nightshift.db"):
        self.db = sqlite3.connect(path)
        self.db.executescript(DDL)

    def log(self, job, text, served_by, answer, teacher=None, student=None):
        j = lambda x: None if x is None else json.dumps(x, sort_keys=True)
        self.db.execute(
            "INSERT INTO calls(ts,job,text,split,served_by,answer,teacher,"
            "student) VALUES(?,?,?,?,?,?,?,?)",
            (time.time(), job, text, split_of(text), served_by,
             j(answer), j(teacher), j(student)))
        self.db.commit()

    def rows(self, split, job=None):
        """Distinct inputs with the newest big-model answer to each."""
        q = ("SELECT job, text, teacher, MAX(id) AS last FROM calls c "
             "WHERE split=? AND teacher IS NOT NULL "
             "AND (? IS NULL OR job=?) AND ts > COALESCE("
             "(SELECT ts FROM cutoff k WHERE k.job=c.job), 0) "
             "GROUP BY job, text ORDER BY last")
        return [(a, b, json.loads(c))
                for a, b, c, _ in self.db.execute(q, (split, job, job))]

    def live_version(self, job):
        r = self.db.execute("SELECT version FROM live WHERE job=?", (job,))
        r = r.fetchone()
        return r[0] if r else None

    def promote(self, job, version):
        self.db.execute("INSERT OR REPLACE INTO live VALUES(?,?,?)",
                        (job, version, time.time()))
        self.db.commit()

    def demote(self, job):
        """Back to the big model, and stop trusting labels from before."""
        self.db.execute("INSERT OR REPLACE INTO cutoff VALUES(?,?)",
                        (job, time.time()))
        self.db.execute("DELETE FROM live WHERE job=?", (job,))
        self.db.commit()

    def recent_shadow(self, job, limit=60):
        """Newest live checks: served by the student, graded by the teacher."""
        since = self.db.execute("SELECT since FROM live WHERE job=?",
                                (job,)).fetchone()
        return self.db.execute(
            "SELECT teacher, student FROM calls WHERE job=? AND ts>=? AND "
            "served_by='student' AND teacher IS NOT NULL "
            "ORDER BY id DESC LIMIT ?",
            (job, since[0] if since else 0, limit)).fetchall()
