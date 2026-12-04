import json
import sqlite3
from contextlib import closing


class DuplicateConflict(Exception):
    pass


class Repository:
    def __init__(self, path, rules):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS calls (
                    call_id TEXT PRIMARY KEY, digest TEXT NOT NULL, created_at TEXT NOT NULL,
                    turn_count INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS audit_results (
                    call_id TEXT PRIMARY KEY REFERENCES calls, status TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS violations (
                    id INTEGER PRIMARY KEY, call_id TEXT NOT NULL REFERENCES audit_results,
                    policy_id TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS policies (
                    digest TEXT PRIMARY KEY, version TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit_logs (
                    call_id TEXT PRIMARY KEY REFERENCES audit_results, event TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS audits_status ON audit_results(status);
                CREATE INDEX IF NOT EXISTS violations_policy ON violations(policy_id, id);
            """)
            db.execute("INSERT OR IGNORE INTO policies VALUES (?, ?, ?)",
                       (rules.digest, rules.version, json.dumps(rules.catalog)))

    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def save(self, records):
        output = []
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for record in records:
                key = record["call_id"]
                existing = db.execute(
                    "SELECT digest, payload FROM calls JOIN audit_results USING(call_id) WHERE call_id = ?",
                    (key,),
                ).fetchone()
                if existing:
                    if existing[0] != record["digest"]:
                        raise DuplicateConflict(key)
                    output.append(json.loads(existing[1]))
                    continue
                public = {field: value for field, value in record.items() if field != "digest"}
                db.execute("INSERT INTO calls VALUES (?, ?, ?, ?)",
                           (key, record["digest"], record["created_at"], record["turn_count"]))
                db.execute("INSERT INTO audit_results VALUES (?, ?, ?)",
                           (key, record["status"], json.dumps(public)))
                db.executemany("INSERT INTO violations(call_id, policy_id, payload) VALUES (?, ?, ?)",
                               [(key, finding["policy_id"], json.dumps(finding)) for finding in record["violations"]])
                db.execute("INSERT INTO audit_logs VALUES (?, ?)", (key, json.dumps({
                    "event": "completed", "issues": record["issues"],
                })))
                output.append(public)
        return output

    def get(self, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM audit_results WHERE call_id = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def list_calls(self, limit, offset):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT payload FROM audit_results ORDER BY rowid DESC LIMIT ? OFFSET ?",
                              (limit, offset)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def list_violations(self, limit, offset):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT call_id, payload FROM violations ORDER BY id DESC LIMIT ? OFFSET ?",
                              (limit, offset)).fetchall()
        return [{"call_id": key, **json.loads(payload)} for key, payload in rows]

    def statistics(self):
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            statuses = dict(db.execute("SELECT status, COUNT(*) FROM audit_results GROUP BY status"))
            policies = dict(db.execute("SELECT policy_id, COUNT(*) FROM violations GROUP BY policy_id"))
            days = dict(db.execute(
                "SELECT substr(created_at, 1, 10) AS day, COUNT(*) FROM calls GROUP BY day ORDER BY day DESC LIMIT 14"))
        return {"total": sum(statuses.values()), "statuses": statuses, "policies": policies, "days": days}
