"""Tests for the plato_tile_query.query module."""
import pytest

from plato_tile_query import query as query_module
from plato_tile_query.query import (
    FilterOp,
    QueryCacheManager,
    SortOrder,
    TileQueryBuilder,
)


class FakeClock:
    """Deterministic stand-in for the time module used by the cache."""

    def __init__(self, now=1000.0):
        self.now = now

    def time(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    """Replace the wall clock used by the cache manager with a fake one."""
    fake = FakeClock()
    monkeypatch.setattr(query_module, "time", fake)
    return fake


# --- builder: filters -------------------------------------------------------

def test_where_with_string_op_records_filter():
    builder = TileQueryBuilder().where("status", "eq", "active")

    assert builder.filter_count == 1
    assert builder.to_dict()["filters"] == [
        {"field": "status", "op": "eq", "value": "active"}
    ]


def test_where_with_enum_op_records_filter():
    builder = TileQueryBuilder().where("count", FilterOp.GTE, 5)

    assert builder.to_dict()["filters"][0]["op"] == "gte"


def test_where_with_unknown_op_raises_value_error():
    with pytest.raises(ValueError):
        TileQueryBuilder().where("status", "equals")


def test_where_without_value_stores_none():
    builder = TileQueryBuilder().where("deleted", "exists")

    assert builder.to_dict()["filters"][0]["value"] is None


def test_filter_count_counts_every_filter():
    builder = (
        TileQueryBuilder()
        .where("a", "eq", 1)
        .where("b", "eq", 2)
        .where("c", "eq", 3)
    )

    assert builder.filter_count == 3


# --- builder: other fluent methods -----------------------------------------

def test_search_stores_query():
    assert TileQueryBuilder().search("hello world").to_dict()["search"] == "hello world"


def test_search_terms_split_on_non_word_characters():
    plan = TileQueryBuilder().search("hello, world!").build_plan()

    assert plan.search_terms == ["hello", "world"]


def test_empty_search_produces_no_terms():
    assert TileQueryBuilder().search("").build_plan().search_terms == []


def test_in_domain_stores_domain():
    assert TileQueryBuilder().in_domain("main").to_dict()["domain"] == "main"


def test_with_tags_appends_tags():
    builder = TileQueryBuilder().with_tags("a", "b").with_tags("c")

    assert builder.to_dict()["tags"] == ["a", "b", "c"]


def test_sort_by_sets_field_and_order():
    data = TileQueryBuilder().sort_by("name", SortOrder.ASC).to_dict()

    assert data["sort_by"] == "name"
    assert data["sort_order"] == "asc"


def test_sort_by_defaults_to_descending():
    assert TileQueryBuilder().to_dict()["sort_order"] == "desc"


def test_page_clamps_page_number_to_one():
    assert TileQueryBuilder().page(0, 20).to_dict()["page"] == 1


def test_page_clamps_page_size_to_the_allowed_range():
    assert TileQueryBuilder().page(1, 500).to_dict()["page_size"] == 100
    assert TileQueryBuilder().page(1, 0).to_dict()["page_size"] == 1


def test_select_sets_fields():
    assert TileQueryBuilder().select("id", "name").to_dict()["fields"] == ["id", "name"]


def test_include_deleted_sets_flag():
    assert TileQueryBuilder().include_deleted().to_dict()["include_deleted"] is True


def test_builder_records_the_configuration_options():
    builder = (
        TileQueryBuilder()
        .explain()
        .cache(30.0)
        .timeout(250.0)
        .post_filter(lambda tile: True)
    )

    assert builder._explain is True
    assert builder._cache_ttl == 30.0
    assert builder._timeout_ms == 250.0
    assert callable(builder._post_filter_fn)


def test_facet_sets_facet_fields():
    assert TileQueryBuilder().facet("status").to_dict()["facet_fields"] == ["status"]


def test_post_filter_is_stored():
    builder = TileQueryBuilder().post_filter(lambda tile: True)

    assert callable(builder._post_filter_fn)


def test_reset_clears_all_builder_state():
    builder = (
        TileQueryBuilder()
        .where("status", "eq", "active")
        .search("hello")
        .in_domain("main")
        .with_tags("a")
        .select("id")
        .include_deleted()
        .explain()
        .cache(30.0)
        .facet("status")
        .post_filter(lambda tile: True)
    )

    builder.reset()
    data = builder.to_dict()

    assert builder.filter_count == 0
    assert not builder.has_search
    assert builder.complexity == "simple"
    assert data["domain"] == ""
    assert data["tags"] == []
    assert data["fields"] == []
    assert data["facet_fields"] == []
    assert data["include_deleted"] is False
    assert builder._cache_ttl == 0.0
    assert builder._post_filter_fn is None


# --- builder: introspection -------------------------------------------------

def test_to_dict_contains_every_documented_key():
    data = TileQueryBuilder().to_dict()

    assert set(data) == {
        "filters",
        "domain",
        "search",
        "tags",
        "sort_by",
        "sort_order",
        "page",
        "page_size",
        "fields",
        "include_deleted",
        "facet_fields",
    }


def test_to_dict_returns_copies_not_live_state():
    builder = TileQueryBuilder().where("status", "eq", "active").with_tags("a")
    data = builder.to_dict()

    data["filters"][0]["field"] = "mutated"
    data["filters"].append({"field": "extra"})
    data["tags"].append("b")

    assert builder.filter_count == 1
    assert builder.to_dict()["filters"][0]["field"] == "status"
    assert builder.to_dict()["tags"] == ["a"]


def test_has_search_reports_blank_searches_as_absent():
    assert TileQueryBuilder().search("hello").has_search is True
    assert TileQueryBuilder().search("   ").has_search is False
    assert TileQueryBuilder().has_search is False


def test_complexity_is_derived_from_the_query_shape():
    assert TileQueryBuilder().complexity == "simple"
    assert TileQueryBuilder().where("a", "eq", 1).complexity == "moderate"
    assert (
        TileQueryBuilder()
        .where("a", "eq", 1)
        .where("b", "eq", 2)
        .where("c", "eq", 3)
        .where("d", "eq", 4)
        .complexity
        == "complex"
    )
    assert TileQueryBuilder().with_tags("t").complexity == "moderate"


# --- builder: query plan ----------------------------------------------------

def test_build_plan_copies_the_filters():
    builder = TileQueryBuilder().where("status", "eq", "active")
    plan = builder.build_plan()

    plan.filters[0]["field"] = "mutated"

    assert builder.to_dict()["filters"][0]["field"] == "status"


def test_build_plan_carries_the_sort_and_pagination_values():
    plan = TileQueryBuilder().sort_by("name", SortOrder.ASC).page(3, 25).build_plan()

    assert plan.sort_field == "name"
    assert plan.sort_order == "asc"
    assert plan.page == 3
    assert plan.page_size == 25


def test_build_plan_cost_scales_with_the_number_of_filters():
    plan = TileQueryBuilder().where("a", "eq", 1).where("b", "eq", 2).build_plan()

    assert plan.estimated_cost == pytest.approx(0.2)


def test_build_plan_cost_is_capped_at_one():
    builder = TileQueryBuilder()
    for index in range(20):
        builder.where("field%d" % index, "eq", index)

    assert builder.build_plan().estimated_cost == 1.0


def test_build_plan_cost_includes_search_and_post_filter():
    plain = TileQueryBuilder().build_plan().estimated_cost
    with_search = TileQueryBuilder().search("term").build_plan().estimated_cost
    with_post_filter = (
        TileQueryBuilder().post_filter(lambda tile: True).build_plan().estimated_cost
    )

    assert with_search == pytest.approx(plain + 0.3)
    assert with_post_filter == pytest.approx(plain + 0.2)


def test_build_plan_hints_at_a_full_table_scan():
    hints = TileQueryBuilder().build_plan().optimization_hints

    assert "Full table scan — add filters to reduce cost" in hints


def test_build_plan_hints_at_deep_pagination():
    hints = TileQueryBuilder().page(11, 20).build_plan().optimization_hints

    assert "Deep pagination — consider cursor-based approach" in hints


def test_build_plan_hints_at_a_large_page_size():
    hints = TileQueryBuilder().page(1, 51).build_plan().optimization_hints

    assert "Large page size — may impact latency" in hints


def test_build_plan_has_no_hints_for_a_small_filtered_query():
    hints = TileQueryBuilder().where("a", "eq", 1).page(1, 20).build_plan().optimization_hints

    assert hints == []


# --- cache manager ----------------------------------------------------------

def test_put_then_get_returns_the_cached_entry():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [{"id": 1}], 1)

    entry = manager.get({"q": 1})

    assert entry is not None
    assert entry.result == [{"id": 1}]
    assert entry.total == 1
    assert entry.hit_count == 1
    assert entry.query_plan_hash == entry.key


def test_get_misses_for_an_unknown_query():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)

    assert manager.get({"q": 1}) is None


def test_stats_count_hits_and_misses():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [], 0)
    manager.get({"q": 1})
    manager.get({"other": 2})

    stats = manager.stats

    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["size"] == 1
    assert stats["max_size"] == 10
    assert stats["hit_rate"] == pytest.approx(0.5)


def test_stats_of_an_untouched_cache():
    stats = QueryCacheManager(max_size=10, default_ttl=60.0).stats

    assert stats["hits"] == 0
    assert stats["misses"] == 0
    assert stats["size"] == 0
    assert stats["hit_rate"] == 0.0


def test_default_ttl_is_used_when_no_ttl_is_given():
    manager = QueryCacheManager(max_size=10, default_ttl=42.0)
    manager.put({"q": 1}, [], 0)

    entry = manager.get({"q": 1})

    assert entry is not None
    assert entry.ttl == 42.0


def test_default_ttl_is_used_for_a_non_positive_ttl():
    manager = QueryCacheManager(max_size=10, default_ttl=42.0)
    manager.put({"q": 1}, [], 0, ttl=-5.0)

    entry = manager.get({"q": 1})

    assert entry is not None
    assert entry.ttl == 42.0


def test_expired_entry_is_a_miss(clock):
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    clock.now = 100.0
    manager.put({"q": 1}, [], 0, ttl=1.0)
    clock.now = 200.0

    assert manager.get({"q": 1}) is None


def test_expired_entry_does_not_count_as_a_hit(clock):
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    clock.now = 100.0
    manager.put({"q": 1}, [], 0, ttl=1.0)
    clock.now = 200.0
    manager.get({"q": 1})

    assert manager.stats["hits"] == 0
    assert manager.stats["misses"] == 1


def test_invalidate_removes_only_the_given_query():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [], 0)
    manager.put({"q": 2}, [], 0)

    manager.invalidate({"q": 1})

    assert manager.get({"q": 1}) is None
    assert manager.get({"q": 2}) is not None


def test_invalidate_with_an_empty_query_does_not_clear_the_cache():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [], 0)

    manager.invalidate({})

    assert manager.stats["size"] == 1
    assert manager.get({"q": 1}) is not None


def test_invalidate_without_an_argument_clears_the_cache():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [], 0)

    manager.invalidate()

    assert manager.stats["size"] == 0


def test_clear_empties_the_cache():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [], 0)

    manager.clear()

    assert manager.stats["size"] == 0


def test_the_oldest_entry_is_evicted_when_the_cache_is_full(clock):
    manager = QueryCacheManager(max_size=2, default_ttl=1000.0)
    clock.now = 100.0
    manager.put({"q": 1}, [], 0)
    clock.now = 200.0
    manager.put({"q": 2}, [], 0)
    clock.now = 300.0
    manager.put({"q": 3}, [], 0)

    assert manager.stats["size"] == 2
    assert manager.get({"q": 1}) is None
    assert manager.get({"q": 2}) is not None
    assert manager.get({"q": 3}) is not None


def test_cache_key_does_not_depend_on_the_query_order():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"b": {"x": 1, "y": 2}}, [], 0)

    assert manager.get({"b": {"y": 2, "x": 1}}) is not None


def test_different_queries_get_different_cache_entries():
    manager = QueryCacheManager(max_size=10, default_ttl=60.0)
    manager.put({"q": 1}, [], 0)

    assert manager.get({"q": 2}) is None
    assert manager.stats["size"] == 1
