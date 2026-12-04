-- S04 restore.sql: Undo the bloat-inducing UPDATE, re-enable autovacuum and reclaim space.
-- setup.sql appends ' [bloat-pass-1]' to notes on every run; strip all copies so repeated
-- runs of S04 do not permanently grow the data used by other scenarios (e.g. S08 sorts on notes).
UPDATE orders
SET notes = replace(notes, ' [bloat-pass-1]', '')
WHERE notes LIKE '%[bloat-pass-1]%';

ALTER TABLE orders RESET (autovacuum_enabled);
VACUUM FULL ANALYZE orders;
