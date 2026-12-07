-- Reference rows that are system vocabulary, not district data. Safe to run twice.
-- Synthetic data generators should load this after 001_schema.sql and before any fact rows.

-- Department areas: a generic high-school list (the district's real list is a local configuration decision).
-- 'Unassigned' already exists (001).
INSERT INTO canvas_sync.subject_areas (key, label, shown, sort_order) VALUES
    ('English',                     'English',                     true,  10),
    ('Mathematics',                 'Mathematics',                 true,  20),
    ('Science',                     'Science',                     true,  30),
    ('Social Studies',              'Social Studies',              true,  40),
    ('World Languages',             'World Languages',             true,  50),
    ('Visual Arts',                 'Visual Arts',                 true,  60),
    ('Music',                       'Music',                       true,  70),
    ('Physical Education / Health', 'Physical Education / Health', true,  80),
    ('Technology / Engineering',    'Technology / Engineering',    true,  90),
    ('Business Education',          'Business Education',          true, 100),
    ('Special Education',           'Special Education',           true, 110),
    ('Guidance',                    'Guidance',                    false, 120)
ON CONFLICT (key) DO NOTHING;
