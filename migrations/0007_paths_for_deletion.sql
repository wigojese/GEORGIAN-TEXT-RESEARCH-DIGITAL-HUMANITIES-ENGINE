-- Deleting a text checks every row that points to its sentences. Without these paths each check reads all tokens.
CREATE INDEX token_sentence ON token (sentence_id);
CREATE INDEX token_representation ON token (representation_id);
CREATE INDEX segment_parent ON segment (parent_id);
CREATE INDEX segment_representation ON segment (representation_id);
CREATE INDEX segment_page ON segment (page_image_id) WHERE page_image_id IS NOT NULL;
