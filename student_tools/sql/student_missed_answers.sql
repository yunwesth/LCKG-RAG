-- One student's own answer to each question tagged with one standard, in one section and snapshot.
-- Same row shape as missed_answers.sql (n is always 1), so the same Python tally applies.
SELECT a.name AS assessment, a.assessment_date, q.question_index, q.correct_answer,
       r.responses ->> q.question_index::text AS answer, 1 AS n
FROM mastery.assessments a
JOIN mastery.assessment_questions q ON q.assessment_id = a.id
JOIN mastery.student_results r ON r.assessment_id = a.id
JOIN mastery.snapshots sn ON sn.id = r.run_id AND sn.description = %(snapshot)s
WHERE r.student_id = %(student_id)s AND a.section_id = %(section_id)s AND q.standard_code = %(code)s
ORDER BY a.assessment_date, q.question_index
