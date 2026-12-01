// Names of the lessons inside a lesson grouping, in teaching order.
MATCH (:LessonGrouping {identifier: $id})-[:hasPart]->(n:Lesson)
WHERE n.name IS NOT NULL
RETURN n.name AS name
ORDER BY toInteger(n.position), name
LIMIT $limit
