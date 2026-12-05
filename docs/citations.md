# Citations

## Neo4j graph schema

- **Source** — [Neo4j Cypher Manual, Create constraints](https://neo4j.com/docs/cypher-manual/5/constraints/create-constraints/).
  - **Summary** — Neo4j supports property uniqueness constraints on nodes and relationships, and these constraints have backing indexes.
  - **Adaptation** — The graph applies uniqueness to shared MySQL IDs, category names, and order-line IDs using syntax compatible with Neo4j 5.20 Community Edition.

## MongoDB execution plans

- **Source:** [MongoDB Explain Results](https://www.mongodb.com/docs/v8.0/reference/explain-results/).
- **Summary:** MongoDB explain results show the indexes used and the number of keys and documents examined.
- **Reflection:** I used explain results to check our MongoDB indexes. Task 5 examined 201,758 index entries without reading any full documents.

## Redis sorted sets

- **Source:** [Redis ZREVRANGEBYSCORE](https://redis.io/docs/latest/commands/zrevrangebyscore/).
- **Summary:** This command returns sorted set members within a score range, from the highest score to the lowest score.
- **Reflection:** I used product IDs as members and viewing times as scores to find Sarah's five most recently viewed products.

## Redis MGET

- **Source:** [Redis MGET](https://redis.io/docs/latest/commands/mget/).
- **Summary:** MGET reads multiple keys in one command.
- **Reflection:** I used MGET to read stock quantities in Task 3. The MySQL version was faster because it could use an index to find low-stock variants directly. I kept both versions to compare their performance.

## MySQL execution plans

- **Source:** [MySQL EXPLAIN Output Format](https://dev.mysql.com/doc/refman/8.4/en/explain-output.html).
- **Summary:** EXPLAIN shows how MySQL reads tables and uses indexes.
- **Reflection:** I used EXPLAIN to understand the performance difference between the MySQL and Redis versions of Task 3.

## Claude (generative AI)

- **Source:** [Claude](https://claude.ai), Anthropic's AI assistant, used by all three team members.
- **Summary:** We asked Claude for structural code and repetitive tasks, such as boilerplate for loaders and scripts, formatting, and drafting documentation. It also answered questions about syntax and tools.
- **Reflection:** We agreed with Claude's output for routine code and formatting. We made the design choices ourselves, including the database for each feature, the schemas, and the query logic. One team member reviewed all generated code and diagrams before submission, and we changed or rejected suggestions that did not fit our design.
