import yfinance as yf
import pandas as pd


def get_market_history(
    ticker_symbol,
    period="1y",
    interval="1d"
):
    """
    Yahoo Finance se historical market prices fetch karta hai.

    auto_adjust=True:
    OHLC prices ko dividends aur stock splits ke
    liye adjust karta hai.
    """

    symbol = ticker_symbol.strip().upper()

    if not symbol:
        raise ValueError("Ticker symbol cannot be empty.")

    try:
        ticker = yf.Ticker(symbol)

        history = ticker.history(
            period=period,
            interval=interval,
            auto_adjust=True,
            actions=True,
            raise_errors=True
        )

        if history.empty:
            raise ValueError(
                f"No market data returned for {symbol}."
            )

        required_columns = [
            "Open",
            "High",
            "Low",
            "Close",
            "Volume"
        ]

        missing_columns = [
            column
            for column in required_columns
            if column not in history.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing market columns: {missing_columns}"
            )

        history.index.name = "market_date"

        return history

    except Exception as exc:
        raise RuntimeError(
            f"Yahoo Finance data fetch failed for {symbol}: {exc}"
        ) from exc


def calculate_market_indicators(history):
    """
    Historical market data se basic indicators calculate karta hai.
    """

    if history.empty:
        raise ValueError("History dataframe is empty.")

    close_prices = history["Close"].dropna()

    if len(close_prices) < 2:
        raise ValueError(
            "At least two closing-price observations are required."
        )

    daily_returns = close_prices.pct_change().dropna()

    volatility = (
        daily_returns.std() * (252 ** 0.5) * 100
        if len(daily_returns) > 1
        else None
    )

    return {
        "first_close": float(close_prices.iloc[0]),
        "latest_close": float(close_prices.iloc[-1]),
        "total_return_percent": float(
            (close_prices.iloc[-1] / close_prices.iloc[0] - 1) * 100
        ),
        "annualized_volatility_percent": (
            float(volatility) if volatility is not None else None
        ),
        "observations": int(len(close_prices))
    }