-- Additive migration. Old readers remain compatible and existing listings keep NULL.
ALTER TABLE listings ADD COLUMN IF NOT EXISTS source_variant VARCHAR(160);
