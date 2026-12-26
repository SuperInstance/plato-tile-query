# Changelog

## 0.2.0

- The description and README no longer say the crate filters, searches, sorts or paginates tiles: it describes queries and caches results you give it.
- Removed `post_filter`, `explain`, `cache` and `timeout`, which had no effect.
- The cache key is the whole query, so different queries cannot share an entry. `query_plan_hash` is an FNV-1a fingerprint, no longer labelled MD5.
- Replacing a cached entry no longer evicts another one; a cache of size 0 holds nothing.
