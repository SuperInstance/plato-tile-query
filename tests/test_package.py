"""Tests for the public package surface of plato_tile_query."""
import plato_tile_query
from plato_tile_query import (
    FilterOp,
    QueryCacheManager,
    QueryResult,
    SortOrder,
    TileQueryBuilder,
)


def test_version_is_exposed():
    assert plato_tile_query.__version__ == "0.1.0"


def test_every_exported_name_is_importable():
    for name in plato_tile_query.__all__:
        assert hasattr(plato_tile_query, name), name


def test_filter_op_values_are_stable():
    assert FilterOp.EQ.value == "eq"
    assert FilterOp.STARTS_WITH.value == "starts_with"
    assert FilterOp.NOT_IN.value == "not_in"
    assert FilterOp.TYPE_IS.value == "type_is"


def test_sort_order_values_are_stable():
    assert SortOrder.ASC.value == "asc"
    assert SortOrder.DESC.value == "desc"


def test_query_result_uses_sensible_defaults():
    result = QueryResult(tiles=[{"id": 1}], total=1, page=1, page_size=20)

    assert result.query_time_ms == 0.0
    assert result.facets == {}
    assert result.cache_hit is False
    assert result.plan is None
    assert result.timed_out is False


def test_query_cache_manager_is_constructible_without_arguments():
    manager = QueryCacheManager()

    assert manager.max_size == 100
    assert manager.default_ttl == 60.0
    assert manager.stats["size"] == 0


def test_tile_query_builder_is_constructible_without_arguments():
    builder = TileQueryBuilder()

    assert builder.filter_count == 0
    assert builder.has_search is False
    assert builder.complexity == "simple"


