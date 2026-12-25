-- Phase 11: witnesses that belong to one text, stored comparisons, judgements by persons.

ALTER TABLE witness ADD COLUMN note text;
ALTER TABLE reading DROP CONSTRAINT reading_variation_check;
-- "reference": the reading that most witnesses have. The others are described against it. It is not the better reading.
ALTER TABLE reading ADD CONSTRAINT reading_variation_check CHECK (variation IN ('reference','punctuation','abbreviation','orthographic','morphological','lexical','word_order','absent_here','present_here','unclassified'));
ALTER TABLE apparatus_entry ADD COLUMN moved_to int;
CREATE UNIQUE INDEX collation_of_run ON collation_set (run_id);
ALTER TABLE variant_judgement ADD COLUMN judged_at timestamptz NOT NULL DEFAULT now();
