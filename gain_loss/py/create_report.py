#!/usr/bin/env python3

import csv
import html
from collections import defaultdict, deque
from datetime import datetime, timedelta
import re
import sys
from pathlib import Path
import webbrowser

try:
    import yfinance as yf
except ImportError:  # pragma: no cover - runtime dependency check
    yf = None

BASE_DIR = Path("/home/dev/stock/gain_loss")
OUTPUT_DIR = BASE_DIR / "output"
INPUT_FILE = OUTPUT_DIR / "gain_loss.csv"
TRANSACTIONS_FILE = OUTPUT_DIR / "transactions.csv"
POSITIONS_FILE = OUTPUT_DIR / "positions.csv"
OUTPUT_FILE = OUTPUT_DIR / "gain_loss.html"


def esc(value):
    return html.escape(str(value))


def fmt_signed_money(value):
    value = float(value)
    if value < 0:
        return f"({abs(value):,.2f})"
    return f"{value:,.2f}"


def fmt_total(value):
    value = float(value)
    if value < 0:
        return f"({abs(value):,.2f})"
    return f"{value:,.2f}"


def fmt_percent(value):
  value = float(value)
  return f"{value * 100:,.2f}%"


def parse_txn_date(value):
  text = str(value or "")
  match = re.search(r"\d{1,2}/\d{1,2}/\d{4}", text)
  if not match:
    return None
  return datetime.strptime(match.group(0), "%m/%d/%Y").date()


def parse_period_arg(value):
    value = str(value or "").strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def parse_money(value):
  text = str(value or "").strip().replace("$", "").replace(",", "")
  if not text:
    return 0.0
  if text.startswith("(") and text.endswith(")"):
    text = "-" + text[1:-1]
  try:
    return float(text)
  except ValueError:
    return 0.0


def is_etf_or_fund_description(description):
    text = str(description or "").upper()
    if re.search(r"\bETF\b", text):
        return True
    return (
        re.search(r"\bFUND\b", text) is not None
        or "MONEY INVESTOR" in text
        or "MONEY MARKET" in text
        or "TREASURY MONEY" in text
        or "INDEX FUND" in text
        or "MUTUAL FUND" in text
    )


def is_probable_cusip_symbol(symbol):
    sym = str(symbol or "").strip().upper()
    return len(sym) == 9 and sym[0].isdigit() and re.fullmatch(r"[0-9A-Z]{9}", sym) is not None


def is_individual_stock(symbol, description):
    sym = str(symbol or "").strip().upper()
    if not sym:
        return False
    # Schwab cash-like mutual fund symbols are commonly 5 letters ending in X (e.g., SWVXX/SNSXX).
    if len(sym) == 5 and sym.endswith("X"):
        return False
    if is_probable_cusip_symbol(sym):
        return False
    if is_etf_or_fund_description(description):
        return False
    return True


EPSILON = 1e-9


def is_positive_journaled_share_transfer(record):
    return record["action"] == "JOURNALED SHARES" and record["qty"] > EPSILON


def is_negative_journaled_share_transfer(record):
    return record["action"] == "JOURNALED SHARES" and record["qty"] < -EPSILON


def load_transaction_records(transactions_file):
    if not transactions_file.exists():
        return []

    records = []
    with open(transactions_file, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader):
            tx_date = parse_txn_date(row.get("Date", ""))
            if tx_date is None:
                continue

            action = str(row.get("Action", "")).strip().upper()
            symbol = str(row.get("Symbol", "")).strip()
            description = str(row.get("Description", "")).strip()
            account = str(row.get("AccountId", "")).strip()
            raw_qty = parse_money(row.get("Quantity", ""))
            if action in {"BUY", "SELL"}:
                qty = abs(raw_qty)
            else:
                qty = raw_qty
            price = abs(parse_money(row.get("Price", "")))
            fees = abs(parse_money(row.get("Fees & Comm", "")))

            if not symbol or abs(qty) <= EPSILON:
                continue
            if not is_individual_stock(symbol, description):
                continue

            records.append(
                {
                    "date": tx_date,
                    "action": action,
                    "symbol": symbol,
                    "description": description,
                    "account": account,
                    "qty": qty,
                    "price": price,
                    "fees": fees,
                    "order": idx,
                }
            )

    def action_priority(record):
        if record["action"] == "BUY":
            return 0
        if is_positive_journaled_share_transfer(record):
            return 1
        if record["action"] == "SELL":
            return 2
        return 1

    records.sort(key=lambda r: (r["date"], action_priority(r), r["order"]))
    return records


def normalize_account_id(value):
    text = str(value or "").strip()
    match = re.search(r"\.\.\.(\d+)", text)
    if match:
        return f"XXX{match.group(1)}"
    return text


def load_current_positions_cost_basis(positions_file):
    if not positions_file.exists():
        return {}

    positions = {}
    current_account = None
    header = None
    account_symbol_seen = set()

    with open(positions_file, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue

            cells = [str(cell or "").strip() for cell in row]
            first = cells[0].strip('"') if cells else ""

            if len(cells) == 1 and first and first not in {"Symbol", "Cash & Cash Investments", "Positions Total"}:
                current_account = normalize_account_id(first)
                header = None
                continue

            if "Symbol" in cells and "Cost/Share" in cells and "Qty (Quantity)" in cells:
                header = {name: idx for idx, name in enumerate(cells)}
                continue

            if header is None or not first or first in {"Cash & Cash Investments", "Positions Total"}:
                continue

            symbol = first
            desc_text = cells[header.get("Description", -1)] if header.get("Description", -1) < len(cells) else ""
            qty_text = cells[header.get("Qty (Quantity)", -1)] if header.get("Qty (Quantity)", -1) < len(cells) else ""
            cost_text = cells[header.get("Cost/Share", -1)] if header.get("Cost/Share", -1) < len(cells) else ""
            asset_text = cells[header.get("Asset Type", -1)] if header.get("Asset Type", -1) < len(cells) else ""
            if asset_text != "Equity":
                continue
            if not is_individual_stock(symbol, desc_text):
                continue
            qty = abs(parse_money(qty_text))
            cost = abs(parse_money(cost_text))
            if qty <= 0 or cost <= 0:
                continue

            key = f"{current_account}|{symbol}" if current_account else symbol
            if key in account_symbol_seen:
                continue
            account_symbol_seen.add(key)
            positions[key] = {"qty": qty, "cost": cost}

    return positions


def load_current_positions_unrealized_total(positions_file):
    if not positions_file.exists():
        return None

    total_market_value = 0.0
    total_cost_basis = 0.0
    current_header = None

    with open(positions_file, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue

            cells = [str(cell or "").strip() for cell in row]
            if (
                "Symbol" in cells
                and "Description" in cells
                and "Asset Type" in cells
                and "Cost Basis" in cells
            ):
                market_col = None
                for candidate in ("Mkt Val (Market Value)", "Mkt Val", "Market Value"):
                    if candidate in cells:
                        market_col = candidate
                        break
                if market_col is None:
                    current_header = None
                    continue

                current_header = {name: idx for idx, name in enumerate(cells)}
                current_header["_market_col_name"] = market_col
                continue

            if current_header is None:
                continue

            symbol_idx = current_header.get("Symbol", -1)
            desc_idx = current_header.get("Description", -1)
            asset_idx = current_header.get("Asset Type", -1)
            cost_idx = current_header.get("Cost Basis", -1)
            market_idx = current_header.get(current_header["_market_col_name"], -1)
            max_idx = max(symbol_idx, desc_idx, asset_idx, cost_idx, market_idx)
            if max_idx < 0 or max_idx >= len(cells):
                continue

            symbol = cells[symbol_idx]
            desc_text = cells[desc_idx]
            asset_text = cells[asset_idx]
            if not symbol or symbol in {"Cash & Cash Investments", "Positions Total"}:
                continue
            if asset_text != "Equity":
                continue
            if not is_individual_stock(symbol, desc_text):
                continue

            market_value = parse_money(cells[market_idx])
            cost_basis = parse_money(cells[cost_idx])
            if market_value == 0.0 and cost_basis == 0.0:
                continue

            total_market_value += market_value
            total_cost_basis += cost_basis

    return total_market_value - total_cost_basis


def yfinance_symbol(symbol):
    normalized = str(symbol or "").strip().upper()
    if normalized in {"BRKB", "BRK.B", "BRK/B", "BRK-B"}:
        return "BRK-B"
    return normalized.replace(".", "-")


def yfinance_symbol_candidates(symbol):
    normalized = str(symbol or "").strip().upper()
    if normalized in {"BRKB", "BRK.B", "BRK/B", "BRK-B"}:
        return ["BRK-B", "BRK.B", "BRK/B", "BRKB"]
    return [yfinance_symbol(normalized)]


def download_close_lookup(symbol, start_date, end_date):
    if yf is None:
        raise SystemExit("ERROR: yfinance is required to compute unrealized gain/loss.")

    fetch_start = (start_date - timedelta(days=30)).isoformat()
    fetch_end = (end_date + timedelta(days=1)).isoformat()
    for candidate in yfinance_symbol_candidates(symbol):
        data = yf.download(
            candidate,
            start=fetch_start,
            end=fetch_end,
            auto_adjust=False,
            actions=False,
            progress=False,
            threads=False,
        )

        if data is None or data.empty or "Close" not in data:
            continue

        close_data = data["Close"]
        if hasattr(close_data, "columns"):
            if len(close_data.columns) == 0:
                continue
            close_data = close_data.iloc[:, 0]

        close_by_day = {}
        for ts, close in close_data.items():
            if close is None:
                continue
            try:
                close_value = float(close)
            except (TypeError, ValueError):
                continue
            if close_value != close_value:
                continue
            close_by_day[getattr(ts, "date", lambda: ts)()] = close_value

        if close_by_day:
            return close_by_day

    return {}


def download_open_close_lookup(symbol, start_date, end_date):
    if yf is None:
        raise SystemExit("ERROR: yfinance is required to compute unrealized gain/loss.")

    fetch_start = (start_date - timedelta(days=30)).isoformat()
    fetch_end = (end_date + timedelta(days=1)).isoformat()
    for candidate in yfinance_symbol_candidates(symbol):
        data = yf.download(
            candidate,
            start=fetch_start,
            end=fetch_end,
            auto_adjust=False,
            actions=False,
            progress=False,
            threads=False,
        )

        if data is None or data.empty or "Open" not in data or "Close" not in data:
            continue

        open_data = data["Open"]
        close_data = data["Close"]

        if hasattr(open_data, "columns"):
            if len(open_data.columns) == 0:
                continue
            open_data = open_data.iloc[:, 0]
        if hasattr(close_data, "columns"):
            if len(close_data.columns) == 0:
                continue
            close_data = close_data.iloc[:, 0]

        open_close_by_day = {}
        for ts, close in close_data.items():
            try:
                open_price = float(open_data.loc[ts])
                close_price = float(close)
            except (TypeError, ValueError, KeyError):
                continue

            if (
                open_price != open_price
                or close_price != close_price
                or open_price <= 0.0
            ):
                continue

            day_key = getattr(ts, "date", lambda: ts)()
            open_close_by_day[day_key] = {"open": open_price, "close": close_price}

        if open_close_by_day:
            return open_close_by_day

    return {}


def build_daily_price_lookup(symbols, start_date, end_date):
    price_history = {}
    for symbol in symbols:
        price_history[symbol] = download_close_lookup(symbol, start_date, end_date)

    daily_lookup = {}
    for symbol, close_by_day in price_history.items():
        filled = {}
        last_close = None
        day = start_date
        while day <= end_date:
            if day in close_by_day:
                last_close = close_by_day[day]
            filled[day] = last_close
            day += timedelta(days=1)
        daily_lookup[symbol] = filled

    return daily_lookup


def build_unrealized_market_value_series(records, start_date, end_date):
    """
    Reconstruct open lots day-by-day from the full transaction history, then
    mark-to-market each open lot using that calendar day's closing price.

    Unrealized gain/loss on day D = sum over open lots of
        qty * (close_D - lot_cost).
    Only negative (loss) contributions are accumulated so the series remains
    an unrealized-loss measure consistent with the existing chart labels.
    Holdings that did not exist on a given historical day are excluded.
    """
    if not records:
        days = (end_date - start_date).days + 1
        return [0.0] * max(days, 0), {}

    # Symbols that appear in individual-stock transactions (already filtered).
    symbols = sorted({r["symbol"] for r in records})
    if not symbols:
        days = (end_date - start_date).days + 1
        return [0.0] * max(days, 0), {}

    # Need prices for the report window so every open lot can be valued
    # from the first day of the report period onward.
    price_lookup = build_daily_price_lookup(symbols, start_date, end_date)

    lots = defaultdict(list)  # lot_key -> [{"qty", "price"}, ...]
    pending_transfers_by_symbol = defaultdict(deque)

    # Index records by date for sequential processing.
    records_by_date = defaultdict(list)
    for r in records:
        records_by_date[r["date"]].append(r)

    all_txn_dates = sorted(records_by_date.keys())
    if not all_txn_dates:
        days = (end_date - start_date).days + 1
        return [0.0] * max(days, 0), {}

    series = []
    # Process every calendar day from the earliest transaction through end_date
    # so lots that opened before the report window are correctly carried in.
    walk_day = all_txn_dates[0]
    while walk_day <= end_date:
        # Apply all transactions that settled on this calendar day.
        for tx in records_by_date.get(walk_day, []):
            lot_key = f"{tx['account']}|{tx['symbol']}" if tx["account"] else tx["symbol"]

            if tx["action"] == "BUY" or is_positive_journaled_share_transfer(tx):
                if is_positive_journaled_share_transfer(tx):
                    pending = pending_transfers_by_symbol[tx["symbol"]]
                    remaining = tx["qty"]
                    while remaining > EPSILON and pending:
                        transfer_lot = pending.popleft()
                        matched = min(remaining, transfer_lot["qty"])
                        lots[lot_key].append(
                            {"qty": matched, "price": transfer_lot["price"]}
                        )
                        if transfer_lot["qty"] > matched + EPSILON:
                            transfer_lot["qty"] -= matched
                            pending.appendleft(transfer_lot)
                        remaining -= matched
                    if remaining > EPSILON:
                        lots[lot_key].append({"qty": remaining, "price": tx["price"]})
                else:
                    lots[lot_key].append({"qty": tx["qty"], "price": tx["price"]})
                continue

            if tx["action"] != "SELL" and not is_negative_journaled_share_transfer(tx):
                continue

            is_transfer_out = is_negative_journaled_share_transfer(tx)
            remaining = abs(tx["qty"])
            account_lots = lots[lot_key]
            lot_idx = 0
            while remaining > EPSILON and lot_idx < len(account_lots):
                lot = account_lots[lot_idx]
                if lot["qty"] <= EPSILON:
                    account_lots.pop(lot_idx)
                    continue
                matched = min(remaining, lot["qty"])
                if is_transfer_out:
                    pending_transfers_by_symbol[tx["symbol"]].append(
                        {"qty": matched, "price": lot["price"]}
                    )
                lot["qty"] -= matched
                remaining -= matched
                if lot["qty"] <= EPSILON:
                    account_lots.pop(lot_idx)
                else:
                    lot_idx += 1

        # Mark-to-market open lots once we are inside the report window.
        if walk_day >= start_date:
            symbol_gain_loss = defaultdict(float)

            for lot_key, account_lots in lots.items():
                symbol = lot_key.split("|", 1)[1] if "|" in lot_key else lot_key
                current_price = price_lookup.get(symbol, {}).get(walk_day)

                if current_price is None:
                    continue

                for lot in account_lots:
                    if lot["qty"] <= EPSILON:
                        continue

                    lot_gain_loss = lot["qty"] * (current_price - lot["price"])
                    symbol_gain_loss[symbol] += lot_gain_loss

            # Include net unrealized gain/loss across all individual stocks.
            total_unrealized_gain_loss = sum(symbol_gain_loss.values())

            series.append(round(total_unrealized_gain_loss, 2))

        walk_day += timedelta(days=1)

    # If start_date is before any transactions, pad leading zeros.
    expected_days = (end_date - start_date).days + 1
    if len(series) < expected_days:
        series = [0.0] * (expected_days - len(series)) + series

    return series, price_lookup


def build_unrealized_from_positions_snapshot_series(positions_file, start_date, end_date):
    """
    Build unrealized gain/loss from the current positions snapshot
    (positions.csv Equity stocks), using cost/share and quantity.

    For each day:
        unrealized = sum(qty * (close_day - cost_share))

    This anchors the result to the broker snapshot rather than reconstructed
    transaction lots, which can diverge from broker cost basis due to
    adjustments (wash sales, corporate actions, etc.).
    """
    positions = load_current_positions_cost_basis(positions_file)
    if not positions:
        days = (end_date - start_date).days + 1
        return [0.0] * max(days, 0), {}

    symbols = sorted(
        {
            key.split("|", 1)[1] if "|" in key else key
            for key in positions.keys()
        }
    )
    if not symbols:
        days = (end_date - start_date).days + 1
        return [0.0] * max(days, 0), {}

    price_lookup = build_daily_price_lookup(symbols, start_date, end_date)

    series = []
    day = start_date
    while day <= end_date:
        total_unrealized = 0.0
        for key, pos in positions.items():
            symbol = key.split("|", 1)[1] if "|" in key else key
            close_price = price_lookup.get(symbol, {}).get(day)
            if close_price is None:
                continue
            total_unrealized += pos["qty"] * (close_price - pos["cost"])

        series.append(round(total_unrealized, 2))
        day += timedelta(days=1)

    return series, price_lookup


def build_benchmark_series(symbol, start_date, end_date, daily_invested_capital):
    days = (end_date - start_date).days + 1
    if days <= 0:
        return [], None, None

    normalized_daily_capital = []
    if daily_invested_capital:
        normalized_daily_capital = [max(float(v), 0.0) for v in daily_invested_capital[:days]]
    if len(normalized_daily_capital) < days:
        normalized_daily_capital.extend([0.0] * (days - len(normalized_daily_capital)))

    open_close_by_day = download_open_close_lookup(symbol, start_date, end_date)
    if not open_close_by_day:
        return [0.0] * days, None, None

    entry_day = None
    entry_price = None
    series = []
    cumulative_pnl = 0.0
    shares = 0.0
    prev_market_close = None
    prev_day_capital = None
    pending_capital_flow = 0.0
    debug_rows = []
    day = start_date
    day_index = 0
    while day <= end_date:
        capital = normalized_daily_capital[day_index]
        open_price = None
        close_price = None
        prev_close_for_day = None
        day_pnl = 0.0
        capital_flow = 0.0
        applied_capital_flow = 0.0
        shares_before = shares
        shares_after_rebalance = shares
        shares_after = shares
        status = "NO_MARKET_DATA"

        if prev_day_capital is not None:
            capital_flow = capital - prev_day_capital
            pending_capital_flow += capital_flow
        prev_day_capital = capital

        day_prices = open_close_by_day.get(day)
        if day_prices is not None:
            open_price = float(day_prices["open"])
            close_price = float(day_prices["close"])
            if open_price > 0.0 and close_price > 0.0:
                if entry_day is None:
                    entry_day = day
                    entry_price = open_price
                    shares_before = capital / open_price if capital > 0.0 else 0.0
                    shares = shares_before
                    shares_after_rebalance = shares
                    day_pnl = shares_before * (close_price - open_price)
                    shares_after = shares
                    pending_capital_flow = 0.0
                    status = "FIRST_DAY_OPEN_CLOSE"
                else:
                    prev_close_for_day = prev_market_close
                    shares_before = shares
                    if (
                        prev_market_close is not None
                        and prev_market_close > 0.0
                    ):
                        applied_capital_flow = pending_capital_flow
                        if abs(applied_capital_flow) > EPSILON:
                            shares += applied_capital_flow / prev_market_close
                        shares_after_rebalance = shares
                        day_pnl = shares * (close_price - prev_market_close)
                        shares_after = shares
                        pending_capital_flow = 0.0
                        status = "PREV_CLOSE_TO_CLOSE"
                    else:
                        shares_after_rebalance = shares
                        shares_after = shares
                        status = "MISSING_PREV_CLOSE"
                prev_market_close = close_price

        cumulative_pnl += day_pnl
        series.append(round(cumulative_pnl, 2))
        debug_rows.append(
            {
                "day": day,
                "open": open_price,
                "close": close_price,
                "prev_close": prev_close_for_day,
                "capital": capital,
                "capital_flow": capital_flow,
                "applied_capital_flow": applied_capital_flow,
                "shares_before": shares_before,
                "shares_after_rebalance": shares_after_rebalance,
                "shares_after": shares_after,
                "day_pnl": day_pnl,
                "cumulative": cumulative_pnl,
                "status": status,
            }
        )
        day += timedelta(days=1)
        day_index += 1

    print()
    print(f"DEBUG {symbol} benchmark inputs/results:")
    print(
        "date|open|close|prev_close|daily_invested_capital|capital_flow|applied_capital_flow|shares_before|shares_after_rebalance|shares_after_close|daily_benchmark_gain_loss|cumulative_pnl|status"
    )
    for row in debug_rows:
        open_text = "" if row["open"] is None else f"{row['open']:.2f}"
        close_text = "" if row["close"] is None else f"{row['close']:.2f}"
        prev_close_text = "" if row["prev_close"] is None else f"{row['prev_close']:.2f}"
        print(
            f"{row['day'].isoformat()}|"
            f"{open_text}|"
            f"{close_text}|"
            f"{prev_close_text}|"
            f"{row['capital']:.2f}|"
            f"{row['capital_flow']:.2f}|"
            f"{row['applied_capital_flow']:.2f}|"
            f"{row['shares_before']:.8f}|"
            f"{row['shares_after_rebalance']:.8f}|"
            f"{row['shares_after']:.8f}|"
            f"{row['day_pnl']:.2f}|"
            f"{row['cumulative']:.2f}|"
            f"{row['status']}"
        )
    print()

    return series, entry_day, entry_price


def compute_realized_metrics(transactions_file, start_date, end_date):
    records = load_transaction_records(transactions_file)
    if not records:
        return None

    # Include all account/symbol books so unsold holdings are part of deployed capital.
    all_keys = set()
    for r in records:
        k = f"{r['account']}|{r['symbol']}" if r["account"] else r["symbol"]
        all_keys.add(k)

    if not all_keys:
        return None

    lots = defaultdict(list)
    pending_transfers_by_symbol = defaultdict(deque)
    realized_gain = 0.0
    open_cost_basis = 0.0
    end_of_day_cost_basis = {}
    daily_buy_notional = defaultdict(float)
    daily_sell_notional = defaultdict(float)
    sell_transactions_count = 0

    idx = 0
    while idx < len(records):
        current_day = records[idx]["date"]

        while idx < len(records) and records[idx]["date"] == current_day:
            tx = records[idx]
            lot_key = f"{tx['account']}|{tx['symbol']}" if tx["account"] else tx["symbol"]

            if tx["action"] == "BUY" or is_positive_journaled_share_transfer(tx):
                if is_positive_journaled_share_transfer(tx):
                    pending = pending_transfers_by_symbol[tx["symbol"]]
                    remaining = tx["qty"]

                    while remaining > EPSILON and pending:
                        transfer_lot = pending.popleft()
                        matched = min(remaining, transfer_lot["qty"])
                        lots[lot_key].append(
                            {"qty": matched, "price": transfer_lot["price"]}
                        )
                        open_cost_basis += matched * transfer_lot["price"]

                        if transfer_lot["qty"] > matched + EPSILON:
                            transfer_lot["qty"] -= matched
                            pending.appendleft(transfer_lot)

                        remaining -= matched

                    if remaining > EPSILON:
                        lots[lot_key].append({"qty": remaining, "price": tx["price"]})
                        open_cost_basis += remaining * tx["price"]
                else:
                    lots[lot_key].append({"qty": tx["qty"], "price": tx["price"]})
                    open_cost_basis += tx["qty"] * tx["price"]

                if start_date <= tx["date"] <= end_date:
                    daily_buy_notional[tx["date"]] += tx["qty"] * tx["price"]
                idx += 1
                continue

            if tx["action"] != "SELL" and not is_negative_journaled_share_transfer(tx):
                idx += 1
                continue

            is_transfer_out = is_negative_journaled_share_transfer(tx)
            if tx["action"] == "SELL" and start_date <= tx["date"] <= end_date:
                daily_sell_notional[tx["date"]] += tx["qty"] * tx["price"]
                sell_transactions_count += 1

            remaining = abs(tx["qty"])
            lot_idx = 0
            account_lots = lots[lot_key]

            while remaining > 1e-9 and lot_idx < len(account_lots):
                lot = account_lots[lot_idx]
                if lot["qty"] <= 1e-9:
                    account_lots.pop(lot_idx)
                    continue

                matched = min(remaining, lot["qty"])
                if is_transfer_out:
                    pending_transfers_by_symbol[tx["symbol"]].append(
                        {"qty": matched, "price": lot["price"]}
                    )
                elif start_date <= tx["date"] <= end_date:
                    fee_share = tx["fees"] * (matched / tx["qty"]) if tx["qty"] > 1e-9 else 0.0
                    realized_gain += matched * (tx["price"] - lot["price"]) - fee_share

                open_cost_basis -= matched * lot["price"]

                lot["qty"] -= matched
                remaining -= matched

                if lot["qty"] <= 1e-9:
                    account_lots.pop(lot_idx)
                else:
                    lot_idx += 1

            idx += 1

        end_of_day_cost_basis[current_day] = max(open_cost_basis, 0.0)

    period_days = max((end_date - start_date).days, 1)
    days_in_period = period_days + 1

    running_cost_basis = 0.0
    known_cost_basis_days = sorted(end_of_day_cost_basis.keys())
    if known_cost_basis_days:
        seed_day = None
        for d in known_cost_basis_days:
            if d <= start_date:
                seed_day = d
            else:
                break
        if seed_day is not None:
            running_cost_basis = end_of_day_cost_basis[seed_day]

    total_cost_basis = 0.0
    day = start_date
    while day <= end_date:
        if day in end_of_day_cost_basis:
            running_cost_basis = end_of_day_cost_basis[day]
        total_cost_basis += running_cost_basis
        day += timedelta(days=1)

    avg_all_holdings_cost_basis = total_cost_basis / days_in_period if days_in_period > 0 else 0.0
    daily_invested_capital = []

    running_cost_basis = 0.0
    if known_cost_basis_days:
        seed_day = None
        for d in known_cost_basis_days:
            if d <= start_date:
                seed_day = d
            else:
                break
        if seed_day is not None:
            running_cost_basis = end_of_day_cost_basis[seed_day]

    day = start_date
    while day <= end_date:
        if day in end_of_day_cost_basis:
            running_cost_basis = end_of_day_cost_basis[day]
        daily_invested_capital.append(running_cost_basis)
        day += timedelta(days=1)

    print()
    print(
        f"DEBUG daily_invested_capital ({start_date.isoformat()} -> {end_date.isoformat()}):"
    )
    print("date|daily_invested_capital|daily_cost_basis_change")
    day = start_date
    prev_capital = None
    for capital in daily_invested_capital:
        if prev_capital is None:
            capital_change = 0.0
        else:
            capital_change = capital - prev_capital
        print(f"{day.isoformat()}|{capital:.2f}|{capital_change:.2f}")
        prev_capital = capital
        day += timedelta(days=1)
    if daily_invested_capital:
        print(f"ENDING_COST_BASIS|{daily_invested_capital[-1]:.2f}")
    print()

    trade_days = sorted(set(daily_buy_notional.keys()) | set(daily_sell_notional.keys()))
    avg_trading_capital = avg_all_holdings_cost_basis

    # Use transfer-aware, day-by-day tied-up cost basis as the primary capital denominator.
    avg_invested_capital = avg_all_holdings_cost_basis

    if avg_invested_capital <= 0:
        return None

    period_return = realized_gain / avg_invested_capital
    cagr = None
    if period_return > -1.0:
        cagr = (1.0 + period_return) ** (365.25 / period_days) - 1.0

    return {
        "realized_gain": realized_gain,
        "avg_invested_capital": avg_invested_capital,
        "avg_trading_capital": avg_trading_capital,
        "avg_all_holdings_cost_basis": avg_all_holdings_cost_basis,
        "daily_invested_capital": daily_invested_capital,
        "sell_transactions_count": sell_transactions_count,
        "trade_days": len(trade_days),
        "all_keys": len(all_keys),
        "period_days": period_days,
        "period_return": period_return,
        "cagr": cagr,
    }


def build_svg_chart(labels, daily, cumulative):
    if not labels:
        return "<p>No data available for chart.</p>"

    width = 1040
    height = 420
    left = 78
    right = 78
    top = 24
    bottom = 88
    plot_w = width - left - right
    plot_h = height - top - bottom

    min_daily = min(min(daily), 0.0)
    max_daily = max(max(daily), 0.0)
    if abs(max_daily - min_daily) < 1e-9:
        max_daily += 1.0
        min_daily -= 1.0

    raw_min_cum = min(min(cumulative), 0.0)
    raw_max_cum = max(max(cumulative), 0.0)

    # Align the 0-value across both axes to reduce visual confusion.
    # Daily zero location ratio from top (0..1):
    #   r_top = max_daily / (max_daily - min_daily)
    daily_span = max_daily - min_daily
    r_top = max_daily / daily_span if daily_span > 1e-9 else 0.5

    if 1e-6 < r_top < 1 - 1e-6:
        # Build cumulative bounds as [-k*(1-r), k*r] so y_cum(0) aligns with y_daily(0).
        need_from_max = raw_max_cum / r_top if r_top > 1e-9 else 0.0
        need_from_min = (-raw_min_cum) / (1.0 - r_top) if (1.0 - r_top) > 1e-9 else 0.0
        k = max(need_from_max, need_from_min, 1.0)
        max_cum = k * r_top
        min_cum = -k * (1.0 - r_top)
    else:
        # Degenerate daily range; fall back to natural cumulative bounds including zero.
        min_cum = raw_min_cum
        max_cum = raw_max_cum
        if abs(max_cum - min_cum) < 1e-9:
            max_cum += 1.0
            min_cum -= 1.0

    def y_daily(v):
        return top + (max_daily - v) * plot_h / (max_daily - min_daily)

    def y_cum(v):
        return top + (max_cum - v) * plot_h / (max_cum - min_cum)

    def tick_values(min_value, max_value, step):
        if step <= 0:
            return []
        start = int(min_value // step) * step
        if start > min_value:
            start -= step
        end = int(-(-max_value // step)) * step
        values = []
        current = start
        while current <= end:
            values.append(current)
            current += step
        return values

    n = len(labels)
    step = plot_w / max(n, 1)
    bar_w = max(2.0, step * 0.68)
    x_mid = [left + (i + 0.5) * step for i in range(n)]
    y_zero = y_daily(0.0)

    svg = []
    svg.append(
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="100%" role="img" aria-label="Daily and cumulative gain loss chart">'
    )
    svg.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" />')

    svg.append(
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" fill="#ffffff" stroke="#d1d5db"/>'
    )
    svg.append(
        f'<line x1="{left}" y1="{y_zero:.2f}" x2="{left + plot_w}" y2="{y_zero:.2f}" stroke="#9ca3af" stroke-dasharray="4 3"/>'
    )

    for x, label, value in zip(x_mid, labels, daily):
        y = y_daily(value)
        h = abs(y - y_zero)
        y_top = min(y, y_zero)
        color = "#16a34a" if value >= 0 else "#dc2626"
        svg.append(
            f'<rect x="{x - bar_w / 2:.2f}" y="{y_top:.2f}" width="{bar_w:.2f}" height="{max(h, 1):.2f}" fill="{color}">'
            f'<title>{esc(label)} Daily {value:,.2f}</title></rect>'
        )

    line_points = " ".join(f"{x:.2f},{y_cum(v):.2f}" for x, v in zip(x_mid, cumulative))
    svg.append(f'<polyline fill="none" stroke="#1d4ed8" stroke-width="2.5" points="{line_points}"/>')
    for x, label, v in zip(x_mid, labels, cumulative):
        y = y_cum(v)
        svg.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.3" fill="#1d4ed8"><title>{esc(label)} Cumulative {v:,.2f}</title></circle>'
        )

    for val in tick_values(min_daily, max_daily, 100):
        y = y_daily(val)
        is_major = (val % 1000) == 0
        svg.append(
            f'<line x1="{left - 5 if is_major else left - 3}" y1="{y:.2f}" x2="{left}" y2="{y:.2f}" stroke="#6b7280" stroke-width="{1.4 if is_major else 1}"/>'
        )
        if is_major:
            svg.append(
                f'<text x="{left - 8}" y="{y + 4:.2f}" text-anchor="end" font-size="11" fill="#374151">{val:,.0f}</text>'
            )

    for val in tick_values(min_cum, max_cum, 1000):
        y = y_cum(val)
        is_major = (val % 5000) == 0
        svg.append(
            f'<line x1="{left + plot_w}" y1="{y:.2f}" x2="{left + plot_w + (5 if is_major else 3)}" y2="{y:.2f}" stroke="#6b7280" stroke-width="{1.4 if is_major else 1}"/>'
        )
        if is_major:
            svg.append(
                f'<text x="{left + plot_w + 8}" y="{y + 4:.2f}" text-anchor="start" font-size="11" fill="#1e40af">{val:,.0f}</text>'
            )

    # Explicit zero ticks on both axes to make alignment obvious.
    y_zero_cum = y_cum(0.0)
    svg.append(f'<line x1="{left - 6}" y1="{y_zero:.2f}" x2="{left}" y2="{y_zero:.2f}" stroke="#374151"/>')
    svg.append(f'<text x="{left - 10}" y="{y_zero + 4:.2f}" text-anchor="end" font-size="11" fill="#374151">0</text>')
    svg.append(f'<line x1="{left + plot_w}" y1="{y_zero_cum:.2f}" x2="{left + plot_w + 6}" y2="{y_zero_cum:.2f}" stroke="#1e40af"/>')
    svg.append(f'<text x="{left + plot_w + 10}" y="{y_zero_cum + 4:.2f}" text-anchor="start" font-size="11" fill="#1e40af">0</text>')

    tick_count = min(10, n)
    if tick_count <= 1:
        idxs = [0]
    else:
        idxs = sorted(set(round(i * (n - 1) / (tick_count - 1)) for i in range(tick_count)))

    for i in idxs:
        x = x_mid[i]
        label = labels[i]
        svg.append(
            f'<line x1="{x:.2f}" y1="{top + plot_h}" x2="{x:.2f}" y2="{top + plot_h + 4}" stroke="#6b7280"/>'
        )
        svg.append(
            f'<text x="{x:.2f}" y="{top + plot_h + 20}" text-anchor="end" transform="rotate(-35 {x:.2f} {top + plot_h + 20})" font-size="11" fill="#374151">{esc(label)}</text>'
        )

    svg.append(
        f'<text x="18" y="{top + plot_h / 2:.2f}" transform="rotate(-90 18 {top + plot_h / 2:.2f})" text-anchor="middle" font-size="12" fill="#374151">Daily Gain/Loss ($)</text>'
    )
    svg.append(
        f'<text x="{width - 18}" y="{top + plot_h / 2:.2f}" transform="rotate(90 {width - 18} {top + plot_h / 2:.2f})" text-anchor="middle" font-size="12" fill="#1e40af">Cumulative Gain/Loss ($)</text>'
    )
    svg.append(
        f'<rect x="{left}" y="6" width="10" height="10" fill="#16a34a"/><text x="{left + 14}" y="15" font-size="11" fill="#374151">Daily Gain/Loss (green=positive, red=negative)</text>'
    )
    svg.append(
        f'<line x1="{left + 285}" y1="11" x2="{left + 315}" y2="11" stroke="#1d4ed8" stroke-width="2.5"/><text x="{left + 320}" y="15" font-size="11" fill="#374151">Cumulative Gain/Loss</text>'
    )

    svg.append("</svg>")
    return "".join(svg)


def build_cumulative_compare_chart(
    labels,
    realized_cumulative,
    unrealized_cumulative_loss,
    net_cumulative,
    voo_benchmark,
):
    if not labels:
        return "<p>No data available for chart.</p>"

    width = 1040
    height = 420
    left = 78
    right = 40
    top = 24
    bottom = 88
    plot_w = width - left - right
    plot_h = height - top - bottom

    all_values = realized_cumulative + unrealized_cumulative_loss + net_cumulative + voo_benchmark + [0.0]
    min_y = min(all_values)
    max_y = max(all_values)
    if abs(max_y - min_y) < 1e-9:
        max_y += 1.0
        min_y -= 1.0
    else:
        pad = (max_y - min_y) * 0.08
        max_y += pad
        min_y -= pad

    def y_val(v):
        return top + (max_y - v) * plot_h / (max_y - min_y)

    n = len(labels)
    step = plot_w / max(n, 1)
    x_mid = [left + (i + 0.5) * step for i in range(n)]
    y_zero = y_val(0.0)

    def line_points(values):
        return " ".join(f"{x:.2f},{y_val(v):.2f}" for x, v in zip(x_mid, values))

    def tick_values(min_value, max_value, step):
        if step <= 0:
            return []
        start = int(min_value // step) * step
        if start > min_value:
            start -= step
        end = int(-(-max_value // step)) * step
        values = []
        current = start
        while current <= end:
            values.append(current)
            current += step
        return values

    svg = []
    svg.append(
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="100%" role="img" aria-label="Cumulative realized, unrealized loss, and net gain chart">'
    )
    svg.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" />')
    svg.append(
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" fill="#ffffff" stroke="#d1d5db"/>'
    )
    svg.append(
        f'<line x1="{left}" y1="{y_zero:.2f}" x2="{left + plot_w}" y2="{y_zero:.2f}" stroke="#9ca3af" stroke-dasharray="4 3"/>'
    )

    for val in tick_values(min_y, max_y, 1000):
        y = y_val(val)
        is_major = (val % 5000) == 0
        svg.append(
            f'<line x1="{left - 5 if is_major else left - 3}" y1="{y:.2f}" x2="{left}" y2="{y:.2f}" stroke="#6b7280" stroke-width="{1.4 if is_major else 1}"/>'
        )
        svg.append(
            f'<line x1="{left}" y1="{y:.2f}" x2="{left + plot_w}" y2="{y:.2f}" stroke="{('#e5e7eb' if is_major else '#f3f4f6')}" stroke-width="{1.2 if is_major else 1}"/>'
        )
        if is_major:
            svg.append(
                f'<text x="{left - 8}" y="{y + 4:.2f}" text-anchor="end" font-size="11" fill="#374151">{val:,.0f}</text>'
            )

    y_zero_cum = y_val(0.0)
    svg.append(f'<line x1="{left - 6}" y1="{y_zero_cum:.2f}" x2="{left}" y2="{y_zero_cum:.2f}" stroke="#374151"/>')
    svg.append(f'<text x="{left - 10}" y="{y_zero_cum + 4:.2f}" text-anchor="end" font-size="11" fill="#374151">0</text>')
    svg.append(f'<line x1="{left + plot_w}" y1="{y_zero_cum:.2f}" x2="{left + plot_w + 6}" y2="{y_zero_cum:.2f}" stroke="#1e40af"/>')
    svg.append(f'<text x="{left + plot_w + 10}" y="{y_zero_cum + 4:.2f}" text-anchor="start" font-size="11" fill="#1e40af">0</text>')

    lines = [
        (realized_cumulative, "#1d4ed8", "Realized Cumulative"),
        (unrealized_cumulative_loss, "#dc2626", "Unrealized Cumulative Gain/Loss"),
        (net_cumulative, "#059669", "Net Cumulative (Realized + Unrealized Gain/Loss)"),
        (voo_benchmark, "#b45309", "VOO Gain/Loss (Cumulative Avg Invested-Capital Benchmark)"),
    ]

    for values, color, label in lines:
        svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{line_points(values)}"/>')
        for x, date_label, v in zip(x_mid, labels, values):
            y = y_val(v)
            svg.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.1" fill="{color}"><title>{esc(date_label)} {esc(label)} {v:,.2f}</title></circle>'
            )

    tick_count = min(10, n)
    if tick_count <= 1:
        idxs = [0]
    else:
        idxs = sorted(set(round(i * (n - 1) / (tick_count - 1)) for i in range(tick_count)))

    for i in idxs:
        x = x_mid[i]
        label = labels[i]
        svg.append(
            f'<line x1="{x:.2f}" y1="{top + plot_h}" x2="{x:.2f}" y2="{top + plot_h + 4}" stroke="#6b7280"/>'
        )
        svg.append(
            f'<text x="{x:.2f}" y="{top + plot_h + 20}" text-anchor="end" transform="rotate(-35 {x:.2f} {top + plot_h + 20})" font-size="11" fill="#374151">{esc(label)}</text>'
        )

    svg.append(
        f'<text x="18" y="{top + plot_h / 2:.2f}" transform="rotate(-90 18 {top + plot_h / 2:.2f})" text-anchor="middle" font-size="12" fill="#374151">Cumulative Gain/Loss ($)</text>'
    )
    svg.append(
        f'<line x1="{left}" y1="11" x2="{left + 30}" y2="11" stroke="#1d4ed8" stroke-width="2.5"/><text x="{left + 36}" y="15" font-size="11" fill="#374151">Realized Cumulative</text>'
    )
    svg.append(
        f'<line x1="{left + 230}" y1="11" x2="{left + 260}" y2="11" stroke="#dc2626" stroke-width="2.5"/><text x="{left + 266}" y="15" font-size="11" fill="#374151">Unrealized Cumulative Gain/Loss</text>'
    )
    svg.append(
        f'<line x1="{left + 520}" y1="11" x2="{left + 550}" y2="11" stroke="#059669" stroke-width="2.5"/><text x="{left + 556}" y="15" font-size="11" fill="#374151">Net Cumulative</text>'
    )
    svg.append(
        f'<line x1="{left + 730}" y1="11" x2="{left + 760}" y2="11" stroke="#b45309" stroke-width="2.5"/><text x="{left + 766}" y="15" font-size="11" fill="#374151">VOO Benchmark</text>'
    )

    svg.append("</svg>")
    return "".join(svg)


if not INPUT_FILE.exists():
    raise SystemExit(f"ERROR: Input file not found:\n{INPUT_FILE}")

with open(INPUT_FILE, "r", newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    rows = list(reader)

if not rows:
    raise SystemExit("ERROR: gain_loss.csv contains no data.")

for row in rows:
    row["Avg_Days_Held"] = int(float(row.get("Avg_Days_Held", 0) or 0))
    row["Gain_Loss"] = float(row.get("Gain_Loss", 0.0) or 0.0)

by_date = defaultdict(list)
for row in rows:
    by_date[row["Date"]].append(row)

for key in by_date:
    by_date[key].sort(key=lambda item: item["Symbol"])

report_date = datetime.now().strftime("%B %-d, %Y")
try:
    report_time = datetime.now().strftime("%-I:%M %p")
except ValueError:
    report_time = datetime.now().strftime("%I:%M %p")

total_gain = sum(float(r["Gain_Loss"]) for r in rows)

sorted_gain_dates = sorted(by_date.keys())
period_start = datetime.strptime(sorted_gain_dates[0], "%Y-%m-%d").date()
period_end = datetime.strptime(sorted_gain_dates[-1], "%Y-%m-%d").date()
if len(sys.argv) >= 3:
    arg_start = parse_period_arg(sys.argv[1])
    arg_end = parse_period_arg(sys.argv[2])
    if arg_start is not None and arg_end is not None:
        period_start = arg_start
        period_end = arg_end
else:
    # Keep unrealized values current by default (realized remains flat on no-trade days).
    today = datetime.now().date()
    if today > period_end:
        period_end = today

if period_start > period_end:
    period_start, period_end = period_end, period_start

chart_labels = []
daily_totals = []
cumulative_totals = []
running_total = 0.0
day = period_start
while day <= period_end:
    day_key = day.strftime("%Y-%m-%d")
    day_total = sum(float(r["Gain_Loss"]) for r in by_date.get(day_key, []))
    running_total += day_total
    chart_labels.append(day_key)
    daily_totals.append(round(day_total, 2))
    cumulative_totals.append(round(running_total, 2))
    day += timedelta(days=1)

chart_svg = build_svg_chart(chart_labels, daily_totals, cumulative_totals)

realized_metrics = compute_realized_metrics(
    TRANSACTIONS_FILE,
    period_start,
    period_end,
)

transaction_records = load_transaction_records(TRANSACTIONS_FILE)
unrealized_market_value_series, price_lookup = build_unrealized_from_positions_snapshot_series(
    POSITIONS_FILE,
    period_start,
    period_end,
)
positions_unrealized_total = load_current_positions_unrealized_total(POSITIONS_FILE)
positions_unrealized_text = ""
if positions_unrealized_total is not None:
    if unrealized_market_value_series:
        # Ensure final plotted unrealized value matches broker snapshot exactly.
        unrealized_market_value_series[-1] = round(positions_unrealized_total, 2)

    model_unrealized_last = unrealized_market_value_series[-1] if unrealized_market_value_series else 0.0
    model_to_snapshot_delta = model_unrealized_last - positions_unrealized_total
    positions_unrealized_text = (
        f"Current Positions Snapshot Unrealized (positions.csv Equity stocks): {fmt_total(positions_unrealized_total)}"
        f"<br/>Chart Unrealized vs Snapshot Delta: {fmt_total(model_to_snapshot_delta)}"
    )

net_cumulative = [
    round(realized + unrealized, 2)
    for realized, unrealized in zip(cumulative_totals, unrealized_market_value_series)
]
benchmark_capital_series = (
    realized_metrics["daily_invested_capital"] if realized_metrics else [0.0] * len(chart_labels)
)
voo_benchmark_series, voo_entry_day, voo_entry_price = build_benchmark_series(
    "VOO",
    period_start,
    period_end,
    benchmark_capital_series,
)
compare_chart_svg = build_cumulative_compare_chart(
    chart_labels,
    cumulative_totals,
    unrealized_market_value_series,
    net_cumulative,
    voo_benchmark_series,
)

if realized_metrics and realized_metrics["cagr"] is not None:
    voo_summary_text = (
        f"VOO Benchmark Gain/Loss (share-model: first day open→close, then previous close→current close with capital-flow share adjustments): {fmt_total(voo_benchmark_series[-1] if voo_benchmark_series else 0.0)}"
    )
    if voo_entry_day is not None and voo_entry_price is not None:
        voo_summary_text += f" (entry {voo_entry_day.isoformat()} @ {voo_entry_price:,.2f})"
else:
    voo_summary_text = ""

sections_html = []
for date_key in sorted(by_date):
    day_rows = by_date[date_key]
    day_total = sum(float(r["Gain_Loss"]) for r in day_rows)

    item_rows = []
    for item in day_rows:
        item_rows.append(
            f"""
            <tr>
                <td class=\"symbol\">{esc(item['Symbol'])}</td>
                <td class=\"days\">{item['Avg_Days_Held']}</td>
                <td class=\"gain\">{fmt_signed_money(item['Gain_Loss'])}</td>
            </tr>
            """
        )

    sections_html.append(
        f"""
        <div class=\"date-block\">
            <div class=\"date-label\">Date {esc(date_key)}:</div>
            <table class=\"day-table\" cellspacing=\"0\" cellpadding=\"0\">
                <thead>
                    <tr>
                        <th>Symbol</th>
                        <th>Avg_Days_Held</th>
                        <th>Gain_Loss</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(item_rows)}
                </tbody>
            </table>
            <div class=\"day-total\">Total &nbsp; {fmt_total(day_total)}</div>
        </div>
        """
    )

page = f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
  <title>Stock Gain / Loss</title>
  <style>
    body {{
      margin: 0;
      padding: 30px;
      background: #f3f4f6;
      font-family: Arial, sans-serif;
      color: #111827;
    }}
    .container {{
      max-width: 1100px;
      margin: 0 auto;
      background: white;
      border-radius: 12px;
      box-shadow: 0 4px 16px rgba(0,0,0,0.08);
      padding: 24px 28px;
    }}
    h1 {{
      margin: 0 0 10px 0;
      font-size: 2rem;
    }}
    .subtitle {{
      margin-bottom: 22px;
      color: #6b7280;
      font-size: 14px;
    }}
    .chart-block {{
      border-top: 1px solid #e5e7eb;
      margin-bottom: 24px;
      padding-top: 16px;
    }}
        .summary-block {{
            margin: 10px 0 18px 0;
            padding: 12px 14px;
            background: #f9fafb;
            border: 1px solid #e5e7eb;
            border-radius: 8px;
        }}
        .summary-title {{
            font-weight: 700;
            margin-bottom: 6px;
            color: #111827;
        }}
    .chart-title {{
      font-weight: 700;
      font-size: 1.1rem;
      margin: 0 0 10px 0;
    }}
    .chart-wrap {{
      position: relative;
      width: 100%;
      min-height: 320px;
      height: 420px;
      overflow-x: auto;
    }}
    .date-block {{
      margin-bottom: 26px;
      border-top: 1px solid #e5e7eb;
      padding-top: 18px;
    }}
    .date-label {{
      font-weight: 700;
      font-size: 1.2rem;
      margin-bottom: 8px;
    }}
    .day-table {{
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
    }}
    th, td {{
      padding: 8px 12px;
      text-align: left;
      border-bottom: 1px solid #e5e7eb;
    }}
    th {{
      font-size: 12px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: #4b5563;
      background: #f9fafb;
    }}
    .symbol {{
      width: 50%;
      font-weight: 600;
    }}
    .days {{
      width: 20%;
      text-align: right;
      font-variant-numeric: tabular-nums;
    }}
    .gain {{
      width: 30%;
      text-align: right;
      font-variant-numeric: tabular-nums;
      font-weight: 700;
    }}
    .day-total {{
      margin-top: 8px;
      text-align: right;
      font-weight: 700;
      font-size: 1.05rem;
    }}
    .period-total {{
      margin-top: 20px;
      border-top: 2px solid #111827;
      padding-top: 12px;
      text-align: right;
      font-size: 1.15rem;
      font-weight: 700;
    }}
    .period-metrics {{
      margin-top: 8px;
      text-align: right;
      color: #374151;
      font-size: 0.95rem;
      line-height: 1.5;
    }}
    @media (max-width: 768px) {{
      body {{
        padding: 16px;
      }}
      .container {{
        padding: 16px;
      }}
      .chart-wrap {{
        height: 340px;
      }}
    }}
  </style>
</head>
<body>
  <div class=\"container\">
    <h1>Stock Gain / Loss</h1>
    <div class=\"subtitle\">{esc(report_date)} at {esc(report_time)}</div>
        <div class="summary-block">
            <div class="summary-title">Summary Statistics</div>
            <div class="period-total">Total Gain for Period Entered &nbsp; {fmt_total(total_gain)}</div>
            <div class="period-metrics">
                {f"Realized Return (validated trading-capital basis): {fmt_percent(realized_metrics['period_return'])}<br/>CAGR (annualized over {realized_metrics['period_days']} calendar days): {fmt_percent(realized_metrics['cagr'])}<br/>Average Trading Capital (daily tied-up cost basis): {fmt_total(realized_metrics['avg_trading_capital'])}<br/>Completed Transactions (sell count): {realized_metrics['sell_transactions_count']}<br/>Trading Days in Period: {realized_metrics['trade_days']}<br/>Account/Symbol Books Included: {realized_metrics['all_keys']}<br/>{voo_summary_text}<br/>{positions_unrealized_text}" if realized_metrics and realized_metrics['cagr'] is not None else "CAGR unavailable for this period."}
            </div>
        </div>
    <div class=\"chart-block\">
            <div class="chart-title">Cumulative Realized Gain/Loss</div>
      <div class=\"chart-wrap\">
        {chart_svg}
      </div>
    </div>
        <div class=\"chart-block\">
            <div class=\"chart-title\">Cumulative Realized/Unrealized/Net Gain/Loss vs VOO Benchmark Comparison</div>
            <div class=\"chart-wrap\">
                {compare_chart_svg}
            </div>
        </div>
    {''.join(sections_html)}
  </div>
</body>
</html>
"""

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write(page)

print()
print("HTML report created:")
print(OUTPUT_FILE)
print()

# webbrowser.open(OUTPUT_FILE.resolve().as_uri())
