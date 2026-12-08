from weather_api.cache import TTLCache


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_returns_value_until_it_expires():
    clock = FakeClock()
    cache: TTLCache[str, int] = TTLCache(ttl_seconds=10, max_entries=10, clock=clock)
    cache.set("a", 1)

    clock.now = 9.9
    assert cache.get("a") == 1
    clock.now = 10
    assert cache.get("a") is None
    assert len(cache) == 0


def test_evicts_least_recently_used_entry_when_full():
    cache: TTLCache[str, int] = TTLCache(ttl_seconds=10, max_entries=2, clock=FakeClock())
    cache.set("a", 1)
    cache.set("b", 2)
    cache.get("a")  # "b" is now the least recently used
    cache.set("c", 3)

    assert cache.get("a") == 1
    assert cache.get("b") is None
    assert cache.get("c") == 3


def test_missing_key_returns_none():
    cache: TTLCache[str, int] = TTLCache(ttl_seconds=10, max_entries=2)
    assert cache.get("missing") is None
