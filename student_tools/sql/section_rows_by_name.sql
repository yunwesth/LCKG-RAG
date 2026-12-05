-- Every section row of every class whose name matches exactly (any case), plus the rows of the same class
-- under another teacher (co-taught: same source_id up to ':T<teacher>'). Grouping into classes, the teacher
-- filter and the choice of the row that holds the data happen in Python (StudentTools.find_sections).
WITH s AS (
  SELECT sec.id, sec.name, sec.source_id, sec.teacher_id,
         regexp_replace(coalesce(sec.source_id, ''), ':T[0-9]+$', '') AS sis
  FROM canvas_sync.sections sec
),
hit AS (
  SELECT DISTINCT sis FROM s WHERE lower(s.name) = lower(%(name)s) AND s.sis <> ''
)
SELECT s.id, s.name, s.source_id, st.first_name AS teacher_first, st.last_name AS teacher_last,
       EXISTS (SELECT 1 FROM mastery.standard_mastery m WHERE m.section_id = s.id) AS has_mastery
FROM s
LEFT JOIN canvas_sync.staff st ON st.id = s.teacher_id
WHERE s.sis IN (SELECT sis FROM hit) OR lower(s.name) = lower(%(name)s)
ORDER BY s.id
