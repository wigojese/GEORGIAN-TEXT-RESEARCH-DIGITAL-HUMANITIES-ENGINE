-- Phase 6 and 7: several divisions of one text into words, the basis of a reading, and corpora that remember the exact word division.

-- A text may be cut into words by different rules or by a treebank. Each division is kept; none replaces another.
CREATE TABLE tokenization (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, representation_id bigint NOT NULL REFERENCES representation,
  rules text NOT NULL, rules_version text NOT NULL, stage text NOT NULL CHECK (stage IN ('old','middle','new','modern')), parameters jsonb NOT NULL DEFAULT '{}',
  sentence_set_id bigint NOT NULL REFERENCES segment_set, run_id bigint NOT NULL REFERENCES analysis_run, UNIQUE (id, representation_id));
CREATE TRIGGER tokenization_immutable BEFORE UPDATE OR DELETE ON tokenization FOR EACH ROW EXECUTE FUNCTION refuse_change();

ALTER TABLE token DROP CONSTRAINT token_representation_id_ord_key;
ALTER TABLE token ADD COLUMN tokenization_id bigint NOT NULL, ADD COLUMN kind text NOT NULL CHECK (kind IN ('word','number','punctuation','symbol')),
  ADD FOREIGN KEY (tokenization_id, representation_id) REFERENCES tokenization (id, representation_id), ADD UNIQUE (tokenization_id, ord);

-- Where a reading comes from: it stood in the source, it occurs in a treebank, it was guessed from the ending, a model predicted it, a person gave it.
ALTER TABLE token_analysis ADD COLUMN basis text NOT NULL DEFAULT 'person' CHECK (basis IN ('source','attested','guessed','model','person'));
ALTER TABLE annotation_set ADD COLUMN tokenization_id bigint REFERENCES tokenization;

-- A frozen corpus must name the word division too, or a later division would change its numbers.
ALTER TABLE corpus_member ADD COLUMN tokenization_id bigint, ADD FOREIGN KEY (tokenization_id, representation_id) REFERENCES tokenization (id, representation_id);

-- Results of a finished run do not change.
CREATE TRIGGER run_result_immutable BEFORE UPDATE OR DELETE ON run_result FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE FUNCTION run_is_open() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF (SELECT status FROM analysis_run WHERE id = NEW.run_id) <> 'running' THEN RAISE EXCEPTION 'a finished run takes no new results'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER run_result_open BEFORE INSERT ON run_result FOR EACH ROW EXECUTE FUNCTION run_is_open();

-- The checks below replace the ones of 0001 and 0002. The old ones read the whole text again for every row, so a novel took minutes.
-- A text is cut once into overlapping pieces; a passage of up to 2000 characters lies inside one piece.
-- Nested loops are off here: the planner cannot see how many pieces there are and would compare every row with every piece.
CREATE FUNCTION text_pieces(rep bigint) RETURNS TABLE (k int, piece text) LANGUAGE plpgsql STABLE AS $$
DECLARE b text;
BEGIN
  SELECT body || '' INTO b FROM representation WHERE id = rep;
  FOR i IN 0 .. length(b) / 2000 LOOP k := i; piece := substr(b, i * 2000 + 1, 4000); RETURN NEXT; END LOOP;
END $$;
CREATE OR REPLACE FUNCTION token_matches_text() RETURNS trigger LANGUAGE plpgsql SET enable_nestloop = off AS $$
DECLARE bad record;
BEGIN
  WITH c AS MATERIALIZED (SELECT r.id, t.k, t.piece FROM (SELECT DISTINCT representation_id AS id FROM new_rows) r, text_pieces(r.id) t),
  n AS MATERIALIZED (SELECT representation_id AS id, ord, start_pos + 2000 * g AS s, least(end_pos - start_pos - 2000 * g, 2000) AS len, substr(form, 2000 * g + 1, CASE WHEN g < greatest(end_pos - start_pos - 1, 0) / 2000 THEN 2000 ELSE length(form) + 1 END) AS part
                       FROM new_rows, generate_series(0, greatest(end_pos - start_pos - 1, 0) / 2000) g)
  SELECT n.id, n.ord INTO bad FROM n LEFT JOIN c ON c.id = n.id AND c.k = n.s / 2000 WHERE substr(c.piece, n.s % 2000 + 1, n.len) IS DISTINCT FROM n.part LIMIT 1;
  IF FOUND THEN RAISE EXCEPTION 'token % of representation % does not match its offsets', bad.ord, bad.id; END IF;
  RETURN NULL;
END $$;
CREATE OR REPLACE FUNCTION alignment_fits() RETURNS trigger LANGUAGE plpgsql SET enable_nestloop = off AS $$
DECLARE bad int;
BEGIN
  WITH r AS MATERIALIZED (SELECT c.id, length(c.body) AS len, p.id AS pid, length(p.body) AS plen FROM representation c LEFT JOIN representation p ON p.id = c.derived_from_id WHERE c.id IN (SELECT representation_id FROM new_rows))
  SELECT n.ord INTO bad FROM new_rows n JOIN r ON r.id = n.representation_id WHERE r.pid IS NULL OR n.end_pos > r.len OR n.parent_end > r.plen OR (n.rule = 'copy' AND n.end_pos - n.start_pos <> n.parent_end - n.parent_start) LIMIT 1;
  IF NOT FOUND THEN
    WITH r AS MATERIALIZED (SELECT id, derived_from_id AS pid FROM representation WHERE id IN (SELECT representation_id FROM new_rows)),
    c AS MATERIALIZED (SELECT r.id, t.k, t.piece FROM r, text_pieces(r.id) t), p AS MATERIALIZED (SELECT r.id, t.k, t.piece FROM r, text_pieces(r.pid) t),
    n AS MATERIALIZED (SELECT representation_id AS id, ord, start_pos + 2000 * g AS s, parent_start + 2000 * g AS ps, least(end_pos - start_pos - 2000 * g, 2000) AS len
                         FROM new_rows, generate_series(0, greatest(end_pos - start_pos - 1, 0) / 2000) g WHERE rule = 'copy')
    SELECT n.ord INTO bad FROM n LEFT JOIN c ON c.id = n.id AND c.k = n.s / 2000 LEFT JOIN p ON p.id = n.id AND p.k = n.ps / 2000
     WHERE substr(c.piece, n.s % 2000 + 1, n.len) IS DISTINCT FROM substr(p.piece, n.ps % 2000 + 1, n.len) LIMIT 1;
  END IF;
  IF FOUND THEN RAISE EXCEPTION 'alignment row % does not fit the texts', bad; END IF;
  RETURN NULL;
END $$;
CREATE OR REPLACE FUNCTION segment_fits() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (WITH r AS MATERIALIZED (SELECT id, length(body) AS len FROM representation WHERE id IN (SELECT representation_id FROM new_rows)) SELECT 1 FROM new_rows n JOIN r ON r.id = n.representation_id WHERE n.start_pos < 0 OR n.end_pos > r.len)
  THEN RAISE EXCEPTION 'a segment reaches outside its text'; END IF;
  RETURN NULL;
END $$;
