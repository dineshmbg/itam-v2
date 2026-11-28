-- Read-only check of the monitoring collector's database role (mon_collector). Changes NOTHING: it only asks PostgreSQL what the role may do.
-- Run it as the database administrator, in the portal's database, after mon-roles.sql:
--     psql -U postgres -d ongc_ank -f check-mon-roles.sql
-- Every line should say PASS. A FAIL means the role can do something it should not, or cannot do something the collector needs.

WITH want(check_name, actual, expected) AS (VALUES
  -- the role itself
  ('role exists and can log in',              (SELECT rolcanlogin FROM pg_roles WHERE rolname = 'mon_collector'), TRUE),
  ('not a superuser',                         (SELECT rolsuper FROM pg_roles WHERE rolname = 'mon_collector'), FALSE),
  ('cannot create databases',                 (SELECT rolcreatedb FROM pg_roles WHERE rolname = 'mon_collector'), FALSE),
  ('cannot create roles',                     (SELECT rolcreaterole FROM pg_roles WHERE rolname = 'mon_collector'), FALSE),
  ('cannot bypass row security / replicate',  (SELECT rolbypassrls OR rolreplication FROM pg_roles WHERE rolname = 'mon_collector'), FALSE),
  ('cannot create objects in schema mon',     has_schema_privilege('mon_collector', 'mon', 'CREATE'), FALSE),
  ('cannot create objects in schema public',  has_schema_privilege('mon_collector', 'public', 'CREATE'), FALSE),
  -- what the collector needs
  ('read monitoring config: mon.asset',       has_table_privilege('mon_collector', 'mon.asset', 'SELECT'), TRUE),
  ('read monitoring config: mon.target',      has_table_privilege('mon_collector', 'mon.target', 'SELECT'), TRUE),
  ('read the allowlist: mon.subnet',          has_table_privilege('mon_collector', 'mon.subnet', 'SELECT'), TRUE),
  ('write measurements: mon.sample',          has_table_privilege('mon_collector', 'mon.sample', 'INSERT'), TRUE),
  ('write evidence: mon.evidence',            has_table_privilege('mon_collector', 'mon.evidence', 'INSERT, UPDATE'), TRUE),
  ('write facts: mon.asset_fact',             has_table_privilege('mon_collector', 'mon.asset_fact', 'INSERT, UPDATE'), TRUE),
  ('heartbeat: mon.collector',                has_table_privilege('mon_collector', 'mon.collector', 'INSERT, UPDATE'), TRUE),
  ('record poll result: target.last_error',   has_column_privilege('mon_collector', 'mon.target', 'last_error', 'UPDATE'), TRUE),
  ('move a scan along: scan.state',           has_column_privilege('mon_collector', 'mon.scan', 'state', 'UPDATE'), TRUE),
  ('write scan results',                      has_table_privilege('mon_collector', 'mon.scan_result', 'INSERT'), TRUE),
  ('write port results',                      has_table_privilege('mon_collector', 'mon.scan_port', 'INSERT'), TRUE),
  ('record which collector ran a scan',       has_column_privilege('mon_collector', 'mon.scan', 'collector_id', 'UPDATE'), TRUE),
  ('cannot allow active probes',              has_column_privilege('mon_collector', 'mon.subnet', 'active_allowed', 'UPDATE'), FALSE),
  ('call ensure_sample_partitions',           has_function_privilege('mon_collector', 'mon.ensure_sample_partitions(date, integer)', 'EXECUTE'), TRUE),
  ('call apply_retention (does nothing while OFF)', has_function_privilege('mon_collector', 'mon.apply_retention()', 'EXECUTE'), TRUE),
  -- what it must NOT be able to do
  ('cannot switch targets on/off: target.enabled', has_column_privilege('mon_collector', 'mon.target', 'enabled', 'UPDATE'), FALSE),
  ('cannot change safeguards',                has_column_privilege('mon_collector', 'mon.target', 'safeguards', 'UPDATE'), FALSE),
  ('cannot add targets',                      has_table_privilege('mon_collector', 'mon.target', 'INSERT'), FALSE),
  ('cannot add or change assets',             has_table_privilege('mon_collector', 'mon.asset', 'INSERT, UPDATE, DELETE'), FALSE),
  ('cannot change the allowlist',             has_table_privilege('mon_collector', 'mon.subnet', 'INSERT, UPDATE, DELETE'), FALSE),
  ('cannot change exclusions',                has_table_privilege('mon_collector', 'mon.scan_exclusion', 'INSERT, UPDATE, DELETE'), FALSE),
  ('cannot launch scans',                     has_table_privilege('mon_collector', 'mon.scan', 'INSERT'), FALSE),
  ('cannot change credential names',          has_table_privilege('mon_collector', 'mon.credential_ref', 'INSERT, UPDATE, DELETE'), FALSE),
  ('cannot change the retention policy',      has_table_privilege('mon_collector', 'mon.retention', 'UPDATE'), FALSE),
  ('cannot delete measurements directly',     has_table_privilege('mon_collector', 'mon.sample', 'DELETE, TRUNCATE'), FALSE),
  ('cannot read or change monitoring grants', has_table_privilege('mon_collector', 'mon.user_grant', 'SELECT, INSERT, UPDATE, DELETE'), FALSE),
  ('cannot touch alerts or alert rules',      has_table_privilege('mon_collector', 'mon.alert_rule', 'INSERT, UPDATE, DELETE'), FALSE),
  ('cannot read portal users',                has_table_privilege('mon_collector', 'public.portal_user', 'SELECT'), FALSE),
  ('cannot read the ITAM asset register',     has_table_privilege('mon_collector', 'public.asset', 'SELECT'), FALSE),
  ('cannot read the activity log',            has_table_privilege('mon_collector', 'public.portal_activity', 'SELECT'), FALSE)
)
SELECT CASE WHEN actual IS NOT DISTINCT FROM expected THEN 'PASS' ELSE 'FAIL' END AS result, check_name, actual, expected FROM want
ORDER BY result, check_name;
