import unittest
from unittest.mock import patch

import pandas as pd

from my_package import main


class DummyRestClient:
    def __init__(self, api_key: str):
        self.api_key = api_key


class FakeShortInterestItem:
    def __init__(self, settlement_date: str, short_interest: int, ticker: str):
        self.settlement_date = settlement_date
        self.short_interest = short_interest
        self.ticker = ticker


class FakeRestClient:
    def __init__(self, results):
        self._results = results

    def list_short_interest(self, **_kwargs):
        return self._results


class TestMain(unittest.TestCase):
    def test_build_client_requires_api_key(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(RuntimeError):
                main.build_client()

    def test_build_client_uses_api_key(self):
        with patch.dict("os.environ", {"POLYGON_API_KEY": "secret-key"}, clear=True):
            with patch("my_package.main.RESTClient", DummyRestClient):
                client = main.build_client()
        self.assertIsInstance(client, DummyRestClient)
        self.assertEqual(client.api_key, "secret-key")

    def test_fetch_short_interest_returns_dataframe(self):
        items = [
            FakeShortInterestItem("2025-10-01", 1000, "AAPL"),
            FakeShortInterestItem("2025-10-02", 1500, "AAPL"),
        ]
        client = FakeRestClient(items)

        df = main.fetch_short_interest(client, "AAPL", "2025-10-01", "2025-10-31")

        self.assertEqual(list(df.columns), ["date", "short_interest", "ticker"])
        self.assertEqual(len(df), 2)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(df["date"]))
        self.assertListEqual(df["short_interest"].tolist(), [1000, 1500])

    def test_plot_short_interest_can_skip_show(self):
        data = pd.DataFrame(
            {
                "date": pd.to_datetime(["2025-10-01", "2025-10-02"]),
                "short_interest": [1000, 1200],
            }
        )

        # Should not raise when show_plot is False
        main.plot_short_interest(data, "AAPL", show_plot=False)

    def test_main_allows_dependency_injection(self):
        items = [FakeShortInterestItem("2025-10-01", 1000, "MSFT")]
        client = FakeRestClient(items)

        result_df = main.main("MSFT", client=client, show_plot=False)

        self.assertEqual(result_df.iloc[0]["ticker"], "MSFT")
        self.assertEqual(result_df.iloc[0]["short_interest"], 1000)


if __name__ == "__main__":
    unittest.main()
