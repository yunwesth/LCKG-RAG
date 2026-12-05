-- Every word typed must be the start of the first or last name. The words arrive lower-case with LIKE
-- wildcards escaped by the caller. total = all matches, the rows are capped.
SELECT id, first_name, last_name, grade_level, count(*) OVER () AS total FROM canvas_sync.students s
WHERE (SELECT bool_and(lower(s.first_name) LIKE w || '%%' OR lower(s.last_name) LIKE w || '%%')
       FROM unnest(%(words)s::text[]) AS w)
ORDER BY last_name, first_name, id
LIMIT %(cap)s
