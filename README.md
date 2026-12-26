# plato-tile-query

A fluent builder that describes a tile query (filters, search, sort, page), and a small cache for results.

It does not run queries. Nothing here reads, filters, searches or sorts tiles: hand the description from `to_dict()` or `build_plan()` to your own store.

## Install

```bash
cargo add plato-tile-query
```

## Use

```rust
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

This repository also holds a Python version under `src/plato_tile_query`. It is separate code and does not have the changes of Rust 0.2.0.
