-- Monitoring collector: its own least-privilege database role.
--
-- NOT run automatically by anything. The database administrator reviews it and runs it on the PostgreSQL server, as a superuser, AFTER the portal
-- has been started once (db/setup.py creates the `mon` schema):
--     psql -U postgres -d ongc_ank -f mon-roles.sql
-- Then set the password yourself (it is never written in a file) and put it in the Podman secret `itam-mon-db-password` on the VM:
--     psql -U postgres -c "\password mon_collector"
-- Allow it in pg_hba.conf ONLY from the VM's address, with TLS (hostssl), e.g.:
--     hostssl  ongc_ank  mon_collector  <VM address>/32  scram-sha-256
--
-- Afterwards check it (read-only, changes nothing):  psql -U postgres -d ongc_ank -f check-mon-roles.sql   - every line must say PASS.
--
-- What the collector may do: read monitoring configuration, write samples, record its own heartbeat, call the partition function.
-- What it may NOT do: touch any ITAM table, create or drop anything, change configuration or grants.

DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mon_collector') THEN
    CREATE ROLE mon_collector LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION CONNECTION LIMIT 5;
  END IF;
END $$;

GRANT CONNECT ON DATABASE ongc_ank TO mon_collector;
GRANT USAGE ON SCHEMA mon TO mon_collector;
GRANT SELECT ON mon.asset, mon.site, mon.target, mon.credential_ref, mon.kpi_registry TO mon_collector;
GRANT SELECT, INSERT, UPDATE ON mon.collector TO mon_collector;
GRANT SELECT, INSERT, UPDATE ON mon.asset_fact TO mon_collector;
-- the collector may only record how its own polls went; it can never change what is monitored or how
GRANT UPDATE (last_poll_at, last_ok_at, last_error, consecutive_failures, state) ON mon.target TO mon_collector;
GRANT SELECT, INSERT, UPDATE ON mon.evidence TO mon_collector;
GRANT INSERT ON mon.sample TO mon_collector;
GRANT EXECUTE ON FUNCTION mon.ensure_sample_partitions(date, integer) TO mon_collector;
-- retention: the collector may CALL the clean-up, which takes no arguments and does nothing unless an administrator switched it on in the portal
GRANT EXECUTE ON FUNCTION mon.apply_retention() TO mon_collector;
-- subnet scanner: the collector reads the allowlist and exclusions, moves a scan along, and writes results. It can never add a range to the allowlist.
GRANT SELECT ON mon.subnet, mon.scan_exclusion TO mon_collector;
GRANT SELECT ON mon.scan TO mon_collector;
GRANT UPDATE (state, note, finished_at, started_at, collector_id) ON mon.scan TO mon_collector;
GRANT SELECT, INSERT ON mon.scan_result TO mon_collector;
GRANT SELECT, INSERT ON mon.scan_port TO mon_collector;      -- one row per port asked (network scanner, 2026-11-28)
