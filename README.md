# plato-tile-query

A fluent builder for tile query descriptions and a simple in-memory cache for results; does not execute queries.

## Why it exists

This crate provides a structured way to describe tile queries (filters, search, sort, pagination) and cache their results. It does not run or interpret queries—use it to build descriptions that your own tile store can execute.

It is NOT a query engine or database abstraction. For that, consider `plato-tile-store` or `plato-tile-index`. It is also NOT a replacement for a full-featured query builder like `sqlx` or `diesel`.

Prior-art as of 2026-12-27 includes `plato-tile-query` (Python) and `plato-tile-plan` (Rust), both of which are conceptually similar but not directly compatible.

## Theory

### Definitions

- A **tile** is a `HashMap<String, serde_json::Value>`.
- A **filter** is a `Filter` struct with `field`, `op`, and `value`.
- A **query plan** is a `QueryPlan` with cost estimates and optimization hints.
- A **query result** is a `QueryResult` with tiles, metadata, and cache info.
- A **cache entry** is a `QueryCache` with a result, TTL, and stats.

### Invariants

- `page` is always ≥ 1.
- `page_size` is clamped to [1, 100].
- `QueryPlan::estimated_cost` is a fixed formula: `filters.len() * 0.1 + (search ? 0.3 : 0)` capped at 1.0.
- `QueryCacheManager::make_key` orders keys deterministically to ensure cache consistency.
- `QueryCacheManager::put` evicts oldest entries when full and not replacing an existing key.
- `QueryCacheManager::put` uses default TTL when `ttl <= 0.0`.
- `fnv1a_hex` is a non-cryptographic hash used for query plan fingerprinting.

### Proof Sketches

- The `make_key` function ensures that two queries with the same content but different insertion order produce the same key. This is proved by sorting entries before serialization.
- The `evict` function removes the oldest entry based on `created_at`, ensuring LRU eviction.

### Heuristics

- Optimization hints are added for full scans, deep pagination, and large page sizes.
- Complexity is determined by the number of filters, search terms, and tags.

## Worked examples

```text
use plato_tile_query::{FilterOp, QueryCacheManager, SortOrder, TileQueryBuilder};

let query = TileQueryBuilder::new()
    .filter("status", FilterOp::Eq, Some("active".into()))
    .sort_by("name", SortOrder::Asc)
    .page(1, 20)
    .to_dict();

let mut cache = QueryCacheManager::new(100, 60.0);
assert!(cache.get(&query).is_none());
// Run the query yourself, then keep the result.
cache.put(&query, Vec::new(), 0, 0.0);
assert!(cache.get(&query).is_some());
```

```text
use plato_tile_query::{FilterOp, TileQueryBuilder};

let plan = TileQueryBuilder::new()
    .filter("x", FilterOp::Gt, Some(10.into()))
    .search("term")
    .build_plan();

assert_eq!(plan.filters.len(), 1);
assert_eq!(plan.search_terms, vec!["term"]);
assert!(plan.estimated_cost > 0.0);
```

## API guide

```toml
plato-tile-query = "0.2"
```

### Public signatures

```text
pub struct TileQueryBuilder { ... }
impl TileQueryBuilder {
    pub fn new() -> Self;
    pub fn filter(self, field: &str, op: FilterOp, value: Option<serde_json::Value>) -> Self;
    pub fn search(self, query: &str) -> Self;
    pub fn in_domain(self, domain: &str) -> Self;
    pub fn with_tags(self, tags: &[&str]) -> Self;
    pub fn sort_by(self, field: &str, order: SortOrder) -> Self;
    pub fn page(self, num: usize, size: usize) -> Self;
    pub fn select(self, fields: &[&str]) -> Self;
    pub fn include_deleted(self) -> Self;
    pub fn facet(self, fields: &[&str]) -> Self;
    pub fn reset(&mut self) -> &mut Self;
    pub fn build_plan(&self) -> QueryPlan;
    pub fn to_dict(&self) -> HashMap<String, serde_json::Value>;
    pub fn filter_count(&self) -> usize;
    pub fn has_search(&self) -> bool;
    pub fn complexity(&self) -> &'static str;
}
```

```text
pub struct QueryCacheManager { ... }
impl QueryCacheManager {
    pub fn new(max_size: usize, default_ttl: f64) -> Self;
    pub fn get(&mut self, query_dict: &HashMap<String, serde_json::Value>) -> Option<&QueryCache>;
    pub fn put(&mut self, query_dict: &HashMap<String, serde_json::Value>, tiles: Vec<HashMap<String, serde_json::Value>>, total: usize, ttl: f64);
    pub fn invalidate(&mut self, query_dict: Option<&HashMap<String, serde_json::Value>>);
    pub fn clear(&mut self);
    pub fn stats(&self) -> HashMap<String, serde_json::Value>;
}
```

### Cost

- `build_plan`: O(n) where n is the number of filters.
- `to_dict`: O(n) where n is the number of fields.
- `get`/`put`: O(1) average, O(n) worst-case due to hash collision.
- `evict`: O(n) where n is the number of cached entries.

### Failure modes

- `page` and `page_size` are clamped to valid ranges.
- `put` with `max_size == 0` does nothing.
- `get` returns `None` if key is not found or TTL expired.
- `to_dict` and `build_plan` panic only on serialization errors (which are not expected).

## Honest limitations

- Does not execute queries.
- Uses a simple in-memory cache with LRU eviction.
- `QueryPlan::estimated_cost` is a fixed heuristic, not a runtime measurement.
- `fnv1a_hex` is not a cryptographic hash.
- `QueryCacheManager` does not support concurrent access.

## Interconnections

This crate is part of the PLATO framework. It works with `plato-tile-store` to describe queries and `plato-tile-index` for indexing.

## References

- Author: SuperInstance
- Title: plato-tile-query
- Year: 2024

## Not this? Look next

- `plato-tile-store`: A tile store with query execution.
- `plato-tile-index`: A tile index with query planning.

## Goes with

- `plato-tile-store` → `plato-tile-query` → `plato-tile-index`

## Help improve / expand

- File an issue for missing filter operations.
- Add invariant tests for `build_plan` edge cases.
- Done = `cargo test` + `cargo clippy`
