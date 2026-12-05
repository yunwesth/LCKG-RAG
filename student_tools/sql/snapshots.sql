-- The mastery snapshots in date order. Each one is cumulative from the first school day.
SELECT description AS name, snapshot_date AS date FROM mastery.snapshots ORDER BY snapshot_date
