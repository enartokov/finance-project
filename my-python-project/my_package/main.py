import os
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import pandas as pd
from polygon import RESTClient


def build_client() -> RESTClient:
    """
    Build a Polygon REST client using the POLYGON_API_KEY environment variable.
    Raises:
        RuntimeError: if the API key is missing.
    """
    load_env_file()
    api_key = os.getenv("POLYGON_API_KEY")
    if not api_key:
        raise RuntimeError("Set the POLYGON_API_KEY environment variable.")
    return RESTClient(api_key)


def load_env_file(env_path: str = ".env") -> None:
    """Load environment variables from a .env file if it exists."""

    env_file = Path(env_path)
    if not env_file.exists():
        return

    for line in env_file.read_text().splitlines():
        if not line or line.strip().startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def fetch_short_interest(
    client: RESTClient,
    ticker: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """Fetch short interest data for a ticker within the provided date range."""
    data = []
    for item in client.list_short_interest(
        ticker=ticker,
        settlement_date_gte=start_date,
        settlement_date_lte=end_date,
        sort="settlement_date.asc",
        limit=1000,
    ):
        data.append(
            {
                "date": item.settlement_date,
                "short_interest": item.short_interest,
                "ticker": item.ticker,
            }
        )
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    return df


def plot_short_interest(
    data: pd.DataFrame, ticker_symbol: str, *, show_plot: bool = True
) -> None:
    """Plot the fetched short interest data."""
    plt.figure(figsize=(10, 5))
    plt.plot(
        data["date"],
        data["short_interest"],
        marker="o",
        linestyle="-",
        color="red",
    )
    plt.title(f"Short Interest in {ticker_symbol}", fontsize=14, fontweight="bold")
    plt.xlabel("Date")
    plt.ylabel("Short Interest")
    plt.grid(True)

    plt.gca().xaxis.set_major_locator(mdates.MonthLocator())
    plt.gca().xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    plt.xticks(rotation=45)
    plt.gca().yaxis.set_major_formatter(ticker.StrMethodFormatter("{x:,.0f}"))

    plt.tight_layout()
    if show_plot:
        plt.show()
    else:
        plt.close()


def main(
    ticker_symbol: str | None = None,
    *,
    client: RESTClient | None = None,
    show_plot: bool = True,
) -> pd.DataFrame:
    """Entrypoint for fetching and plotting short interest data."""

    client = client or build_client()
    ticker_symbol = ticker_symbol or input("Enter a ticker symbol: ").strip().upper()

    short_interest = fetch_short_interest(
        client, ticker_symbol, "2025-10-01", "2025-11-18"
    )
    print(short_interest)
    plot_short_interest(short_interest, ticker_symbol, show_plot=show_plot)
    return short_interest


if __name__ == "__main__":
    main()
