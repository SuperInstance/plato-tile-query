use plato_tile_query::*;
use std::collections::HashMap;

#[test]
fn test_page_is_always_at_least_one() {
    let builder = TileQueryBuilder::new().page(0, 10);
    assert_eq!(builder.build_plan().page, 1);
}

#[test]
fn test_page_size_is_clamped_to_100() {
    let builder = TileQueryBuilder::new().page(1, 150);
    assert_eq!(builder.build_plan().page_size, 100);
}

#[test]
fn test_page_size_is_clamped_to_1() {
    let builder = TileQueryBuilder::new().page(1, 0);
    assert_eq!(builder.build_plan().page_size, 1);
}

#[test]
fn test_query_plan_cost_formula() {
    let builder = TileQueryBuilder::new()
        .filter("x", FilterOp::Eq, Some(1.into()))
        .filter("y", FilterOp::Gt, Some(2.into()))
        .search("term");
    let plan = builder.build_plan();
    assert_eq!(plan.estimated_cost, 0.5); // 2 filters * 0.1 + 0.3 for search
}

#[test]
fn test_query_plan_cost_capped_at_one() {
    let mut builder = TileQueryBuilder::new();
    for i in 0..20 {
        builder = builder.filter("x", FilterOp::Eq, Some(i.into()));
    }
    let plan = builder.build_plan();
    assert_eq!(plan.estimated_cost, 1.0);
}

#[test]
fn test_cache_key_deterministic_ordering() {
    let mut cm = QueryCacheManager::new(10, 60.0);
    let mut q1 = HashMap::new();
    q1.insert("z".to_string(), serde_json::Value::from(1));
    q1.insert("a".to_string(), serde_json::Value::from(2));
    let mut q2 = HashMap::new();
    q2.insert("a".to_string(), serde_json::Value::from(2));
    q2.insert("z".to_string(), serde_json::Value::from(1));
    // make_key is private; the public consequence of order-independent
    // keys is that a put under one insertion order hits under the other.
    cm.put(&q1, Vec::new(), 0, 60.0);
    assert!(cm.get(&q2).is_some());
}

#[test]
fn test_cache_evicts_oldest_entry() {
    let mut cache = QueryCacheManager::new(2, 60.0);
    let q1 = TileQueryBuilder::new().search("a").to_dict();
    let q2 = TileQueryBuilder::new().search("b").to_dict();
    let q3 = TileQueryBuilder::new().search("c").to_dict();
    cache.put(&q1, Vec::new(), 1, 0.0);
    cache.put(&q2, Vec::new(), 2, 0.0);
    cache.put(&q3, Vec::new(), 3, 0.0);
    assert!(cache.get(&q1).is_none()); // q1 should be evicted
    assert!(cache.get(&q2).is_some());
    assert!(cache.get(&q3).is_some());
}

#[test]
fn test_cache_default_ttl_used_when_ttl_is_non_positive() {
    let mut cache = QueryCacheManager::new(10, 60.0);
    let q = TileQueryBuilder::new().search("test").to_dict();
    cache.put(&q, Vec::new(), 1, -1.0);
    assert!(cache.get(&q).is_some());
}

#[test]
fn test_cache_key_contains_query_content() {
    let q = TileQueryBuilder::new().search("needle").to_dict();
    let mut cache = QueryCacheManager::new(1, 60.0);
    cache.put(&q, Vec::new(), 1, 0.0);
    let entry = cache.get(&q).unwrap();
    assert!(entry.key.contains("needle"));
}
