// Standards of ONE jurisdiction nearest to a query vector, by exact cosine. The vector index cannot pre-filter
// (Neo4j Community), so the range index idx_item_jurisdiction (created by `python -m scripts.ingest`) narrows first.
// Without that index this scans every standard (1.7 s for New Jersey, 3.6 s for Maryland); with it about 0.4 s
// including the embedding call.
MATCH (n:StandardsFrameworkItem)
WHERE n.jurisdiction = $jurisdiction AND n.embedding IS NOT NULL
WITH n, vector.similarity.cosine(n.embedding, $vector) AS score
WHERE score IS NOT NULL  // a wrong-size embedding gives NULL, which would sort first
ORDER BY score DESC
LIMIT $limit
RETURN n.identifier AS id, labels(n)[0] AS label, n.statementCode AS code, n.name AS name,
       n.description AS description, n.gradeLevel AS grade_level,
       n.jurisdiction AS jurisdiction, n.academicSubject AS subject, score
