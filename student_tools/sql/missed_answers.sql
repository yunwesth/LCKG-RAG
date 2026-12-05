-- How often each answer was given to each question tagged with one standard, in one section and snapshot.
-- Python classifies the answers (full / partial / no credit / no response / wrong) and ranks the questions.
SELECT a.name AS assessment, a.assessment_date, q.question_index, q.correct_answer,
       r.responses ->> q.question_index::text AS answer, count(*) AS n
FROM mastery.assessments a
JOIN mastery.assessment_questions q ON q.assessment_id = a.id
JOIN mastery.student_results r ON r.assessment_id = a.id
JOIN mastery.snapshots sn ON sn.id = r.run_id AND sn.description = %(snapshot)s
WHERE a.section_id = %(section_id)s AND q.standard_code = %(code)s
GROUP BY a.name, a.assessment_date, q.question_index, q.correct_answer, r.responses ->> q.question_index::text
ORDER BY a.assessment_date, q.question_index, answer
