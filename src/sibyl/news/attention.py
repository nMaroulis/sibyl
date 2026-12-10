"""Optional AssetFeed crowd attention: mentions per day and a sentiment index, read-only and attributed."""

import json
import re
import threading
from datetime import UTC, datetime
from typing import Literal

import httpx

from sibyl.news.providers import read_public

API_URL = "https://api.assetfeed.com/api/v2/get_chart_data"
SOURCE_URL = "https://assetfeed.com"
WINDOWS = (7, 30, 90)
CACHE_SECONDS = 15 * 60  # AssetFeed refreshes its counts every 15 minutes
SPIKE_RATIO = 2.0
MIN_BASELINE_FOR_SPIKE = 5
QUOTES = sorted(
    {"USDT", "USDC", "USD", "BUSD", "FDUSD", "TUSD", "DAI", "EUR", "GBP", "JPY", "BTC", "ETH", "BNB"},
    key=len,
    reverse=True,
)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
Status = Literal["fresh", "stale", "unavailable", "not_configured"]


def coin_from_symbol(symbol: str) -> str | None:
    """Read ``BTC/USDT``, ``BTC/USDT:USDT`` or ``BTCUSDT`` as the coin ``BTC``; a bare coin stays itself."""
    text = (symbol or "").strip().upper()
    if not text:
        return None
    if "/" in text:
        return text.split("/")[0].strip() or None
    for quote in QUOTES:
        if len(text) > len(quote) and text.endswith(quote):
            return text[: -len(quote)]
    return text


def mood_label(value: float | None) -> str:
    """The index runs from 0 (very bearish) to 100 (very bullish); 40 to 60 is neutral."""
    if value is None:
        return "not enough posts"
    return "bullish" if value > 60 else "bearish" if value < 40 else "neutral"


def _series(payload: object, kind: str) -> list[dict]:
    """Validate one ``get_chart_data`` answer; a malformed answer is an error, never a guess."""
    data = payload.get("data") if isinstance(payload, dict) else None
    rows = data.get("series") if isinstance(data, dict) else None
    if (
        not isinstance(payload, dict)
        or payload.get("success") is not True
        or not isinstance(rows, list)
        or len(rows) > max(WINDOWS)
    ):
        raise ValueError("AssetFeed answered in an unexpected shape.")
    series = []
    for row in rows:
        value = row.get("value") if isinstance(row, dict) else None
        date = row.get("date") if isinstance(row, dict) else None
        if not isinstance(date, str) or not DATE.match(date) or isinstance(value, bool):
            raise ValueError("AssetFeed returned an invalid observation.")
        if value is not None and (not isinstance(value, int | float) or value != value or value < 0):
            raise ValueError("AssetFeed returned an invalid observation.")
        if kind == "index" and value is not None and value > 100:
            raise ValueError("AssetFeed returned an invalid observation.")
        series.append({"date": date, "value": value})
    if len({row["date"] for row in series}) != len(series):
        raise ValueError("AssetFeed repeated a date.")
    return sorted(series, key=lambda row: row["date"])


def summarize_mentions(series: list[dict]) -> dict:
    """Latest day against the average of the days before it; a spike needs a real baseline."""
    values = [row["value"] for row in series if row["value"] is not None]
    if not values:
        return {"latest": None, "baseline": None, "ratio": None, "spike": False}
    latest, earlier = values[-1], values[:-1]
    if not earlier:
        return {"latest": latest, "baseline": None, "ratio": None, "spike": False}
    baseline = sum(earlier) / len(earlier)
    ratio = latest / baseline if baseline > 0 else None
    spike = ratio is not None and baseline >= MIN_BASELINE_FOR_SPIKE and ratio >= SPIKE_RATIO
    return {
        "latest": latest,
        "baseline": round(baseline, 2),
        "ratio": None if ratio is None else round(ratio, 2),
        "spike": spike,
    }


class AssetFeedAttention:
    """Read mentions and the sentiment index of one coin with the user's own AssetFeed key.

    The key is server-only and never appears in a result. Reads are cached for 15 minutes and a
    failed refresh keeps the last good data marked stale; missing data is reported, never invented.
    """

    def __init__(self, api_key: str = "", transport: httpx.BaseTransport | None = None):
        self._key = api_key.strip()
        self.transport = transport
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, int], dict] = {}

    @property
    def configured(self) -> bool:
        return bool(self._key)

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    def _fetch(self, coin: str, kind: str, days: int) -> list[dict]:
        body = read_public(
            API_URL,
            params={"class": "crypto", "identifier": coin, "kind": kind, "days": days},
            headers={"Authorization": f"Bearer {self._key}", "Accept": "application/json"},
            transport=self.transport,
        )
        return _series(json.loads(body), kind)

    @staticmethod
    def _failure(exc: Exception, coin: str) -> str:
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            if status == 401:
                return "AssetFeed did not accept the API key."
            if status in {402, 429}:
                return "The AssetFeed usage limit is reached."
            if status in {404, 422}:
                return f"AssetFeed has no mention data for {coin}."
        return "AssetFeed could not provide a valid update."

    def read(self, asset: str, days: int = 30, *, refresh: bool = True) -> dict:
        """Read mentions per day and the sentiment index, with attribution and a fresh/stale status."""
        coin = coin_from_symbol(asset)
        base = {"source": "AssetFeed", "url": SOURCE_URL, "asset": coin, "days": days}
        if not self.configured:
            return {
                **base,
                "status": "not_configured",
                "note": "Set SIBYL_ASSETFEED_API_KEY to your AssetFeed key to enable this source.",
            }
        if coin is None or days not in WINDOWS:
            raise ValueError("Choose a coin such as BTC and 7, 30 or 90 days.")

        now = self._now()
        key = (coin, days)
        with self._lock:
            cached = self._cache.get(key)
        age = (now - datetime.fromisoformat(cached["fetched_at"])).total_seconds() if cached else None

        if refresh and (cached is None or age >= CACHE_SECONDS):
            try:
                mentions = self._fetch(coin, "mentions", days)
                try:
                    index = self._fetch(coin, "index", days)
                except (httpx.HTTPError, ValueError):
                    index = []  # a coin may have mentions but no index; never fail the whole read for it
                cached = {"fetched_at": now.isoformat(), "mentions": mentions, "index": index, "error": None}
            except (httpx.HTTPError, ValueError, TypeError, OSError) as exc:
                cached = {**(cached or {}), "error": self._failure(exc, coin)}
            if "mentions" in cached:
                with self._lock:
                    self._cache[key] = cached

        if not cached or "mentions" not in cached:
            return {**base, "status": "unavailable", "error": cached["error"] if cached else None}

        index_points = [row for row in cached["index"] if row["value"] is not None]
        latest_index = index_points[-1] if index_points else None
        stale = cached["error"] is not None or (age is not None and age >= CACHE_SECONDS and not refresh)
        return {
            **base,
            "status": "stale" if stale else "fresh",
            "fetched_at": cached["fetched_at"],
            "error": cached["error"],
            "mentions": {
                "unit": "mentions per day",
                "series": cached["mentions"],
                **summarize_mentions(cached["mentions"]),
            },
            "mood": {
                "unit": "index points (0 very bearish, 100 very bullish)",
                "series": cached["index"],
                "latest": None if latest_index is None else latest_index["value"],
                "latest_date": None if latest_index is None else latest_index["date"],
                "label": mood_label(None if latest_index is None else latest_index["value"]),
            },
            "note": (
                "Daily counts and a text-based sentiment index of posts about the coin. They describe attention and "
                "tone, not price direction or a trading signal."
            ),
        }
