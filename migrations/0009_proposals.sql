-- A proposed storyboard and what a person decided about each part of it. Neither is a story: a story is made only by a person's decision.
CREATE TABLE visual_proposal (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, title text NOT NULL CHECK (title <> ''), body jsonb NOT NULL, facts jsonb NOT NULL, maker text NOT NULL CHECK (maker <> ''),
  created_by bigint NOT NULL REFERENCES agent, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE visual_proposal_run (visual_proposal_id bigint NOT NULL REFERENCES visual_proposal, run_id bigint NOT NULL REFERENCES analysis_run, PRIMARY KEY (visual_proposal_id, run_id));
CREATE INDEX ON visual_proposal_run (run_id);
CREATE TABLE visual_decision (
  visual_story_id bigint PRIMARY KEY REFERENCES visual_story, visual_proposal_id bigint NOT NULL REFERENCES visual_proposal, decisions jsonb NOT NULL,
  created_by bigint NOT NULL REFERENCES agent, created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON visual_decision (visual_proposal_id);
CREATE TRIGGER visual_proposal_immutable BEFORE UPDATE ON visual_proposal FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER visual_decision_immutable BEFORE UPDATE ON visual_decision FOR EACH ROW EXECUTE FUNCTION refuse_change();
