-- READ ONLY. Did an earlier Replace / Redeploy asset or engineer rename leave records under the wrong name?
-- Run it on the production database BEFORE installing the release with the fix (afterwards a new machine's own older records can look like a hit).
-- A table this portal version does not have yet is skipped. Nothing is changed; the results are the NOTICE lines.
SET client_min_messages = notice;
BEGIN TRANSACTION READ ONLY;
DO $$
DECLARE r RECORD; n BIGINT; hits BIGINT := 0; swaps BIGINT := 0; names BIGINT := 0;
BEGIN
  SELECT count(*) INTO swaps FROM portal_audit WHERE dataset = 'assets' AND action IN ('REPLACE','REDEPLOY');
  SELECT count(*) INTO names FROM portal_audit WHERE dataset = 'engineers' AND action = 'RENAME';
  RAISE NOTICE 'Replace/Redeploy done so far: %   Engineer renames done so far: %', swaps, names;

  FOR r IN SELECT * FROM (VALUES
      ('maint_job','asset_key','received_at'), ('pm_work_order','asset_key','created_at'), ('pm_finding','asset_key','created_at'),
      ('portal_sw_obs','asset_key','inspected_at'), ('portal_sw_update','asset_key',NULL), ('portal_sw_update_fail','asset_key',NULL),
      ('amc_removal_line','asset_key',NULL), ('asset','replaced_by_key',NULL), ('mon.asset','itam_asset_key','created_at')) v(t, c, at) LOOP
    CONTINUE WHEN to_regclass(r.t) IS NULL OR NOT EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid = to_regclass(r.t) AND attname = r.c AND NOT attisdropped);
    EXECUTE format('SELECT count(*) FROM %s x WHERE x.%I IS NOT NULL AND NOT EXISTS (SELECT 1 FROM asset a WHERE a.asset_key = x.%I)', r.t, r.c, r.c) INTO n;
    IF n > 0 THEN hits := hits + n; RAISE NOTICE 'CHECK  %.%: % record(s) under an asset name that no longer exists', r.t, r.c, n; END IF;
    CONTINUE WHEN r.at IS NULL OR to_regclass('asset_alias') IS NULL;
    EXECUTE format('SELECT count(*) FROM %s x WHERE EXISTS (SELECT 1 FROM asset_alias l WHERE l.alias_key = x.%I AND l.reason = ''REPLACED'' AND l.created_at > x.%I)', r.t, r.c, r.at) INTO n;
    IF n > 0 THEN hits := hits + n; RAISE NOTICE 'CHECK  %.%: % record(s) older than the replacement, now shown under the new machine', r.t, r.c, n; END IF;
  END LOOP;

  IF names > 0 THEN
    FOR r IN SELECT * FROM (VALUES ('maint_job','engineer_key'), ('maint_job','handed_engineer'), ('pm_record','done_by'), ('pm_work_order','done_by'), ('svc_call','site_incharge')) v(t, c) LOOP
      CONTINUE WHEN to_regclass(r.t) IS NULL;
      EXECUTE format('SELECT count(*) FROM %s x WHERE EXISTS (SELECT 1 FROM portal_audit p WHERE p.dataset = ''engineers'' AND p.action = ''RENAME'' AND p.changes #>> ''{engineer_key,old}'' = x.%I)
                      AND NOT EXISTS (SELECT 1 FROM portal_engineer e WHERE e.engineer_key = x.%I)', r.t, r.c, r.c) INTO n;
      IF n > 0 THEN hits := hits + n; RAISE NOTICE 'CHECK  %.%: % record(s) under an engineer''s old name', r.t, r.c, n; END IF;
    END LOOP;
  END IF;
  RAISE NOTICE '%', CASE WHEN hits = 0 THEN 'RESULT: OK - no misplaced records found.' ELSE 'RESULT: ' || hits || ' finding(s) - send these lines back before using Replace, Redeploy or Rename engineer.' END;
END $$;
ROLLBACK;
