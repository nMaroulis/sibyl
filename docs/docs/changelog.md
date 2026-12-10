---
title: Changelog
description: Release notes for Sibyl, starting with the v2.0.0 connected crypto workspace.
---

import Tabs from '@theme/Tabs';
import TabItem from '@theme/TabItem';

# Changelog

:::info[About this changelog]

User-visible Sibyl releases are recorded here using [Keep a Changelog](https://keepachangelog.com/en/1.0.0/) categories and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

**v2.0.0 is the baseline for the current application.** Subsequent releases will document changes to this workspace. Planned work is tracked separately in the [implementation checklist](developers/backend-roadmap.md).

:::

:::tip[Install or update Sibyl]

From a source checkout, select the release you intend to run, install its locked dependencies and build the dashboard. See [installation](getting-started/installation.md) and [deployment](developers/deployment.md) for complete setup and workspace backup instructions.

<Tabs groupId="sibyl-installation">
<TabItem value="source" label="Source checkout" default>

```bash title="Terminal"
uv sync --frozen
npm ci
npm run build
uv run sibyl
```

</TabItem>
<TabItem value="docker" label="Docker Compose">

```bash title="Terminal"
# Configure .env, including a private SIBYL_API_TOKEN.
docker compose up --build
```

</TabItem>
</Tabs>

:::

---

## Release notes

## [2.5.0] - 2026-12-10

:::note[Latest Release]

Version 2.5.x focuses on resolving issues in both backend and frontend based on rigorous testing.

:::

### Added

- News adds an optional AssetFeed connection for social mention counts and sentiment in Reporter, with encrypted key storage and an offline Demo mode.
- Strategy Monitor separates run status from outstanding orders and retained holdings. Separately funded strategies can share an account and pair, with warnings during review and safeguards against crossing a tracked peer order.

- Strategy studio starts with an account or feed, shares algorithm settings across backtest, paper, and exchange deployment, and places historical work in Experiments. Broker can explain the actual strategies and parameters from the same definitions used by the UI.

- Strategies offers algorithm cards and a dedicated exchange setup with production and test accounts. Trade follows the selected execution account and pair, with optional live WebSocket depth and an explicit Binance comparison.

- Settings → Workspace adds separate, persistent switches for manual spot orders and exchange strategies. Switching automation off pauses exchange runs. Trade and Strategies link to Workspace when their permission is off.

- AI model settings supports multiple named deployments per provider, each with its own credentials and model selection. Cards show active routing, masked keys, connection checks, and full-width local runtime monitors.

- Settings renames Interface to UI · UX and adds four page transitions with a live preview. Dock reveal expands from the selected button, Slide comes in from the dock edge, and Fade dissolves in place.
- Navigation adds four dock finishes and lets you pin shortcuts in either dock position. Account stays pinned and unpinned shortcuts move to More.
- Enabled messaging connections appear first and show a live timeline of connection checks, received messages, and reply, alert and briefing outcomes. Per-message logs explain recorded failures, and each card shows log storage and can clear settled diagnostics.

- API model cards show recent request outcomes, recorded model calls, and available token totals. API deployments also have automatic context sizing and optional context and output limits in Advanced. Message logs show the model selected for the request.

### Changed

- Strategies puts Deploy first with an explicit real-funds or test-funds badge. The four-step builder shares one Amount across run modes and groups timeframe and indicator lookback in the market setup. Backtests can use the latest closed candles or a custom UTC date range with an exact saved input. They also model per-order caps, partial exits and the allocated-loss pause, with open-position valuation and limit evidence in Experiments. Order limits also apply to paper strategies. Strategy risk controls share one panel, and field help opens from small inline disclosures. The single-choice run selector keeps backtest results in the builder with starting and ending balances, performance ratios, saved experiment links, and run-specific Broker chat.

- Refresh hosted AI model presets against current provider catalogs and use each custom endpoint's own model ID.

- New browsers start with Light mode, the bottom dock, navigation labels enabled, and Soft zoom.

### Fixed

- OpenAI status checks and agent chats omit sampling parameters rejected by newer reasoning models. Supported OpenAI models use their published context windows instead of the generic fallback.

- The floating bottom dock leaves scroll clearance below the workspace so the page ends cleanly and its last controls stay reachable.
- More opens in one motion, with scrolling available when its shortcuts exceed the viewport.
- Account gives Historical basket risk consistent spacing when collapsed and expanded, and uses compact status badges in Account balances.

## [2.4.0] - 2026-11-23

:::note[Release summary]

Account and Trade can import more exchange activity, track FIFO cost basis across pairs, and reconcile fills and funding with clearer coverage limits. More exchanges support reviewed spot orders and recovery after an uncertain submission. Strategies adds shared exposure and loss controls, while the Portfolio lab and optional Optuna tuning expand what you can test on historical data.

Private messaging expands to Discord, Slack, WhatsApp, Signal, and email alongside Telegram. Alert delivery and scheduled briefings can use all six channels. ProtoLink investigations can pause for input or approval and resume from saved progress. Research adds Ethereum block and transaction lookup, SEC EDGAR filings, and attributed article imports. Chronos adds trained forecasting options, including elastic net and seasonal ARIMA, plus drift monitoring.

Settings adds dark mode and an optional floating bottom dock with icon-only navigation. Workspace gains scheduled jobs, credential and vault rotation, and diagnostics for worker stalls and API readiness. The [release plan](developers/release-2.4.md) tracks remaining work and live provider verification.

:::

### Added

- Settings adds an Interface tab with dark mode, an optional floating glass dock along the bottom, and a toggle for navigation labels. These preferences are saved in the browser.
- Bybit imports dated on-chain deposits and rollback revisions, with local allowances for reviewed V5 private reads. Production Unified Trading Accounts can opt into cash spot order signals that wake enabled REST readers.
- Chronos adds a native elastic-net family and optional trailing observed-volume features for direct forecasting recipes, including rolling evaluation and portable refits.
- Research Library supports Voyage AI embeddings with separate encrypted credentials and adds attributed article-file imports with an explicit rights declaration.
- Account basket studies show each asset’s signed contribution to observed tail mean loss.
- Explorer adds Ethereum mainnet block and transaction lookup with hash-pinned pages, exact wei amounts and source-attributed receipt state.
- Equities can browse public SEC EDGAR filings by ticker or CIK, filter exact forms, and open historical index ranges and official filing links.
- The independent readiness watcher can deliver opt-in HTTPS outage/recovery notifications. Manual OpenTelemetry spans correlate probes with API observations using W3C trace context.
- The GitHub release workflow prepares keyless build provenance for Python distributions and their locked runtime requirements.
- OKX imports on-chain deposits and withdrawals and posted Funding/Trading transfers. Balance checks apply native net transfer changes and compare Trading wallet cash quantities. Added local read allowances for the reviewed OKX endpoints.
- Upbit Korea Trade order discovery can scan 30 days through resumable seven-day windows. Upbit Account’s initial fill import uses the same 30-day range. Gemini can scan recent closed orders separately by selected pair, with explicit saturation limits.
- Bitstamp can recover a terminal or market order when exact status and a recent verified private creation event establish the original submitted terms.
- Research Library adds consented Gemini text embeddings with a separate encrypted embedding key.
- Chronos adds a 14-day SARIMA option with actual native fit evidence and separately versioned recipes.
- Native agent evaluation adds six cases for multi-market grounding, read-only controls, private help, missing-model evidence and untrusted news passed through Sibyl.
- Workspace diagnostics report bounded API timing and status counts. `sibyl probe` checks backend readiness independently from another process or host and can watch for outage and recovery transitions.
- Poloniex and Upbit Korea support reviewed spot market buys and sells, with current pair checks and client-ID recovery. Poloniex orders use unborrowed spot funds.
- Trade supports explicit quote-budget market buys on Bitget Classic, Poloniex, Upbit Korea, Gate, HTX and BitMart. Review, recovery and order history keep the original budget separate from base fills and actual execution cost.
- BitMart supports reviewed spot market sells in the entered base quantity. Sibyl checks the current increment and pair limits and can recover the submission through its saved client ID, original size, and spot scope.
- HTX supports reviewed base-sized spot market sells. Sibyl checks current pair permissions and native sell-size limits and recovers uncertain submissions by the saved client ID on the verified spot wallet.
- Bitget Classic supports reviewed spot market sells in the entered base quantity. An uncertain submission can recover using its saved client ID and the original quantity from exact order details. Fill quantities and fees stay separate from the original size.
- Gate supports reviewed cash spot IOC market sells using the entered base quantity. Sibyl checks current pair rules and can recover uncertain submissions by the saved client text and original size, preserving partial fills and fees.
- CoinEx supports manual spot market buys and sells in the entered base quantity. Review and confirmation check current pair rules, and an uncertain submission can recover once both history scans verify the original currency, quantity and client ID.
- MEXC supports manual spot market buys and sells using the approved base quantity. Sibyl checks the selected pair's current API permissions and market sizing rules during review and rechecks eligibility before submission.
- MEXC market orders can recover after an uncertain submission when the exact client ID, original base quantity and zero original quote budget agree. Partial fills and fees use the same execution ledger as Account history.

- Bitstamp resting spot GTC limits can recover from an uncertain submission. Sibyl matches the saved client ID to fresh order status and verifies the original amount and limit price on the selected pair’s open-order list.

- Bitfinex adds manually reviewed cash `EXCHANGE MARKET` buys and sells, preserving signed base amounts and the saved integer client ID.
- Phemex adds manually reviewed `ByBase` spot IOC market buys and sells, without converting a buy into a quote budget.
- Crypto.com Exchange adds manually reviewed cash SPOT IOC market buys and sells using native base quantity and `client_oid`.
- Bitfinex market submissions with uncertain acknowledgements can recover through complete bounded cash-order scans using the saved cid and original signed size.
- Phemex market submissions with uncertain acknowledgements can recover by exact clOrdID and original base-sized IOC terms.
- Crypto.com market submissions with uncertain acknowledgements can recover by exact client_oid and verified original cash IOC quantity. Quote-budget or missing-size evidence remains uncertain.

- Crypto.com Exchange adds account-wide regular cash open-order discovery. Explicit native execution flags exclude margin, liquidation and advanced orders; absent scope evidence is excluded.
- Crypto.com recent terminal-order discovery uses selected pairs, fixed native day ranges and saved nanosecond splits for capped responses.
- Crypto.com ordinary cash GTC limits can recover uncertain submissions by exact saved `client_oid` and verified original terms, without repeating an order write.
- Crypto.com exact-order execution checks verify the native cash parent, account, instrument and direction. Native trade IDs and signed fee costs/rebates share the Account ledger; unverified fee-credit consumption remains unknown.
- Crypto.com selected-market Account history starts with seven days and overlaps one day on later passes. Exact-order reads cover at most thirty days since creation; missing parents, retention and saturated timestamp groups remain explicit coverage limits.

- Phemex adds selected-pair open spot order discovery. Trade requires exact pairs before queuing Phemex and shows that its open-order scope differs from account-wide snapshots.

- Phemex recent spot order discovery freezes creation bounds and saves native offset checkpoints across restart.

- Phemex base-sized spot GTC limits can recover uncertain submissions by exact saved clOrdID and original native order evidence.

- Phemex exact-order reconciliation imports native execution UUIDs, converts nanosecond source times without floating-point rounding and uses verified currency scales for fee costs. Quote budgets stay separate from executed quantities and costs.

- Phemex selected-market Account history starts with seven days, saves native pages and overlaps one day on later passes. Exact-order checks share its execution identities and corrections.

- Gate selected-market cash Account history verifies native parent-wallet scope and resumes fixed seven-day numbered queries. Point-card fees remain a review boundary.

- HTX selected-market spot Account history verifies the native wallet and parent orders, retains 48-hour range checkpoints and splits saturated execution timestamps. Unverified fee deductions remain unknown.

- Upbit Korea exact-order reconciliation imports individual execution UUIDs and checks the native trade count. Aggregate paid fees are not guessed into per-execution fees.

- Upbit Korea Account history checkpoints regular current open orders, recent creation-window closed orders and their execution details. It shares native IDs with exact-order checks; older closed-order coverage and per-fill fees remain incomplete.

- Gemini recent discovery uses its documented closed-order endpoint, including cancelled orders without fills. A full 500-order response reports a coverage limit rather than guessing timestamp continuation.

- Bitfinex adds account-wide ordinary cash open-order discovery. Margin, linked, expiring and flagged order instructions remain outside this discovery scope.

- Bitfinex recent-order discovery uses fixed creation-time windows and saved splits for capped responses. Historical partial fills show the cancelled remainder; native creation time is preserved separately from updates.

- Bitfinex GTC cash limits can recover uncertain submissions by saved int45 cid and verified API-origin terms. Both open and bounded closed matches are checked before attribution. Known orders can continue tracking through retained closed-order reads.

- Bitfinex exact-order reconciliation imports actual cash executions and reported fee currencies. Native wallet-effect signs become positive fee costs and negative rebates. The native order-trades endpoint covers executions up to ten days old.

- Bitfinex selected-market Account history freezes a 90-day cash-wallet query and saves capped-window splits across restart. Shared native IDs retain fee corrections without duplicate fills; missing cash-type evidence requires review.

- Poloniex exact-order execution checks verify the cash spot parent and share native trade/order identities and reported fees with Account history. Missing parent evidence stops for review.

- Poloniex selected-market Account history starts with seven days, saves native pageId checkpoints and overlaps one day on later passes. Batches retain at most 20 fills to bound parent-order checks.

- Upbit Korea adds regular open spot order discovery with saved numbered pages. Reserved orders and unknown markets are excluded.

- Upbit Korea recent closed-order discovery freezes the selected creation-time window and splits capped responses across restart. Saturated single timestamps show a coverage limit.

- Upbit Korea regular GTC limits can recover uncertain submissions through their saved identifier and verified original details. Quote budgets and limit prices are kept separate from actual executed funds.

- Poloniex adds account-wide open cash spot order discovery with restart-safe native ID checkpoints and explicit borrowed-order exclusions. Pending cancellations remain active until the exchange confirms a terminal state.

- Poloniex recent order discovery uses a frozen update-time window, preserving older orders changed recently. Trade and Settings show the cash-only scope and native history retention.

- Poloniex cash spot GTC limits can recover an uncertain submission through the exact saved client ID and verified original terms. The lookup reads existing orders without resubmitting them.

- BitMart v4 adds open and recent cash spot order discovery with explicit date bounds, restart-safe split windows and saturation limits. Open reads include older orders within available venue history.

- BitMart spot GTC limits can recover an uncertain submission by the saved client ID and verified original terms. Settings shows its short query window for API-cancelled orders that had no fills.

- BitMart exact-order reconciliation and resumable selected-market Account history share native trade/order IDs and reported fee observations. Imports start with a seven-day query and overlap one day on later passes.

- CoinEx adds account-wide open-order discovery and recent finished orders, with saved native page checkpoints and cash spot validation.

- CoinEx spot GTC limits can recover an uncertain submission through client-filtered pending orders and bounded finished-order history. Recovery waits for the complete lookup before attaching a native ID.

- CoinEx exact-order reconciliation and resumable Account history share native deal and order IDs, reported fee currencies and correction observations. History starts with a 30-day query and overlaps one day on later passes.

- CoinEx v2 partial-fill and cancellation states are normalized in the exchange client for consistent order monitoring. Settings and Broker help reflect the implemented coverage and CoinEx’s removal of cancelled orders that had no fills.

- Gate exact-order reconciliation validates the native cash spot parent and imports individual fills with native IDs and reported fees. Read windows and page checkpoints survive restart.

- HTX order discovery reads the verified spot wallet’s open orders and selected-pair recent history. Trade shows native history limits and resumes saved page/window checkpoints.

- HTX spot GTC limits can recover their native order ID using the saved client ID and verified original order details.

- HTX exact-order reconciliation validates the parent wallet and native execution identities. Unverified fee deductions stay unknown. Settings distinguishes these order reads from pending account-wide fill imports.

- Bitget Classic and MEXC spot limits can recover their native order ID by the saved client ID after an uncertain submission. The lookup verifies the order details before resuming tracking.

- MEXC order discovery adds read-only account-wide open orders and up to seven days of history for selected pairs. Saturated history responses split into smaller time windows.

- MEXC exact-order reconciliation and resumable Account history share native deal and order IDs. Both retain reported fee currencies and can preserve the two legs of a self-trade.

- Gemini order discovery imports account-wide open spot limit orders for read-only review. Trade shows its open-only scope.

- Gate order discovery imports open and recent finished cash spot orders across the account.

- Gate can recover uncertain spot GTC limits by saved client ID. A bounded finished-order check covers orders that left the pending list.

- Bitget Classic order discovery imports open and recent regular spot orders using native order-ID pagination.

- Bitget Classic can reconcile an order against its exact native fills. Account history and Trade share execution IDs, so checking both does not double-count fills.

- KuCoin Classic order discovery imports open spot orders across the account and recent orders for selected markets. The Trade sync form shows KuCoin's status-specific retention limits.

- Bitstamp can import account-wide open spot limit orders as read-only records for order and fill checks. Trade shows the open-only scope.

- Gemini spot GTC limit orders can recover their native order ID after a lost acknowledgment. Sibyl verifies the original order terms against the exact saved client ID before attaching the result.

- Trade can discover open and recent cash spot orders across a Bybit UTA account. It resumes saved pages after restart and discloses Bybit's tighter retention for canceled, rejected and deactivated orders.

- Bybit cash spot client-ID recovery checks realtime orders, then bounded history when needed. Orders recovered from history retain the verified native status immediately.

- KuCoin Classic cash spot client-ID recovery checks HF order details and falls back to the legacy namespace for older submissions.

- OKX cash spot market and GTC limit orders can recover a lost acknowledgment through their saved client order ID. Sibyl verifies the latest native result against the reviewed submission before attaching it. Uncertain outcomes remain visible after misses or mismatches.

- Trade can import account-wide OKX cash spot orders, including orders placed outside Sibyl. Native pagination resumes after restart, imported orders link to the existing fill ledger, and the sync form explains the shorter retention for unfilled cancellations.

- Gemini spot imports retain trade reversals in Account history and order reconciliation. Full busts remove the fill and fees from accounting totals. Manual and unverified breaks flag affected balance checks and net results for review. Earlier fill observations remain available.

- Trade and Account history show per-fill settlement reported by Coinbase Exchange Sandbox. Exchange strategies wait for reported settlement on filled terminal orders. Later settlement corrections reopen dependent execution and ownership checks.

- Historical sale funding can link an earlier reconciled buy, including fills from venue-discovered orders. Sibyl derives fee-adjusted acquisition basis, checks active reservations at approval and requires a new review when either linked fill changes. The user records why the units were still unmanaged.

- A reconciled sale with insufficient recorded ownership can be repaired using an explicitly asserted historical contribution from unmanaged holdings. The contribution is consumed by its linked sale and uses the execution price as its reference mark. The decision journal preserves the asserted basis, source note and each later revision alongside the native fill.

- Underfunded local releases can be repaired after a fill correction. Sibyl uses the units available at the release’s original checkpoint and caps any restoration at the amount originally approved. Repair receipts retain the original history, and unresolved venue sales show the exact shortfall.

- Strategy ownership repairs now support corrected handoff quantities. The review recalculates both sides at the original reference price, replays already executed sales, and records revised units and cash-flow values beside the original receipts. Sales or releases that exceed corrected ownership keep execution blocked.

- Strategy ownership can repair cost basis after an exchange corrects a fill, even after a descendant has sold part of the position or handed it to another run. The monitor previews revised basis and realized P&L. Approval preserves the original receipts, transfer quantities and cash flows, with a separate journal receipt on every affected run.

- Stopped exchange strategies can approve a bounded liquidation plan. A fixed sell floor and order/size/time limits apply to each child, and further sells wait for native fill and cancellation reconciliation. Global halt, restart and explicit stop withdraw future-sell authority while preserving submitted orders and journal evidence.

- Exchange strategies can approve historical prices for fees and rebates charged in another asset. The monitor shows the exact fill and candle evidence, retains receipts in the decision journal, and applies approved prices to budget and loss controls. Changed native fee facts pause further execution pending review.

- Exchange strategy monitors now show flow-adjusted lifetime gains and returns with dated ownership flows, exact venue marks and historical third-currency fee evidence. Reconciled flat terminal runs can be archived and restored while their journals and reconciliation stay available. Position ownership labels fills matched to a single recorded Sibyl manual order and links the source runs behind invalidated handoff receipts.

- Confirmed Bitcoin transactions offer **Verify inclusion**. Sibyl checks the header hash and recalculates the Merkle root locally. The completed Bitcoin Explorer scope and future chain research now appear separately on the roadmap.

- Historical Bitcoin block lookup in **Research → Block explorer** accepts a height or hash and pages transactions from the selected block. It shows indexer best-chain status, opens transactions in the inspector and exports the active page. Demo and native Explorer use the same contracts.

- Bybit same-UID wallet transfers in **Trade → Account history → Funding** show direction and both wallet types for movements crossing UNIFIED. Manual imports, optional pending updates, and recent sync retain native cursor progress and observed revisions. Cross-account pairing excludes these rows.

- Optional Theil–Sen comparison in **Markets → Correlation** overlays a robust return fit with OLS on the same aligned candles. Both betas and median absolute residuals are available in the chart, JSON export and native Analyst evidence.

- Bitcoin output watches in **Research → Block explorer** retain observed spend and block-inclusion changes in the local inbox with before/after evidence. Mainnet and Demo are separate. Watches support pause, resume and removal, preserve the last reliable reading during failures and pause on workspace recovery.

- Portfolio lab for 2–8 fixed-weight assets: exact same-quote/source common windows, residual cash, post-cost target sizing, interval or previous-close drift rebalancing and identical-input buy-and-hold/cash comparisons. Interactive region/range zoom, allocation and price/trade views, bounded markers/paged fills, cost/risk/source evidence, exports and checked offline reruns share the existing native Broker tools. Demo stays explicit; coordinated multi-asset execution and real-market acceptance remain pending.

- Optional semantic search cutoff calibration with separate owner-labeled fit/held-out questions, actual top-passage evidence and deterministic threshold selection. Explicit per-scope activation, complete corpus/index bindings, stale and concurrent-change abstention, safe stop/restart, raw comparison isolation and native Wiki/Reporter quality reads keep the filter inspectable. Active search returns one passage or none; this is empirical retrieval evidence, not answer confidence. Real-model and forward-quality acceptance remain pending.

- Native user-login service management for macOS launchd, Linux systemd user units and Windows Task Scheduler: preview/install/start/status/stop/restart/uninstall, marked definitions, exact launch receipts, explicit replacement and occupied-port checks. Stream-independent rotating logs, a lazy Settings status panel and native read-only Technician help keep OS process state distinct from API/worker readiness. Installation never starts immediately or removes workspace data; Windows hard-stop and real-platform acceptance limits remain explicit.
- Optional OpenAI/Mistral research embeddings through ProtoLink’s native OpenAIEmbedder, branded provider selection, separate encrypted keys and explicit permission for passage/query processing. A fixed-phrase probe precedes model selection; revision fences, strict model/batch/vector checks, single-attempt SDK requests and bounded responses protect existing citations/indexes. Keyword/local search stay available; hosted alias-weight verification, broader provider coverage and real-model acceptance remain explicit limitations.
- Native nonseasonal ARIMA(p,1,q) forecasting with bounded explicit orders, one training-only statsmodels fit shared across horizons and identical causal 90-close filtering for evaluation/inference. Actual convergence, iterations, native coefficients, AIC/BIC and likelihood accompany independent benchmark/coverage evidence. Reruns, rolling studies, portable local refits, retained candidate recalibration and native Chronos guidance keep the recipe; failed/constant-return fits are rejected. An optional weekly SARIMA recipe adds one seven-day autoregressive term, a distinct versioned engine, seasonal coefficient evidence and the same held-out comparisons. Other seasonal orders, exogenous inputs and wider market validation remain pending.
- Robust Huber forecasting with a real fixed-scale IRLS fit, training-only median/MAD target normalization, validated residual cutoff and actual convergence/downweight diagnostics. Chronological test/calibration, naive/drift comparisons, rolling studies, exact-input reruns, portable refits and explicit recalibration preserve its recipe. No extra ML dependency or automatic trading; feature leverage and future accuracy remain separate limitations.
- Provider quota evidence and read allowances: reviewed Binance Spot GET weights with observed minute IP ceilings, conservative Kraken key-scoped counters and Coinbase Exchange Sandbox public/private/fills buckets. Bounded quota waits precede native signing; Source health and native Technician tools distinguish app estimates, reported counters, unreviewed costs and deferrals. Native writes remain single-attempt and outside read admission; endpoint/tier coverage and live quota acceptance remain explicit gaps.
- Strategy Position ownership: on-demand native balance/dust checks across all same-base owners, separately reviewed manual adoption/release, original-basis handoff during new-run approval and immutable journal/CSV receipts. Local reference capital flows stay out of marked/shared trading profit; missing backing or corrected ancestor fills block attributed execution. Reviewed repair across executed descendants remains pending.
- Scheduled research briefings through all six checked private messaging routes, sharing alert destination cards and delivery review. Acceptance-time connection controls prevent paused/replaced recipients from inheriting a running report; revision-scoped withdrawal preserves new work. Native ProtoLink report execution, frozen model choices, exact provider IDs and local report retention remain intact. Telegram documents remain supported; other routes use bounded text.
- Optional private alert delivery through Discord, Slack, Signal, WhatsApp and email alongside Telegram. Checked destination cards bind future-only consent to the native recipient and connection revision; a shared durable outbox preserves provider-specific text bounds, exact acceptance IDs, reply-window limits, pause/cancellation uncertainty and provider-neutral receipt review. Native Technician help and the general pending inventory reflect implemented v2.4 foundations.
- Audited split/merged transfer groups with explicit same-asset fee conventions and exact principal allocation matrices. Atomic pair/group reservations, current funding-review fingerprints, immutable evidence and whole-group validation preserve known/unknown acquisition origins through cross-pair FIFO. A progressive preview/confirmation dialog and native read-only Accountant evidence explain every allocation; independent balance/return classification remains separate.
- Optional native Optuna TPE/random distribution search for built-in and explicitly trusted plugin strategies. Immutable source pins, common training warmups, explicit invalid/pruned trials, independent chronological tests, exact simulated executions, version-pinned replay and one-off local job receipts extend research without deploying parameters. Progressive controls, charts and native Broker evidence explain actual studies; missing optional dependencies remain explicit.
- Opt-in native CCXT Pro private order signals for Binance/Testnet, Coinbase Advanced, Kraken and OKX production cash spot. Persistent reconnect/restart wakeups and periodic backstops accelerate separately enabled REST readers while preserving pauses/backoff. Settings and native Broker evidence report actual signals/scheduling without stream-to-ledger writes, execution permissions or complete-history claims.
- Retained worker incidents sampled by an independent local observer, including actual blocked-event-loop detection, deduplicated attention/resumption notices, completion-based recovery, unresolved process boundaries and explicit observation gaps. Workspace history and native Technician evidence remain passive; no trading operation is cancelled or retried, and external uptime is not inferred.
- Opt-in private Telegram documents, local photo OCR and bounded whisper.cpp speech transcription. Fixed-origin byte-bounded downloads, consent revisions, independently checked image/audio bounds and owned cancellable children feed the existing research library. Native Sibyl/Wiki/Reporter requests use retained document IDs and citations; no image/audio LLM capability is implied. Settings expose actual dependency presence and keep original media/model paths out of agent prompts.
- Optional native ProtoLink research checkpoints with explicit continuation, human questions and exact-argument local-note approval. Frozen team credentials remain in a private encrypted snapshot; completed reports use cumulative native evidence, waits survive restart without paid replay, and restores quarantine stale cursors. Exact matching note observations reconcile native uncertainty without replaying the write. Ordinary chats and specialists remain read-only.
- WhatsApp Cloud API private text through an HMAC-verified bounded callback and explicitly configured Graph version, with reply-window guards and durable send outcomes. Paired IMAP/SMTP email uses verified TLS, a private subject phrase, read-only UID cursors, fixed recipients and standard-library clients. Setup hides saved secrets; provider live acceptance remains explicit.
- Private Discord bot DMs, Slack Socket Mode and a loopback signal-cli bridge, using direct protocol clients and native ProtoLink conversations. Shared encrypted settings, sender/recipient binding, post-commit acknowledgments, duplicate suppression, responsive Pause, actual provider-acceptance receipts and restore quarantine extend messaging without adding agent action permissions. Live service acceptance remains a deployment check.
- Exact-source forecast drift comparisons against training-only bins, non-overlapping recent returns, stale/gap/coverage gates and explicit candidate recalibration policies. Opt-in local schedules retain policy revisions, cooldowns and actual training outcomes; new numbered models retain independent test evidence and never replace their parent automatically. Chronos reads saved drift through native tools.
- Shared strategy exposure caps per account/base asset, optional 1–168-hour observed-loss windows, persistent release-bound latches and native-write admission checks. Optional entry-risk sizing uses the approved algorithm stop distance and fee reserve within existing budget/precision caps; it does not place a protective stop.
- Guarded manual GTC limit/cancel adapters for the eleven remaining configured production exchanges, with native base quantities, IDs, wallet scopes and time-in-force mappings. Actual SDK request tests cover buy/sell/cancel without placing orders. Market execution, recovery, exact-fill reconciliation, automatic strategies and live acceptance remain independent capabilities.
- Write-only same-account API credential replacement with inactivity/revision checks, retained account history, paused imports, cleared client/access state and a local audit. Explicit local vault rotation rewraps encrypted profiles with native MultiFernet, preserves authentication timestamps and supports interruption recovery across SQLite/key-file publication. Workspace controls expose opaque key IDs and actual audit dates; matching encrypted archives remain restorable.
- Durable local jobs with explicit domain handlers, paused defaults, one-off/recurring schedules, skip/once catch-up, persistent submission deduplication, cancellation without late success, retained receipts and restore quarantine. Workspace controls support bounded health checks, retained account calculations and explicit pinned-input forecast training; Technician can inspect outcomes without mutation tools.
- Across-pair account/asset FIFO with selected reporting units, retained historical conversion paths, third-currency fees/rebates and reviewed cross-account transfer lots. Unknown basis, missing prices, funding scope and approximate candle marks remain explicit. Independent audited opening assets, correction-aware invalidation, CSV export and native Accountant evidence are available in Trade → Account history → Performance.
- Append-only normalized fill revisions committed atomically with shared fills/import checkpoints. Identical imports remain idempotent; older records receive labeled retained baselines rather than fabricated correction history.
- Concise native Technician setup evidence with optional full per-feature limitations, keeping ordinary coordinator setup requests within the existing model context budget.

## [2.3.0] - 2026-11-10

:::note[Release summary]

Markets adds live Binance, Kraken and Coinbase previews, with clear source/interval limits and REST fallback. Trade gains reviewed native Binance conditional/OCO orders and unfilled replacement. Research expands with comparable strategy references, nested validation, custom Python research plugins, Granger lag analysis, continuous position-carrying replay, portable ridge/neural forecasts with optional causal features, and saved retrieval-quality evaluations. Account adds observed-history basket risk and hourly volatility/tail watches alongside concentration metrics. Bitstamp/Gemini fill imports, protected inbox retention/export, process/latency diagnostics, content-free workspace health reports and Telegram notification/conversation review extend local operations. Native read-only ProtoLink tools explain the saved evidence and controls throughout. ProtoLink 0.8.4 adds safe streamed answers, native progress and usage rollups, bounded admission and retained run subscriptions.

:::

### Added

- Shared native Wiki/Reporter research tools, schema-driven query/pagination bounds and correctable missing evaluation selections. Static guides/methodology use ProtoLink inline execution while domain reads keep bounded workers. Consultation cards use native lifecycle classification and avoid per-token database writes; agent factories and tool contracts have clearer docstrings.

- ProtoLink 0.8.4 native answer-only streaming for API/local JSON-mode and native providers, typed public activity, shared Markdown, replacement/final updates and authoritative saved replies. Remove Sibyl's answer projector, model-protocol flag, raw activity classifier and semaphore. Native FIFO admission bounds roots/waiters and exposes queue state; native usage separates reported/estimated/unknown root and child calls. Retained read-only subscriptions add independent cursors, explicit gaps and deletion guards; group submission IDs remain process-local, without exactly-once or durable-resumption claims.

- Workspace health reports: an explicit bounded read-only SQLite quick check, allowlisted runtime/resource/worker summaries, JSON download without credentials or private content, and passive Technician access to the last report.

- Trusted local Python strategy plugins for historical backtests: explicit installed entry-point allowlists, bounded manifests/controls, immutable prefix-only observations, shared next-open cost simulation, source-revision pins, retained inputs/decision fingerprints, offline reruns, charts/exports and native read-only Broker evidence. An installable momentum example is included; plugin jobs/optimization and Freqtrade remain pending.
- Markets Granger lag analysis with an explicit one-to-five lag order, reference-first bidirectional tests, consecutive return windows, training-only classical F/Bonferroni evidence, independent later-target MAE comparisons, residual diagnostics, source-labeled UI/JSON export and native Analyst context. Inference assumptions and the distinction between lag predictability and causation remain explicit.

- Optional trained small neural forecasts: an eight-unit tanh network fitted locally with fixed-seed Adam, training-only normalization, chronological calibration and independent test/rolling benchmarks. The UI exposes real training loss, numerical family and bounded portable refits; ridge remains the default.
- Opt-in hourly historical basket-risk watches for annualized volatility and daily 95% expected shortfall, using up to eight currently held assets, exact-source conversion history, complete fresh valuation, clear subset labels, hysteresis and retained inputs. These descriptive watches never enforce trading policy or guarantee future losses.
- Optional Telegram `.txt` documents for long conversation replies and scheduled research briefings, sent with direct HTTP multipart uploads. Complete UTF-8 content is capped at 64 KiB; actual confirmations, uncertainty, rate limits, original recipient binding and unsent withdrawal reuse the existing durable outboxes.

- Coinbase Advanced Trade public ticker previews and native five-minute candles through the existing bounded stream lifecycle. Exact spot IDs, connection-wide sequence checks including subscription acknowledgments, sanitized rejection, public USDC-alias refusal and same-source REST fallback preserve attribution. A bounded actual unauthenticated BTC-USD ticker/candle observation passed through the production transport/parser.
- Optional continuous single-market walk-forward deployment replay carrying cash, units and entry cost through parameter updates, with actual fills/fees, global trade cap, transition balances, fixed-setting comparison and retained independent-window scores. This historical replay starts no live strategy.
- Explicit saved Account basket-risk studies with current-value weights, observed inverse/bridge history, a common consecutive daily suffix, sample covariance/correlation, volatility, historical VaR/shortfall, variance contributions, hypothetical paths, bounded work/storage and full input export. Subset coverage and dated evidence stay visible; Accountant reads saved results through native ProtoLink tools.
- Telegram conversation-reply review reusing the notification review contract: grouped chunks, original recorded targets, unknown legacy identity disclosure, exact text inspection, atomic unsent withdrawal and separate bounded user acknowledgments. No review action resends or reruns inference. Emoji chunks now respect native UTF-16 limits.

- Optional nested strategy validation scores fixed candidates across inner chronological windows wholly inside each outer training prefix, retaining per-window metrics, deterministic selection, work budgets, independent outer tests and native Broker evidence.
- A richer causal forecast recipe adds six trailing-price trend/volatility statistics to return lags. Train-only scaling, purged evaluation, rolling studies, exact reruns, prospective forecasts and portable refits retain the selected recipe; legacy returns-only artifacts remain unchanged.
- An owner-labeled Research retrieval-quality lab with saved suites, keyword/semantic/hybrid comparisons, pinned corpus/index evidence, precision/recall/MRR/nDCG/hit-rate metrics, query rankings, exact citations, export, Stop and restart interruption. Wiki/Reporter read saved results through native ProtoLink tools; scores do not establish answer confidence.
- Telegram alert/briefing delivery review with explicit queued-text/target inspection, withdrawal of unsent remainders, stale-review protection and separate bounded user acknowledgments. Confirmed native outcomes are preserved; no review action resends a message. Technician receives compact read-only outcomes without private message bodies.

- Shared, on-demand Binance production/Testnet public ticker and candle WebSockets, bounded viewer queues, validated source/environment selection, reconnect/backoff, freshness states, background-tab cleanup and authenticated browser display streams. Closed-candle analysis and execution remain on their existing REST paths.
- Native stop-loss and take-profit GTC limits, with separate trigger/limit validation and exact conditional recovery matching. Per-instrument permissions and the Settings capability inventory reflect implemented paths.
- Durable native two-leg OCO reviews, one-quantity semantics, typed list confirmation, independent child status/fill reconciliation and exact child-ID recovery after uncertain list submission. Demo and other adapters do not emulate these orders.
- Separately reviewed, wholly unfilled manual-limit replacement through native STOP_ON_FAILURE/ONLY_NEW requests. Retain both records, estimated reservation release, a durable compound-command latch and conservative uncertainty; cancellation and replacement are explicitly non-atomic.
- Progressive OCO entry, conditional fields and eligible order-monitor replacement controls. Native read-only Analyst stream evidence and Broker OCO/trigger/replacement evidence, plus updated typed page help.
- A bounded, opt-in native advanced-order Testnet acceptance runner with isolated encrypted state, endpoint/notional gates, controlled OCO response-loss recovery and optional fill/cancel observation. Deterministic tests cover concurrency, restart, partial-fill races, SDK request fields and stream lifecycle.

- Cost-aware buy-and-hold, cash, scheduled-installment and 50/50 asset/cash backtest references over the exact strategy evaluation window, with a selectable equity overlay, configurable candle cadence, fees, returns, drawdowns and disclosed assumptions. Older saved runs remain readable.
- Portable bounded JSON forecast bundles containing the full frozen input and recipe. Imports verify integrity, refit locally, deduplicate and retain an explicitly unverified import namespace; forecasts and prospective outcomes are not copied. Model archive/restore retains outputs and evaluations and does not silently stop existing monitors.
- Authenticated inbox JSON/CSV exports with kind and UTC date filters, explicit truncation, and opt-in age retention for read notices. Bounded cleanup protects unread records, unfinished delivery evidence and unprocessed enabled delivery cursors. Monotonic notification sequences preserve future delivery admission after cleanup.
- Lightweight current-Python-process CPU, resident memory, thread count, database/WAL size, free workspace-volume space and process uptime in Workspace. Saved provider read history adds fixed latency histograms, p50/p95 upper bounds and sample coverage across restarts; historical reads without buckets remain visibly partial.
- Native read-only Broker/Chronos/Technician evidence and page help for the new research, library and history controls.

- Bitstamp selected-market imports using native transaction IDs and Gemini millisecond-boundary imports with retained edge identities, durable restart checkpoints and native-currency fees. Embedded native order details feed exact-order reconciliation for both. Saturated Gemini timestamp groups, reversal flags and missing identity/side evidence stop for review instead of inventing complete coverage. Settings reflects implemented support; private-account acceptance remains outstanding.
- Kraken v2 public ticker/OHLC previews through the shared bounded stream lifecycle, supported native intervals, explicit provider/receipt timing, historical-snapshot rejection and rejection/REST-fallback states. Receipt timing does not establish last-trade freshness; no execution or indicator path consumes forming candles.
- Unsigned sample distance correlation with a 360-observation work bound, explicit undefined coefficients, and same-interval log-return OLS beta/intercept/R²/residual summaries, scatter inspection and export. Analyst receives exact comparison selections through native request context and offers compact typed relationship evidence.
- Whole-basket asset HHI, effective asset count and largest/top-three value shares in Account, with no score for incomplete coverage. Optional fixed-account HHI/top-three alerts reuse fresh complete valuations, hysteresis, cooldowns, saved evidence and existing Telegram delivery. Accountant/Technician explain the implemented scope.

### Fixed

- Module chats retain a clear request-level working status after tools complete, with elapsed time, subtle activity indication and an explanation that the final reply is still pending.

- Agent dialogs, Sibyl replies and consultation answers now render Markdown headings, lists, tables, links and code instead of showing raw formatting. Raw HTML is excluded and generated images are not fetched automatically.

- Correlations deep links now select the requested panel. Factual Ask dialogs follow the selected Granger order or saved custom/built-in backtest instead of returning unrelated market or default-strategy summaries.

- Constant-series correlations now remain unavailable instead of displaying fabricated zero coefficients. Return comparisons require adjacent selected intervals and never bridge missing candles.
- Preserve newer verified native fill/status observations when a delayed or lost single-order/OCO submission acknowledgment arrives. Group uncertainty cannot overwrite an independently recovered child.

### Verification

On November 6, 2026, actual public ticker events were observed from production and Testnet streams. In a separate virtual-fund Testnet workspace, conditional limit submission/cancellation, OCO child recovery after deliberately discarding a successful response, sibling cancellation, native replacement and duplicate approval identity passed. A marketable limit filled before cancellation; this is not intermediate partial-fill or genuine outage acceptance. No production order was submitted.

## [2.2.0] - 2026-11-07

:::note[Release summary]

Sibyl gains saved investigations and scheduled AI briefings, with inspectable specialist evidence and optional Telegram delivery. A new research library supports document imports and optional local semantic search, while Account performance estimates, live forecast scorecards, rolling forecast evaluation and Bitcoin output-spend checks deepen the analysis tools.

Order/fill notifications, background-worker diagnostics and encrypted workspace backup and recovery make everyday operation easier to inspect and manage.

:::

### Added

- Measured Account investment-performance periods with fresh opening/closing valuations, source-bound funding reviews, explicit/manual external-flow assertions, coverage gates, per-account/combined Modified Dietz estimates, audit/export and native Accountant evidence. Historical conversion automation and provider-verified full accounting remain outside this workflow.
- Live forecast scorecards for predictions saved before their targets, exact-source observed daily closes, versioned actual-price corrections, equal-horizon naïve/drift comparisons, pause/resume, explicit feed refresh, JSON exports and native Chronos tools. Missing prices and historical/Demo predictions cannot become live evidence.
- Per-account order/fill notifications with atomic observed-change receipts, future-only cursors, partial-fill/cancellation/error/correction categories, inbox history, retention-gap handling, native Broker evidence and optional existing Telegram delivery.
- Optional local Ollama embeddings in **Research → My research**, with explicit model checks, bounded checkpointed indexing, partial-coverage reporting, cosine search and keyword/semantic rank fusion. Exact source citations survive retrieval; deletion and reindexing invalidate vectors. Wiki and Reporter use native typed retrieval/status tools. Chat settings stay independent; broader real-model relevance evaluation and hosted embedding providers remain pending.
- Historical rolling forecast evaluation with expanding/fixed training windows, fresh causal ridge fits and calibration per fold, purged boundaries, pooled naïve/drift comparisons, saved reproducible reports, per-window charts and JSON exports. Chronos reads selected reports through native ProtoLink tools; training and evaluation share bounded admission. No automatic model selection, deployment or recalibration is added.
- Bitcoin output-spend checks in **Research → Block explorer**, with explicit per-page refresh, confirmed/pending/unspent/unknown states, spending-transaction navigation, dated JSON exports, deterministic Demo examples and a native read-only Explorer tool. Failed checks never imply unspent funds; spendability and independent chain verification remain outside scope.
- **Research → My research**: bounded PDF/text/Markdown imports, original retention, attributed exact passages, lexical search across uploads and retained news, source management and changed-citation protection. Wiki and Reporter expose native read-only library tools; search/reading also work without an LLM.
- Background-worker supervision with actual iteration times, duration/deadline states, sanitized fault history, explicit storage retries, cancellation/draining and an app-wide attention notice. Workspace settings exposes current progress; Technician can inspect it through a native tool.
- Passphrase-encrypted local workspace archives with authenticated inspection, download/import, SQLite online snapshots and non-destructive restore into a new directory. Recovery starts with workers/exchange execution paused, accounts inactive, strategy/calendar pauses and pending-message quarantine; explicit review and restart are required. Installed-package smoke coverage exercises isolated research, worker diagnostics and encrypted recovery.
- Saved investigations in **Sibyl → Investigations**: reusable questions, progressive starting-context controls, native specialist collaboration, structured findings, uncertainty and follow-up questions.
- Versioned reruns with fresh conversations and frozen team-model choices, consultation progress, exact-request Stop, restart interruption, saved history, side-by-side comparison and JSON export.
- Inspectable source receipts from retained native ProtoLink evidence, with actual tool attribution, source links, retrieval times, bounded previews and fingerprints. Invalid structured answers or invented tool citations fail explicitly; uncited interpretations remain labeled.
- Native read-only Sibyl tools for finding previous investigations, reading dated reports and inspecting actual briefing calendars/delivery outcomes, with setup help separated from observations.
- Daily/weekly investigation briefings with local time-zone/DST rules, pause/resume/edit/archive controls, extra run-now actions, frozen queued team models, missed-time handling and schedule-specific report retention. No inference backlog is replayed after restart.
- Opt-in Telegram briefing summaries or fuller reports through the existing direct-HTTP client, bound to the explicitly reviewed bot/private user. Durable message-part receipts, rate-limit retries, expiry and conservative uncertain-send handling keep delivery inspectable.
- User/developer briefing guides, progressive calendar controls and delivery history, plus native collaboration, concurrent admission, privacy, restart, retention and mock-transport acceptance tests.

- Opt-in Telegram delivery for price, account-risk, strategy and connection alert rules, with future-only cursors, explicitly checked recipients, cooldown suppression and observation-based expiry.
- Per-rule delivery editors and a shared Delivery history tab with confirmed part counts, failure/suppression reasons and pause controls. Shared outbox admission and restart tests preserve briefing behavior; Technician setup help explains the new workflow.
- A developer agent-evaluation command using native ProtoLink cases, repeated runs, actual specialist tool evidence, scope/link/number checks and baseline score comparisons. Isolated local-model fixtures cover missing accounts/models, explicit market selection, native consultations and an untrusted news excerpt; model-specific failures remain recorded.
- Native correctable selection errors for removed articles, trained models, strategy runs and saved investigations/calendars, with useful next steps and focused acceptance tests. Agent help explains opt-in alert delivery.

### Fixed

- Make the investigation credential-privacy test independent of optional OpenAI SDK installation. Drain automatic workers before forecast and strategy tests that advance fake clocks manually, removing CI timing races without weakening runtime guards.
- Fix repository-helper imports during CI test collection by setting pytest’s checkout-root import path explicitly. Name application, release-package, installed-platform and documentation jobs/steps by their purpose.
- Replace the large Account summary cards and stacked pricing warnings with a compact metric strip and one accessible warning disclosure. Keep partial values, excluded asset counts, shared valuation-feed attribution and workspace strategy scope explicit; update Accountant help and the Account guide.
- Make the account-sync API test wait for asynchronous completion when the background worker already owns the import slot, avoiding a timing-dependent failure.
- Label retained exchange strategy summaries with their actual environment instead of describing every selected run as paper execution; leave unavailable equity explicit and distinguish the mixed saved-run catalog. Record paper mode when creating virtual runs. Reject investigation/calendar mismatches instead of returning another investigation's schedule.

## [2.1.0] - 2026-11-01

:::note[Release summary]

Chronos gains its first trained forecasting workflow: reproducible daily inputs, versioned numerical models, chronological evaluation and saved forecasts. Explorer adds public Bitcoin transaction and address inspection. Strategy research adds reproducible seeded random search with recorded candidate plans and chronological evaluation. These workflows keep source attribution, optional Demo input and implementation limits visible.

:::

### Added

- Complete Python wheels and source archives containing the built React dashboard, with installed-resource lookup and source-checkout development support. The launcher adds version, port, workspace, environment-file, dashboard override and readiness-based browser-opening options.
- A Python-package distribution workflow with isolated installed-app checks on Linux, Windows, Apple Silicon and Intel. Manual runs produce reviewable artifacts; published GitHub Releases receive the wheel, source archive, locked runtime requirements and checksum manifest after checks pass. No extra repository or registry is required.
- One release-version command synchronizes Python/npm metadata and lock entries without changing dependencies. Current docs headings and package commands derive their version from metadata; historical release notes remain fixed.

- A modular Python `forecasting/` engine for direct autoregressive ridge models. It fits daily log-return lags with NumPy, without new ML dependencies or startup model downloads.
- Current-feed training from 360–720 closed daily candles and offline training from immutable daily datasets with up to 5,000 observations. The smaller Demo action uses synthetic input through the same numerical pipeline without changing account or source settings.
- Chronological 60/20/20 training, calibration and test partitions, with targets crossing a boundary excluded. Feature scaling, coefficients and benchmark drift use training data only; empirical band widths are fixed before independent testing.
- Per-horizon MAE, RMSE, MAPE, naïve/drift comparisons, MAE skill and observed band coverage. Negative skill remains visible, and overlapping multi-day targets are disclosed.
- Nominal 90% empirical bands from calibration log errors and descriptive counts of lag features outside training ranges. Neither provides a guaranteed future coverage rate or calibrated regime-change detection.
- A bounded JSON model registry with numbered versions, engine/NumPy provenance, source/input/artifact fingerprints and exact-input reruns that preserve previous versions.
- Explicit forecasts from saved input or the original matching market feed, with observation dates, stale-input labels and the latest twenty saved outputs per model. Retained observation windows and result fingerprints support offline inspection and JSON export.
- A Trained models workspace with progressive model settings, source/environment badges, partition summaries, held-out price charts, metrics, forecast charts and model/evidence exports.
- Native typed Chronos tools for finding model versions, inspecting evaluation and reading selected saved forecasts. Page Ask dialogs and Sibyl consultations use the same registry and evidence; training and persistence remain explicit application actions.
- User/developer forecasting guides and refreshed implementation coverage, with remaining model families, rolling evaluation and calibrated drift monitoring kept on the pending checklist.
- Bitcoin mainnet transaction/address lookup through a dedicated read-only backend package and the public mempool.space indexer. Checksummed mainnet identifiers are validated before requests; no API key or exchange connection is required.
- Transaction inclusion/confirmation observations, exact satoshi fees and sat/vB, available previous-output evidence, coinbase handling and paged inputs/outputs. Address reports separate confirmed totals from pending changes and offer cursor-based confirmed history plus bounded pending activity.
- An in-page Bitcoin lookup with source/time labels, explicit synthetic Demo examples, linked reference navigation, JSON observation exports and contextual Explorer conversations. Native typed ProtoLink tools expose the same lookup and activity evidence to Explorer and Sibyl.
- Bitcoin user/developer guides covering public-query privacy, non-atomic chain observations, missing evidence, pagination/response bounds and the distinction between an address and an owner's complete wallet.
- Seeded finite random search for strategy validation: up to four indicator parameters and eight explicit values each, sampling at most sixteen distinct candidates from up to 4,096 combinations. The existing chronological train/test and 60,000-bar work limits remain in force.
- Price-independent, versioned candidate plans with seed, sampled space indices, coverage, recipe/plan fingerprints and complete-space parameter validation. A mismatched saved plan refuses exact-study replay instead of silently changing candidates.
- Progressive random-search controls, evaluated-candidate tables and sampling evidence in saved studies/exports and Broker's existing native ProtoLink report tool. Grid and fixed-setting workflows remain available; Bayesian/distribution-based optimization and nested validation remain pending.

### Changed

- Keep agent declarations at the top level of `agents/` and organize shared runtime, model, request and presentation code under `agents/utils/`. Update application imports, scripts, tests and developer documentation to the new layout.

- Group services into domain subpackages for accounts, markets, portfolio, trading, funding, transfers, research, alerts and workspace settings. Consolidate funding imports with the existing funding workers and update all callers and documentation.

- Installed apps use a stable per-user data directory unless an explicit environment/CLI path is set. Source checkouts retain their repository `.sibyl`, including without an environment file. Docker installs a normal complete package; the existing source-build Compose setup remains available. Homebrew and prebuilt registry images are deferred independently of package publication.

- Give the documentation a full-width landing page with an animated crystal ball, exchange and AI-provider marks, and direct paths into the guides. Refresh guide typography, navigation, tables and reading layouts; illustration motion can be paused and respects reduced-motion preferences. Fonts and integration artwork are served locally.
- Refine the crystal-ball illustration with intersecting perspective orbits, compact tiles for nine integrations including Gemini, DeepSeek and Bybit, provider marks that pass in front of and behind the glass, fading provider-colored trails, moving reflections, soft depth shading and opal edge lighting. Motion stays lightweight and shares the existing pause and reduced-motion controls.
- Split documentation navigation into Getting started, User guide and Developers, with dedicated sidebars and guide/developer overview pages. Welcome belongs to Getting started; chapter links stay visible without category dropdowns.

- Show the complete exchange catalog, hosted/local AI choices and messaging availability on the documentation homepage. Add illustrated introductions and reading paths to Getting started and key user/developer guides, plus a visual explanation of technical-bias weights. Clarify current source/Docker installation paths and record proposed distribution methods separately.
- Forecasting now opens the trained-model workspace; the existing untrained log-return projection remains available under Statistical baseline with its original API contract.
- Align application, Python/npm package metadata and documentation branding at v2.1.0.

### Fixed

- Normalize Windows path separators when deciding whether to serve the dashboard fallback. Missing API routes and assets keep their 404 responses on every platform, while dashboard deep links still open normally.

- Packaged dashboard documentation links open the public site instead of requiring a local Docusaurus server; development builds keep the local preview.

- Give the homepage gradient heading enough space for its descenders so “See the bigger picture.” renders without cropped letters.

- Replace the approximate DeepSeek marks in the documentation and dashboard with the official whale SVG, served locally with its original proportions and source attribution.

### Scope

This is the initial trained model family, not LSTM/ARIMA or pretrained Chronos weights. Independent historical test results do not establish profitable trading or future calibration. Automatic recalibration, monitored drift, richer model families and larger model lifecycle management remain pending. Bitcoin research trusts a public indexer; it does not aggregate complete wallets, verify spendability/chain proofs or broadcast transactions. No exchange-execution or agent mutation permissions are added.

## [2.0.0] - 2026-10-28

:::note[Release summary]

A major upgrade to Sibyl: a complete connected crypto workspace with a React interface, modular Python backend and a native ProtoLink AI team. Accounts, market analysis, strategy research, reviewed spot execution and source-linked research come together in one application you can run locally.

This release establishes the current product baseline, with explicit provider coverage, optional Demo previews and documented implementation boundaries.

:::

### Added

#### Workspace and connected accounts

- A React dashboard with a floating navigation dock, focused module pages, contextual AI dialogs, responsive layouts and progressive advanced controls.
- Combined, exchange and individual-account portfolio views, allocation and holdings filters, free/reserved balances, valuation history and CSV exports.
- Twenty production exchange adapters through a shared `ExchangeClient` interface, dedicated Binance Spot Testnet and Coinbase Exchange Sandbox clients, and an offline `DemoClient` using the same domain APIs.
- Searchable exchange setup with provider logos, required credential fields and implementation-based account, trading, history, market-data and automation indicators.
- Explicit account activation: fresh workspaces have no active accounts, multiple exchange accounts can be active together, and activating an exchange disables the optional Demo account.
- Exact direct, inverse and short-route held-asset valuation, with observed stablecoin/fiat conversions, timestamps, incomplete coverage and visible unpriced assets.

#### Markets and reusable data

- Searchable spot pairs, configurable per-source watchlists, public exchange feeds, saved account environments and supported CoinGecko/CryptoCompare API sources.
- Interactive line and candlestick charts with indicators, OHLCV inspection, volume, drag-region zoom, panning, a navigator and CSV export.
- Backend-calculated returns, trend/momentum, volatility, drawdowns, tail-risk and volume statistics, correlations and a versioned, explainable technical-bias score.
- Persistent source-specific candle history, reviewed resumable backfills, coverage-gap inspection, retention controls and immutable research datasets.
- Shared read admission, bounded concurrency, cooldowns and retained provider-read diagnostics, separating observed connectivity from quote freshness.

#### Trade, history and accounting

- Reviewed spot market and GTC limit orders, cancellation and persisted partial-fill/status monitoring on the documented provider allowlist. Gemini supports GTC limits and cancellation only.
- A persistent Demo wallet with virtual reservations, resting limit matching, cancellations and simulated fills.
- Native order/fill reconciliation, bounded client-ID recovery for uncertain submissions and read-only open/recent order discovery on supported clients.
- Durable selected-market fill imports, incremental checkpoints, pause/resume, rescans and native-currency fee evidence.
- Retained market-level FIFO performance, audited opening inventory and optional current marks, with unresolved cost and coverage kept explicit.
- Binance crypto funding imports, Kraken posted deposit/withdrawal/transfer ledger imports and Bybit master-UID on-chain withdrawal imports.
- Opt-in pending-record updates and rolling recent-history scans, with resumable pages, source-change guards, observed funding versions and persistent fetched-window gaps.
- Audited own-account transfer review and eligible original-lot carryover, including explicit same-asset fee allocations.
- Saved native-asset balance checkpoints, comparisons with retained trades/fees/eligible funding, funding-effect reviews and downloadable evidence.

#### Strategy studio

- Six configurable algorithms: EMA Crossover, RSI Reversion, Bollinger Bands, Bollinger Surge, Impulse Breakout and Quantum Momentum.
- Deterministic historical simulation with fees/slippage, price-chart execution markers, equity and cost-aware buy-and-hold comparisons, drawdowns, trade-level accounting and performance metrics.
- Saved immutable inputs, compatible experiment comparison, exact-input reruns and full evidence exports.
- Bounded grid search, chronological holdouts and expanding walk-forward validation with retained training rankings and independent test-window results.
- Persistent isolated paper runs with price/equity/drawdown monitoring, decision journals, skipped-signal reasons and lifecycle controls.
- Separately approved exchange strategies for nine provider/environment variants, with account-bound allocations, price-capped GTC orders, fill-derived ownership and paused restart recovery.
- Reviewed stop/cancel and position-exit flows, optional order lifetimes, per-order limits, a durable global submission halt and opt-in shared exposure/observed UTC daily-loss policies.

#### Sibyl and the AI team

- A dedicated Sibyl chat that discovers and consults ten registered specialists through native ProtoLink discovery and delegation.
- Individual agent files, system prompts, typed read-only tools and topic-based page help for Accountant, Analyst, Broker, Chronos, Reporter, Technician, Wiki, Explorer, Equity Analyst and Oracle.
- Contextual specialist dialogs, saved conversations, live tool/consultation activity, request-specific Stop, retained outcomes and inspectable native run evidence.
- Native ProtoLink 0.8.3 lifecycle, bounded threaded tool execution, lazy request-local model factories, frozen team model selection, private dependencies, conversation storage and correlated reports.
- API/local provider selection, model presets and custom IDs, encrypted provider profiles and optional per-agent model overrides.
- Ollama server/model detection, setup guidance and explicit Start/Stop controls for a server started by Sibyl.
- A direct-HTTP Telegram client with encrypted bot configuration, private-user binding, polling, conversation mapping and durable delivery outcomes.
- Clearly unavailable setup previews for WhatsApp, Discord, Slack, Signal and Email.

#### News, research and forecasting

- Public publisher collectors for CoinDesk, Cointelegraph, Decrypt, The Block and CryptoSlate; optional CryptoSlate website collection and NewsAPI access.
- A retained deduplicated news archive, source health, publisher/asset/date/search filters, excerpt summaries, VADER text-polarity distributions and trends, and links to full articles at the publisher.
- An attributed Alternative.me Fear & Greed index with dated comparisons and explicit stale/unavailable states.
- Twenty backend-fetched crypto project profiles with CoinPaprika information, attributed Wikipedia history excerpts and source links, plus a curated concept glossary.
- Recent Bitcoin block inspection and optional equity quotes, adjusted price history, company information and descriptive statistics.
- Chronos log-return forecast baselines and theoretical uncertainty bands, explicitly labeled untrained.

#### Alerts, documentation and deployment

- Persistent price-level/crossing rules, strategy lifecycle subscriptions, recorded connection-failure watches and fixed-account value/concentration/observed-drawdown alerts.
- A local notification inbox with retained evidence, unread state, review links and revision-checked alert controls.
- Unified Settings sections for Exchanges, AI models, News, Market data, Messaging and Workspace.
- Docusaurus installation, user, security, API, architecture, testing and deployment guides, plus an audited implementation checklist and Coming soon inventory.
- Locked Python/npm dependencies, a combined dashboard/API container, Docker Compose configuration and automated backend, frontend and documentation checks.

### Changed

- Establish React and FastAPI as the application interface and API, with domain logic in modular Python packages.
- Run every module assistant through ProtoLink primitives; use domain tools for evidence and keep execution in the reviewed trading pipeline.
- Treat Demo as an explicit optional preview, with source and environment labels across account, market, trading and research workflows.
- Derive exchange capability indicators from implemented features and document authenticated acceptance separately from adapter support.

### Fixed

- Explain Telegram's bot-token and personal-user-ID fields, validate incomplete setup without silently disabling Save, and show why Check/Enable require a saved connection.
- Fold saved Telegram credentials behind Edit, distinguish listening/paused/setup states with ambient activity, clarify Enable/Pause/Resume and separate complete replies from sent message parts.
- Keep scripted model-configuration tests independent of optional provider SDK installation, while verifying that missing SDKs still report an unavailable setup.

### Security

- Store exchange, model and messaging credentials encrypted in the backend's local Fernet vault; never return them through public APIs or agent tools.
- Keep exchange submissions disabled by default. Manual and automated execution require their applicable server flags, account permissions and scoped review/approval.
- Retain uncertain native writes without automatic resubmission; reconcile retained order and execution evidence before further action.
- Require an API token for non-loopback binding and document the one-user, one-worker deployment boundary.

### Release scope

Implementation is provider-specific. Recorded acceptance includes Binance/Coinbase account reads, bounded Binance funding reads and scoped Binance Testnet order/strategy lifecycles. Broader authenticated execution, live correction scenarios and venue-specific failure acceptance remain pending; see the [acceptance record](developers/exchange-acceptance.md).

The technical-bias score measures rule-based direction. News sentiment describes supplied text. Chronos is an untrained baseline. These outputs retain their assumptions and evidence rather than claiming calibrated predictions.

The [feature coverage](guides/feature-coverage.md) and [pending checklist](developers/backend-roadmap.md) track remaining work, including broader reconciliation, conditional orders, WebSockets, trained forecasting, RAG, additional messaging clients and deferred multi-user hosting.

---

## Version 1.0

The original Python/Streamlit dashboard is preserved in [nMaroulis/sibyl-streamlit](https://github.com/nMaroulis/sibyl-streamlit), including its exchange overview, strategy planning/backtesting, market analysis, forecasting, research and AI-assistant modules. It is maintained separately from the v2.0.0 application baseline documented here.
