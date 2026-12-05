-- One student's mastery per standard and class across every snapshot, in date order, with each standard's
-- evidence in that class (tagged questions up to the latest snapshot, latest assessment date).
WITH qs AS (
  SELECT a.section_id, q.standard_code AS code, count(*) AS questions, max(a.assessment_date) AS last_assessed
  FROM mastery.assessment_questions q
  JOIN mastery.assessments a ON a.id = q.assessment_id
  WHERE a.assessment_date <= (SELECT max(snapshot_date) FROM mastery.snapshots)
  GROUP BY a.section_id, q.standard_code
)
SELECT st.code, st.description, sec.id AS section_id, sec.name AS section_name,
       tch.last_name AS teacher_last, sn.description AS snapshot, sn.snapshot_date,
       m.mastery_score AS score, coalesce(qs.questions, 0) AS questions, qs.last_assessed
FROM mastery.standard_mastery m
JOIN mastery.standards st ON st.id = m.standard_id
JOIN mastery.snapshots sn ON sn.id = m.run_id
JOIN canvas_sync.sections sec ON sec.id = m.section_id
LEFT JOIN canvas_sync.staff tch ON tch.id = sec.teacher_id
LEFT JOIN qs ON qs.section_id = m.section_id AND qs.code = st.code
WHERE m.student_id = %(student_id)s
ORDER BY st.code, sec.name, sec.id, sn.snapshot_date
