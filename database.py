"""
SQL Server persistence for the OKX BTC spot bot.

This module does not place exchange orders. It records confirmed fills supplied
by the caller, calculates per-lot break-even values, and reads open lots.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from typing import Optional

import pyodbc
from dotenv import load_dotenv
from lot_math import calculate_break_even, allocate_remaining_buy_fee, dec

load_dotenv()

D = Decimal


class DatabaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class DatabaseSettings:
    server: str = os.getenv("DB_SERVER", r"DESKTOP\SQLEXPRESS")
    database: str = os.getenv("DB_DATABASE", "crypto_trading")
    driver: str = os.getenv("DB_DRIVER", "ODBC Driver 18 for SQL Server")
    trusted_connection: bool = os.getenv("DB_TRUSTED_CONNECTION", "true").lower() == "true"
    username: str = os.getenv("DB_USERNAME", "")
    password: str = os.getenv("DB_PASSWORD", "")
    encrypt: str = os.getenv("DB_ENCRYPT", "yes")
    trust_server_certificate: str = os.getenv("DB_TRUST_SERVER_CERTIFICATE", "yes")


settings = DatabaseSettings()


def _connection_string() -> str:
    parts = [
        f"DRIVER={{{settings.driver}}}",
        f"SERVER={settings.server}",
        f"DATABASE={settings.database}",
        f"Encrypt={settings.encrypt}",
        f"TrustServerCertificate={settings.trust_server_certificate}",
        "Connection Timeout=10",
    ]
    if settings.trusted_connection:
        parts.append("Trusted_Connection=yes")
    else:
        if not settings.username or not settings.password:
            raise DatabaseError("SQL authentication selected but DB_USERNAME/DB_PASSWORD are missing.")
        parts.extend([f"UID={settings.username}", f"PWD={settings.password}"])
    return ";".join(parts) + ";"


def get_connection():
    try:
        return pyodbc.connect(_connection_string(), autocommit=False)
    except pyodbc.Error as exc:
        raise DatabaseError(f"Could not connect to SQL Server: {exc}") from exc


def test_connection() -> str:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT DB_NAME(), @@SERVERNAME, @@VERSION")
        row = cur.fetchone()
        return f"Database: {row[0]} | Server: {row[1]}"


def verify_schema() -> None:
    required = {
        "dbo.okx_active_lots",
        "dbo.okx_sold_lots",
        "dbo.okx_archive",
    }
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT s.name + '.' + t.name
            FROM sys.tables t
            JOIN sys.schemas s ON s.schema_id = t.schema_id
            WHERE s.name = 'dbo'
              AND t.name IN ('okx_active_lots', 'okx_sold_lots', 'okx_archive')
        """)
        found = {row[0] for row in cur.fetchall()}
    missing = required - found
    if missing:
        raise DatabaseError(
            "Missing required tables: " + ", ".join(sorted(missing))
            + ". Run the three revised SQL scripts in the configured database."
        )


def create_active_lot(
    *,
    acquisition_date_utc,
    quantity,
    buy_price_usdt,
    gross_cost_usdt,
    buy_fee_usdt,
    purchase_value_aud,
    buy_fee_aud,
    purchase_aud_exchange_rate,
    exchange_order_id: Optional[str] = None,
    exchange_trade_id: Optional[str] = None,
    estimated_sell_fee_rate=D("0.001"),
) -> int:
    """
    Insert one active lot for one confirmed buy fill.
    Call once per unique exchange fill, never once per submitted order.
    """
    qty = _decimal(quantity, "quantity")
    price = _decimal(buy_price_usdt, "buy_price_usdt")
    gross = _decimal(gross_cost_usdt, "gross_cost_usdt")
    fee = _decimal(buy_fee_usdt, "buy_fee_usdt")
    aud_value = _decimal(purchase_value_aud, "purchase_value_aud")
    aud_fee = _decimal(buy_fee_aud, "buy_fee_aud")
    fx = _decimal(purchase_aud_exchange_rate, "purchase_aud_exchange_rate")
    sell_fee = _decimal(estimated_sell_fee_rate, "estimated_sell_fee_rate")

    if qty <= 0 or price < 0 or gross < 0 or fee < 0:
        raise ValueError("Invalid buy fill values.")
    if aud_value < 0 or aud_fee < 0 or fx <= 0:
        raise ValueError("Invalid AUD values or exchange rate.")
    if not D("0") <= sell_fee < D("1"):
        raise ValueError("Invalid estimated sell fee rate.")

    with get_connection() as conn:
        cur = conn.cursor()
        if exchange_trade_id:
            cur.execute(
                "SELECT LotID FROM dbo.okx_active_lots WHERE ExchangeTradeID = ?",
                exchange_trade_id,
            )
            existing = cur.fetchone()
            if existing:
                return int(existing[0])
            cur.execute(
                "SELECT LotID FROM dbo.okx_archive WHERE LotID IN "
                "(SELECT LotID FROM dbo.okx_sold_lots WHERE ExchangeTradeID = ?)",
                exchange_trade_id,
            )
            if cur.fetchone():
                raise DatabaseError("This exchange trade ID already appears in historical sale records.")

        cur.execute("""
            INSERT INTO dbo.okx_active_lots
            (
                Symbol, AcquisitionDateUTC, OriginalQuantity,
                OriginalBuyPriceUSDT, OriginalCostUSDT, BuyFeeUSDT,
                RemainingQuantity, RemainingCostUSDT,
                PurchaseValueAUD, BuyFeeAUD, RemainingCostAUD,
                PurchaseAUDExchangeRate, EstimatedSellFeeRate,
                ExchangeOrderID, ExchangeTradeID
            )
            OUTPUT INSERTED.LotID
            VALUES
            ('BTC-USDT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, acquisition_date_utc, qty, price, gross, fee, qty, gross,
             aud_value, aud_fee, aud_value, fx, sell_fee,
             exchange_order_id, exchange_trade_id)
        lot_id = int(cur.fetchone()[0])
        conn.commit()
        return lot_id


def get_active_lots():
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT LotID, AcquisitionDateUTC, OriginalQuantity,
                   RemainingQuantity, RemainingCostUSDT, BuyFeeUSDT,
                   EstimatedSellFeeRate, ExchangeOrderID, ExchangeTradeID
            FROM dbo.okx_active_lots
            WHERE Symbol = 'BTC-USDT'
            ORDER BY AcquisitionDateUTC, LotID
        """)
        columns = [column[0] for column in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]



def get_lot_break_even(lot_id: int, target_net_profit_rate=D("0")) -> Decimal:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT RemainingQuantity, RemainingCostUSDT, BuyFeeUSDT,
                   EstimatedSellFeeRate, OriginalQuantity
            FROM dbo.okx_active_lots
            WHERE LotID = ? AND Symbol = 'BTC-USDT'
        """, int(lot_id))
        row = cur.fetchone()

    if not row:
        raise DatabaseError(f"Active BTC lot {lot_id} was not found.")

    remaining_quantity = D(str(row[0]))
    remaining_buy_fee = allocate_remaining_buy_fee(
        D(str(row[2])), D(str(row[4])), remaining_quantity
    )
    return calculate_break_even(
        quantity=remaining_quantity,
        buy_cost_usdt=D(str(row[1])),
        buy_fee_usdt=remaining_buy_fee,
        estimated_sell_fee_rate=D(str(row[3])),
        target_net_profit_rate=dec(target_net_profit_rate, "target_net_profit_rate"),
    )
