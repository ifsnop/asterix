---
title: "A definitions change that renames or removes fields can break the SQL.md example queries, which only the MySQL CI job runs"
author: Diego
date: 2026-12-05
branch: feat/cat048-re-1-13
cost: { minutes: 1, tokens: 1760 }
id: l-5b88b28d
scope: repo
status: active
src: agent
touches:
  - tests/run_tests.sh
  - SQL.md
  - tests/sql/doc_queries.sql
  - tests/sql/load_mysql.sh
---

## Decided
When an item's fields change (an opaque item decoded, a field renamed), search the example queries for the old column names and point them at the new ones, because otherwise the MySQL CI job fails with "ERROR 1054 Unknown column" while every local suite passes. If the samples loaded for the examples have no data for that item, the expected results do not change.

## Watch out
- The local suites (install/test, tests/run_tests.sh including the -Q checks) compare -Q with -j and the schema golden, but never run the SQL.md queries against a server; only the MySQL CI job does.
- Without a MySQL/MariaDB server locally, grep is the only check before pushing.

In the code: tests/sql/doc_queries.sql and the same text in SQL.md (kept identical), tests/sql/doc_queries.expected; run with tests/sql/load_mysql.sh <asterix> mysql -h... ; example: CAT048 RE decoded removed cat048_IRE.VAL, Q1 now reads re.ERR_ERR.
