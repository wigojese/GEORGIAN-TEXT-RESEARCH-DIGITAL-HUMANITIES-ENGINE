-- Phases 8 and 9: parts of a collection, checked readings, narrative divisions, characters and relations with their evidence.

-- One file may hold several works. Each is a document of its own; the file is stored once.
ALTER TABLE document_version ADD COLUMN section text, ADD COLUMN section_start int, ADD CHECK ((section IS NULL) = (section_start IS NULL));
