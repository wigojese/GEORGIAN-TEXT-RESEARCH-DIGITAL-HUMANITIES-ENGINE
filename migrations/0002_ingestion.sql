-- Phase 5: what importing needs beyond the base schema.

-- Statements about texts: where each was read, when it was recorded, what it replaces. Nothing is overwritten.
ALTER TABLE assertion ADD COLUMN source_note text, ADD COLUMN recorded_at timestamptz NOT NULL DEFAULT now(),
  ADD COLUMN recorded_by bigint REFERENCES agent, ADD COLUMN supersedes_id bigint REFERENCES assertion, ADD COLUMN batch_id bigint;
CREATE SEQUENCE assertion_batch;                    -- statements recorded together: a disputed author has several rows in one batch
CREATE FUNCTION assertion_keeps_its_content() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' OR (to_jsonb(NEW) - 'status') IS DISTINCT FROM (to_jsonb(OLD) - 'status')
  THEN RAISE EXCEPTION 'a statement is never changed or deleted: record a new one'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER assertion_immutable BEFORE UPDATE OR DELETE ON assertion FOR EACH ROW EXECUTE FUNCTION assertion_keeps_its_content();
CREATE VIEW document_metadata AS                    -- the latest batch for each field of each document
  SELECT * FROM (SELECT a.*, max(batch_id) OVER (PARTITION BY subject_id, property) AS last_batch FROM assertion a WHERE subject_table = 'document') x WHERE batch_id = last_batch;

-- The kind of witness may simply not be known at import.
ALTER TABLE witness DROP CONSTRAINT witness_kind_check;
ALTER TABLE witness ADD CONSTRAINT witness_kind_check CHECK (kind IN ('manuscript','inscription','printed_edition','critical_edition','modern_transcription','digital_edition','treebank','unknown'));

CREATE TABLE import_problem (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id bigint NOT NULL REFERENCES analysis_run, representation_id bigint REFERENCES representation,
  code text NOT NULL, severity text NOT NULL CHECK (severity IN ('info','warning','error')), message text NOT NULL,
  start_pos int, end_pos int, page text, cases int NOT NULL DEFAULT 1 CHECK (cases > 0), CHECK (start_pos <= end_pos));
CREATE INDEX ON import_problem (run_id);

ALTER TABLE document_version ADD COLUMN run_id bigint REFERENCES analysis_run, ADD UNIQUE (document_id, source_file_id);

-- A layer may only grow out of a layer of the same document version, and an alignment row must fit inside both texts.
CREATE FUNCTION layer_stays_in_its_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.derived_from_id IS NOT NULL AND (SELECT document_version_id FROM representation WHERE id = NEW.derived_from_id) <> NEW.document_version_id
  THEN RAISE EXCEPTION 'a layer cannot be derived from another document version'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER representation_parent BEFORE INSERT ON representation FOR EACH ROW EXECUTE FUNCTION layer_stays_in_its_version();
CREATE FUNCTION alignment_fits() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE bad int;
BEGIN
  SELECT n.ord INTO bad FROM new_rows n JOIN representation c ON c.id = n.representation_id LEFT JOIN representation p ON p.id = c.derived_from_id
   WHERE p.id IS NULL OR n.end_pos > length(c.body) OR n.parent_end > length(p.body)
      OR (n.rule = 'copy' AND substr(c.body, n.start_pos+1, n.end_pos-n.start_pos) IS DISTINCT FROM substr(p.body, n.parent_start+1, n.parent_end-n.parent_start)) LIMIT 1;
  IF FOUND THEN RAISE EXCEPTION 'alignment row % does not fit the texts', bad; END IF;
  RETURN NULL;
END $$;
CREATE TRIGGER alignment_check AFTER INSERT ON representation_alignment REFERENCING NEW TABLE AS new_rows FOR EACH STATEMENT EXECUTE FUNCTION alignment_fits();
CREATE TRIGGER alignment_immutable BEFORE UPDATE OR DELETE ON representation_alignment FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE FUNCTION segment_fits() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM new_rows n JOIN representation r ON r.id = n.representation_id WHERE n.start_pos < 0 OR n.end_pos > length(r.body))
  THEN RAISE EXCEPTION 'a segment reaches outside its text'; END IF;
  RETURN NULL;
END $$;
CREATE TRIGGER segment_check AFTER INSERT ON segment REFERENCING NEW TABLE AS new_rows FOR EACH STATEMENT EXECUTE FUNCTION segment_fits();
