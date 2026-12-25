-- Phases 8 and 9: parts of a collection, checked readings, narrative divisions, characters and relations with their evidence.

-- One file may hold several works. Each is a document of its own; the file is stored once.
ALTER TABLE document_version ADD COLUMN section text, ADD COLUMN section_start int, ADD CHECK ((section IS NULL) = (section_start IS NULL));

-- Marks made by people name the guideline they followed.
ALTER TABLE segment_set ADD COLUMN guideline text;

-- Characters. A form that may mean several persons keeps all of them and belongs to none.
ALTER TABLE entity ADD UNIQUE (work_id, kind, preferred_label);
ALTER TABLE mention ADD COLUMN form text, ADD COLUMN form_case text, ADD COLUMN candidates text[], ADD CHECK (entity_id IS NOT NULL OR cardinality(candidates) > 1);
CREATE INDEX ON mention (run_id);

-- Typed relations. "Appear together" is a measurement and has no place here, so it can never turn into friendship.
INSERT INTO vocabulary_term (scheme, code, label_ka, label_en) VALUES
  ('relation','family','ნათესაობა','family'), ('relation','marriage','ქორწინება','marriage'), ('relation','friendship','მეგობრობა','friendship'), ('relation','love','სიყვარული','love'),
  ('relation','alliance','კავშირი','political alliance'), ('relation','rivalry','მეტოქეობა','rivalry'), ('relation','conflict','კონფლიქტი','conflict'), ('relation','religious','სარწმუნოებრივი კავშირი','religious association'),
  ('relation','military','სამხედრო კავშირი','military association'), ('relation','patronage','მფარველობა','patronage'), ('relation','subordination','დაქვემდებარება','subordination'), ('relation','authority','ძალაუფლება','authority'),
  ('relation','communication','ურთიერთობა სიტყვით','communication'), ('relation','unknown','გაურკვეველი','unknown or ambiguous');
ALTER TABLE entity_relation ADD COLUMN detail text, ADD COLUMN certainty text NOT NULL DEFAULT 'probable' CHECK (certainty IN ('certain','probable','possible','disputed')), ADD COLUMN during text, ADD COLUMN note text;
CREATE TABLE relation_review (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, relation_id bigint NOT NULL REFERENCES entity_relation, reviewer_id bigint NOT NULL REFERENCES agent,
  decision review_status NOT NULL, note text, reviewed_at timestamptz NOT NULL DEFAULT now());
CREATE OR REPLACE FUNCTION relation_needs_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status = 'confirmed' AND NOT EXISTS (SELECT 1 FROM relation_evidence WHERE relation_id = NEW.id) THEN RAISE EXCEPTION 'a relationship without a source passage cannot be confirmed'; END IF;
  IF NEW.status = 'confirmed' AND NOT EXISTS (SELECT 1 FROM relation_review WHERE relation_id = NEW.id AND decision = 'confirmed') THEN RAISE EXCEPTION 'only a recorded human review can confirm a relationship'; END IF;
  RETURN NEW;
END $$;

-- A set of readings that a person went through, wholly or in part. It is preferred to later drafts.
ALTER TABLE annotation_set ADD COLUMN checked boolean NOT NULL DEFAULT false;
