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
