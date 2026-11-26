"""Monitoring data retention: old sample partitions can be removed, but ONLY after an administrator switches it on.

Safety, all in the database so no caller can loosen it:
  - the policy ships OFF (enabled = FALSE). Switched off, apply_retention() does nothing at all;
  - the keep period is at least 30 days (CHECK), default 400, and only a WHOLE day older than that is ever removed - never today, never a recent day;
  - the removal functions read the policy themselves and take no arguments, so the collector (which may call them) cannot ask for more than the policy allows;
  - every removed day is written to mon.retention_run (day, partition, rows, size) - the audit trail outlives the data;
  - the portal asks for the typed phrase CONFIRM DELETE OLD-SAMPLES to switch it on or to shorten the period, and shows exactly what would be removed first.
Only measurements (mon.sample partitions) are covered. Assets, targets, alerts, evidence and the activity log are never touched by this job."""
from . import auth, db

CONFIRM = "CONFIRM DELETE OLD-SAMPLES"
MIN_KEEP, DEFAULT_KEEP, MAX_KEEP = 30, 400, 3650

_PLAN = """SELECT c.relname::text AS rel, to_date(substr(c.relname, 8), 'YYYYMMDD') AS d, pg_total_relation_size(c.oid) AS b
           FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
           WHERE i.inhparent = 'mon.sample'::regclass AND c.relname ~ '^sample_[0-9]{8}$' ORDER BY 1"""

DDL = [
    f"""CREATE TABLE IF NOT EXISTS mon.retention (
          key TEXT PRIMARY KEY CHECK (key = 'samples'), keep_days INTEGER NOT NULL DEFAULT {DEFAULT_KEEP} CHECK (keep_days >= {MIN_KEEP} AND keep_days <= {MAX_KEEP}),
          enabled BOOLEAN NOT NULL DEFAULT FALSE, updated_by TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), last_run_at TIMESTAMPTZ, last_run_note TEXT)""",
    "INSERT INTO mon.retention (key) VALUES ('samples') ON CONFLICT DO NOTHING",
    """CREATE TABLE IF NOT EXISTS mon.retention_run (
          run_id BIGSERIAL PRIMARY KEY, ran_at TIMESTAMPTZ NOT NULL DEFAULT now(), partition_name TEXT NOT NULL, day DATE NOT NULL, row_count BIGINT NOT NULL, bytes BIGINT NOT NULL,
          keep_days INTEGER NOT NULL)""",
    # what WOULD be removed under the current policy (whether or not it is switched on). Read-only.
    f"""CREATE OR REPLACE FUNCTION mon.retention_plan() RETURNS TABLE (partition_name text, day date, row_count bigint, bytes bigint) LANGUAGE plpgsql SECURITY DEFINER
       SET search_path = pg_catalog, mon AS $$
       DECLARE keep integer; r record; n bigint;
       BEGIN
         SELECT keep_days INTO keep FROM mon.retention WHERE key = 'samples';
         IF keep IS NULL OR keep < {MIN_KEEP} THEN RETURN; END IF;
         FOR r IN {_PLAN} LOOP
           IF r.d + 1 <= current_date - keep THEN          -- the WHOLE day is older than the keep period
             EXECUTE format('SELECT count(*) FROM mon.%I', r.rel) INTO n;
             partition_name := r.rel; day := r.d; row_count := n; bytes := r.b; RETURN NEXT;
           END IF;
         END LOOP;
       END $$""",
    # does the removal - and only when the policy is switched on. No arguments: the policy is the only input.
    f"""CREATE OR REPLACE FUNCTION mon.apply_retention() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, mon AS $$
       DECLARE pol record; r record; dropped integer := 0;
       BEGIN
         SELECT * INTO pol FROM mon.retention WHERE key = 'samples';
         IF pol.key IS NULL OR NOT pol.enabled OR pol.keep_days < {MIN_KEEP} THEN RETURN 0; END IF;
         FOR r IN SELECT * FROM mon.retention_plan() LOOP
           INSERT INTO mon.retention_run (partition_name, day, row_count, bytes, keep_days) VALUES (r.partition_name, r.day, r.row_count, r.bytes, pol.keep_days);
           EXECUTE format('DROP TABLE mon.%I', r.partition_name);
           dropped := dropped + 1;
         END LOOP;
         IF dropped > 0 THEN
           UPDATE mon.retention SET last_run_at = now(), last_run_note = format('Removed %s day(s) older than %s days', dropped, pol.keep_days) WHERE key = 'samples';
         END IF;
         RETURN dropped;
       END $$""",
    "REVOKE ALL ON FUNCTION mon.retention_plan() FROM PUBLIC",
    "REVOKE ALL ON FUNCTION mon.apply_retention() FROM PUBLIC",
]


def status():
    pol = db.one("SELECT keep_days, enabled, updated_by, updated_at, last_run_at, last_run_note FROM mon.retention WHERE key = 'samples'")
    parts = db.query(_PLAN)
    plan = db.query("SELECT partition_name, day, row_count, bytes FROM mon.retention_plan()")
    return {"policy": pol, "confirm_phrase": CONFIRM, "limits": {"min_keep": MIN_KEEP, "max_keep": MAX_KEEP},
            "stored": {"days": len(parts), "oldest": min((p["d"] for p in parts), default=None), "bytes": sum(p["b"] for p in parts)},
            "plan": plan, "plan_rows": sum(p["row_count"] for p in plan), "plan_bytes": sum(p["bytes"] for p in plan),
            "runs": db.query("SELECT ran_at, partition_name, day, row_count, bytes, keep_days FROM mon.retention_run ORDER BY run_id DESC LIMIT 50")}


def set_policy(b, by):
    """Change the keep period and/or switch the job on or off. Switching ON, or SHORTENING the period while on, needs the typed phrase."""
    try:
        keep = int(b.get("keep_days"))
    except (TypeError, ValueError):
        raise auth.AuthError("Keep period must be a whole number of days.", 400) from None
    if keep < MIN_KEEP or keep > MAX_KEEP:
        raise auth.AuthError(f"Keep period must be between {MIN_KEEP} and {MAX_KEEP} days.", 400)
    enabled = b.get("enabled") is True
    with db.write() as con:
        cur = con.execute("SELECT keep_days, enabled FROM mon.retention WHERE key = 'samples' FOR UPDATE").fetchone()
        old_keep, old_on = (cur["keep_days"], cur["enabled"]) if isinstance(cur, dict) else cur
        if enabled and (not old_on or keep < old_keep) and b.get("confirm") != CONFIRM:
            raise auth.AuthError(f"This lets the portal permanently remove measurements older than {keep} days. Type {CONFIRM} to confirm.", 400)
        con.execute("UPDATE mon.retention SET keep_days = %s, enabled = %s, updated_by = %s, updated_at = now() WHERE key = 'samples'", (keep, enabled, by))
    return {"before": {"keep_days": old_keep, "enabled": old_on}, "after": {"keep_days": keep, "enabled": enabled}}
