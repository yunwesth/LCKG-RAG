-- Exact full name, any letter case. Never completed or corrected.
SELECT id, first_name, last_name, grade_level FROM canvas_sync.students
WHERE lower(first_name || ' ' || last_name) = lower(%(t)s)
ORDER BY id
