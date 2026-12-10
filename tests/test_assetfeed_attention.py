"""AssetFeed crowd attention uses mocked HTTP; CI never contacts AssetFeed or needs a key."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from sibyl.api.app import create_app
from sibyl.config import Settings
from sibyl.news.attention import AssetFeedAttention, coin_from_symbol, mood_label, summarize_mentions

NOW = datetime(2026, 12, 8, 12, tzinfo=UTC)
KEY = "af-test-secret-key"


def rows(values, start=1):
    return [{"date": f"2026-12-{start + i:02d}", "value": value} for i, value in enumerate(values)]


def answer(series, status=200):
    body = {"success": True, "data": {"series": series}} if status == 200 else {"success": False}
    return httpx.Response(status, json=body)


class Feed:
    """A mock AssetFeed: records requests and answers per kind."""

    def __init__(self, mentions=None, index=None, status=200, index_status=None):
        self.mentions = mentions if mentions is not None else rows([10, 12, 8, 10, 30])
        self.index = index if index is not None else rows([50, 55, None, 62, 70])
        self.status, self.index_status = status, index_status
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        kind = request.url.params["kind"]
        if kind == "index":
            return answer(self.index, self.index_status or self.status)
        return answer(self.mentions, self.status)

    def transport(self):
        return httpx.MockTransport(self)


def reader(feed, key=KEY, now=NOW):
    service = AssetFeedAttention(key, transport=feed.transport())
    service._now = lambda: now
    return service


@pytest.mark.parametrize(
    ("symbol", "coin"),
    [
        ("BTC/USDT", "BTC"),
        ("eth/usdc:usdc", "ETH"),
        ("ETH/BTC", "ETH"),
        ("SOLUSDT", "SOL"),
        ("DOGEFDUSD", "DOGE"),
        ("BTC", "BTC"),
        ("USDT", "USDT"),
        ("/USDT", None),
        ("  ", None),
    ],
)
def test_coin_from_symbol(symbol, coin):
    assert coin_from_symbol(symbol) == coin


@pytest.mark.parametrize(
    ("value", "label"),
    [
        (75, "bullish"),
        (61, "bullish"),
        (60, "neutral"),
        (40, "neutral"),
        (39, "bearish"),
        (None, "not enough posts"),
    ],
)
def test_mood_label(value, label):
    assert mood_label(value) == label


def test_spike_needs_twice_the_usual_and_a_real_baseline():
    assert summarize_mentions(rows([10, 12, 8, 10, 30]))["spike"] is True
    assert summarize_mentions(rows([10, 12, 8, 10, 14]))["spike"] is False
    assert summarize_mentions(rows([1, 1, 1, 1, 3]))["spike"] is False
    assert summarize_mentions(rows([0, 0, 4]))["ratio"] is None
    assert summarize_mentions(rows([7])) == {"latest": 7, "baseline": None, "ratio": None, "spike": False}
    assert summarize_mentions(rows([None, None]))["latest"] is None
    assert summarize_mentions([])["spike"] is False


def test_without_a_key_nothing_is_requested():
    feed = Feed()
    result = reader(feed, key="  ").read("BTC/USDT")

    assert result["status"] == "not_configured"
    assert "SIBYL_ASSETFEED_API_KEY" in result["note"]
    assert feed.requests == []


def test_a_fresh_read_sends_the_key_as_a_header_and_never_returns_it():
    feed = Feed()
    result = reader(feed).read("BTC/USDT", 30)

    assert [request.url.params["kind"] for request in feed.requests] == ["mentions", "index"]
    first = feed.requests[0]
    assert first.url.host == "api.assetfeed.com" and first.url.path == "/api/v2/get_chart_data"
    assert first.url.params["class"] == "crypto" and first.url.params["identifier"] == "BTC"
    assert first.url.params["days"] == "30"
    assert first.headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in str(first.url)
    assert KEY not in json.dumps(result)

    assert result["status"] == "fresh" and result["source"] == "AssetFeed" and result["asset"] == "BTC"
    assert result["mentions"]["latest"] == 30 and result["mentions"]["baseline"] == 10
    assert result["mentions"]["spike"] is True
    assert result["mood"]["latest"] == 70 and result["mood"]["label"] == "bullish"
    assert result["mood"]["latest_date"] == "2026-12-05"
    assert "not price direction" in result["note"]


def test_reads_inside_fifteen_minutes_use_the_cache_and_later_ones_refresh():
    feed = Feed()
    service = reader(feed)

    service.read("BTC", 30)
    service._now = lambda: NOW + timedelta(minutes=14)
    service.read("BTC", 30)
    assert len(feed.requests) == 2

    service._now = lambda: NOW + timedelta(minutes=16)
    service.read("BTC", 30)
    assert len(feed.requests) == 4


def test_cache_only_read_never_calls_out():
    feed = Feed()
    result = reader(feed).read("BTC", 30, refresh=False)

    assert result["status"] == "unavailable"
    assert feed.requests == []


def test_a_failed_refresh_keeps_the_last_good_data_marked_stale():
    feed = Feed()
    service = reader(feed)
    service.read("BTC", 30)

    feed.status = 429
    service._now = lambda: NOW + timedelta(minutes=20)
    result = service.read("BTC", 30)

    assert result["status"] == "stale"
    assert result["mentions"]["latest"] == 30
    assert "limit" in result["error"]


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (401, "did not accept"),
        (429, "limit"),
        (402, "limit"),
        (422, "no mention data for BTC"),
        (500, "could not provide"),
    ],
)
def test_a_first_failure_is_unavailable_with_a_plain_reason(status, message):
    result = reader(Feed(status=status)).read("BTC", 30)

    assert result["status"] == "unavailable"
    assert message in result["error"]
    assert "mentions" not in result


def test_a_coin_without_an_index_keeps_its_mentions():
    result = reader(Feed(index_status=422)).read("BTC", 30)

    assert result["status"] == "fresh"
    assert result["mentions"]["latest"] == 30
    assert result["mood"]["latest"] is None and result["mood"]["label"] == "not enough posts"


@pytest.mark.parametrize(
    "series",
    [
        [{"date": "2026-12-01", "value": True}],
        [{"date": "2026-12-01", "value": -3}],
        [{"date": "2026-12-01", "value": "7"}],
        [{"date": "yesterday", "value": 7}],
        [{"date": "2026-12-01", "value": 1}, {"date": "2026-12-01", "value": 2}],
        [{"date": "2026-12-01", "value": float("nan")}],
        rows(range(91)),
        ["not a row"],
    ],
)
def test_an_invalid_answer_is_rejected_instead_of_guessed(series):
    result = reader(Feed(mentions=series)).read("BTC", 30)

    assert result["status"] == "unavailable"
    assert "mentions" not in result


def test_an_index_above_100_is_rejected():
    result = reader(Feed(index=rows([50, 120]))).read("BTC", 30)

    assert result["mood"]["latest"] is None


def test_a_redirect_is_not_followed():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(302, headers={"location": "https://evil.test/"})
    )
    service = AssetFeedAttention(KEY, transport=transport)

    assert service.read("BTC", 30)["status"] == "unavailable"


@pytest.mark.parametrize(("asset", "days"), [("BTC", 14), ("/USDT", 30), ("BTC", 0)])
def test_bad_arguments_are_rejected(asset, days):
    with pytest.raises(ValueError, match="7, 30 or 90"):
        reader(Feed()).read(asset, days)


def test_the_reporter_gets_the_tool_only_when_a_key_is_configured(tmp_path):
    with TestClient(create_app(Settings(data_dir=tmp_path / "off", _env_file=None))) as off:
        assert "crowd_attention" not in off.app.state.services.agents.agents["reporter"].tools

    configured = Settings(data_dir=tmp_path / "on", assetfeed_api_key=KEY, _env_file=None)
    with TestClient(create_app(configured)) as on:
        tool = on.app.state.services.agents.agents["reporter"].tools["crowd_attention"]
        assert "AssetFeed" in tool.description and "trading signal" in tool.description
        assert KEY not in tool.description
        tool.validate_args({"days": 30})
        with pytest.raises(ValueError):
            tool.validate_args({"days": 14})
