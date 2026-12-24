"""Read attributed AssetFeed mentions and sentiment with independent freshness for each series."""

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from threading import Lock

import httpx

from sibyl.news.providers import read_public

API_URL = "https://api.assetfeed.com/api/v2/get_chart_data"
SOURCE_URL = (
    "https://assetfeed.com?utm_source=github&utm_medium=pr&utm_campaign=integrations&utm_content=sibyl"
)
WINDOWS = (3, 7, 14, 30, 90, 180, 365)  # the ranges the API has; how far a key reaches depends on it
DEFAULT_DAYS = 7
# The series are daily, so the answers are kept for hours.
CACHE_TTL = timedelta(hours=12)
FAILURE_TTL = timedelta(hours=1)
MAX_OBSERVATION_AGE = timedelta(days=2)
MAX_CACHE_ENTRIES = 128
MAX_MENTION_COUNT = 2**53 - 1
SPIKE_RATIO = 2.0
MIN_BASELINE_FOR_SPIKE = 5
COMPACT_QUOTES = ("FDUSD", "USDT", "USDC", "BUSD", "TUSD", "DAI", "USD", "EUR", "GBP", "JPY")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TICKER = re.compile(r"[A-Z0-9][A-Z0-9._-]{0,19}")


def coin_from_symbol(symbol: str) -> str | None:
    """Read a ticker or market pair; use a slash for pairs quoted in BTC, ETH or BNB."""
    text = symbol.strip().upper()
    if "/" in text:
        text = text.split("/", 1)[0].strip()
    elif text not in COMPACT_QUOTES:
        for quote in COMPACT_QUOTES:
            if len(text) > len(quote) and text.endswith(quote):
                text = text[: -len(quote)]
                break
    return text if TICKER.fullmatch(text) else None


def mood_label(value: float | None) -> str:
    """Classify an index on AssetFeed's 0–100 scale; a blank value has no mood."""
    if value is None:
        return "not enough posts"
    return "bullish" if value > 60 else "bearish" if value < 40 else "neutral"


def _window_start(today: date, days: int) -> date:
    """First date a window of `days` can hold; delayed data starts and ends up to two days earlier."""
    return today - timedelta(days=days - 1) - MAX_OBSERVATION_AGE


def _series(payload: object, kind: str, days: int, today: date) -> list[dict]:
    """Validate the provider response for exactly the requested daily window."""
    data = payload.get("data") if isinstance(payload, dict) else None
    rows = data.get("series") if isinstance(data, dict) else None
    if (
        not isinstance(payload, dict)
        or payload.get("success") is not True
        or not isinstance(rows, list)
        or len(rows) > days
    ):
        raise ValueError("AssetFeed answered in an unexpected shape.")

    start = _window_start(today, days)
    series = {}
    for row in rows:
        if not isinstance(row, dict) or "value" not in row:
            raise ValueError("AssetFeed returned an invalid observation.")
        day_text = row.get("date")
        if not isinstance(day_text, str) or not DATE.fullmatch(day_text):
            raise ValueError("AssetFeed returned an invalid observation date.")
        day = date.fromisoformat(day_text)
        value = row["value"]
        if day in series or not start <= day <= today:
            raise ValueError("AssetFeed returned a repeated or out-of-window observation.")
        if value is not None and (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or value < 0
            or (value > 100 if kind == "index" else value > MAX_MENTION_COUNT or value % 1 != 0)
        ):
            raise ValueError("AssetFeed returned an invalid observation.")
        series[day] = value
    return [{"date": day.isoformat(), "value": series[day]} for day in sorted(series)]


def summarize_mentions(series: list[dict]) -> dict:
    """Compare the latest observed day with the average of earlier observed days."""
    values = [row["value"] for row in series if row["value"] is not None]
    if not values:
        return {"latest": None, "baseline": None, "ratio": None, "spike": False}
    latest, earlier = values[-1], values[:-1]
    if not earlier:
        return {"latest": latest, "baseline": None, "ratio": None, "spike": False}
    baseline = sum(value / len(earlier) for value in earlier)
    ratio = latest / baseline if baseline > 0 else None
    return {
        "latest": latest,
        "baseline": round(baseline, 2),
        "ratio": None if ratio is None else round(ratio, 2),
        "spike": ratio is not None and baseline >= MIN_BASELINE_FOR_SPIKE and ratio >= SPIKE_RATIO,
    }


@dataclass(frozen=True)
class SeriesRead:
    """One series' last successful observations and latest attempt."""

    checked_at: datetime
    fetched_at: datetime | None = None
    rows: tuple[dict, ...] = ()
    error: str | None = None

    def evidence(self, now: datetime, days: int) -> dict:
        """Describe coverage still inside the current window, including its latest date."""
        start = _window_start(now.date(), days).isoformat()
        rows = [dict(row) for row in self.rows if start <= row["date"] <= now.date().isoformat()]
        latest = next((row for row in reversed(rows) if row["value"] is not None), None)
        status = "unavailable"
        if latest is not None:
            stale = (
                self.error is not None
                or now - self.checked_at >= CACHE_TTL
                or now.date() - date.fromisoformat(latest["date"]) > MAX_OBSERVATION_AGE
            )
            status = "stale" if stale else "fresh"
        return {
            "status": status,
            "series": rows,
            "latest": latest["value"] if latest else None,
            "latest_date": latest["date"] if latest else None,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
            "error": self.error,
        }


class AssetFeedAttention:
    """Read public social metrics using a server-only credential resolved for each read."""

    def __init__(
        self,
        api_key: str | Callable[[], str] = "",
        transport: httpx.BaseTransport | None = None,
        days: int = DEFAULT_DAYS,
    ):
        self._api_key = api_key
        # The API takes fixed ranges only, so round the setting up to the next one.
        self.days = next((window for window in WINDOWS if window >= days), WINDOWS[-1])
        self.transport = transport
        self._lock = Lock()
        self._cache: dict[tuple[bytes, str, int, str], SeriesRead] = {}

    def _key(self) -> str:
        return (self._api_key() if callable(self._api_key) else self._api_key).strip()

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    def _fetch(self, key: str, coin: str, kind: str, days: int, today: date) -> list[dict]:
        body = read_public(
            API_URL,
            params={"class": "crypto", "identifier": coin, "kind": kind, "days": days},
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            transport=self.transport,
        )
        return _series(json.loads(body), kind, days, today)

    @staticmethod
    def _failure(exc: Exception, days: int) -> str:
        """Say what happened and what to do. The headers tell apart the refusals that share a status."""
        if isinstance(exc, httpx.HTTPStatusError):
            status, headers = exc.response.status_code, exc.response.headers
            if status == 401:
                return (
                    "AssetFeed: the API key was not accepted, check it in Settings → News → Crowd attention."
                )
            if status == 403 and "x-quota-limit" in headers:
                return f"AssetFeed: this key does not include {days} days, use 7 or fewer."
            if status == 403:
                return "AssetFeed: this account cannot use the API right now, check it on assetfeed.com."
            if status == 429 and "retry-after" in headers:
                return "AssetFeed: too many requests just now, try again in a little while."
            if status in (402, 429):
                return (
                    "AssetFeed: this key has no requests left for now, try again later or save another key."
                )
            if status in (404, 422):
                return "AssetFeed: no data for this coin, or the request was rejected. Check the ticker."
        return "AssetFeed: could not get a valid answer, try again later."

    def check(self) -> dict:
        """Test the saved connection with one real request for Bitcoin mention counts."""
        key = self._key()
        if not key:
            return {"ok": False, "message": "Save a key and enable crowd attention before checking."}
        try:
            self._fetch(key, "BTC", "mentions", self.days, self._now().date())
        except (httpx.HTTPError, ValueError, OverflowError, OSError) as exc:
            return {"ok": False, "message": self._failure(exc, self.days)}
        return {"ok": True, "message": "AssetFeed accepted the request for Bitcoin mentions."}

    def _read_series(
        self, key: str, coin: str, days: int, kind: str, now: datetime, refresh: bool
    ) -> SeriesRead:
        identity = (sha256(key.encode()).digest(), coin, days, kind)
        with self._lock:
            cached = self._cache.get(identity)
        if not refresh or (cached and now - cached.checked_at < (FAILURE_TTL if cached.error else CACHE_TTL)):
            return cached or SeriesRead(now)

        try:
            rows = self._fetch(key, coin, kind, days, now.date())
            result = SeriesRead(now, now, tuple(rows))
        except (httpx.HTTPError, ValueError, OverflowError, OSError) as exc:
            result = SeriesRead(
                now,
                cached.fetched_at if cached else None,
                cached.rows if cached else (),
                self._failure(exc, days),
            )
        with self._lock:
            current = self._cache.get(identity)
            if current and current.checked_at > now:
                return current
            self._cache.pop(identity, None)
            if len(self._cache) >= MAX_CACHE_ENTRIES:
                self._cache.pop(next(iter(self._cache)))
            self._cache[identity] = result
        return result

    def read(self, asset: str, days: int | None = None, *, refresh: bool = True) -> dict:
        """Read and label mentions and mood for one coin; without `days`, over the configured range."""
        days = self.days if days is None else days
        coin = coin_from_symbol(asset)
        base = {"source": "AssetFeed", "url": SOURCE_URL, "asset": coin, "days": days}
        key = self._key()
        if not key:
            return {
                **base,
                "status": "not_configured",
                "note": "Enable AssetFeed in Settings → News → Crowd attention.",
                "settings_url": "/settings?tab=news",
            }
        if coin is None or days not in WINDOWS:
            raise ValueError("Choose a coin such as BTC and 3, 7, 14, 30, 90, 180 or 365 days.")

        now = self._now()
        mentions = self._read_series(key, coin, days, "mentions", now, refresh).evidence(now, days)
        mood = self._read_series(key, coin, days, "index", now, refresh).evidence(now, days)
        statuses = {mentions["status"], mood["status"]}
        if "stale" in statuses:
            status = "stale"
        elif "fresh" in statuses:
            status = "partial" if mentions["error"] or mood["error"] else "fresh"
        else:
            status = "unavailable"
        return {
            **base,
            "status": status,
            "fetched_at": mentions["fetched_at"] or mood["fetched_at"],
            "error": mentions["error"] or mood["error"],
            "mentions": {
                "unit": "mentions per day",
                **mentions,
                **summarize_mentions(mentions["series"]),
            },
            "mood": {
                "unit": "index points (0 very bearish, 100 very bullish)",
                **mood,
                "label": (
                    mood_label(mood["latest"])
                    if mood["latest"] is not None or (mood["fetched_at"] and not mood["error"])
                    else "unavailable"
                ),
            },
            "note": (
                "Daily counts and a text-based sentiment index of posts about the coin. They describe attention and "
                "tone, not price direction or a trading signal."
            ),
        }
