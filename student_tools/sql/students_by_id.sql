-- A number is an id: the database id or the SIS id (source_id 'gen:<id>', a synthetic-data assumption).
SELECT id, first_name, last_name, grade_level FROM canvas_sync.students
WHERE id = %(n)s OR source_id = 'gen:' || %(t)s
ORDER BY id
