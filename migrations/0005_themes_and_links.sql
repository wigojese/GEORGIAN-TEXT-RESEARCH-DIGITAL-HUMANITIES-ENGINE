-- Phase 10: themes and motifs that belong to no single work, and links between texts with a person's decision.

CREATE UNIQUE INDEX entity_without_work ON entity (kind, preferred_label) WHERE work_id IS NULL;

-- A link says that two passages are alike and of what kind. Who took from whom is a separate statement with a reason.
ALTER TABLE text_link ADD COLUMN direction text NOT NULL DEFAULT 'undecided' CHECK (direction IN ('a_from_b','b_from_a','common_source','undecided')), ADD COLUMN note text, ADD COLUMN recorded_by bigint REFERENCES agent,
  ADD CHECK (direction = 'undecided' OR note IS NOT NULL);
CREATE TABLE text_link_review (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, link_id bigint NOT NULL REFERENCES text_link, reviewer_id bigint NOT NULL REFERENCES agent,
  decision review_status NOT NULL, note text, reviewed_at timestamptz NOT NULL DEFAULT now());
CREATE FUNCTION link_needs_review() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status = 'confirmed' AND NOT EXISTS (SELECT 1 FROM text_link_review WHERE link_id = NEW.id AND decision = 'confirmed') THEN RAISE EXCEPTION 'only a recorded human review can confirm a link between texts'; END IF;
  IF (SELECT a.representation_id FROM evidence a WHERE a.id = NEW.a_evidence_id AND a.kind = 'text_span') IS NULL OR (SELECT b.representation_id FROM evidence b WHERE b.id = NEW.b_evidence_id AND b.kind = 'text_span') IS NULL
  THEN RAISE EXCEPTION 'a link between texts needs a passage on both sides'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER text_link_confirm BEFORE INSERT OR UPDATE ON text_link FOR EACH ROW EXECUTE FUNCTION link_needs_review();
