-- One row per (student, standard) of one data section in one snapshot, with each standard's evidence:
-- how many tagged questions up to the snapshot date, and the date of the latest assessment on it.
WITH snap AS (
  SELECT id, snapshot_date FROM mastery.snapshots WHERE description = %(snapshot)s
),
qs AS (
  SELECT q.standard_code AS code, count(*) AS questions, max(a.assessment_date) AS last_assessed
  FROM mastery.assessment_questions q
  JOIN mastery.assessments a ON a.id = q.assessment_id
  CROSS JOIN snap
  WHERE a.section_id = %(section_id)s AND a.assessment_date <= snap.snapshot_date
  GROUP BY q.standard_code
)
SELECT st.code, st.description, m.student_id, m.mastery_score AS score,
       coalesce(qs.questions, 0) AS questions, qs.last_assessed
FROM mastery.standard_mastery m
JOIN snap ON snap.id = m.run_id
JOIN mastery.standards st ON st.id = m.standard_id
LEFT JOIN qs ON qs.code = st.code
WHERE m.section_id = %(section_id)s
ORDER BY st.code, m.student_id
