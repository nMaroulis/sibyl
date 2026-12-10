"""Thin HTTP routes: validate input, call a service, return JSON contracts."""

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from protolink import ContextLimitError, RunAdmissionError

from sibyl import __version__
from sibyl.agents.utils.conversations import SibylRequest
from sibyl.agents.utils.model_selection import AgentId, AgentModelRequest
from sibyl.agents.utils.network import ModelRequired
from sibyl.agents.utils.providers import ProviderId
from sibyl.agents.utils.reporting import run_details
from sibyl.agents.utils.requests import CancelSibylRequest
from sibyl.agents.utils.streaming import retained_run, stream_reply
from sibyl.api.app import Services
from sibyl.credentials.connections import ConnectionCredentials, ReplaceCredentials
from sibyl.exchanges.registry import provider_catalog
from sibyl.market_data.backfills import (
    CandleRange,
    DatasetBacktest,
    DatasetCreate,
    ImportAction,
    RetentionRequest,
)
from sibyl.market_data.research import RangeBacktest, current_backtest, range_backtest, saved_backtest
from sibyl.models import (
    AccountActivation,
    AgentRequest,
    BacktestRequest,
    CancelOrderConfirm,
    Connection,
    ConnectionCreate,
    ExchangeOrderConfirm,
    ExchangeOrderRequest,
    OrderRequest,
    OrderTracking,
    PaperStrategyRequest,
    Timeframe,
)
from sibyl.research_library.semantic.contracts import SemanticNotReady
from sibyl.services.accounts.sync import AccountSyncRequest
from sibyl.services.alerts.service import PriceAlertAction, PriceAlertCreate, PriceAlertUpdate, alert_example
from sibyl.services.funding.sync import FundingSyncRequest
from sibyl.services.markets.analytics import analyze, correlation, forecast
from sibyl.services.markets.service import TIMEFRAMES
from sibyl.services.markets.watchlists import WatchlistItem, WatchlistOrder
from sibyl.services.portfolio.performance import OpeningInventory
from sibyl.services.trading.discovery import OrderDiscoveryRequest
from sibyl.services.trading.examples import order_examples
from sibyl.services.trading.reporting import trading_report
from sibyl.services.transfers.reconciliation import TransferConfirm, TransferPair
from sibyl.services.workspace.data_settings import (
    AssetFeedSettingsRequest,
    MarketSettingsRequest,
    NewsSettingsRequest,
)
from sibyl.services.workspace.llm_settings import ModelChoice, ModelSettingsRequest
from sibyl.services.workspace.model_checks import check_model
from sibyl.services.workspace.roadmap import implementation_status
from sibyl.strategies import CATALOG
from sibyl.strategies.guidance import PARAMETER_HELP

router = APIRouter()


def services(request: Request) -> Services:
    """Resolve application-scoped services without module-level singleton state."""
    return request.app.state.services


S = Annotated[Services, Depends(services)]
Symbol = Annotated[str, Query(pattern=r"^[A-Z0-9]{1,12}/[A-Z0-9]{1,12}$")]
MarketSource = Annotated[str, Query(max_length=120, pattern=r"^[a-z0-9:-]+$")]


@router.get("/system", tags=["System"])
def system(s: S):
    """Expose safe configuration, including the distinction between data and execution modes."""
    model = s.agents.models.resolve()
    return {
        "version": __version__,
        "mode": s.settings.mode,
        "market_exchange": s.settings.market_exchange,
        "market_source": s.data_settings.public_market()["active"],
        "execution": "paper",
        "llm_provider": model["provider"],
        "llm_model": model["model"],
        "agent_engine": "ProtoLink",
        "agents": len(s.agents.network.cards),
        "agent_runtime": s.agents.network.group.snapshot().to_dict(),
        "manual_spot_trading": s.trading.manual_settings(),
        "exchange_strategy_execution": s.trading.strategy_settings(),
        "allow_live_trading": s.settings.allow_live_trading,
        "allow_strategy_execution": s.settings.allow_strategy_execution,
        "accounts": s.accounts.public(),
    }


@router.get("/settings/llm", tags=["Settings"])
def model_settings(s: S, response: Response):
    """List added models and the masked previews of saved provider credentials."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.models.public()


@router.post("/settings/llm", tags=["Settings"])
def save_model_settings(body: ModelSettingsRequest, s: S, response: Response):
    """Encrypt a provider key and activate its model for subsequent requests."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.models.save(body)


@router.post("/settings/llm/models", tags=["Settings"])
def add_model(body: ModelSettingsRequest, s: S, response: Response):
    """Add a model without changing the workspace default or an existing connection."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.models.save(body, add_only=True)


@router.post("/settings/llm/default", tags=["Settings"])
def select_model_default(body: ModelChoice, s: S, response: Response):
    """Set the workspace default to an added model or tool mode."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.models.select_default(body)


@router.post("/settings/llm/check", tags=["Settings"])
async def check_saved_model(body: ModelChoice, s: S, response: Response):
    """Explicitly check one added model without sending conversation or tool data."""
    response.headers["Cache-Control"] = "no-store"
    return await check_model(s.agents.models, body)


@router.post("/settings/llm/agents/{agent}", tags=["Settings"])
def assign_agent_model(agent: AgentId, body: AgentModelRequest, s: S, response: Response):
    """Set or clear one model override; reuse its provider's encrypted endpoint/key."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.models.assign(agent, body)


@router.delete("/settings/llm/{provider}/key", tags=["Settings"])
def remove_model_key(provider: ProviderId, s: S, response: Response):
    """Remove a saved provider key; environment credentials remain separately configured."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.models.remove_key(provider)


@router.get("/accounts", tags=["Accountant"])
def active_accounts(s: S, response: Response):
    """Read active selection and combined/exchange/account viewing options without provider calls."""
    response.headers["Cache-Control"] = "no-store"
    return s.accounts.public()


@router.post("/accounts/demo", tags=["Accountant"])
def enable_demo(s: S):
    """Explicitly connect and activate the isolated virtual preview, without resetting its ledger."""
    s.store.add_connection(ConnectionCreate(exchange="demo", label="Demo preview"))
    return s.accounts.public()


@router.post("/connections/{connection_id}/activation", tags=["Accountant"])
def activate_account(connection_id: str, body: AccountActivation, s: S):
    """Change inclusion in account views; activating an exchange automatically disables Demo."""
    before = set(s.accounts.public()["active_ids"])
    s.store.activate_account(connection_id, body.active)
    result = s.accounts.public()
    for identity in before - set(result["active_ids"]):
        s.account_sync.pause(identity)
        s.funding_sync.pause(identity)
    return result


@router.get("/portfolio", tags=["Accountant"], include_in_schema=False)
@router.get("/account", tags=["Accountant"])
def portfolio(s: S, scope: str = Query("all", max_length=120, pattern=r"^[a-z0-9:-]+$")):
    """Aggregate priced spot balances and disclose incomplete valuation."""
    return s.portfolio.overview(scope)


@router.get("/settings/news", tags=["Settings"])
def news_settings(s: S, response: Response):
    """List available news collectors and saved selections without returning provider keys."""
    response.headers["Cache-Control"] = "no-store"
    return s.data_settings.public_news()


@router.post("/settings/news", tags=["Settings"])
def save_news_settings(body: NewsSettingsRequest, s: S, response: Response):
    """Save publisher choices, a collector method and an encrypted optional NewsAPI key."""
    response.headers["Cache-Control"] = "no-store"
    return s.data_settings.save_news(body)


@router.get("/settings/news/assetfeed", tags=["Settings"])
def assetfeed_settings(s: S, response: Response):
    """Report safe AssetFeed configuration without calling the provider."""
    response.headers["Cache-Control"] = "no-store"
    return s.data_settings.public_assetfeed()


@router.post("/settings/news/assetfeed", tags=["Settings"])
def save_assetfeed_settings(body: AssetFeedSettingsRequest, s: S, response: Response):
    """Set the crowd-attention preference and optionally encrypt a new key."""
    response.headers["Cache-Control"] = "no-store"
    return s.data_settings.save_assetfeed(body)


@router.delete("/settings/news/assetfeed/key", tags=["Settings"])
def remove_assetfeed_key(s: S, response: Response):
    """Clear the encrypted key and disable the connection."""
    response.headers["Cache-Control"] = "no-store"
    return s.data_settings.remove_assetfeed_key()


@router.post("/settings/news/assetfeed/check", tags=["Settings"])
def check_assetfeed(s: S, response: Response):
    """Test access explicitly, keeping Demo News offline."""
    response.headers["Cache-Control"] = "no-store"
    if s.research.news_service.default_mode == "demo":
        return {"ok": False, "message": "Switch News to public sources before checking the connection."}
    return s.research.attention.check()


@router.get("/settings/market", tags=["Settings"])
def market_settings(s: S, response: Response):
    """Discover feeds and key presence without exposing encrypted credentials."""
    response.headers["Cache-Control"] = "no-store"
    return s.data_settings.public_market()


@router.post("/settings/market", tags=["Settings"])
def save_market_settings(body: MarketSettingsRequest, s: S, response: Response):
    """Activate a reference feed for subsequent reads, independently of account mode."""
    response.headers["Cache-Control"] = "no-store"
    result = s.data_settings.save_market(body)
    if body.api_key is not None:
        s.market.forget_source(body.source)
    return result


@router.get("/providers/health", tags=["Settings"])
def provider_health(s: S, response: Response, source: MarketSource | None = None):
    """Inspect observed source health and local queues; never probe a provider."""
    response.headers["Cache-Control"] = "no-store"
    return s.market.provider_health(source)


@router.get("/providers/health/history", tags=["Settings"])
def provider_health_history(
    s: S, response: Response, source: MarketSource, window: Literal["24h", "7d"] = "24h"
):
    """Read retained hourly transport outcomes; gaps do not establish provider downtime."""
    response.headers["Cache-Control"] = "no-store"
    return s.market.provider_health_history(source, 24 if window == "24h" else 168)


@router.delete("/settings/market/{provider}/key", tags=["Settings"])
def remove_market_key(provider: str, s: S, response: Response):
    """Delete a provider credential; select another default before removing a required key."""
    response.headers["Cache-Control"] = "no-store"
    result = s.data_settings.remove_market_key(provider)
    s.market.forget_source(provider)
    return result


@router.get("/markets", tags=["Analyst"])
def markets(s: S, source: MarketSource | None = None):
    """Read a sourced watchlist; a page override never changes workspace preferences."""
    return s.watchlists.overview(source)


@router.get("/markets/watchlist", tags=["Analyst"])
def market_watchlist(s: S, response: Response, source: MarketSource | None = None):
    """Read the selected feed's persisted symbols and order, without fetching quotes."""
    response.headers["Cache-Control"] = "no-store"
    return s.watchlists.config(source)


@router.post("/markets/watchlist/items", tags=["Analyst"])
def add_watchlist_item(body: WatchlistItem, s: S, source: MarketSource | None = None):
    """Append an exact provider pair idempotently; credentials never enter the list."""
    return s.watchlists.add(body.symbol, source)


@router.delete("/markets/watchlist/items", tags=["Analyst"])
def remove_watchlist_item(s: S, symbol: Symbol, source: MarketSource | None = None):
    """Remove a saved pair without requiring a successful provider quote."""
    return s.watchlists.remove(symbol, source)


@router.post("/markets/watchlist/order", tags=["Analyst"])
def reorder_watchlist(body: WatchlistOrder, s: S, source: MarketSource | None = None):
    """Save a permutation of the latest list, rejecting edits that would discard members."""
    return s.watchlists.reorder(body.symbols, source)


@router.get("/markets/analysis", tags=["Analyst"])
def analysis(
    s: S,
    symbol: Symbol = "BTC/USDT",
    limit: int = Query(180, ge=60, le=720),
    timeframe: Timeframe = "1d",
    source: MarketSource | None = None,
):
    """Calculate indicators for an exact provider pair using closed candle intervals."""
    with s.market.snapshot(source):
        s.market.client().market(symbol)
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            **s.market.metadata(),
            **analyze(s.market.candles(symbol, limit, timeframe), 365 * 86400 / TIMEFRAMES[timeframe]),
        }


@router.get("/markets/correlation", tags=["Analyst"])
def correlations(
    s: S,
    symbols: str = Query("BTC/USDT,ETH/USDT,SOL/USDT,LINK/USDT", max_length=350),
    timeframe: Timeframe = "1d",
    limit: int = Query(90, ge=30, le=720),
    method: Literal["pearson", "spearman", "distance"] = "pearson",
    transform: Literal["log_returns", "prices", "changes"] = "log_returns",
    robust: bool = False,
    source: MarketSource | None = None,
):
    """Compare up to eight exact provider pairs on aligned closed candles from one feed."""
    selected = list(dict.fromkeys(symbols.split(",")))
    if not 2 <= len(selected) <= 8:
        raise ValueError("Choose between two and eight markets.")
    import re

    if any(not re.fullmatch(r"[A-Z0-9]{1,12}/[A-Z0-9]{1,12}", symbol) for symbol in selected):
        raise ValueError("Use canonical symbols such as BTC/USDT.")
    with s.market.snapshot(source):
        for symbol in selected:
            s.market.client().market(symbol)
        histories = {symbol: s.market.candles(symbol, limit, timeframe) for symbol in selected}
        return {
            **s.market.metadata(),
            "timeframe": timeframe,
            **correlation(histories, method, transform, seconds=TIMEFRAMES[timeframe], robust=robust),
        }


@router.get("/markets/symbols", tags=["Analyst"])
def market_symbols(s: S, source: MarketSource | None = None):
    """Discover exact spot pairs, supported timeframes and provider candle limits."""
    with s.market.snapshot(source):
        return s.market.symbols()


@router.get("/markets/orderbook", tags=["Broker"])
def orderbook(
    s: S, symbol: Symbol = "BTC/USDT", depth: int = Query(10, ge=5, le=50), source: MarketSource | None = None
):
    """Read an exact public order-book snapshot without submitting orders."""
    with s.market.snapshot(source):
        s.market.client().market(symbol)
        return s.market.orderbook(symbol, depth)


@router.get("/portfolio/accounts", tags=["Accountant"], include_in_schema=False)
@router.get("/account/accounts", tags=["Accountant"])
def account_details(s: S, scope: str = Query("all", max_length=120, pattern=r"^[a-z0-9:-]+$")):
    """Read separate account balances and available quote-conversion rates."""
    return s.portfolio.accounts(scope)


@router.get("/reports/trading", tags=["Broker"])
def trade_report(s: S):
    """Inspect local execution records and matched-lot paper P&L."""
    return trading_report(s.store, s.trading)


@router.get("/exchanges", tags=["Technician"])
def exchange_providers():
    """Discover configured exchanges, credential fields and installed SDK capabilities."""
    return provider_catalog()


def account_connection(s: Services, connection_id: str) -> Connection:
    """Resolve public account metadata without exposing vault contents."""
    connection = next((item for item in s.store.connections() if item.id == connection_id), None)
    if connection is None:
        raise HTTPException(404, "Connection not found.")
    return connection


@router.get("/connections/{connection_id}/balances", tags=["Technician"])
def connection_balances(connection_id: str, s: S):
    """Read one saved real or demo account, explicitly identifying its source."""
    connection = account_connection(s, connection_id)
    return {
        "source": connection.exchange,
        "sandbox": connection.sandbox,
        "items": s.market.account_balances(connection),
    }


@router.get("/connections/{connection_id}/open-orders", tags=["Broker"])
def connection_open_orders(connection_id: str, s: S, symbol: Symbol = "BTC/USDT"):
    """Read one market's open orders; this route never submits or cancels orders."""
    connection = account_connection(s, connection_id)
    with s.market.adapter(connection) as client:
        items = client.fetch_open_orders(symbol)
    return {"source": connection.exchange, "sandbox": connection.sandbox, "symbol": symbol, "items": items}


@router.get("/connections/{connection_id}/trades", tags=["Broker"])
def connection_trades(
    connection_id: str,
    s: S,
    symbol: Symbol = "BTC/USDT",
    since: int | None = Query(None, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    """Read a bounded page of exchange fills; since is UTC Unix milliseconds."""
    connection = account_connection(s, connection_id)
    with s.market.adapter(connection) as client:
        items = client.fetch_my_trades(symbol, since=since, limit=limit)
    return {
        "source": connection.exchange,
        "sandbox": connection.sandbox,
        "symbol": symbol,
        "items": items,
        "limit": limit,
        "since": since,
        "complete_history": False,
    }


@router.get("/account-sync", tags=["Accountant"])
def account_sync_status(s: S):
    """Read import support, saved progress and failures without contacting exchanges."""
    return s.account_sync.snapshot()


@router.post("/connections/{connection_id}/sync", status_code=202, tags=["Accountant"])
def sync_account(connection_id: str, body: AccountSyncRequest, s: S):
    """Queue selected-market fill imports; this never submits an exchange order."""
    connection = account_connection(s, connection_id)
    if not connection.active:
        raise ValueError("Activate this account in Settings before importing history.")
    return s.account_sync.enqueue(connection, body.symbols, body.mode)


@router.post("/connections/{connection_id}/sync/pause", tags=["Accountant"])
def pause_account_sync(connection_id: str, s: S, symbol: Symbol | None = None):
    """Pause selected or all account imports, keeping retained fills and checkpoints."""
    account_connection(s, connection_id)
    return s.account_sync.pause(connection_id, symbol)


@router.get("/connections/{connection_id}/markets", tags=["Accountant"])
def connection_markets(connection_id: str, s: S):
    """List exact spot markets for a saved account's venue and test environment."""
    connection = account_connection(s, connection_id)
    with s.market.adapter(connection) as client:
        symbols = sorted(client.load_markets())
    return {"source": connection.exchange, "sandbox": connection.sandbox, "symbols": symbols}


@router.get("/account-ledger/fills", tags=["Accountant"])
def account_fills(
    s: S,
    account_id: str = Query("", max_length=100),
    symbol: Symbol | None = None,
    side: Literal["", "buy", "sell"] = "",
    environment: Literal["", "demo", "test", "production"] = "",
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
):
    """Read retained normalized fills; native fee currencies are never summed together."""
    return s.account_sync.ledger.fills(account_id, symbol or "", side, environment, limit, offset)


@router.get("/account-ledger/performance", tags=["Accountant"])
def account_performance(
    s: S,
    response: Response,
    account_id: str = Query("", max_length=100),
    symbol: Symbol | None = None,
    environment: Literal["", "demo", "test", "production"] = "",
    mark: bool = False,
):
    """Compute market FIFO over all selected retained fills; current marks are opt-in."""
    response.headers["Cache-Control"] = "no-store"
    return s.performance.report(account_id, symbol or "", environment, mark)


@router.get("/funding-sync", tags=["Accountant"])
def funding_sync_status(s: S, response: Response):
    """Read funding support and range progress without private exchange reads."""
    response.headers["Cache-Control"] = "no-store"
    return s.funding_sync.snapshot()


@router.post("/connections/{connection_id}/funding-sync", status_code=202, tags=["Accountant"])
def sync_funding(connection_id: str, body: FundingSyncRequest, s: S, response: Response):
    """Queue read-only funding history in an explicit date range; no transfers are initiated."""
    response.headers["Cache-Control"] = "no-store"
    return s.funding_sync.enqueue(account_connection(s, connection_id), body)


@router.post("/connections/{connection_id}/funding-sync/pause", tags=["Accountant"])
def pause_funding(
    connection_id: str, s: S, stream: Literal["deposit", "withdrawal", "transfer"] | None = None
):
    """Pause future funding pages, retaining observations and the last successful checkpoint."""
    account_connection(s, connection_id)
    return s.funding_sync.pause(connection_id, stream)


@router.get("/account-ledger/funding", tags=["Accountant"])
def funding_events(
    s: S,
    response: Response,
    account_id: str = Query("", max_length=100),
    asset: str = Query("", max_length=20, pattern=r"^$|^[A-Z0-9][A-Z0-9.]{0,19}$"),
    kind: Literal["", "deposit", "withdrawal", "transfer"] = "",
    status: Literal["", "pending", "completed", "failed", "cancelled", "restricted", "unknown"] = "",
    environment: Literal["", "demo", "test", "production"] = "",
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
):
    """Read retained funding observations and completed native-asset totals."""
    response.headers["Cache-Control"] = "no-store"
    return s.funding_sync.ledger.events(account_id, asset, kind, status, environment, limit, offset)


@router.get("/account-ledger/funding/example", tags=["Accountant"])
def funding_example(s: S, response: Response):
    """Read an isolated funding example without changing wallet or ledger state."""
    response.headers["Cache-Control"] = "no-store"
    return s.funding_sync.example()


@router.get("/account-ledger/transfers", tags=["Accountant"])
def transfer_reviews(
    s: S,
    response: Response,
    account_id: str = Query("", max_length=100),
    asset: str = Query("", max_length=20, pattern=r"^$|^[A-Z0-9][A-Z0-9.]{0,19}$"),
    environment: Literal["", "demo", "test", "production"] = "",
    include_removed: bool = False,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
):
    """Read heuristic suggestions and user-confirmed classifications, without inferring cash-flow returns."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.report(account_id, asset, environment, include_removed, limit, offset)


@router.get("/account-ledger/transfers/example", tags=["Accountant"])
def transfer_example(s: S, response: Response):
    """Compute an isolated ambiguous-pair example without inserting funding observations or links."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.example()


@router.get("/account-ledger/transfers/events", tags=["Accountant"])
def transfer_records(
    s: S,
    response: Response,
    direction: Literal["in", "out"],
    account_id: str = Query("", max_length=100),
    asset: str = Query("", max_length=20, pattern=r"^$|^[A-Z0-9][A-Z0-9.]{0,19}$"),
    environment: Literal["", "demo", "test", "production"] = "",
    q: str = Query("", max_length=120),
    limit: int = Query(25, ge=1, le=50),
    offset: int = Query(0, ge=0, le=1_000_000),
):
    """Search retained records for a manual pair, including records outside the suggestion scan."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.events(direction, account_id, asset, environment, q, limit, offset)


@router.post("/account-ledger/transfers/example/preview", tags=["Accountant"])
def preview_example_transfer(body: TransferPair, s: S, response: Response):
    """Validate an allocation against isolated fixture records only; no persistence."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.example_preview(body)


@router.post("/account-ledger/transfers/preview", tags=["Accountant"])
def preview_transfer(body: TransferPair, s: S, response: Response):
    """Prepare exact source versions for a review; this endpoint persists nothing."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.preview(body)


@router.post("/account-ledger/transfers", tags=["Accountant"])
def confirm_transfer(body: TransferConfirm, s: S, response: Response):
    """Save an audited user assertion; source-version checks and unique membership prevent stale/double links."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.confirm(body)


@router.get("/account-ledger/transfers/{link_id}", tags=["Accountant"])
def transfer_detail(link_id: str, s: S, response: Response):
    """Read saved/current evidence and the latest fifty confirm/reconfirm/remove actions."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.detail(link_id)


@router.post("/account-ledger/transfers/{link_id}/review", tags=["Accountant"])
def review_transfer(link_id: str, body: TransferConfirm, s: S, response: Response):
    """Reconfirm changed source facts or restore a removed link after reviewing current observations."""
    response.headers["Cache-Control"] = "no-store"
    return s.transfers.confirm(body, link_id)


@router.delete("/account-ledger/transfers/{link_id}", status_code=204, tags=["Accountant"])
def remove_transfer(link_id: str, s: S):
    """Soft-remove a classification; retain the audit trail and release source records for another review."""
    s.transfers.remove(link_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/connections/{connection_id}/opening-inventory", tags=["Accountant"])
def save_opening_inventory(connection_id: str, body: OpeningInventory, s: S, response: Response):
    """Record user-entered opening quantity and optional quote cost, separate from fills."""
    response.headers["Cache-Control"] = "no-store"
    return s.performance.save_opening(connection_id, body)


@router.get("/account-ledger/performance/example", tags=["Accountant"])
def performance_example(s: S, response: Response, transfers: bool = False, fees: bool = False):
    """Read an isolated computed example; never create paper orders or ledger entries."""
    response.headers["Cache-Control"] = "no-store"
    return s.performance.transfer_example(fees) if transfers or fees else s.performance.example()


@router.get("/account-ledger/performance/markets", tags=["Accountant"])
def performance_markets(s: S, response: Response):
    """List market filters from retained fills and opening-only assertions, without provider reads."""
    response.headers["Cache-Control"] = "no-store"
    return s.performance.markets()


@router.get("/connections/{connection_id}/opening-inventory/audit", tags=["Accountant"])
def opening_inventory_audit(connection_id: str, symbol: Symbol, s: S, response: Response):
    """Read the latest fifty local changes to a market's opening inventory assertion."""
    response.headers["Cache-Control"] = "no-store"
    return s.performance.audit(connection_id, symbol)


@router.delete("/connections/{connection_id}/opening-inventory", status_code=204, tags=["Accountant"])
def remove_opening_inventory(connection_id: str, symbol: Symbol, s: S):
    """Remove a basis assertion, retaining its local audit trail and imported fills."""
    s.performance.remove_opening(connection_id, symbol)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get("/connections", response_model=list[Connection], tags=["Technician"])
def connections(s: S):
    """Read saved connection metadata; API credentials cannot be retrieved."""
    return s.store.connections()


@router.post("/connections", response_model=Connection, status_code=201, tags=["Technician"])
def add_connection(body: ConnectionCreate, s: S):
    """Save encrypted credentials. A separate check makes a provider request."""
    before = set(s.accounts.public()["active_ids"])
    result = s.store.add_connection(body)
    for identity in before - set(s.accounts.public()["active_ids"]):
        s.account_sync.pause(identity)
        s.funding_sync.pause(identity)
    return result


@router.get("/connections/{connection_id}/credentials/status", tags=["Technician"])
def saved_credential_status(connection_id: str, s: S, response: Response):
    """Read only an opaque credential revision and actual replacement dates."""
    response.headers["Cache-Control"] = "no-store"
    return ConnectionCredentials(s.store).state(connection_id)


@router.put("/connections/{connection_id}/credentials", tags=["Technician"])
def replace_connection_credentials(connection_id: str, body: ReplaceCredentials, s: S, response: Response):
    """Replace same-account secrets without deleting history, activating or probing the account."""
    response.headers["Cache-Control"] = "no-store"
    result = ConnectionCredentials(s.store).replace(connection_id, body)
    s.account_sync.pause(connection_id)
    s.funding_sync.pause(connection_id)
    with s.store.db() as db:
        discovery = s.trading.discovery.read(db, connection_id)
    if discovery:
        s.trading.discovery.pause(connection_id)
    s.market.forget(connection_id)
    return result


@router.delete("/connections/{connection_id}", status_code=204, tags=["Technician"])
def delete_connection(connection_id: str, s: S):
    """Disconnect a saved account and clear its cached decrypted client."""
    s.store.delete_connection(connection_id)
    s.account_sync.pause(connection_id, disconnected=True)
    s.funding_sync.pause(connection_id, disconnected=True)
    with s.store.db() as db:
        discovery = s.trading.discovery.read(db, connection_id)
    if discovery:
        s.trading.discovery.pause(connection_id, disconnected=True)
    s.market.forget(connection_id)
    return Response(status_code=204)


@router.post("/connections/{connection_id}/check", tags=["Technician"])
def check_connection(connection_id: str, s: S):
    """Verify credentials against the exchange using read-only balance access."""
    return s.market.check_connection(account_connection(s, connection_id))


@router.get("/paper/balances", tags=["Broker"])
def paper_balances(s: S):
    """Read the separate manual paper ledger, including in live-data mode."""
    s.accounts.require_demo()
    from sibyl.exchanges.demo import DemoClient

    balance = DemoClient(store=s.store).fetch_balance()
    return {"mode": "paper", "balances": balance["free"], "total": balance["total"], "used": balance["used"]}


@router.get("/orders", tags=["Broker"])
def orders(s: S):
    """Read persisted manual paper fills."""
    return s.store.orders()


@router.post("/orders/preview", tags=["Broker"])
def preview_order(body: OrderRequest, s: S):
    """Estimate notional and a 0.1% paper fee without mutating funds."""
    s.accounts.require_demo()
    with s.market.snapshot():
        price = s.market.price(body.symbol)
        notional = price * body.quantity
        return {
            "symbol": body.symbol,
            "side": body.side,
            "quantity": body.quantity,
            "price": price,
            "notional": notional,
            "fee": notional * 0.001,
            "total": notional * (1.001 if body.side == "buy" else 0.999),
            "mode": "paper",
            "source": s.market.source,
        }


@router.post("/orders", status_code=201, tags=["Broker"])
def place_order(body: OrderRequest, s: S):
    """Fill a paper market order atomically. Real exchange execution is unavailable."""
    s.accounts.require_demo()
    return s.store.execute_paper(body, s.market.price(body.symbol), require_demo=True)


@router.get("/exchange-orders", tags=["Broker"])
def exchange_orders(s: S, response: Response):
    """List exchange order intents and their actual submission status."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.list_orders()


@router.get("/exchange-orders/example", tags=["Broker"])
def order_monitor_example(response: Response):
    """Return illustrative status observations without creating wallet/order records."""
    response.headers["Cache-Control"] = "no-store"
    return [{**detail["order"], "reconciliation": detail["reconciliation"]} for detail in order_examples()]


@router.get("/exchange-orders/monitor", tags=["Broker"])
def combined_order_monitor(
    s: S,
    response: Response,
    account_id: str = Query("", max_length=100),
    exchange: str = Query("", max_length=40),
    origin: Literal["", "sibyl", "strategy", "imported"] = "",
    status: Literal["", "active", "terminal"] = "",
    limit: int = Query(25, ge=1, le=50),
    offset: int = Query(0, ge=0, le=100000),
):
    """Filter/page all retained orders, including read-only orders discovered at exchanges."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.monitor(
        account_id=account_id, exchange=exchange, origin=origin, status=status, limit=limit, offset=offset
    )


@router.get("/exchange-orders/discovery", tags=["Broker"])
def order_discovery(s: S, response: Response):
    """Inspect local discovery progress and supported active accounts without provider reads."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.discovery.snapshot()


@router.post("/exchange-orders/discovery", tags=["Broker"])
def start_order_discovery(body: OrderDiscoveryRequest, s: S, response: Response):
    """Enable bounded read-only discovery; this never activates accounts or enables execution."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.discovery.enqueue(body)


@router.post("/exchange-orders/discovery/{account_id}/pause", tags=["Broker"])
def pause_order_discovery(account_id: str, s: S, response: Response):
    """Pause discovery while preserving orders and private page checkpoints."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.discovery.pause(account_id)


@router.get("/exchange-orders/example/{example_id}/reconciliation", tags=["Broker"])
def order_reconciliation_example(example_id: str, response: Response):
    """Inspect isolated execution evidence without importing fixtures into the workspace."""
    response.headers["Cache-Control"] = "no-store"
    detail = next((item for item in order_examples() if item["order"]["id"] == example_id), None)
    if detail is None:
        raise HTTPException(404, "Order example not found.")
    return detail


@router.post("/exchange-orders/{intent_id}/refresh", tags=["Broker"])
def refresh_exchange_order(intent_id: str, s: S, response: Response):
    """Read the status of a recorded exchange order without any resubmission."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.refresh(intent_id)


@router.post("/exchange-orders/{intent_id}/recover", tags=["Broker"])
def recover_exchange_order(intent_id: str, s: S, response: Response):
    """Read one saved-client-ID lookup page; never submit or retry a native order."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.recover(intent_id)


@router.get("/exchange-orders/{intent_id}/reconciliation", tags=["Broker"])
def order_reconciliation(intent_id: str, s: S, response: Response):
    """Read retained order/execution evidence, without probing a provider."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.reconciliation.detail(intent_id)


@router.post("/exchange-orders/{intent_id}/reconcile", tags=["Broker"])
def reconcile_order(intent_id: str, s: S):
    """Observe native state and import one exact-order execution page; never resubmit."""
    s.trading.refresh(intent_id)
    return s.trading.reconciliation.detail(intent_id)


@router.post("/exchange-orders/{intent_id}/reconcile/tracking", tags=["Broker"])
def track_order_executions(intent_id: str, body: OrderTracking, s: S):
    """Pause/resume only the persisted fill-read job, including terminal orders."""
    return s.trading.reconciliation.tracking(intent_id, body.enabled)


@router.post("/exchange-orders/preview", tags=["Broker"])
def preview_exchange_order(body: ExchangeOrderRequest, s: S):
    """Validate a spot market/GTC limit order and create a 60 second review intent."""
    return s.trading.preview(body)


@router.post("/exchange-orders/{intent_id}/confirm", tags=["Broker"])
def confirm_exchange_order(intent_id: str, body: ExchangeOrderConfirm, s: S):
    """Submit an explicit, user-confirmed exchange order at most once."""
    return s.trading.execute(intent_id, body.confirmation)


@router.post("/exchange-orders/{intent_id}/cancel/preview", tags=["Broker"])
def preview_cancellation(intent_id: str, s: S, response: Response):
    """Observe native status and create a separate 60 second cancellation review."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.lifecycle.preview_cancel(intent_id)


@router.post("/exchange-orders/{intent_id}/cancel", tags=["Broker"])
def cancel_exchange_order(intent_id: str, body: CancelOrderConfirm, s: S, response: Response):
    """Send a user-confirmed cancellation once; ambiguous outcomes remain uncertain."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.lifecycle.cancel(intent_id, body.cancel_id, body.confirmation)


@router.post("/exchange-orders/{intent_id}/tracking", tags=["Broker"])
def order_tracking(intent_id: str, body: OrderTracking, s: S, response: Response):
    """Persist automatic native status reads; this never enables order execution."""
    response.headers["Cache-Control"] = "no-store"
    return s.trading.lifecycle.track(intent_id, body.enabled)


@router.get("/strategies", tags=["Broker"])
def strategies():
    """Describe the six available strategy algorithms."""
    return CATALOG


@router.get("/strategies/parameters", tags=["Broker"])
def strategy_parameters():
    """Explain the strategy builder's indicators, simulation assumptions and limits."""
    return PARAMETER_HELP


@router.post("/strategies/backtest", tags=["Broker"])
def run_backtest(body: BacktestRequest, s: S, source: MarketSource | None = None):
    """Retain a historical simulation from the selected exact feed."""
    with s.market.snapshot(source):
        return current_backtest(s.market, s.store, body)


@router.post("/strategies/backtest/range", tags=["Broker"])
def run_range_backtest(body: RangeBacktest, s: S, response: Response, source: MarketSource | None = None):
    """Fetch or reuse a complete closed UTC range and save the exact simulation input."""
    response.headers["Cache-Control"] = "no-store"
    with s.market.snapshot(source):
        return range_backtest(s.market, s.store, body)


@router.get("/strategies/jobs", tags=["Broker"])
def strategy_jobs(s: S):
    """Read durable paper strategies, current virtual equity, and execution logs."""
    return s.strategies.jobs()


@router.post("/strategies/jobs", status_code=201, tags=["Broker"])
def start_strategy(body: PaperStrategyRequest, s: S, source: MarketSource | None = None):
    """Start a virtual strategy, optionally pinned to a selected price source."""
    return s.strategies.start(body, source=source)


@router.get("/strategies/jobs/{job_id}", tags=["Broker"])
def strategy_monitor(job_id: str, s: S, limit: int = Query(300, ge=10, le=2000)):
    """Read the run, observed price/equity chart, and recorded decision markers."""
    return s.strategies.journal.monitor(job_id, limit)


@router.get("/strategies/jobs/{job_id}/events", tags=["Broker"])
def strategy_events(
    job_id: str,
    s: S,
    limit: int = Query(100, ge=1, le=500),
    before: int | None = Query(None, ge=1),
    action: Literal[
        "all",
        "fills",
        "HOLD",
        "SKIP_BUY",
        "SKIP_SELL",
        "ERROR",
        "START",
        "PAUSE",
        "RESUME",
        "STOP",
        "BUY",
        "SELL",
        "RECOVERED",
        "ORDER_PLANNED",
        "ORDER_SUBMITTED",
        "FILL_CORRECTION",
        "FEE_VALUATION",
        "OWNERSHIP",
        "OWNERSHIP_REPAIR",
        "ARCHIVE",
        "RESTORE",
        "STOP_CANCEL",
        "CANCEL_QUEUED",
        "CANCEL_BLOCKED",
        "CANCEL_REQUESTED",
        "CANCEL_UNKNOWN",
        "CANCEL_RECONCILING",
        "CANCEL_RECONCILED",
        "LIQUIDATION",
        "CLOSE_APPROVED",
        "CLOSE_SUBMITTED",
        "CLOSE_UNKNOWN",
        "CLOSE_RECONCILING",
        "CLOSE_RECONCILED",
        "CLOSE_INTERRUPTED",
        "CLOSE_REJECTED",
    ] = "all",
):
    """Page the durable decision journal newest first, with optional action filtering."""
    return s.strategies.journal.events(job_id, limit, before, action)


@router.get("/strategies/jobs/{job_id}/events.csv", tags=["Broker"])
def strategy_events_export(
    job_id: str,
    s: S,
    action: Literal[
        "all",
        "fills",
        "HOLD",
        "SKIP_BUY",
        "SKIP_SELL",
        "ERROR",
        "START",
        "PAUSE",
        "RESUME",
        "STOP",
        "BUY",
        "SELL",
        "RECOVERED",
        "ORDER_PLANNED",
        "ORDER_SUBMITTED",
        "FILL_CORRECTION",
        "FEE_VALUATION",
        "OWNERSHIP",
        "OWNERSHIP_REPAIR",
        "ARCHIVE",
        "RESTORE",
        "STOP_CANCEL",
        "CANCEL_QUEUED",
        "CANCEL_BLOCKED",
        "CANCEL_REQUESTED",
        "CANCEL_UNKNOWN",
        "CANCEL_RECONCILING",
        "CANCEL_RECONCILED",
        "LIQUIDATION",
        "CLOSE_APPROVED",
        "CLOSE_SUBMITTED",
        "CLOSE_UNKNOWN",
        "CLOSE_RECONCILING",
        "CLOSE_RECONCILED",
        "CLOSE_INTERRUPTED",
        "CLOSE_REJECTED",
    ] = "all",
):
    """Stream the complete matching journal in CSV without exposing credentials."""
    chunks = s.strategies.journal.export(job_id, action)
    return StreamingResponse(
        chunks,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=strategy-events.csv"},
    )


@router.post("/strategies/jobs/{job_id}/{action}", tags=["Broker"])
def strategy_action(job_id: str, action: Literal["pause", "resume", "stop"], s: S):
    """Pause, resume, or permanently stop evaluation without liquidating virtual holdings."""
    return s.strategies.status(job_id, {"pause": "paused", "resume": "running", "stop": "stopped"}[action])


@router.get("/forecast", tags=["Chronos"])
def price_forecast(s: S, symbol: Symbol = "BTC/USDT", horizon: int = Query(14, ge=1, le=30)):
    """Return an explicitly untrained log-return baseline and uncertainty band."""
    with s.market.snapshot():
        return {
            "symbol": symbol,
            "source": s.market.source,
            **forecast(s.market.candles(symbol, 180), horizon),
        }


@router.get("/news", tags=["Reporter"])
def news(
    s: S,
    summary: Literal["excerpt", "extractive"] = "excerpt",
    mode: Literal["demo", "live"] | None = None,
    publisher: str = Query("", max_length=40),
    asset: str = Query("", max_length=10),
    sentiment: Literal["", "positive", "neutral", "negative"] = "",
    q: str = Query("", max_length=200),
    days: int = Query(7, ge=0, le=365),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0, le=5000),
):
    """Search retained excerpts and analyze the filtered set before pagination."""
    return s.research.news(
        summary,
        mode=mode,
        publisher=publisher,
        asset=asset,
        sentiment=sentiment,
        q=q,
        days=days,
        limit=limit,
        offset=offset,
    )


@router.get("/news/sources", tags=["Reporter"])
def news_sources(s: S):
    """Inspect publisher health without initiating network requests."""
    return {"items": s.research.news_service.sources()}


@router.post("/news/refresh", tags=["Reporter"])
def refresh_news(s: S):
    """Refresh public publisher feeds with a per-source 60-second minimum interval."""
    return s.research.news_service.refresh(force=True)


@router.get("/news/fear-greed", tags=["Reporter"])
def fear_greed(s: S, mode: Literal["demo", "live"] | None = None):
    """Read attributed Alternative.me observations or explicitly illustrative demo values."""
    return s.research.fear_greed.read(mode or s.research.news_service.default_mode)


@router.get("/news/{article_id}", tags=["Reporter"])
def news_article(article_id: str, s: S, mode: Literal["demo", "live"] | None = None):
    """Read an archived story by its stable ID, independently of paging and filters."""
    return {"item": s.research.news_service.article(article_id, mode)}


@router.get("/knowledge", tags=["Wiki"])
def knowledge(s: S, q: str = Query("", max_length=200)):
    """Search the built-in glossary without a model or embedding database."""
    return s.research.knowledge(q)


@router.get("/research/crypto", tags=["Research"])
def crypto_catalog(s: S):
    """List the 20 curated crypto profiles; this is not a live ranking."""
    return s.research.crypto.catalog()


@router.get("/research/crypto/{asset_id}", tags=["Research"])
def crypto_profile(asset_id: str, s: S):
    """Fetch public fundamentals, background/history, and an independently sourced market snapshot."""
    return s.research.crypto.profile(asset_id)


@router.get("/ethereum/blocks/{reference}", tags=["Explorer"])
def ethereum_block(
    reference: str,
    s: S,
    offset: int = Query(default=0, ge=0, le=200000),
    limit: int = Query(default=25, ge=1, le=50),
):
    """Read one Ethereum mainnet block and an ordered page of its transaction hashes."""
    return s.research.ethereum.block(reference, offset=offset, limit=limit)


@router.get("/ethereum/transactions/{transaction_hash}", tags=["Explorer"])
def ethereum_transaction(transaction_hash: str, s: S):
    """Read one Ethereum mainnet transaction and the matching receipt when available."""
    return s.research.ethereum.transaction(transaction_hash)


@router.get("/blocks", tags=["Explorer"])
def blocks(s: S, count: int = Query(10, ge=1, le=100)):
    """Read recent Bitcoin block summaries."""
    return s.research.blocks(count)


@router.get("/equities/disclosures/status", tags=["Stocks"])
def disclosure_status(s: S):
    """Read EDGAR setup without contacting its servers."""
    return s.research.edgar.status()


@router.get("/equities/disclosures", tags=["Stocks"])
def stock_disclosures(
    s: S,
    issuer: str = Query(min_length=1, max_length=12),
    archive: str | None = Query(default=None, max_length=64),
    form: str | None = Query(default=None, max_length=24),
    offset: int = Query(default=0, ge=0, le=15000),
    limit: int = Query(default=25, ge=1, le=50),
):
    """Read a bounded page of one company's selected official SEC index."""
    return s.research.edgar.page(issuer, archive, form, offset=offset, limit=limit)


@router.get("/stocks/{symbol}", tags=["Stocks"])
def stock(symbol: str, s: S):
    """Read sample equities or optional yfinance-backed data."""
    return s.research.stock(symbol)


@router.get("/sibyl", tags=["Sibyl"])
def sibyl_status(s: S):
    """Read model setup and runtime registry readiness without a provider probe."""
    return s.agents.network.status()


@router.get("/sibyl/conversations", tags=["Sibyl"])
def sibyl_conversations(s: S):
    """List saved local conversation titles."""
    return s.agents.network.conversations.list()


@router.post("/sibyl/conversations", tags=["Sibyl"], status_code=201)
def create_sibyl_conversation(s: S):
    """Create a new chat without contacting a language model."""
    return s.agents.network.conversations.create()


@router.get("/sibyl/conversations/{session_id}", tags=["Sibyl"])
def sibyl_conversation(session_id: str, s: S):
    """Read completed messages and actual specialist consultations."""
    return s.agents.network.conversation(session_id)


@router.delete("/sibyl/conversations/{session_id}", tags=["Sibyl"], status_code=204)
async def delete_sibyl_conversation(session_id: str, s: S):
    """Delete a local chat; active conversations cannot be deleted."""
    try:
        s.agents.network.delete_conversation(session_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/sibyl/conversations/{session_id}/activity", tags=["Sibyl"])
def sibyl_activity(session_id: str, s: S, response: Response):
    """Read live collaboration progress and the last request outcome without inference."""
    response.headers["Cache-Control"] = "no-store"
    return s.agents.network.activity(session_id)


@router.get("/sibyl/conversations/{session_id}/requests", tags=["Sibyl"])
def sibyl_request_history(session_id: str, s: S, response: Response):
    """Read up to 20 recent request summaries, including stopped or failed attempts."""
    response.headers["Cache-Control"] = "no-store"
    s.agents.network.conversations.require(session_id)
    return s.agents.network.requests.history(session_id)


@router.get("/sibyl/conversations/{session_id}/requests/{request_id}", tags=["Sibyl"])
def sibyl_request_detail(session_id: str, request_id: str, s: S, response: Response):
    """Read retained consultation evidence for this exact request and conversation."""
    response.headers["Cache-Control"] = "no-store"
    s.agents.network.conversations.require(session_id)
    return s.agents.network.requests.get(session_id, request_id)


@router.post("/sibyl/conversations/{session_id}/cancel", tags=["Sibyl"], status_code=202)
async def cancel_sibyl_request(session_id: str, body: CancelSibylRequest, s: S):
    """Stop the exact pending request; preserve its completed read-only observations."""
    try:
        return await s.agents.network.cancel(session_id, body.request_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/sibyl/ask", tags=["Sibyl"])
async def ask_sibyl(body: SibylRequest, s: S):
    """Ask the lead ProtoLink agent; it chooses specialist consultations itself."""
    try:
        return await s.agents.network.ask(body)
    except RunAdmissionError as exc:
        raise HTTPException(503, str(exc)) from exc
    except (ModelRequired, ContextLimitError) as exc:
        raise HTTPException(409, str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(
            504, "Sibyl timed out. Try a more focused question or check your model provider."
        ) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except LookupError:
        raise
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        raise HTTPException(
            502, "Sibyl could not complete this answer. Check your model provider and try again."
        ) from exc


@router.get("/settings/messaging", tags=["Settings"])
def messaging_settings(s: S, response: Response):
    """Return each private connection and its recent operational activity."""
    response.headers["Cache-Control"] = "no-store"
    result = s.messaging.public()
    for channel in result["channels"]:
        if channel["id"] in {"discord", "slack", "signal", "whatsapp", "email"}:
            channel.update(s.private_channels.public(channel["id"]))
    return result


@router.post("/sibyl/ask/stream", tags=["Sibyl"])
async def stream_sibyl(body: SibylRequest, s: S):
    """Stream safe native activity and one committed reply; disconnect cancels work."""
    return StreamingResponse(
        stream_reply(lambda: ask_sibyl(body, s)),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/agents", tags=["Oracle"])
def agents(s: S):
    """Describe all embedded ProtoLink agents and their available module tools."""
    return s.agents.catalog()


@router.post("/agents/ask", tags=["Oracle"])
async def ask_agent(body: AgentRequest, s: S):
    """Run a module's ProtoLink tool and optionally perform model inference."""
    try:
        return await s.agents.ask(body)
    except RunAdmissionError as exc:
        raise HTTPException(503, str(exc)) from exc
    except SemanticNotReady as exc:
        raise HTTPException(400, str(exc)) from exc
    except ContextLimitError as exc:
        raise HTTPException(409, str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(
            504, "The model request timed out. Try a shorter question or check your provider."
        ) from exc
    except asyncio.CancelledError:
        raise
    except LookupError:
        raise
    except Exception as exc:
        raise HTTPException(
            502, "The agent could not complete this request. Check the provider and module data."
        ) from exc


@router.get("/agents/runs/{run_id}", tags=["Oracle"])
def agent_run_report(run_id: str, s: S, response: Response):
    """Read a persisted native ProtoLink report without invoking an agent or provider."""
    report = s.agents.network.run_store.get_report(run_id)
    if report is None:
        raise LookupError("Agent run report not found.")
    response.headers["Cache-Control"] = "no-store"
    return report.to_dict()


@router.get("/agents/runs/{run_id}/stream", tags=["Oracle"])
def observe_agent_run(
    run_id: str,
    s: S,
    after: Annotated[int, Query(ge=0)] = 0,
    answer_after: Annotated[int, Query(ge=0)] = 0,
):
    """Replay native public activity/answers for a retained run without executing work.

    Cursors are independent. Native gaps are explicit; disconnect only detaches
    this viewer. Retention is bounded to this backend process, not persisted resumes.
    """
    try:
        handle = s.agents.network.group.get_run(run_id)
        # A deleted chat/report must not remain publicly replayable just because
        # the SDK retains a completed handle in memory.
        if handle.task.is_terminal and s.agents.network.run_store.get_report(run_id) is None:
            raise KeyError(run_id)
    except KeyError as exc:
        raise HTTPException(
            404, "This live run is no longer retained. Saved replies remain available."
        ) from exc
    structured = any(
        part.type == "infer" and isinstance(part.content, dict) and part.content.get("output_schema")
        for message in handle.task.messages
        for part in message.parts
    )
    return StreamingResponse(
        retained_run(handle, after=after, answer_after=answer_after, answers=not structured),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/agents/runs/{run_id}/summary", tags=["Oracle"])
def agent_run_summary(run_id: str, s: S, response: Response):
    """Read tools/timing and provider metrics without raw model, prompt or tool data."""
    report = s.agents.network.run_store.get_report(run_id)
    if report is None:
        raise LookupError("Agent run report not found.")
    response.headers["Cache-Control"] = "no-store"
    return run_details(report)


@router.post("/agents/ask/stream", tags=["Oracle"])
async def stream_agent(body: AgentRequest, s: S):
    """Stream safe native specialist activity and one committed module reply."""
    return StreamingResponse(
        stream_reply(lambda: ask_agent(body, s)),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/runs", tags=["System"])
def runs(s: S, kind: Literal["agent", "backtest"] | None = None):
    """Inspect the 50 latest persisted agent runs or historical backtests."""
    return s.store.runs(kind)


@router.get("/roadmap", tags=["System"])
def roadmap():
    """Expose the audited implementation inventory, including explicitly deferred scope."""
    return implementation_status()


@router.get("/alerts", tags=["Alerts"])
def price_alerts(
    s: S, response: Response, include_archived: bool = False, offset: int = Query(0, ge=0, le=1_000_000)
):
    """Read saved rules without evaluating them or calling providers."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.rules(include_archived, offset)


@router.post("/alerts", tags=["Alerts"], status_code=201)
def create_price_alert(body: PriceAlertCreate, s: S, response: Response):
    """Arm one source-pinned threshold rule; no trade or external delivery is possible."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.create(body)


@router.post("/alerts/{rule_id}/action", tags=["Alerts"])
def change_price_alert(rule_id: str, body: PriceAlertAction, s: S, response: Response):
    """Pause, rearm, archive or restore a price rule."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.change(rule_id, body.action)


@router.post("/alerts/{rule_id}/edit", tags=["Alerts"])
def edit_price_alert(rule_id: str, body: PriceAlertUpdate, s: S, response: Response):
    """Save revised settings paused, preserving immutable past notifications."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.edit(rule_id, body)


@router.post("/alerts/{rule_id}/check", tags=["Alerts"])
def check_price_alert(rule_id: str, s: S, response: Response):
    """Check one armed rule if due; preserve the provider cooldown/backoff budget."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.check(rule_id)


@router.get("/notifications", tags=["Alerts"])
def notification_inbox(
    s: S, response: Response, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=1_000_000)
):
    """Page retained local notifications; reading never acknowledges them."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.inbox(limit, offset)


@router.post("/notifications/read-all", tags=["Alerts"])
def read_all_notifications(s: S, response: Response):
    """Acknowledge unread local notifications without deleting their evidence."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.mark_read()


@router.post("/notifications/{notification_id}/read", tags=["Alerts"])
def read_notification(notification_id: str, s: S, response: Response):
    """Persist one notification's read state idempotently."""
    response.headers["Cache-Control"] = "no-store"
    return s.alerts.mark_read(notification_id)


@router.get("/alerts/example", tags=["Alerts"])
def price_alert_example(response: Response):
    """Inspect an isolated example without saving rules or triggering notifications."""
    response.headers["Cache-Control"] = "no-store"
    return alert_example()


@router.get("/market-history", tags=["Market history"])
def candle_history(
    s: S,
    response: Response,
    source: MarketSource,
    symbol: Symbol = "BTC/USDT",
    timeframe: Timeframe = "1d",
    start: str | None = Query(None, max_length=40),
    end: str | None = Query(None, max_length=40),
):
    """Read retained closed bars, missing-slot evidence and saved import progress offline."""
    response.headers["Cache-Control"] = "no-store"
    return s.history.status(source, symbol, timeframe, start, end)


@router.post("/market-history/imports", status_code=202, tags=["Market history"])
def queue_candles(body: CandleRange, s: S, response: Response):
    """Queue an explicit historical range, without reading candle pages in this request."""
    response.headers["Cache-Control"] = "no-store"
    return s.history.queue(body)


@router.post("/market-history/imports/{identity}/action", tags=["Market history"])
def change_candle_import(identity: str, body: ImportAction, s: S, response: Response):
    """Pause/resume checkpoints, or explicitly rescan a completed/failed range."""
    response.headers["Cache-Control"] = "no-store"
    return s.history.action(identity, body.action)


@router.post("/market-history/retention", tags=["Market history"])
def prune_candles(body: RetentionRequest, s: S, response: Response):
    """Remove old mutable observations after typed review; immutable inputs survive."""
    meta = s.history.metadata(body.source)
    response.headers["Cache-Control"] = "no-store"
    return s.market.archive.prune(
        body.source, meta["environment"], body.symbol, body.timeframe, body.before, body.confirmation
    )


@router.get("/market-history/series", tags=["Market history"])
def candle_series(s: S, response: Response):
    """Read retained series identities, including disconnected sources, offline."""
    response.headers["Cache-Control"] = "no-store"
    return s.market.archive.catalog()


@router.get("/market-history/datasets/{identity}/metadata", tags=["Market history"])
def candle_dataset_metadata(identity: str, s: S, response: Response):
    """Read one immutable dataset's verified metadata for a research form."""
    response.headers["Cache-Control"] = "no-store"
    return s.market.archive.dataset(identity)["dataset"]


@router.get("/market-history/datasets", tags=["Market history"])
def candle_datasets(s: S, response: Response, offset: int = Query(0, ge=0, le=1_000_000)):
    """Page immutable dataset metadata without loading large bar arrays."""
    response.headers["Cache-Control"] = "no-store"
    return s.market.archive.datasets(offset)


@router.post("/market-history/datasets", tags=["Market history"], status_code=201)
def save_candle_dataset(body: DatasetCreate, s: S, response: Response):
    """Freeze a complete retained range for reproducible research, without provider reads."""
    meta = s.history.metadata(body.source)
    response.headers["Cache-Control"] = "no-store"
    return s.market.archive.snapshot(meta, body.symbol, body.timeframe, body.start, body.end, body.label)


@router.get("/market-history/datasets/{identity}", tags=["Market history"])
def candle_dataset(identity: str, s: S, response: Response):
    """Read the copied immutable input and its content digest, even after source disconnect."""
    response.headers["Cache-Control"] = "no-store"
    return s.market.archive.dataset(identity)


@router.post("/strategies/backtest/dataset", tags=["Broker"])
def dataset_backtest(body: DatasetBacktest, s: S, response: Response):
    """Backtest an exact immutable dataset; no account, network or trading operation occurs."""
    response.headers["Cache-Control"] = "no-store"
    return saved_backtest(s.market.archive, s.store, body)
