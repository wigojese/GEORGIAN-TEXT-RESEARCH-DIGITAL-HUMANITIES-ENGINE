-- Saved views and visual stories. They point to runs and hold no numbers of their own: a view can change without touching the analysis.
CREATE TABLE visualization (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, title text NOT NULL CHECK (title <> ''), spec jsonb NOT NULL, replaces_id bigint REFERENCES visualization,
  created_by bigint NOT NULL REFERENCES agent, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE visualization_run (visualization_id bigint NOT NULL REFERENCES visualization, run_id bigint NOT NULL REFERENCES analysis_run, PRIMARY KEY (visualization_id, run_id));
CREATE INDEX ON visualization_run (run_id);
CREATE TABLE visual_story (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, title text NOT NULL CHECK (title <> ''), body jsonb NOT NULL, replaces_id bigint REFERENCES visual_story,
  created_by bigint NOT NULL REFERENCES agent, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE visual_story_run (visual_story_id bigint NOT NULL REFERENCES visual_story, run_id bigint NOT NULL REFERENCES analysis_run, PRIMARY KEY (visual_story_id, run_id));
CREATE INDEX ON visual_story_run (run_id);
-- A change is a new row that names the old one, so that an earlier picture can always be made again.
CREATE TRIGGER visualization_immutable BEFORE UPDATE ON visualization FOR EACH ROW EXECUTE FUNCTION refuse_change();
CREATE TRIGGER visual_story_immutable BEFORE UPDATE ON visual_story FOR EACH ROW EXECUTE FUNCTION refuse_change();
