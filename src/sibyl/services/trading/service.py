"""Reviewed native spot intents with durable, at-most-once submission."""

import json
import math
import sqlite3
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import ccxt

from sibyl.alerts.orders.events import schema
from sibyl.alerts.orders.service import OrderAlerts
from sibyl.exchanges.catalog import exchange_spec
from sibyl.models import ExchangeOrderRequest
from sibyl.services.markets.service import Market
from sibyl.services.trading.advanced.service import AdvancedOrders
from sibyl.services.trading.advanced.validation import conditional_prices, replaceable
from sibyl.services.trading.discovery import OrderDiscovery
from sibyl.services.trading.lifecycle import OrderLifecycle, crosses_strategy_order
from sibyl.services.trading.reconciliation import OrderReconciliation
from sibyl.services.trading.recovery import OrderRecovery
from sibyl.storage import Store
from sibyl.strategies.execution.cancellation import pending_evidence
from sibyl.strategies.execution.contracts import ExecutionGuard
from sibyl.strategies.execution.controls import require_submissions


class ExchangeTrading:
    """Submit reviewed orders and retain uncertain outcomes without automatic retries.

    Native execution is restricted to the reviewed provider allowlist and the
    workspace's manual and strategy permissions. Demo limit orders share the explicit Demo wallet.
    Agent tools may read retained monitor/reconciliation evidence, but never expose
    submission, cancellation or tracking controls. Approved strategies use the same durable intents.
    """

    def __init__(self, market: Market, store: Store, *, recovery_required: bool = False):
        self.market, self.store = market, store
        self.recovery_required = recovery_required
        self.strategy_limits = None
        with store.db() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS exchange_orders ("
                "id TEXT PRIMARY KEY, request_key TEXT UNIQUE NOT NULL, payload TEXT NOT NULL)"
            )
        with store.db() as db:
            schema(db)
        self.alerts = OrderAlerts(store)
        self.lifecycle = OrderLifecycle(self)
        self.recovery = OrderRecovery(self)
        self.reconciliation = OrderReconciliation(self)
        self.discovery = OrderDiscovery(self)
        self.advanced = AdvancedOrders(self)

    def manual_enabled(self, db: sqlite3.Connection | None = None) -> bool:
        """Read the manual order permission, respecting restored workspace quarantine."""
        return not self.recovery_required and self.store.trading_permission(
            "manual_spot_trading", default=self.market.settings.allow_live_trading, db=db
        )

    def manual_settings(self) -> dict[str, bool]:
        """Expose the current workspace permission and whether it can be changed."""
        return {"enabled": self.manual_enabled(), "locked": self.recovery_required}

    def strategy_enabled(self, db: sqlite3.Connection | None = None) -> bool:
        """Read exchange automation permission independently of the manual workspace choice."""
        settings = self.market.settings
        return not self.recovery_required and self.store.trading_permission(
            "exchange_strategy_execution",
            default=settings.allow_live_trading and settings.allow_strategy_execution,
            db=db,
        )

    def strategy_settings(self) -> dict[str, bool]:
        """Expose exchange automation permission and the recovery lock."""
        return {"enabled": self.strategy_enabled(), "locked": self.recovery_required}

    def require_strategy_execution(self, db: sqlite3.Connection | None = None):
        """Require the automation permission for new strategy submissions."""
        if not self.strategy_enabled(db):
            raise ExecutionGuard("Exchange strategy execution is off. Enable it in Settings → Workspace.")

    def require_strategy_management(self, db: sqlite3.Connection | None = None):
        """Allow explicit stop/cancel and one-off exits with either exchange permission."""
        if not (self.manual_enabled(db) or self.strategy_enabled(db)):
            raise ExecutionGuard(
                "Enable Manual spot trading or Exchange strategy execution in Settings → Workspace."
            )

    def _enabled(self, *, db: sqlite3.Connection | None = None):
        if not self.manual_enabled(db):
            raise ValueError("Manual spot trading is disabled. Enable it in Settings → Workspace.")

    def _require_order_permission(self, strategy_job_id, close_review_id, *, db=None):
        if strategy_job_id is None:
            self._enabled(db=db)
        elif close_review_id:
            self.require_strategy_management(db)
        else:
            self.require_strategy_execution(db)

    def _connection(self, connection_id: str, *, allow_demo: bool = False):
        connection = next((item for item in self.store.connections() if item.id == connection_id), None)
        if connection is None:
            raise LookupError("Connection not found.")
        if connection.exchange == "demo" and not allow_demo:
            raise ValueError("Demo accounts use paper orders.")
        return connection

    def list_orders(self) -> list[dict]:
        """Inspect the latest 100 local intents, including previews and uncertain writes."""
        with self.store.db() as db:
            rows = db.execute(
                "SELECT payload FROM exchange_orders WHERE COALESCE(json_extract(payload,'$.origin'),'sibyl')!='imported' ORDER BY rowid DESC LIMIT 100"
            ).fetchall()
        details = [self.reconciliation.detail(json.loads(row[0])["id"]) for row in rows]
        return [{**detail["order"], "reconciliation": detail["reconciliation"]} for detail in details]

    def monitor(self, *, account_id="", exchange="", origin="", status="", limit=25, offset=0):
        """Page retained local/imported orders with filters applied before the display limit."""
        clauses, values = ["json_extract(payload,'$.status')!='preview'"], []
        for column, value in (
            ("json_extract(payload,'$.request.connection_id')", account_id),
            ("json_extract(payload,'$.exchange')", exchange),
            ("COALESCE(json_extract(payload,'$.origin'),'sibyl')", origin),
        ):
            if value:
                clauses.append(column + "=?")
                values.append(value)
        if status == "active":
            clauses.append(
                "json_extract(payload,'$.status') NOT IN ('closed','canceled','expired','rejected')"
            )
        elif status == "terminal":
            clauses.append("json_extract(payload,'$.status') IN ('closed','canceled','expired','rejected')")
        where = " AND ".join(clauses)
        with self.store.db() as db:
            db.execute("BEGIN")
            total = db.execute(f"SELECT COUNT(*) FROM exchange_orders WHERE {where}", values).fetchone()[0]
            identities = [
                row[0]
                for row in db.execute(
                    f"SELECT id FROM exchange_orders WHERE {where} ORDER BY json_extract(payload,'$.created_at') DESC,id DESC LIMIT ? OFFSET ?",
                    [*values, limit, offset],
                )
            ]
            accounts = {
                row[0]: {"id": row[0], "label": row[1], "exchange": row[2]}
                for row in db.execute(
                    "SELECT DISTINCT json_extract(payload,'$.request.connection_id'),json_extract(payload,'$.account'),json_extract(payload,'$.exchange') FROM exchange_orders WHERE json_extract(payload,'$.status')!='preview'"
                )
            }
        for connection in self.store.connections():
            if connection.active or connection.id in accounts:
                accounts[connection.id] = {
                    "id": connection.id,
                    "label": connection.label,
                    "exchange": connection.exchange,
                }
        details = [self.reconciliation.detail(identity) for identity in identities]
        return {
            "items": [{**detail["order"], "reconciliation": detail["reconciliation"]} for detail in details],
            "total": total,
            "offset": offset,
            "limit": limit,
            "has_more": offset + len(details) < total,
            "accounts": sorted(accounts.values(), key=lambda row: (row["exchange"], row["label"], row["id"])),
        }

    def refresh(self, intent_id: str) -> dict:
        """Read native status and one execution page; Demo also advances its matcher."""
        self.lifecycle.refresh(intent_id)
        detail = self.reconciliation.sync(intent_id, manual=True)
        return {**detail["order"], "reconciliation": detail["reconciliation"]}

    def recover(self, intent_id: str) -> dict:
        """Read one client-ID page and check fills after adopting its native observation."""
        with self.lifecycle.lock(intent_id):
            with self.store.db() as db:
                existing = self.lifecycle.read(db, intent_id)
            if existing.get("exchange_order_id"):
                return self.refresh(intent_id)
            intent = self.recovery.check(intent_id, manual=True)
            if intent.get("exchange_order_id") and intent["exchange"] == "demo":
                return self.refresh(intent_id)
            detail = (
                self.reconciliation.sync(intent_id, manual=True)
                if intent.get("exchange_order_id")
                else self.reconciliation.detail(intent_id)
            )
            return {**detail["order"], "reconciliation": detail["reconciliation"]}

    def preview(
        self,
        request: ExchangeOrderRequest,
        *,
        strategy_job_id=None,
        strategy_close_review_id=None,
        strategy_expiry_seconds=None,
        oco_group_id=None,
        replacement_of=None,
    ) -> dict:
        """Validate exact precision, native spot limits and free funds without reserving them.

        GTC limits use their explicit price for notional checks. Market orders use
        the current side of the book. The exchange rechecks funds at submission.
        """
        if request.connection_id != "demo":
            self._require_order_permission(strategy_job_id, strategy_close_review_id)
        connection = self._connection(request.connection_id, allow_demo=True)
        demo = connection.exchange == "demo"
        if demo and request.order_type != "limit":
            raise ValueError("Demo market orders use paper orders in the separate market-order form.")
        if not connection.active:
            raise ValueError("Activate this exchange account in Settings before reviewing an order.")
        spec = exchange_spec(connection.exchange)
        budget = request.quote_budget
        if budget is not None and (not spec.market_buy_budget or strategy_job_id is not None):
            raise ValueError("Quote-budget market buys are unavailable in this order workflow.")
        if (
            budget is None
            and spec.market_buy_budget
            and (request.side, request.order_type) == ("buy", "market")
        ):
            raise ValueError(f"{spec.name} market buys require a quote-currency budget.")
        terms = request.model_dump(exclude={"quote_budget"} if budget is None else None)
        if not (demo or spec.supports_order(request.order_type, request.side)):
            if request.order_type == "market" and spec.market_sell_only:
                raise ValueError(
                    f"{spec.name} market buys require a quote-currency budget. Choose a GTC limit buy."
                )
            raise ValueError(
                "Manual exchange orders are not enabled for this provider. Read access is available."
            )
        with self.store.db() as db:
            previous = db.execute(
                "SELECT payload FROM exchange_orders WHERE request_key = ?", (request.idempotency_key,)
            ).fetchone()
        if previous:
            intent = json.loads(previous[0])
            if intent["request"] != terms:
                raise ValueError("This idempotency key belongs to a different exchange order.")
            if strategy_job_id is not None and (
                intent.get("strategy_job_id"),
                intent.get("strategy_close_review_id"),
            ) != (strategy_job_id, strategy_close_review_id):
                raise ValueError("This order key belongs to another strategy approval.")
            if (intent.get("oco_group_id"), intent.get("replacement_of")) != (oco_group_id, replacement_of):
                raise ValueError("This key belongs to another order workflow.")
            return intent
        with self.market.adapter(connection) as client:
            client.load_markets()
            if request.symbol not in client.markets:
                raise ValueError("This market is unavailable on the selected exchange.")
            market = client.market(request.symbol)
            if not market.get("spot", False) or market.get("active") is False:
                raise ValueError("Choose an active spot market.")
            market_order_limits = (
                getattr(client, "market_order_limits", None) if request.order_type == "market" else None
            )
            # A provider's market-specific rules include its quantity precision.
            if budget is not None:
                limits_by_field = client.market_buy_limits(request.symbol, budget)
            elif market_order_limits is not None:
                limits_by_field = market_order_limits(request.symbol, request.side, request.quantity)
            else:
                precise = client.amount_to_precision(request.symbol, request.quantity)
                if Decimal(precise) <= 0 or Decimal(precise) != Decimal(str(request.quantity)):
                    raise ValueError(
                        f"Quantity exceeds market precision. Use {precise} or another valid quantity."
                    )
                limits_by_field = market.get("limits") or {}
            if request.order_type != "market":
                price = request.limit_price
                precise_price = client.price_to_precision(request.symbol, price)
                if Decimal(precise_price) <= 0 or Decimal(precise_price) != Decimal(str(price)):
                    raise ValueError(
                        f"Price exceeds market precision. Use {precise_price} or another valid price."
                    )
            else:
                ticker = client.fetch_ticker(request.symbol)
                price = ticker.get("ask" if request.side == "buy" else "bid") or ticker.get("last")
            if not price or not math.isfinite(price) or price <= 0:
                raise ValueError("No executable reference price is available.")
            notional = budget if budget is not None else request.quantity * price
            if not math.isfinite(notional):
                raise ValueError("Order notional must be finite.")
            fields = [("cost", notional)]
            if budget is None:
                fields.insert(0, ("amount", request.quantity))
            if request.order_type != "market":
                fields.append(("price", price))
            for field, value in fields:
                limits = limits_by_field.get(field) or {}
                if limits.get("min") is not None and value < limits["min"]:
                    raise ValueError(f"Order is below the exchange minimum {field} of {limits['min']}.")
                if limits.get("max") is not None and value > limits["max"]:
                    raise ValueError(f"Order exceeds the exchange maximum {field}.")
            if request.trigger_price is not None:
                conditional_prices(client, request)
            balances = dict(client.fetch_balance().get("free", {}))
            if replacement_of:
                with self.store.db() as db:
                    original = self.lifecycle.read(db, replacement_of)
                replaceable(original)
                if (
                    original["request"]["connection_id"] != connection.id
                    or original["request"]["symbol"] != request.symbol
                    or original["request"]["side"] != request.side
                ):
                    raise ValueError("Replacement account, pair or side differs.")
                asset = request.symbol.split("/")[1 if request.side == "buy" else 0]
                released = original["request"]["quantity"] * (
                    original["request"]["limit_price"] if request.side == "buy" else 1
                )
                balances[asset] = float(balances.get(asset) or 0) + released
            client_order_id = client.format_client_order_id(str(uuid4()))
        base, quote = request.symbol.split("/")
        buffer = 1.001 if demo else 1.01
        needed, asset = (notional * buffer, quote) if request.side == "buy" else (request.quantity, base)
        available = float(balances.get(asset) or 0)
        if not math.isfinite(available) or available < needed:
            fee_note = "0.1% paper fee" if demo else "1% price/fee buffer"
            raise ValueError(f"Insufficient available {asset}; buys require a {fee_note}.")
        now = datetime.now(UTC)
        intent = {
            "id": uuid4().hex,
            "request": terms,
            "status": "preview",
            "account": connection.label,
            "exchange": connection.exchange,
            "sandbox": connection.sandbox,
            "mode": "paper" if demo else "exchange",
            "environment": "demo" if demo else "test" if connection.sandbox else "production",
            "price": float(price),
            "notional": float(notional),
            "fee": None,
            "confirmation": f"{request.side.upper()} {base}",
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=60)).isoformat(),
            "client_order_id": client_order_id,
            "tracking": False,
        }
        if oco_group_id:
            intent.update(origin="oco", oco_group_id=oco_group_id)
        if replacement_of:
            intent.update(
                origin="replacement", replacement_of=replacement_of, confirmation=f"REPLACE {request.symbol}"
            )
        if strategy_job_id is not None:
            intent.update(
                origin="strategy",
                strategy_job_id=strategy_job_id,
                strategy_action="close" if strategy_close_review_id else "signal",
                strategy_close_review_id=strategy_close_review_id,
                strategy_expiry_seconds=strategy_expiry_seconds,
                oco_group_id=oco_group_id,
                replacement_of=replacement_of,
            )
        try:
            with self.store.db() as db:
                db.execute("BEGIN IMMEDIATE")
                collision = db.execute(
                    "SELECT 1 FROM exchange_orders WHERE json_extract(payload,'$.request.connection_id')=? AND json_extract(payload,'$.client_order_id')=?",
                    (request.connection_id, client_order_id),
                ).fetchone()
                if collision:
                    raise ValueError(
                        "A native client order ID collision was detected before submission. Prepare a new review."
                    )
                db.execute(
                    "INSERT INTO exchange_orders VALUES (?, ?, ?)",
                    (intent["id"], request.idempotency_key, json.dumps(intent, allow_nan=False)),
                )
        except sqlite3.IntegrityError:
            return self.preview(
                request,
                strategy_job_id=strategy_job_id,
                strategy_close_review_id=strategy_close_review_id,
                strategy_expiry_seconds=strategy_expiry_seconds,
            )
        return intent

    def execute(
        self,
        intent_id: str,
        confirmation: str,
        *,
        strategy_job_id: str | None = None,
        before_submit=None,
    ) -> dict:
        """Persist submitting before one native write; duplicate confirmations never resend."""
        with self.store.db() as db:
            initial = self.lifecycle.read(db, intent_id)
        with self.lifecycle.lock(initial.get("replacement_of") or intent_id), self.lifecycle.lock(intent_id):
            if initial.get("replacement_of") and initial["status"] == "preview":
                replaceable(self.lifecycle.refresh(initial["replacement_of"]))
            return self._execute(
                intent_id, confirmation, strategy_job_id=strategy_job_id, before_submit=before_submit
            )

    def _execute(
        self,
        intent_id: str,
        confirmation: str,
        *,
        strategy_job_id: str | None = None,
        before_submit=None,
    ) -> dict:
        refusal = None
        with self.store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            intent = self.lifecycle.read(db, intent_id)
            if intent.get("origin") == "oco":
                raise ValueError(
                    "OCO legs require confirmation of their linked list; they cannot be submitted separately."
                )
            if intent.get("origin") == "strategy" and strategy_job_id != intent.get("strategy_job_id"):
                raise ValueError("This order belongs to a strategy approval. Use the strategy controls.")
            if intent.get("origin") == "imported":
                raise ValueError("Imported orders are read-only and cannot be submitted.")
            if confirmation != intent["confirmation"]:
                raise ValueError(f"Type {intent['confirmation']} to confirm this exchange order.")
            if intent["status"] != "preview":
                return intent
            connection = self._connection(intent["request"]["connection_id"], allow_demo=True)
            if connection.exchange != "demo":
                self._require_order_permission(
                    intent.get("strategy_job_id") if intent.get("origin") == "strategy" else None,
                    intent.get("strategy_close_review_id"),
                    db=db,
                )
            if not connection.active:
                raise ValueError(
                    "This account is inactive. Activate it and review the order before confirming."
                )
            if datetime.now(UTC) > datetime.fromisoformat(intent["expires_at"]):
                raise ValueError("Order preview expired. Review a fresh quote before confirming.")
            if intent.get("origin") == "strategy" and crosses_strategy_order(db, intent):
                raise ExecutionGuard(
                    "This order would cross an outstanding order from another strategy on this account and pair. "
                    "Review the other order in Trade."
                )
            if intent.get("origin") == "strategy" and not intent.get("strategy_close_review_id"):
                require_submissions(db, intent.get("strategy_control_revision", 0))
                row = db.execute(
                    "SELECT payload FROM strategy_jobs WHERE id=?", (strategy_job_id,)
                ).fetchone()
                if not row or json.loads(row[0])["status"] != "running" or intent.get("strategy_abandoned"):
                    raise ValueError("This strategy is paused or its unsent order was abandoned.")
                if self.strategy_limits is None:
                    raise ExecutionGuard("Shared strategy admission controls are unavailable.")
                job = json.loads(row[0])
                if (
                    job["connection_id"] != connection.id
                    or job["parameters"]["symbol"] != intent["request"]["symbol"]
                    or job["environment"] != intent["environment"]
                    or job["exchange"] != connection.exchange
                    or job["sandbox"] != connection.sandbox
                ):
                    raise ExecutionGuard("Strategy account, market or environment changed. Review it again.")
                if pending_evidence(db, job["id"], ignore=intent["id"]):
                    raise ExecutionGuard(
                        "Wait for three matching late native status checks after cancellation or changed execution evidence."
                    )
                refusal = self.strategy_limits.admit(db, intent)
            if refusal is None and before_submit is not None:
                # Internal domain guard reads ownership in this same write
                # transaction, immediately before committing the native write boundary.
                before_submit(db, intent)
            if refusal is None:
                if intent.get("replacement_of"):
                    original = self.lifecycle.read(db, intent["replacement_of"])
                    replaceable(original)
                    original.update(replace_state="submitting", replacement_id=intent["id"], next_check=0)
                    self.lifecycle.write(db, original)
                intent.update(
                    status="submitting",
                    tracking=True,
                    next_check=0,
                    submitted_at=datetime.now(UTC).isoformat(),
                )
                if strategy_job_id and intent.get("strategy_expiry_seconds") is not None:
                    intent["strategy_expires_at"] = (
                        datetime.fromisoformat(intent["submitted_at"])
                        + timedelta(seconds=intent["strategy_expiry_seconds"])
                    ).isoformat()
                self.lifecycle.write(db, intent)
        if refusal is not None:
            # A loss trip and its pauses must commit even though this order is refused.
            raise ExecutionGuard(refusal)
        request = ExchangeOrderRequest(**intent["request"])
        try:
            with self.market.adapter(connection, write=True) as client:
                kwargs = {"price": request.limit_price} if request.order_type != "market" else {}
                params = {"clientOrderId": intent["client_order_id"]}
                if request.trigger_price is not None:
                    params["triggerPrice"] = request.trigger_price
                if intent.get("replacement_of"):
                    with self.store.db() as db:
                        original = self.lifecycle.read(db, intent["replacement_of"])
                    # The original's persisted command latch prevents a second review
                    # while this compound native write is in flight or uncertain.
                    replacement = client.cancel_replace(
                        request.symbol,
                        original["exchange_order_id"],
                        request.side,
                        request.quantity,
                        request.limit_price,
                        intent["client_order_id"],
                    )
                    if replacement.get("cancel_result") == "SUCCESS":
                        self.lifecycle.observe(original["id"], replacement["canceled"])
                    if replacement.get("new_result") != "SUCCESS":
                        raise ValueError("Replacement outcome needs native inspection.")
                    result = replacement["order"]
                elif request.quote_budget is not None:
                    result = client.create_market_buy(
                        request.symbol, request.quote_budget, intent["client_order_id"]
                    )
                else:
                    result = client.create_order(
                        request.symbol,
                        request.order_type,
                        request.side,
                        request.quantity,
                        params=params,
                        **kwargs,
                    )
            identity = result.get("id")
            if not isinstance(identity, str) or not identity or len(identity) > 200:
                raise ValueError("Provider did not confirm a usable native order identity.")
            with self.store.db() as db:
                db.execute("BEGIN IMMEDIATE")
                current = self.lifecycle.read(db, intent_id)
                if current.get("exchange_order_id"):
                    # Client-ID recovery may have observed actual fills before
                    # this HTTP response returned. Never replace those facts with
                    # an older submission acknowledgment.
                    if current["exchange_order_id"] != identity:
                        raise ValueError("Submission acknowledgment conflicts with recovered identity.")
                    return current
                current.update(exchange_order_id=identity, status="submitted")
                # Identity and its validated observation commit together. A malformed
                # acknowledgment must not attach an unverified native order ID.
                self.lifecycle.merge_observation(db, current, result)
            return current
        except (ccxt.NetworkError, TimeoutError):
            intent.update(
                status="unknown",
                message="Submission outcome is unknown. Do not resubmit. "
                "Check the exchange using this client order ID before creating another order.",
            )
        except ccxt.ExchangeError:
            intent.update(
                status="unknown" if intent.get("replacement_of") else "rejected",
                tracking=bool(intent.get("replacement_of")),
                message="Replacement outcome is unresolved. Inspect both original and replacement at the exchange; no write is retried."
                if intent.get("replacement_of")
                else "The exchange rejected this order. Check account permissions and limits.",
            )
        except Exception:
            intent.update(
                status="unknown",
                message="Submission could not be confirmed. Check the exchange before placing another order.",
            )
        with self.store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            current = self.lifecycle.read(db, intent_id)
            if current.get("exchange_order_id") and current.get("refreshed_at"):
                return current  # Verified observations outlive a missing HTTP acknowledgment.
            if current.get("exchange_order_id"):
                intent["exchange_order_id"] = current["exchange_order_id"]
            if intent.get("replacement_of"):
                original = self.lifecycle.read(db, intent["replacement_of"])
                original.update(
                    replace_state="unknown",
                    replacement_id=intent["id"],
                    next_check=0,
                    replace_message="Inspect original and replacement client IDs. A compound write is unresolved and will not be retried.",
                )
                self.lifecycle.write(db, original)
            self.lifecycle.write(db, intent)
        return intent
