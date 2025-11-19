import os

from polygon import RESTClient
from dotenv import load_dotenv
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import matplotlib.dates as mdates


def build_client() -> RESTClient:
    """
    Build a Polygon REST client using the POLYGON_API_KEY environment variable.
    Raises:
        RuntimeError: if the API key is missing.
    """
    load_dotenv()
    api_key = os.getenv("POLYGON_API_KEY")
    if not api_key:
        raise RuntimeError("Set the POLYGON_API_KEY environment variable.")
    return RESTClient(api_key)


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


def plot_short_interest(data: pd.DataFrame, ticker_symbol: str) -> None:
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
    plt.show()


def main() -> None:
    """Entrypoint for fetching and plotting short interest data."""
    client = build_client()
    ticker_symbol = (
        input(f"Enter a ticker symbol: ").strip().upper()
    )
    short_interest = fetch_short_interest(
        client, ticker_symbol, "2025-10-01", "2025-11-18"
    )
    print(short_interest)
    plot_short_interest(short_interest, ticker_symbol)


if __name__ == "__main__":
    main()
