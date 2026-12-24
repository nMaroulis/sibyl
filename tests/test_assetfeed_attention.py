"""AssetFeed crowd attention uses mocked HTTP; CI never contacts AssetFeed or needs a key."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from protolink import request_context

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
        self.mentions = mentions if mentions is not None else rows([10, 12, 8, 10, 30], start=3)
        self.index = index if index is not None else rows([50, 55, None, 62, 70], start=3)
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
        ("WBTC", "WBTC"),
        ("WBETH", "WBETH"),
        ("USDT", "USDT"),
        ("FDUSD", "FDUSD"),
        ("bad ticker", None),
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


def test_a_delayed_seven_day_answer_keeps_all_seven_days_by_default():
    # NOW is 12-08 and the answer covers 11-30 to 12-06: it ends the day before yesterday.
    dates = ["2026-11-30", *[f"2026-12-{day:02d}" for day in range(1, 7)]]
    feed = Feed(
        mentions=[{"date": day, "value": 10} for day in dates],
        index=[{"date": day, "value": 55} for day in dates],
    )
    result = reader(feed).read("BTC")

    assert [request.url.params["days"] for request in feed.requests] == ["7", "7"]
    assert result["status"] == "fresh"
    assert [row["date"] for row in result["mentions"]["series"]] == dates
    assert [row["date"] for row in result["mood"]["series"]] == dates


def test_the_connection_check_asks_for_seven_days():
    feed = Feed()
    assert reader(feed).check()["ok"]
    assert feed.requests[0].url.params["days"] == "7"


def test_without_a_key_nothing_is_requested():
    feed = Feed()
    result = reader(feed, key="  ").read("BTC/USDT")

    assert result["status"] == "not_configured"
    assert result["settings_url"] == "/settings?tab=news"
    assert feed.requests == []


def test_a_fresh_read_sends_the_key_as_a_header_and_never_returns_it():
    feed = Feed()
    result = reader(feed).read("BTC/USDT", 7)

    assert [request.url.params["kind"] for request in feed.requests] == ["mentions", "index"]
    first = feed.requests[0]
    assert first.url.host == "api.assetfeed.com" and first.url.path == "/api/v2/get_chart_data"
    assert first.url.params["class"] == "crypto" and first.url.params["identifier"] == "BTC"
    assert first.url.params["days"] == "7"
    assert first.headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in str(first.url)
    assert KEY not in json.dumps(result)

    assert result["status"] == "fresh" and result["source"] == "AssetFeed" and result["asset"] == "BTC"
    assert result["mentions"]["latest"] == 30 and result["mentions"]["baseline"] == 10
    assert result["mentions"]["spike"] is True
    assert result["mood"]["latest"] == 70 and result["mood"]["label"] == "bullish"
    assert result["mood"]["latest_date"] == "2026-12-07"
    assert "not price direction" in result["note"]


def test_reads_inside_twelve_hours_use_the_cache_and_later_ones_refresh():
    feed = Feed()
    service = reader(feed)

    service.read("BTC", 7)
    service._now = lambda: NOW + timedelta(hours=11)
    service.read("BTC", 7)
    assert len(feed.requests) == 2

    service._now = lambda: NOW + timedelta(hours=13)
    service.read("BTC", 7)
    assert len(feed.requests) == 4


def test_cache_only_read_never_calls_out():
    feed = Feed()
    result = reader(feed).read("BTC", 7, refresh=False)

    assert result["status"] == "unavailable"
    assert feed.requests == []


def test_a_failed_refresh_keeps_the_last_good_data_marked_stale():
    feed = Feed()
    service = reader(feed)
    service.read("BTC", 7)

    feed.status = 429
    service._now = lambda: NOW + timedelta(hours=13)
    result = service.read("BTC", 7)

    assert result["status"] == "stale"
    assert result["mentions"]["latest"] == 30
    assert "no requests left" in result["error"]


@pytest.mark.parametrize(
    ("status", "headers", "message"),
    [
        (401, {}, "API key was not accepted"),
        (403, {"x-quota-limit": "1"}, "does not include 30 days, use 7 or fewer"),
        (403, {}, "account cannot use the API"),
        (429, {"x-quota-remaining": "0"}, "no requests left for now"),
        (429, {"retry-after": "60"}, "too many requests just now"),
        (402, {}, "no requests left for now"),
        (422, {}, "no data for this coin"),
        (500, {}, "try again later"),
    ],
)
def test_a_first_failure_is_unavailable_and_says_what_to_do(status, headers, message):
    transport = httpx.MockTransport(lambda request: httpx.Response(status, headers=headers, json={}))
    result = AssetFeedAttention(KEY, transport=transport).read("BTC", 30)

    assert result["status"] == "unavailable"
    assert result["error"].startswith("AssetFeed") and message in result["error"]
    assert result["mentions"]["latest"] is None
    assert AssetFeedAttention(KEY, transport=transport, days=30).check() == {
        "ok": False,
        "message": result["error"],
    }


@pytest.mark.parametrize(("configured", "asked"), [(7, "7"), (30, "30"), (45, "90"), (365, "365")])
def test_the_configured_days_are_the_default_and_go_up_to_a_year(configured, asked):
    feed = Feed()
    service = AssetFeedAttention(KEY, transport=feed.transport(), days=configured)
    service._now = lambda: NOW
    service.read("BTC")
    service.check()

    assert [request.url.params["days"] for request in feed.requests] == [asked] * 3


def test_the_days_setting_comes_from_the_environment(monkeypatch, tmp_path):
    assert Settings(data_dir=tmp_path, _env_file=None).assetfeed_days == 7
    monkeypatch.setenv("SIBYL_ASSETFEED_DAYS", "90")
    configured = Settings(data_dir=tmp_path, _env_file=None)
    assert configured.assetfeed_days == 90
    with TestClient(create_app(configured)) as client:
        assert client.app.state.services.research.attention.days == 90


def test_a_coin_without_an_index_keeps_its_mentions():
    result = reader(Feed(index=[])).read("BTC", 7)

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
        [{"date": "2026-11-31", "value": 7}],
        [{"date": "2026-12-09", "value": 7}],
        [{"date": "2026-11-29", "value": 7}],
        [{"date": "2026-12-01"}],
        [{"date": "2026-12-01", "value": 2.5}],
        [{"date": "2026-12-01", "value": 1}, {"date": "2026-12-01", "value": 2}],
        [{"date": "2026-12-01", "value": float("nan")}],
        rows(range(91)),
        ["not a row"],
    ],
)
def test_an_invalid_answer_is_rejected_instead_of_guessed(series):
    result = reader(Feed(mentions=series, index=[])).read("BTC", 7)

    assert result["status"] == "unavailable"
    assert result["mentions"]["latest"] is None


def test_an_index_above_100_is_rejected():
    result = reader(Feed(index=rows([50, 120]))).read("BTC", 7)

    assert result["mood"]["latest"] is None
    assert result["mood"]["label"] == "unavailable"
    assert result["status"] == "partial"


def test_reply_with_old_observations_is_stale_even_after_a_successful_refresh():
    result = reader(Feed(mentions=rows([8, 10]), index=[])).read("BTC", 7)

    assert result["mentions"]["latest_date"] == "2026-12-02"
    assert result["mentions"]["status"] == result["status"] == "stale"


def test_index_failure_keeps_last_observation_separate_from_updated_mentions():
    feed = Feed()
    service = reader(feed)
    service.read("BTC", 7)
    feed.index_status = 429
    feed.mentions = rows([12], start=8)
    service._now = lambda: NOW + timedelta(hours=13)

    result = service.read("BTC", 7)

    assert result["mentions"]["latest"] == 12
    assert result["mentions"]["status"] == "fresh"
    assert result["mood"]["status"] == "stale"
    assert result["mood"]["latest"] == 70
    assert "no requests left" in result["mood"]["error"]
    assert service.read("BTC", 7)["mood"] == result["mood"]
    assert len(feed.requests) == 4


def test_a_redirect_is_not_followed():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(302, headers={"location": "https://evil.test/"})
    )
    service = AssetFeedAttention(KEY, transport=transport)

    assert service.read("BTC", 7)["status"] == "unavailable"


@pytest.mark.parametrize(("asset", "days"), [("BTC", 45), ("/USDT", 7), ("BTC", 0)])
def test_bad_arguments_are_rejected(asset, days):
    with pytest.raises(ValueError, match="180 or 365"):
        reader(Feed()).read(asset, days)


def test_settings_apply_to_the_running_reporter_without_exposing_the_key(manual_client, monkeypatch):
    client = manual_client
    services = client.app.state.services
    feed = Feed()
    monkeypatch.setattr(services.research.attention, "transport", feed.transport())
    monkeypatch.setattr(services.research.attention, "_now", lambda: NOW)
    path = "/api/v1/settings/news/assetfeed"
    tool = services.agents.agents["reporter"].tools["crowd_attention"]
    assert "AssetFeed" in tool.description and "trading signal" in tool.description
    with pytest.raises(ValueError):
        tool.validate_args({"days": 45})

    live = {"mode": "live", "sources": ["coindesk"]}
    assert client.post("/api/v1/settings/news", json=live).status_code == 200
    assert tool.func()["status"] == "not_configured"
    assert client.post(path, json={"enabled": True}).status_code == 400

    saved = client.post(path, json={"enabled": True, "api_key": KEY})
    assert saved.json() == {"enabled": True, "key_source": "vault"}
    assert saved.headers["cache-control"] == "no-store"
    assert KEY not in client.get(path).text
    invalid_key = f"{KEY}\nextra"
    invalid = client.post(path, json={"enabled": True, "api_key": invalid_key})
    assert invalid.status_code == 422 and KEY not in invalid.text
    with services.store.db() as db:
        record = db.execute("SELECT value FROM workspace_settings WHERE key='data:assetfeed'").fetchone()
    assert KEY.encode() not in record[0]
    assert feed.requests == []

    assert client.post(f"{path}/check").json()["ok"]
    assert len(feed.requests) == 1
    assert feed.requests[0].url.params["kind"] == "mentions"
    with request_context({"page": {"news_asset": "ETH", "symbol": "BTC/USDT", "news_mode": "live"}}):
        assert tool.func()["asset"] == "ETH"
        assert tool.func(asset="WBTC")["asset"] == "WBTC"
        assert feed.requests[1].url.params["identifier"] == "ETH"

    client.post(path, json={"enabled": True, "api_key": "replacement-key"})
    with request_context({"page": {"news_asset": "ETH"}}):
        assert tool.func()["status"] == "fresh"
    assert feed.requests[-1].headers["authorization"] == "Bearer replacement-key"

    removed = client.delete(f"{path}/key")
    assert removed.json() == {"enabled": False, "key_source": None}
    assert tool.func()["status"] == "not_configured"
    assert len(feed.requests) == 7


def test_demo_is_offline_with_an_environment_key_and_removal_disables_fallback(tmp_path, monkeypatch):
    configured = Settings(data_dir=tmp_path, assetfeed_api_key=KEY, _env_file=None)
    with TestClient(create_app(configured)) as client:
        services = client.app.state.services
        feed = Feed()
        monkeypatch.setattr(services.research.attention, "transport", feed.transport())
        path = "/api/v1/settings/news/assetfeed"
        tool = services.agents.agents["reporter"].tools["crowd_attention"]

        assert client.get(path).json() == {"enabled": True, "key_source": "environment"}
        assert not client.post(f"{path}/check").json()["ok"]
        assert tool.func()["status"] == "unavailable"

        client.post("/api/v1/settings/news", json={"mode": "live", "sources": ["coindesk"]})
        with request_context({"page": {"news_mode": "demo"}}):
            assert tool.func()["status"] == "unavailable"
        client.post(path, json={"enabled": True, "api_key": "saved-key"})
        assert client.delete(f"{path}/key").json() == {"enabled": False, "key_source": "environment"}
        assert tool.func()["status"] == "not_configured"
        assert feed.requests == []
