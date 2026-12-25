-- GTR-DH base schema (PostgreSQL 16). Designed and tested in Phase 3, applied unchanged as the first migration.
-- Conventions: all offsets are Unicode code points, 0-based, end excluded (as in W3C TextPositionSelector).
-- Unknown is NULL; disputed values live in `assertion`, never in a single overwritten column.

CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------- vocabularies ----------
-- Spec 1.4: the six kinds of result are kept apart everywhere.
CREATE TYPE origin_layer AS ENUM ('A_source','B_measurement','C_inference','D_ml_prediction','E_llm_interpretation','F_human_annotation');
-- Spec 10: support category of a claim.
CREATE TYPE support_category AS ENUM ('textual_passage','computational_measurement','scholarly_publication',
  'multiple_independent_sources','statistical_inference','interpretative_hypothesis','unverified');
CREATE TYPE review_status AS ENUM ('proposed','confirmed','rejected','revised');
CREATE TYPE rep_layer AS ENUM ('diplomatic','corrected','normalized','analytical');
CREATE TYPE corpus_role AS ENUM ('development','reference','application','control');

CREATE TABLE vocabulary_term (           -- genres, periods, languages, relation types, scripts, segment kinds
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  scheme text NOT NULL, code text NOT NULL, label_ka text NOT NULL, label_en text,
  scope_note text, broader_id bigint REFERENCES vocabulary_term, experimental boolean NOT NULL DEFAULT false,
  UNIQUE (scheme, code));

-- ---------- rights ----------
CREATE TABLE rights_record (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  licence text, rights_holder text, basis text NOT NULL,        -- where the licence statement was seen
  checked_on date NOT NULL,
  may_store boolean NOT NULL DEFAULT false,
  may_show_full boolean NOT NULL DEFAULT false,
  snippet_chars integer NOT NULL DEFAULT 0 CHECK (snippet_chars >= 0),
  may_export_text boolean NOT NULL DEFAULT false,
  may_export_derived boolean NOT NULL DEFAULT false,
  may_send_external boolean NOT NULL DEFAULT false,              -- external LLM or API
  may_train boolean NOT NULL DEFAULT false,
  commercial_use boolean NOT NULL DEFAULT false,
  notes text);

-- ---------- people, institutions, bibliography ----------
CREATE TABLE agent (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('person','organisation','archive','publisher','software','anonymous')),
  preferred_name text NOT NULL, notes text);
CREATE TABLE agent_name (agent_id bigint NOT NULL REFERENCES agent, name text NOT NULL, kind text NOT NULL, PRIMARY KEY (agent_id, name));
CREATE TABLE publication (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, bib_key text UNIQUE NOT NULL, csl jsonb NOT NULL, url text, doi text,
  consulted text NOT NULL CHECK (consulted IN ('full','part','abstract','metadata_only')), locator_note text);

-- ---------- work, expression, witness ----------
CREATE TABLE work (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, title text NOT NULL, notes text);
CREATE TABLE work_title (work_id bigint NOT NULL REFERENCES work, title text NOT NULL, lang text, PRIMARY KEY (work_id, title));
CREATE TABLE expression (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, work_id bigint NOT NULL REFERENCES work,
  kind text NOT NULL CHECK (kind IN ('original','translation','adaptation','paraphrase','compilation','redaction','unknown')),
  derived_from_id bigint REFERENCES expression, language_id bigint REFERENCES vocabulary_term, source_language_id bigint REFERENCES vocabulary_term);
CREATE TABLE expression_term (expression_id bigint NOT NULL REFERENCES expression, term_id bigint NOT NULL REFERENCES vocabulary_term, PRIMARY KEY (expression_id, term_id));
CREATE TABLE witness (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, expression_id bigint NOT NULL REFERENCES expression,
  kind text NOT NULL CHECK (kind IN ('manuscript','inscription','printed_edition','critical_edition','modern_transcription','digital_edition','treebank')),
  siglum text, holder_id bigint REFERENCES agent, shelfmark text, publication_id bigint REFERENCES publication, script_id bigint REFERENCES vocabulary_term,
  based_on_id bigint REFERENCES witness);
-- A codex is rarely one thing: undertext and overtext of a palimpsest, replaced quires, colophons and later notes have their own script, hand and date.
CREATE TABLE witness_part (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, witness_id bigint NOT NULL REFERENCES witness, ord int NOT NULL,
  kind text NOT NULL CHECK (kind IN ('production_unit','undertext','overtext','replacement_leaves','colophon','later_note','later_correction')),
  locus text, script_id bigint REFERENCES vocabulary_term, hand_label text, note text, UNIQUE (witness_id, ord), UNIQUE (id, witness_id));

-- Competing scholarly statements: author, date, place, attribution, kinship ... each with its source.
CREATE TABLE assertion (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  subject_table text NOT NULL, subject_id bigint NOT NULL, property text NOT NULL,
  value jsonb NOT NULL, stated_text text,  -- e.g. the dating exactly as the colophon gives it
  date_from int, date_to int, agent_id bigint REFERENCES agent,
  certainty text NOT NULL DEFAULT 'unknown' CHECK (certainty IN ('certain','probable','possible','disputed','unknown')),
  publication_id bigint REFERENCES publication, locator text, origin origin_layer NOT NULL, status review_status NOT NULL DEFAULT 'proposed',
  CHECK (date_from IS NULL OR date_to IS NULL OR date_from <= date_to));
CREATE INDEX ON assertion (subject_table, subject_id, property);
CREATE TABLE authority_link (            -- never "same as" by default
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, subject_table text NOT NULL, subject_id bigint NOT NULL,
  authority text NOT NULL, identifier text NOT NULL,
  match text NOT NULL CHECK (match IN ('exact','close','candidate','rejected')), decided_by bigint REFERENCES agent,
  CHECK (match <> 'exact' OR decided_by IS NOT NULL));

-- ---------- files and text layers ----------
CREATE TABLE source_file (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, sha256 char(64) UNIQUE NOT NULL, bytes bigint NOT NULL, media_type text NOT NULL,
  storage_path text NOT NULL, original_name text, retrieved_from text, retrieved_at timestamptz, rights_id bigint NOT NULL REFERENCES rights_record);
CREATE TABLE document (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, witness_id bigint NOT NULL REFERENCES witness, witness_part_id bigint, title text NOT NULL,
  rights_id bigint NOT NULL REFERENCES rights_record, quality_note text,
  FOREIGN KEY (witness_part_id, witness_id) REFERENCES witness_part (id, witness_id));
CREATE TABLE document_version (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, document_id bigint NOT NULL REFERENCES document, version_no int NOT NULL,
  source_file_id bigint NOT NULL REFERENCES source_file, created_at timestamptz NOT NULL DEFAULT now(), change_note text, UNIQUE (document_id, version_no));
CREATE TABLE normalization_profile (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL, version text NOT NULL, rules jsonb NOT NULL, UNIQUE (name, version));
CREATE TABLE representation (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, document_version_id bigint NOT NULL REFERENCES document_version,
  layer rep_layer NOT NULL, variant text NOT NULL DEFAULT 'default', body text NOT NULL,
  body_sha256 text NOT NULL,            -- filled by trigger, never supplied by hand
  derived_from_id bigint REFERENCES representation, profile_id bigint REFERENCES normalization_profile, run_id bigint,
  UNIQUE (document_version_id, layer, variant),
  CHECK (layer = 'diplomatic' OR derived_from_id IS NOT NULL));
CREATE TABLE representation_alignment (  -- maps a span of a derived layer to its parent layer
  representation_id bigint NOT NULL REFERENCES representation, ord int NOT NULL,
  start_pos int NOT NULL, end_pos int NOT NULL, parent_start int NOT NULL, parent_end int NOT NULL, rule text,
  PRIMARY KEY (representation_id, ord), CHECK (start_pos <= end_pos AND parent_start <= parent_end));
CREATE TABLE page_image (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, witness_id bigint NOT NULL REFERENCES witness, folio text, iiif_url text, source_file_id bigint REFERENCES source_file);

-- One pass of dividing or marking a text by one scheme and one person or run. Two annotators, or two schools of metrics,
-- each get their own set over the same text, so they can be compared and neither overwrites the other.
CREATE TABLE segment_set (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, representation_id bigint NOT NULL REFERENCES representation,
  scheme text NOT NULL, scheme_version text NOT NULL, guideline_id bigint REFERENCES publication,  -- publication or own guideline that defines the categories
  origin origin_layer NOT NULL, run_id bigint, annotator_id bigint REFERENCES agent, is_draft boolean NOT NULL DEFAULT true,
  CHECK (run_id IS NOT NULL OR annotator_id IS NOT NULL), UNIQUE (id, representation_id));
CREATE TABLE segment (                   -- chapter, sentence, verse line, hemistich, scene, event, unclear passage ...
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, segment_set_id bigint NOT NULL, representation_id bigint NOT NULL REFERENCES representation,
  kind text NOT NULL, ord int NOT NULL, label text, value jsonb, parent_id bigint REFERENCES segment,
  start_pos int NOT NULL, end_pos int NOT NULL, page_image_id bigint REFERENCES page_image, status review_status NOT NULL DEFAULT 'proposed',
  FOREIGN KEY (segment_set_id, representation_id) REFERENCES segment_set (id, representation_id),
  CHECK (start_pos <= end_pos), UNIQUE (segment_set_id, kind, ord));
CREATE TABLE token (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, representation_id bigint NOT NULL REFERENCES representation,
  sentence_id bigint REFERENCES segment, ord int NOT NULL, start_pos int NOT NULL, end_pos int NOT NULL, form text NOT NULL,
  UNIQUE (representation_id, ord), CHECK (start_pos < end_pos));
CREATE INDEX token_form ON token (form text_pattern_ops);
CREATE INDEX token_trgm ON token USING gin (form gin_trgm_ops);

-- ---------- methods, models, runs ----------
CREATE TABLE method (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, code text NOT NULL, version text NOT NULL, name text NOT NULL,
  maturity text NOT NULL CHECK (maturity IN ('experimental','tested','validated')), card jsonb NOT NULL,  -- question, variables, assumptions, confounders, limits
  UNIQUE (code, version));
CREATE TABLE model (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL, version text NOT NULL, provider text NOT NULL, is_external boolean NOT NULL,
  licence text, training_data text, language_stages text[], UNIQUE (name, version));
CREATE TABLE model_evaluation (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, model_id bigint NOT NULL REFERENCES model, dataset text NOT NULL, dataset_version text NOT NULL,
  language_stage text NOT NULL, metric text NOT NULL, value double precision NOT NULL, ci_low double precision, ci_high double precision, n int NOT NULL, run_id bigint, note text);

CREATE TABLE corpus (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text UNIQUE NOT NULL, purpose text NOT NULL, sampling_frame text NOT NULL);
CREATE TABLE corpus_version (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, corpus_id bigint NOT NULL REFERENCES corpus, version text NOT NULL,
  frozen_at timestamptz, datasheet jsonb, UNIQUE (corpus_id, version));
CREATE TABLE corpus_member (corpus_version_id bigint NOT NULL REFERENCES corpus_version, representation_id bigint NOT NULL REFERENCES representation, role corpus_role NOT NULL, stratum jsonb,
  PRIMARY KEY (corpus_version_id, representation_id));

CREATE TABLE analysis_run (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, method_id bigint NOT NULL REFERENCES method, model_id bigint REFERENCES model,
  question text NOT NULL, corpus_version_id bigint REFERENCES corpus_version,
  repeats_run_id bigint REFERENCES analysis_run, repeat_changes text[],     -- which of question/data/method/code/team changed
  parameters jsonb NOT NULL DEFAULT '{}', preprocessing jsonb NOT NULL DEFAULT '{}', environment jsonb NOT NULL DEFAULT '{}', random_seed bigint, prompt_version text,
  started_by bigint REFERENCES agent, started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running','succeeded','failed','cancelled')), error text,
  CHECK (status <> 'failed' OR error IS NOT NULL));
CREATE TABLE run_input (run_id bigint NOT NULL REFERENCES analysis_run, representation_id bigint NOT NULL REFERENCES representation, PRIMARY KEY (run_id, representation_id));
CREATE TABLE run_result (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id bigint NOT NULL REFERENCES analysis_run, origin origin_layer NOT NULL, kind text NOT NULL,
  representation_id bigint REFERENCES representation, start_pos int, end_pos int, metric text, value double precision, ci_low double precision, ci_high double precision,
  payload jsonb, artefact_file_id bigint REFERENCES source_file, CHECK (origin IN ('B_measurement','C_inference','D_ml_prediction','E_llm_interpretation')));
ALTER TABLE representation ADD FOREIGN KEY (run_id) REFERENCES analysis_run;
ALTER TABLE segment_set ADD FOREIGN KEY (run_id) REFERENCES analysis_run;
ALTER TABLE model_evaluation ADD FOREIGN KEY (run_id) REFERENCES analysis_run;

-- ---------- linguistic annotation ----------
CREATE TABLE annotation_set (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, representation_id bigint NOT NULL REFERENCES representation, scheme text NOT NULL, scheme_version text NOT NULL,
  lemma_convention text NOT NULL, origin origin_layer NOT NULL, run_id bigint REFERENCES analysis_run, annotator_id bigint REFERENCES agent, is_draft boolean NOT NULL DEFAULT true,
  CHECK (run_id IS NOT NULL OR annotator_id IS NOT NULL));
CREATE TABLE lemma (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, lemma text NOT NULL, convention text NOT NULL, stage text NOT NULL, upos text NOT NULL, gloss text,
  UNIQUE (lemma, convention, stage, upos));
CREATE TABLE lemma_link (from_id bigint NOT NULL REFERENCES lemma, to_id bigint NOT NULL REFERENCES lemma, kind text NOT NULL, publication_id bigint REFERENCES publication, PRIMARY KEY (from_id, to_id, kind));
-- `token` is what stands in the text. One token may hold several syntactic words (UD multiword tokens),
-- e.g. ამისთჳსცა = ამის + თჳსცა, so analyses and dependencies address (token, part).
CREATE TABLE token_analysis (            -- several alternatives per word are normal
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, annotation_set_id bigint NOT NULL REFERENCES annotation_set, token_id bigint NOT NULL REFERENCES token,
  part int NOT NULL DEFAULT 1, part_form text, alternative int NOT NULL DEFAULT 1, lemma_id bigint REFERENCES lemma, upos text, xpos text, feats jsonb, score real, UNIQUE (annotation_set_id, token_id, part, alternative));
CREATE INDEX ON token_analysis (lemma_id);
CREATE INDEX ON token_analysis (token_id);
CREATE INDEX ON token_analysis USING gin (feats jsonb_path_ops);
CREATE TABLE dependency (annotation_set_id bigint NOT NULL REFERENCES annotation_set, token_id bigint NOT NULL REFERENCES token, part int NOT NULL DEFAULT 1,
  head_token_id bigint REFERENCES token, head_part int, relation text NOT NULL, PRIMARY KEY (annotation_set_id, token_id, part));
CREATE TABLE human_correction (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, target_table text NOT NULL, target_id bigint NOT NULL, before jsonb NOT NULL, after jsonb NOT NULL,
  reason text, corrected_by bigint NOT NULL REFERENCES agent, corrected_at timestamptz NOT NULL DEFAULT now());

-- ---------- evidence and claims ----------
CREATE TABLE evidence (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, kind text NOT NULL CHECK (kind IN ('text_span','run_result','publication')),
  representation_id bigint REFERENCES representation, start_pos int, end_pos int, quote text, prefix text, suffix text, folio text,
  run_result_id bigint REFERENCES run_result, publication_id bigint REFERENCES publication, locator text,
  CHECK ((kind='text_span'  AND representation_id IS NOT NULL AND start_pos < end_pos AND quote IS NOT NULL)
      OR (kind='run_result' AND run_result_id IS NOT NULL)
      OR (kind='publication' AND publication_id IS NOT NULL)));
CREATE TABLE claim (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, statement text NOT NULL, origin origin_layer NOT NULL, category support_category NOT NULL DEFAULT 'unverified',
  run_id bigint REFERENCES analysis_run, ai_assisted boolean NOT NULL DEFAULT false, limitations text, alternatives text,
  status review_status NOT NULL DEFAULT 'proposed', supersedes_id bigint REFERENCES claim, created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (origin <> 'E_llm_interpretation' OR (ai_assisted AND run_id IS NOT NULL)));
CREATE TABLE claim_evidence (claim_id bigint NOT NULL REFERENCES claim, evidence_id bigint NOT NULL REFERENCES evidence,
  stance text NOT NULL DEFAULT 'supports' CHECK (stance IN ('supports','contradicts','context')), PRIMARY KEY (claim_id, evidence_id));
CREATE TABLE claim_review (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, claim_id bigint NOT NULL REFERENCES claim, reviewer_id bigint NOT NULL REFERENCES agent,
  decision review_status NOT NULL, note text, reviewed_at timestamptz NOT NULL DEFAULT now());

-- ---------- entities: characters, persons, places, events, concepts, themes, motifs ----------
CREATE TABLE entity (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('character','historical_person','place','polity','institution','event','concept','theme','motif')),
  work_id bigint REFERENCES work, preferred_label text NOT NULL, description text, geometry jsonb, geo_uncertainty text,
  CHECK (kind <> 'character' OR work_id IS NOT NULL), CHECK (geometry IS NULL OR geo_uncertainty IS NOT NULL));
CREATE TABLE entity_alias (entity_id bigint NOT NULL REFERENCES entity, alias text NOT NULL, kind text NOT NULL, PRIMARY KEY (entity_id, alias));
CREATE TABLE mention (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, entity_id bigint REFERENCES entity, representation_id bigint NOT NULL REFERENCES representation,
  start_pos int NOT NULL, end_pos int NOT NULL, kind text NOT NULL, origin origin_layer NOT NULL, run_id bigint REFERENCES analysis_run, score real,
  status review_status NOT NULL DEFAULT 'proposed', CHECK (start_pos < end_pos));
CREATE INDEX ON mention (entity_id);
CREATE TABLE entity_relation (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, from_id bigint NOT NULL REFERENCES entity, to_id bigint NOT NULL REFERENCES entity,
  relation_type_id bigint NOT NULL REFERENCES vocabulary_term, segment_id bigint REFERENCES segment, story_order int, origin origin_layer NOT NULL, run_id bigint REFERENCES analysis_run,
  score real, status review_status NOT NULL DEFAULT 'proposed', CHECK (from_id <> to_id));
CREATE TABLE relation_evidence (relation_id bigint NOT NULL REFERENCES entity_relation, evidence_id bigint NOT NULL REFERENCES evidence, PRIMARY KEY (relation_id, evidence_id));

-- ---------- text reuse and variants ----------
CREATE TABLE text_link (                 -- intertextual reference
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, a_evidence_id bigint NOT NULL REFERENCES evidence, b_evidence_id bigint NOT NULL REFERENCES evidence,
  class text NOT NULL CHECK (class IN ('exact_quotation','near_quotation','shared_expression','paraphrase','shared_motif','common_source','translation','possible_borrowing','demonstrable_borrowing')),
  score real, origin origin_layer NOT NULL, run_id bigint REFERENCES analysis_run, status review_status NOT NULL DEFAULT 'proposed',
  CHECK (class <> 'demonstrable_borrowing' OR (origin = 'F_human_annotation')), CHECK (a_evidence_id <> b_evidence_id));
CREATE TABLE collation_set (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, expression_id bigint NOT NULL REFERENCES expression, base_representation_id bigint REFERENCES representation, run_id bigint REFERENCES analysis_run);
CREATE TABLE apparatus_entry (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, collation_id bigint NOT NULL REFERENCES collation_set, ord int NOT NULL, UNIQUE (collation_id, ord));
CREATE TABLE reading (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, entry_id bigint NOT NULL REFERENCES apparatus_entry, reading_text text NOT NULL,
  variation text NOT NULL DEFAULT 'unclassified' CHECK (variation IN ('punctuation','abbreviation','orthographic','morphological','lexical','word_order','absent_here','unclassified')),  -- what is seen, not why
  is_conjecture boolean NOT NULL DEFAULT false, conjecture_by bigint REFERENCES agent);
CREATE TABLE reading_witness (reading_id bigint NOT NULL REFERENCES reading, representation_id bigint NOT NULL REFERENCES representation, start_pos int NOT NULL, end_pos int NOT NULL, PRIMARY KEY (reading_id, representation_id));

-- Collation shows that witnesses differ. That a reading is an addition, an omission or an error is a scholar's judgement, kept apart and open to dispute.
CREATE TABLE variant_judgement (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, reading_id bigint NOT NULL REFERENCES reading, against_id bigint REFERENCES reading,
  direction text NOT NULL CHECK (direction IN ('primary','secondary','undecided')), cause text, kinship_value text CHECK (kinship_value IN ('conjunctive','separative','both','none')),
  reason text NOT NULL, judged_by bigint NOT NULL REFERENCES agent, publication_id bigint REFERENCES publication, CHECK (against_id IS DISTINCT FROM reading_id));

-- ---------- rules the database itself enforces ----------
CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '% is append-only: create a new version instead', TG_TABLE_NAME; END $$;
CREATE FUNCTION representation_hash() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.body_sha256 := encode(digest(convert_to(NEW.body,'UTF8'),'sha256'),'hex'); RETURN NEW; END $$;
CREATE TRIGGER representation_hash_ins BEFORE INSERT ON representation FOR EACH ROW EXECUTE FUNCTION representation_hash();
CREATE TRIGGER representation_immutable BEFORE UPDATE OR DELETE ON representation FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER source_file_immutable BEFORE UPDATE OR DELETE ON source_file FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER correction_immutable BEFORE UPDATE OR DELETE ON human_correction FOR EACH ROW EXECUTE FUNCTION refuse_change();

-- A token must be exactly the substring its offsets point at. Set-based, so bulk load stays fast.
CREATE FUNCTION token_matches_text() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE bad record;
BEGIN
  WITH r AS (SELECT DISTINCT representation_id FROM new_rows),
  c AS (SELECT r.representation_id, string_to_array(p.body, NULL) AS ch FROM r JOIN representation p ON p.id = r.representation_id)
  SELECT n.representation_id, n.ord INTO bad FROM new_rows n JOIN c USING (representation_id)
   WHERE array_to_string(c.ch[n.start_pos+1:n.end_pos], '') IS DISTINCT FROM n.form LIMIT 1;
  IF FOUND THEN RAISE EXCEPTION 'token % of representation % does not match its offsets', bad.ord, bad.representation_id; END IF;
  RETURN NULL;
END $$;
CREATE TRIGGER token_offsets_ins AFTER INSERT ON token REFERENCING NEW TABLE AS new_rows FOR EACH STATEMENT EXECUTE FUNCTION token_matches_text();
CREATE TRIGGER token_offsets_upd AFTER UPDATE ON token REFERENCING NEW TABLE AS new_rows FOR EACH STATEMENT EXECUTE FUNCTION token_matches_text();

CREATE FUNCTION evidence_quote_matches() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.kind = 'text_span' AND NEW.quote IS DISTINCT FROM
     (SELECT substr(body, NEW.start_pos+1, NEW.end_pos-NEW.start_pos) FROM representation WHERE id = NEW.representation_id)
  THEN RAISE EXCEPTION 'quotation does not match the source text'; END IF;
  IF NEW.kind = 'publication' AND (SELECT consulted FROM publication WHERE id = NEW.publication_id) = 'metadata_only'
  THEN RAISE EXCEPTION 'a publication that was not consulted cannot be evidence'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER evidence_check BEFORE INSERT OR UPDATE ON evidence FOR EACH ROW EXECUTE FUNCTION evidence_quote_matches();

CREATE FUNCTION claim_may_be_confirmed() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE n_text int; n_run int; n_pub int;
BEGIN
  IF NEW.status <> 'confirmed' THEN RETURN NEW; END IF;
  SELECT count(*) FILTER (WHERE e.kind='text_span'), count(*) FILTER (WHERE e.kind='run_result'), count(DISTINCT e.publication_id) FILTER (WHERE e.kind='publication')
    INTO n_text, n_run, n_pub FROM claim_evidence ce JOIN evidence e ON e.id = ce.evidence_id WHERE ce.claim_id = NEW.id AND ce.stance='supports';
  IF NEW.category = 'unverified' THEN RAISE EXCEPTION 'an unverified claim cannot be confirmed'; END IF;
  IF n_text + n_run + n_pub = 0 THEN RAISE EXCEPTION 'a claim without supporting evidence cannot be confirmed'; END IF;
  IF (NEW.category='textual_passage' AND n_text=0) OR (NEW.category IN ('computational_measurement','statistical_inference') AND n_run=0)
     OR (NEW.category='scholarly_publication' AND n_pub=0) OR (NEW.category='multiple_independent_sources' AND n_pub<2)
  THEN RAISE EXCEPTION 'evidence does not fit category %', NEW.category; END IF;
  IF NOT EXISTS (SELECT 1 FROM claim_review WHERE claim_id=NEW.id AND decision='confirmed') THEN RAISE EXCEPTION 'only a recorded human review can confirm a claim'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER claim_confirm BEFORE INSERT OR UPDATE ON claim FOR EACH ROW EXECUTE FUNCTION claim_may_be_confirmed();

CREATE FUNCTION relation_needs_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status='confirmed' AND NOT EXISTS (SELECT 1 FROM relation_evidence WHERE relation_id=NEW.id)
  THEN RAISE EXCEPTION 'a relationship without a source passage cannot be confirmed'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER relation_confirm BEFORE INSERT OR UPDATE ON entity_relation FOR EACH ROW EXECUTE FUNCTION relation_needs_evidence();

CREATE FUNCTION corpus_is_open() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM corpus_version WHERE id = COALESCE(NEW.corpus_version_id, OLD.corpus_version_id) AND frozen_at IS NOT NULL)
     OR (TG_OP='UPDATE' AND EXISTS (SELECT 1 FROM corpus_version WHERE id = OLD.corpus_version_id AND frozen_at IS NOT NULL))
  THEN RAISE EXCEPTION 'corpus version is frozen'; END IF;
  RETURN COALESCE(NEW, OLD);
END $$;
CREATE TRIGGER corpus_frozen BEFORE INSERT OR UPDATE OR DELETE ON corpus_member FOR EACH ROW EXECUTE FUNCTION corpus_is_open();
CREATE FUNCTION frozen_stays_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF OLD.frozen_at IS NOT NULL THEN RAISE EXCEPTION 'corpus version is frozen'; END IF; RETURN COALESCE(NEW, OLD); END $$;
CREATE TRIGGER corpus_version_frozen BEFORE UPDATE OR DELETE ON corpus_version FOR EACH ROW EXECUTE FUNCTION frozen_stays_frozen();

CREATE FUNCTION run_input_allowed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM analysis_run r JOIN model m ON m.id=r.model_id WHERE r.id=NEW.run_id AND m.is_external)
     AND NOT (SELECT rr.may_send_external FROM representation p JOIN document_version v ON v.id=p.document_version_id JOIN document d ON d.id=v.document_id JOIN rights_record rr ON rr.id=d.rights_id WHERE p.id=NEW.representation_id)
  THEN RAISE EXCEPTION 'rights record does not allow sending this text to an external service'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER run_input_rights BEFORE INSERT ON run_input FOR EACH ROW EXECUTE FUNCTION run_input_allowed();

CREATE FUNCTION finished_run_is_final() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF OLD.status IN ('succeeded','failed','cancelled') THEN RAISE EXCEPTION 'a finished run is final: start a new run'; END IF; RETURN COALESCE(NEW, OLD); END $$;
CREATE TRIGGER run_final BEFORE UPDATE OR DELETE ON analysis_run FOR EACH ROW EXECUTE FUNCTION finished_run_is_final();
