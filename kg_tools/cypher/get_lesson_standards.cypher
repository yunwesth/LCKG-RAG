// Standards aligned to a lesson grouping, most central first: the more of its child lessons align to a
// standard, the more the grouping is about it. DISTINCT because the data holds duplicate alignment edges.
MATCH (s:LessonGrouping {identifier: $id})-[:hasEducationalAlignment]->(n:StandardsFrameworkItem)
WHERE n.description IS NOT NULL
OPTIONAL MATCH (s)-[:hasPart]->(l:Lesson)-[:hasEducationalAlignment]->(n)
WITH n, count(DISTINCT l) AS lessons
RETURN n.statementCode AS code, n.description AS description, lessons
ORDER BY lessons DESC, code
LIMIT $limit
