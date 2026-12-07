-- Shape checks: does a filled database follow DATA_SHAPE.md? Run against SYNTHETIC data only.
-- Each row is one rule with the number of rows that break it (0 = pass). Counts only: no row values are returned.
--   psql -X -f checks/shape_checks.sql
SELECT rule, violations, CASE WHEN violations = 0 THEN 'pass' ELSE 'FAIL' END AS result FROM (
-- ---------------------------------------------------------------- source_id formats
SELECT 'schools.source_id is gen:<id>' AS rule,
       count(*) FILTER (WHERE source_id !~ '^gen:[^:]+$') AS violations FROM canvas_sync.schools
UNION ALL SELECT 'students.source_id is gen:<id>',
       count(*) FILTER (WHERE source_id !~ '^gen:[^:]+$') FROM canvas_sync.students
UNION ALL SELECT 'staff.source_id is gen:<id>',
       count(*) FILTER (WHERE source_id !~ '^gen:[^:]+$') FROM canvas_sync.staff
UNION ALL SELECT 'courses.source_id is gen:<school>:<lower-case name>',
       count(*) FILTER (WHERE source_id !~ '^gen:[^:]+:.+$'
                           OR regexp_replace(source_id, '^gen:[^:]+:', '') <> lower(regexp_replace(source_id, '^gen:[^:]+:', '')))
       FROM canvas_sync.courses
UNION ALL SELECT 'sections.source_id is gen:<section id>:<staff id>',
       count(*) FILTER (WHERE source_id !~ '^gen:.+:[^:]+$') FROM canvas_sync.sections
UNION ALL SELECT 'assessments.source_id is mc:<id>:<section source_id>',
       count(*) FILTER (WHERE source_id !~ '^mc:[^:]+:gen:.+:[^:]+$') FROM mastery.assessments
-- ---------------------------------------------------------------- logical foreign keys
UNION ALL SELECT 'students.school_id -> schools',
       count(*) FROM canvas_sync.students s WHERE s.school_id IS NOT NULL
         AND NOT EXISTS (SELECT 1 FROM canvas_sync.schools x WHERE x.id = s.school_id)
UNION ALL SELECT 'sections.course_id -> courses',
       count(*) FROM canvas_sync.sections s WHERE NOT EXISTS (SELECT 1 FROM canvas_sync.courses x WHERE x.id = s.course_id)
UNION ALL SELECT 'sections.teacher_id -> staff',
       count(*) FROM canvas_sync.sections s WHERE NOT EXISTS (SELECT 1 FROM canvas_sync.staff x WHERE x.id = s.teacher_id)
UNION ALL SELECT 'sections.source_id teacher = teacher_id staff',
       count(*) FROM canvas_sync.sections s JOIN canvas_sync.staff t ON t.id = s.teacher_id
        WHERE regexp_replace(s.source_id, '^.*:', '') <> regexp_replace(t.source_id, '^gen:', '')
UNION ALL SELECT 'enrollments -> students and sections',
       count(*) FROM canvas_sync.enrollments e
        WHERE NOT EXISTS (SELECT 1 FROM canvas_sync.students x WHERE x.id = e.student_id)
           OR NOT EXISTS (SELECT 1 FROM canvas_sync.sections x WHERE x.id = e.section_id)
UNION ALL SELECT 'courses.subject is a subject_areas key',
       count(*) FROM canvas_sync.courses c
        WHERE c.subject IS NULL OR NOT EXISTS (SELECT 1 FROM canvas_sync.subject_areas a WHERE a.key = c.subject)
UNION ALL SELECT 'standards.subject is a subject_areas key',
       count(*) FROM mastery.standards s
        WHERE s.subject IS NOT NULL AND NOT EXISTS (SELECT 1 FROM canvas_sync.subject_areas a WHERE a.key = s.subject)
UNION ALL SELECT 'standard_areas -> standards and subject_areas',
       count(*) FROM mastery.standard_areas sa
        WHERE NOT EXISTS (SELECT 1 FROM mastery.standards x WHERE x.id = sa.standard_id)
           OR NOT EXISTS (SELECT 1 FROM canvas_sync.subject_areas a WHERE a.key = sa.subject)
UNION ALL SELECT 'assessments.section_id -> sections',
       count(*) FROM mastery.assessments a WHERE NOT EXISTS (SELECT 1 FROM canvas_sync.sections x WHERE x.id = a.section_id)
UNION ALL SELECT 'assessments.standard_ids -> standards',
       count(*) FROM mastery.assessments a, unnest(a.standard_ids) sid
        WHERE NOT EXISTS (SELECT 1 FROM mastery.standards x WHERE x.id = sid)
UNION ALL SELECT 'assessment_questions -> assessments',
       count(*) FROM mastery.assessment_questions q
        WHERE NOT EXISTS (SELECT 1 FROM mastery.assessments x WHERE x.id = q.assessment_id)
UNION ALL SELECT 'assessment_questions.standard_code -> standards.code',
       count(*) FROM mastery.assessment_questions q
        WHERE q.standard_code IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mastery.standards x WHERE x.code = q.standard_code)
UNION ALL SELECT 'student_results -> assessments, snapshots, students',
       count(*) FROM mastery.student_results r
        WHERE NOT EXISTS (SELECT 1 FROM mastery.assessments x WHERE x.id = r.assessment_id)
           OR NOT EXISTS (SELECT 1 FROM mastery.snapshots x WHERE x.id = r.run_id)
           OR NOT EXISTS (SELECT 1 FROM canvas_sync.students x WHERE x.id = r.student_id)
UNION ALL SELECT 'standard_mastery -> standards, snapshots, students, sections',
       count(*) FROM mastery.standard_mastery m
        WHERE NOT EXISTS (SELECT 1 FROM mastery.standards x WHERE x.id = m.standard_id)
           OR NOT EXISTS (SELECT 1 FROM mastery.snapshots x WHERE x.id = m.run_id)
           OR NOT EXISTS (SELECT 1 FROM canvas_sync.students x WHERE x.id = m.student_id)
           OR NOT EXISTS (SELECT 1 FROM canvas_sync.sections x WHERE x.id = m.section_id)
-- ---------------------------------------------------------------- value rules
UNION ALL SELECT 'staff display last_name unique (case-insensitive)',
       count(*) - count(DISTINCT lower(last_name)) FROM canvas_sync.staff
UNION ALL SELECT 'students.grade_level within 0..12 or NULL',
       count(*) FILTER (WHERE grade_level NOT BETWEEN 0 AND 12) FROM canvas_sync.students
UNION ALL SELECT 'subject_areas has Unassigned',
       CASE WHEN EXISTS (SELECT 1 FROM canvas_sync.subject_areas WHERE key = 'Unassigned') THEN 0 ELSE 1 END
UNION ALL SELECT 'snapshots has Current',
       CASE WHEN NOT EXISTS (SELECT 1 FROM mastery.snapshots) OR EXISTS (SELECT 1 FROM mastery.snapshots WHERE description = 'Current')
            THEN 0 ELSE 1 END
UNION ALL SELECT 'snapshots labels: Current or <YYYY-YY> <period>',
       count(*) FILTER (WHERE description <> 'Current' AND description !~ '^[0-9]{4}-[0-9]{2} \S+$') FROM mastery.snapshots
UNION ALL SELECT 'snapshots.school_year is YYYY-YYYY',
       count(*) FILTER (WHERE school_year !~ '^[0-9]{4}-[0-9]{4}$') FROM mastery.snapshots
UNION ALL SELECT 'standards.code normalised (upper case, no double spaces)',
       count(*) FILTER (WHERE code <> upper(code) OR code ~ '\s{2,}' OR code <> btrim(code)) FROM mastery.standards
UNION ALL SELECT 'standards.catalog_status in vocabulary',
       count(*) FILTER (WHERE catalog_status NOT IN ('current', 'deprecated', 'not_in_catalog', 'not_covered')) FROM mastery.standards
UNION ALL SELECT 'standards.subject appears in its standard_areas',
       count(*) FROM mastery.standards s
        WHERE s.subject IS NOT NULL AND EXISTS (SELECT 1 FROM mastery.standard_areas x WHERE x.standard_id = s.id)
          AND NOT EXISTS (SELECT 1 FROM mastery.standard_areas x WHERE x.standard_id = s.id AND x.subject = s.subject)
UNION ALL SELECT 'standard_areas.question_count > 0',
       count(*) FILTER (WHERE question_count IS NULL OR question_count <= 0) FROM mastery.standard_areas
UNION ALL SELECT 'assessments.max_score > 0',
       count(*) FILTER (WHERE max_score IS NULL OR max_score <= 0) FROM mastery.assessments
UNION ALL SELECT 'assessments.section_id matches source_id section',
       count(*) FROM mastery.assessments a JOIN canvas_sync.sections s ON s.id = a.section_id
        WHERE regexp_replace(a.source_id, '^mc:[^:]+:', '') <> s.source_id
UNION ALL SELECT 'assessment_questions.question_index >= 1',
       count(*) FILTER (WHERE question_index < 1) FROM mastery.assessment_questions
UNION ALL SELECT 'student_results.responses is an object keyed by question index',
       count(*) FROM mastery.student_results r
        WHERE r.responses IS NOT NULL AND (jsonb_typeof(r.responses) <> 'object'
           OR EXISTS (SELECT 1 FROM jsonb_object_keys(r.responses) k WHERE k !~ '^[0-9]+$'
                      OR NOT EXISTS (SELECT 1 FROM mastery.assessment_questions q
                                     WHERE q.assessment_id = r.assessment_id AND q.question_index = k::int)))
UNION ALL SELECT 'student_results only in snapshots on/after the assessment date',
       count(*) FROM mastery.student_results r JOIN mastery.assessments a ON a.id = r.assessment_id
        JOIN mastery.snapshots s ON s.id = r.run_id WHERE a.assessment_date > s.snapshot_date
UNION ALL SELECT 'standard_mastery student enrolled in the section (warning only)',
       count(*) FROM mastery.standard_mastery m
        WHERE NOT EXISTS (SELECT 1 FROM canvas_sync.enrollments e WHERE e.student_id = m.student_id AND e.section_id = m.section_id)
) checks
ORDER BY (violations = 0), rule;
