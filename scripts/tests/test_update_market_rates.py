# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from datetime import date
from http.client import IncompleteRead
from pathlib import Path
from types import ModuleType
from unittest.mock import call, patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "update_market_rates.py"
TREASURY_CURRENT_MONTH_SOURCE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "current-month/par-yield-curve/csv/current-month.csv"
)
TREASURY_2026_SOURCE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rate-archives/par-yield-curve-rates-2026.csv"
)
TREASURY_HISTORICAL_SOURCE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rate-archives/par-yield-curve-rates-1990-2023.csv"
)
LEGACY_TREASURY_1990_SOURCE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/1990/all?field_tdr_date_value=1990&"
    "type=daily_treasury_yield_curve&page=&_format=csv"
)
FED_FUNDS_SOURCE_URL = (
    "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.csv?"
    "startDate=2000-07-03&endDate=2026-06-12"
)
SOFR_SOURCE_URL = (
    "https://markets.newyorkfed.org/api/rates/all/search.csv?"
    "startDate=2018-04-02&endDate=2026-06-12"
)
NYFED_HEADER = (
    "Effective Date,Rate Type,Rate (%),1st Percentile (%),25th Percentile (%),"
    "75th Percentile (%),99th Percentile (%),Volume ($Billions),"
    "Target Rate From (%),Target Rate To (%),Intra Day - Low (%),"
    "Intra Day - High (%),Standard Deviation (%),30-Day Average SOFR,"
    "90-Day Average SOFR,180-Day Average SOFR,SOFR Index,"
    "Revision Indicator (Y/N),Footnote ID\n"
)
TREASURY_2026_CSV = (
    'Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr",'
    '"3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"\n'
    "06/12/2026,3.69,3.70,3.70,3.78,3.79,3.82,3.86,4.09,4.12,4.21,4.34,4.48,4.98,4.97\n"
    "06/11/2026,3.69,3.69,3.70,3.78,3.79,3.81,3.85,4.05,4.09,4.18,4.31,4.45,4.96,4.95\n"
    "06/10/2026,3.69,3.70,3.72,3.79,3.80,3.82,3.90,4.13,4.17,4.27,4.40,4.55,,5.03\n"
)
TREASURY_1990_CSV = (
    "date,1 mo,2 mo,3 mo,4 mo,6 mo,1 yr,2 yr,3 yr,5 yr,7 yr,10 yr,20 yr,30 yr\n"
    "12/28/1990,,,6.64,,6.85,6.91,7.25,7.48,7.78,8.08,8.14,,8.31\n"
    "12/31/1990,,,6.63,,6.73,6.82,7.15,7.40,7.68,8.00,8.08,,8.26\n"
)
FED_FUNDS_CSV = (
    NYFED_HEADER
    +
    "07/05/2000,EFFR,6.52,,,,,,6.50,,2.00,6.94,0.50,,,,,,\n"
    "07/03/2000,EFFR,7.03,,,,,,6.50,,5.50,7.50,0.28,,,,,,\n"
    "07/04/2000,EFFR,,,,,,,,,,,,,,,,,\n"
)
SOFR_CSV = (
    NYFED_HEADER
    +
    "04/03/2018,SOFRAI,,,,,,,,,,,,1.81000,1.80500,1.80250,1.00012345,,\n"
    +
    "04/03/2018,SOFR,1.83,1.62,1.81,1.91,2.00,825,,,,,,,,,,,\n"
    "04/02/2018,SOFRAI,,,,,,,,,,,,1.80000,1.80000,1.80000,1.00000000,,\n"
    "04/02/2018,SOFR,1.80,1.25,1.77,1.89,2.25,849,,,,,,,,,,,\n"
)
SOFR_AVERAGE_INDEX_ONLY_CSV = (
    NYFED_HEADER
    +
    "06/15/2026,SOFRAI,,,,,,,,,,,,3.60136,3.63561,3.67923,1.24721652,,\n"
)


class FakeHttpResponse:
    def __init__(self, body: bytes, headers: dict[str, str] | None = None) -> None:
        self.body = body
        self.headers = headers if headers is not None else {}

    def __enter__(self) -> "FakeHttpResponse":
        return self

    def __exit__(self, _exc_type: object, _exc: object, _traceback: object) -> bool:
        return False

    def read(self, _amount: int) -> bytes:
        return self.body


def load_updater_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("update_market_rates", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("updater module spec should load")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class MarketRateUpdaterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.updater = load_updater_module()

    def test_fetch_text_retries_incomplete_chunked_response(self) -> None:
        calls = 0
        original_urlopen = self.updater.urlopen

        def flaky_urlopen(_request: object, timeout: int) -> FakeHttpResponse:
            nonlocal calls
            self.assertEqual(self.updater.REQUEST_TIMEOUT_SECONDS, timeout)
            calls += 1
            if calls == 1:
                raise IncompleteRead(b"partial")
            return FakeHttpResponse(b"\xef\xbb\xbfDate\n")

        try:
            self.updater.urlopen = flaky_urlopen

            text = self.updater.fetch_text(TREASURY_2026_SOURCE_URL)
        finally:
            self.updater.urlopen = original_urlopen

        self.assertEqual("Date\n", text)
        self.assertEqual(2, calls)

    def test_fetch_text_fails_closed_after_retry_exhaustion(self) -> None:
        calls = 0
        original_urlopen = self.updater.urlopen

        def broken_urlopen(_request: object, timeout: int) -> FakeHttpResponse:
            nonlocal calls
            self.assertEqual(self.updater.REQUEST_TIMEOUT_SECONDS, timeout)
            calls += 1
            raise IncompleteRead(b"partial")

        try:
            self.updater.urlopen = broken_urlopen

            with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                self.updater.fetch_text(TREASURY_2026_SOURCE_URL)
        finally:
            self.updater.urlopen = original_urlopen

        self.assertEqual(self.updater.FETCH_ATTEMPTS, calls)
        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.FETCH_FAILED,
            context.exception.code,
        )

    def test_fetch_text_rejects_oversized_response_without_retry(self) -> None:
        calls = 0
        original_urlopen = self.updater.urlopen

        def oversized_urlopen(_request: object, timeout: int) -> FakeHttpResponse:
            nonlocal calls
            self.assertEqual(self.updater.REQUEST_TIMEOUT_SECONDS, timeout)
            calls += 1
            return FakeHttpResponse(
                b"",
                {"Content-Length": str(self.updater.MAX_RESPONSE_BYTES + 1)},
            )

        try:
            self.updater.urlopen = oversized_urlopen

            with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                self.updater.fetch_text(TREASURY_2026_SOURCE_URL)
        finally:
            self.updater.urlopen = original_urlopen

        self.assertEqual(1, calls)
        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.FETCH_TOO_LARGE,
            context.exception.code,
        )

    def test_parses_current_treasury_yield_curve_into_basis_points(self) -> None:
        records = self.updater.parse_treasury_csv(
            TREASURY_2026_CSV, TREASURY_2026_SOURCE_URL
        )

        self.assertEqual(3, len(records))
        self.assertEqual("2026-06-10", records[0].date)
        self.assertEqual(369, records[0].par_yields_basis_points["1_month"])
        self.assertEqual(370, records[0].par_yields_basis_points["6_week"])
        self.assertEqual(455, records[0].par_yields_basis_points["10_year"])
        self.assertIsNone(records[0].par_yields_basis_points["20_year"])
        self.assertEqual(503, records[0].par_yields_basis_points["30_year"])

    def test_parses_historical_treasury_headers_with_missing_newer_tenors(self) -> None:
        records = self.updater.parse_treasury_csv(
            TREASURY_1990_CSV, TREASURY_HISTORICAL_SOURCE_URL
        )

        self.assertEqual(2, len(records))
        self.assertEqual("1990-12-28", records[0].date)
        self.assertIsNone(records[0].par_yields_basis_points["1_month"])
        self.assertIsNone(records[0].par_yields_basis_points["20_year"])
        self.assertEqual(664, records[0].par_yields_basis_points["3_month"])
        self.assertEqual(831, records[0].par_yields_basis_points["30_year"])

    def test_retired_treasury_source_url_can_still_be_loaded_from_json(self) -> None:
        stored_record = {
            "date": "1990-12-28",
            "par_yields_basis_points": [None] * len(self.updater.TREASURY_TENOR_KEYS),
            "source_url": LEGACY_TREASURY_1990_SOURCE_URL,
        }

        record = self.updater.parse_treasury_json_record(stored_record)

        self.assertEqual(LEGACY_TREASURY_1990_SOURCE_URL, record.source_url)

    def test_treasury_source_urls_match_the_archive_boundary(self) -> None:
        expected_urls = {
            1990: TREASURY_HISTORICAL_SOURCE_URL,
            2023: TREASURY_HISTORICAL_SOURCE_URL,
            2024: TREASURY_2026_SOURCE_URL.replace("2026.csv", "2024.csv"),
            2026: TREASURY_2026_SOURCE_URL,
        }

        for year, expected_url in expected_urls.items():
            with self.subTest(year=year):
                self.assertEqual(
                    expected_url, self.updater.build_treasury_source_url(year)
                )

    def test_treasury_update_fetches_shared_archive_once_and_limits_the_years(self) -> None:
        historical_csv = TREASURY_1990_CSV + (
            "12/31/1991,,,4.07,,4.16,4.38,4.88,5.45,6.13,6.54,6.71,,7.40\n"
            "12/31/1992,,,3.20,,3.36,3.64,4.46,4.95,5.69,6.27,6.70,,7.39\n"
        )
        responses = {
            TREASURY_HISTORICAL_SOURCE_URL: historical_csv,
            TREASURY_2026_SOURCE_URL: TREASURY_2026_CSV,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            year_dir = root / "by-year"
            with patch.object(
                self.updater, "fetch_text", side_effect=responses.__getitem__
            ) as fetch:
                result = self.updater.update_treasury_from_years(
                    [1990, 1992, 2026], root / "manifest.json", year_dir, True
                )

            self.assertEqual((6, 0, 6, True), result)
            self.assertEqual(
                [call(TREASURY_HISTORICAL_SOURCE_URL), call(TREASURY_2026_SOURCE_URL)],
                fetch.call_args_list,
            )
            self.assertEqual(
                {
                    "1990-treasury-yield-curve.json",
                    "1992-treasury-yield-curve.json",
                    "2026-treasury-yield-curve.json",
                },
                {path.name for path in year_dir.iterdir()},
            )

    def test_treasury_update_rejects_missing_backfill_year_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(self.updater, "fetch_text", return_value=TREASURY_1990_CSV):
                with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                    self.updater.update_treasury_from_years(
                        [1990, 1991], root / "manifest.json", root / "by-year", True
                    )

            self.assertEqual(
                self.updater.MarketRateUpdateErrorCode.INVALID_CSV, context.exception.code
            )
            self.assertEqual([], list(root.iterdir()))

    def test_default_treasury_cli_refresh_uses_only_the_live_feed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_path = root / "manifest.json"
            year_dir = root / "by-year"
            self.updater.update_treasury_from_csv_texts(
                [(TREASURY_2026_SOURCE_URL, "Date,3 Mo\n11/30/2026,4.30\n")],
                manifest_path,
                year_dir,
                True,
            )
            with patch.object(
                self.updater, "fetch_text", return_value="Date,3 Mo\n12/01/2026,4.32\n"
            ) as fetch, patch.object(
                self.updater, "current_utc_date", return_value=date(2026, 12, 2)
            ), patch("sys.stdout"):
                result = self.updater.main(
                    [
                        "--dataset", "treasury-yield-curve", "--write",
                        "--treasury-manifest-path", str(manifest_path),
                        "--treasury-year-dir", str(year_dir),
                    ]
                )

            self.assertEqual(0, result)
            fetch.assert_called_once_with(TREASURY_CURRENT_MONTH_SOURCE_URL)
            records = self.updater.load_treasury_records(year_dir, root / "rates.json")
            self.assertEqual(
                ["2026-11-30", "2026-12-01"], [record.date for record in records]
            )

    def test_treasury_month_rollover_recovers_missing_dates(self) -> None:
        responses = {
            TREASURY_CURRENT_MONTH_SOURCE_URL: "Date,3 Mo\n12/01/2026,4.32\n",
            TREASURY_2026_SOURCE_URL: (
                "Date,3 Mo\n12/01/2026,4.32\n11/30/2026,4.30\n11/27/2026,4.29\n"
            ),
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_path = root / "manifest.json"
            year_dir = root / "by-year"
            self.updater.update_treasury_from_csv_texts(
                [(TREASURY_2026_SOURCE_URL, "Date,3 Mo\n11/27/2026,4.29\n")],
                manifest_path,
                year_dir,
                True,
            )
            with patch.object(
                self.updater, "fetch_text", side_effect=responses.__getitem__
            ) as fetch, patch.object(
                self.updater, "current_utc_date", return_value=date(2026, 12, 2)
            ):
                result = self.updater.update_treasury_from_current_month(
                    manifest_path, year_dir, True
                )

            self.assertEqual((3, 1, 3, True), result)
            self.assertEqual(
                [call(TREASURY_CURRENT_MONTH_SOURCE_URL), call(TREASURY_2026_SOURCE_URL)],
                fetch.call_args_list,
            )
            records = self.updater.load_treasury_records(year_dir, root / "rates.json")
            self.assertEqual(
                ["2026-11-27", "2026-11-30", "2026-12-01"],
                [record.date for record in records],
            )

    def test_treasury_year_rollover_only_fetches_the_previous_year_archive(self) -> None:
        archive_url = TREASURY_2026_SOURCE_URL.replace("2026.csv", "2025.csv")
        responses = {
            TREASURY_CURRENT_MONTH_SOURCE_URL: "Date,3 Mo\n01/02/2026,3.66\n",
            archive_url: "Date,3 Mo\n12/31/2025,3.67\n12/30/2025,3.68\n",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_path = root / "manifest.json"
            year_dir = root / "by-year"
            self.updater.update_treasury_from_csv_texts(
                [(archive_url, "Date,3 Mo\n12/30/2025,3.68\n")],
                manifest_path,
                year_dir,
                True,
            )
            with patch.object(
                self.updater, "fetch_text", side_effect=responses.__getitem__
            ) as fetch, patch.object(
                self.updater, "current_utc_date", return_value=date(2026, 1, 2)
            ):
                result = self.updater.update_treasury_from_current_month(
                    manifest_path, year_dir, True
                )

            self.assertEqual((3, 1, 3, True), result)
            self.assertEqual(
                [call(TREASURY_CURRENT_MONTH_SOURCE_URL), call(archive_url)],
                fetch.call_args_list,
            )
            records = self.updater.load_treasury_records(year_dir, root / "rates.json")
            self.assertEqual(
                ["2025-12-30", "2025-12-31", "2026-01-02"],
                [record.date for record in records],
            )

    def test_treasury_rollover_refuses_to_advance_when_archive_lags(self) -> None:
        responses = {
            TREASURY_CURRENT_MONTH_SOURCE_URL: "Date,3 Mo\n12/01/2026,4.32\n",
            TREASURY_2026_SOURCE_URL: "Date,3 Mo\n11/27/2026,4.29\n",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_path = root / "manifest.json"
            year_dir = root / "by-year"
            self.updater.update_treasury_from_csv_texts(
                [(TREASURY_2026_SOURCE_URL, responses[TREASURY_2026_SOURCE_URL])],
                manifest_path,
                year_dir,
                True,
            )
            with patch.object(
                self.updater, "fetch_text", side_effect=responses.__getitem__
            ), patch.object(
                self.updater, "current_utc_date", return_value=date(2026, 12, 2)
            ):
                with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                    self.updater.update_treasury_from_current_month(
                        manifest_path, year_dir, True
                    )

            self.assertEqual(
                self.updater.MarketRateUpdateErrorCode.STALE_TREASURY_SOURCE,
                context.exception.code,
            )
            records = self.updater.load_treasury_records(year_dir, root / "rates.json")
            self.assertEqual(["2026-11-27"], [record.date for record in records])

    def test_treasury_live_feed_rejects_invalid_months_or_values(self) -> None:
        for csv_text in (
            "Date,3 Mo\n11/30/2026,4.30\n12/01/2026,4.32\n",
            "Date,3 Mo\n12/03/2026,4.32\n",
            "Date,3 Mo\n12/01/2026,\n",
        ):
            with self.subTest(csv_text=csv_text), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with patch.object(
                    self.updater, "fetch_text", return_value=csv_text
                ), patch.object(
                    self.updater, "current_utc_date", return_value=date(2026, 12, 2)
                ):
                    with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                        self.updater.update_treasury_from_current_month(
                            root / "manifest.json", root / "by-year", True
                        )

                self.assertEqual(
                    self.updater.MarketRateUpdateErrorCode.INVALID_CSV,
                    context.exception.code,
                )
                self.assertEqual([], list(root.iterdir()))

    def test_treasury_csv_rejects_rows_outside_the_published_source_period(self) -> None:
        for text, source_url in (
            (TREASURY_2026_CSV, TREASURY_HISTORICAL_SOURCE_URL),
            (TREASURY_1990_CSV, TREASURY_2026_SOURCE_URL),
        ):
            with self.subTest(source_url=source_url):
                with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                    self.updater.parse_treasury_csv(text, source_url)

                self.assertEqual(
                    self.updater.MarketRateUpdateErrorCode.INVALID_CSV, context.exception.code
                )

    def test_treasury_csv_rejects_duplicate_headers_after_case_normalization(self) -> None:
        with self.assertRaises(self.updater.MarketRateUpdateError) as context:
            self.updater.parse_treasury_csv(
                "date,3 mo,3 Mo\n01/02/1990,7.83,7.84\n", TREASURY_HISTORICAL_SOURCE_URL
            )

        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.INVALID_CSV, context.exception.code
        )

    def test_treasury_update_writes_manifest_and_year_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest_path = root / "treasury" / "treasury-yield-curve" / "manifest.json"
            year_dir = root / "treasury" / "treasury-yield-curve" / "by-year"

            first_result = self.updater.update_treasury_from_csv_texts(
                [(TREASURY_2026_SOURCE_URL, TREASURY_2026_CSV)],
                manifest_path,
                year_dir,
                True,
            )
            second_result = self.updater.update_treasury_from_csv_texts(
                [(TREASURY_2026_SOURCE_URL, TREASURY_2026_CSV)],
                manifest_path,
                year_dir,
                True,
            )

            self.assertEqual((3, 0, 3, True), first_result)
            self.assertEqual((3, 3, 3, False), second_result)
            self.assertIn('"record_storage": "by_year"', manifest_path.read_text(encoding="utf-8"))
            self.assertFalse((manifest_path.parent / "rates.json").exists())
            self.assertIn(
                '"date": "2026-06-12"',
                (year_dir / "2026-treasury-yield-curve.json").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertIn(
                '"par_yields_basis_points": [',
                (year_dir / "2026-treasury-yield-curve.json").read_text(
                    encoding="utf-8"
                ),
            )

    def test_parses_nyfed_effr_and_missing_observation(self) -> None:
        records = self.updater.parse_nyfed_csv(
            FED_FUNDS_CSV,
            FED_FUNDS_SOURCE_URL,
            self.updater.NYFED_DATASET_BY_ID["federal-funds"],
        )

        self.assertEqual(3, len(records))
        self.assertEqual("2000-07-03", records[0].date)
        self.assertEqual("EFFR", records[0].rate_type)
        self.assertEqual(703, records[0].rate_basis_points)
        self.assertIsNone(records[1].rate_basis_points)

    def test_parses_sofr_from_secured_endpoint(self) -> None:
        records = self.updater.parse_nyfed_csv(
            SOFR_CSV,
            SOFR_SOURCE_URL,
            self.updater.NYFED_DATASET_BY_ID["sofr"],
        )

        self.assertEqual(2, len(records))
        self.assertEqual("2018-04-02", records[0].date)
        self.assertEqual("SOFR", records[0].rate_type)
        self.assertEqual(180, records[0].rate_basis_points)
        self.assertEqual(125, records[0].percentile_1_basis_points)
        self.assertEqual(177, records[0].percentile_25_basis_points)
        self.assertEqual(189, records[0].percentile_75_basis_points)
        self.assertEqual(225, records[0].percentile_99_basis_points)
        self.assertEqual(849, records[0].volume_billions)
        self.assertEqual(180000, records[0].average_30_day_basis_points_scaled_1000)
        self.assertEqual(180000, records[0].average_90_day_basis_points_scaled_1000)
        self.assertEqual(180000, records[0].average_180_day_basis_points_scaled_1000)
        self.assertEqual(100000000, records[0].sofr_index_scaled_100000000)

    def test_sofr_update_writes_complete_canonical_and_derived_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.updater.NyFedRateDataset(
                dataset_id="sofr",
                path_slug=f"{directory}/sofr",
                rate_type="SOFR",
                api_group="secured",
                api_name="sofr",
                start_date=self.updater.date(2018, 4, 2),
                year_sharded=True,
                api_path="/api/rates/all/search.csv",
            )

            result = self.updater.update_nyfed_from_csv_text(
                SOFR_CSV,
                SOFR_SOURCE_URL,
                dataset,
                True,
            )

            self.assertEqual((2, 0, 2, True), result)
            canonical_json = (dataset.year_dir / "2018-sofr.json").read_text(
                encoding="utf-8"
            )
            self.assertIn('"volume_billions": 849', canonical_json)
            self.assertIn('"percentile_1_basis_points": 125', canonical_json)
            self.assertNotIn("percentiles_basis_points", canonical_json)
            self.assertNotIn("rate_type", canonical_json)
            self.assertNotIn("average_30_day_basis_points_scaled_1000", canonical_json)
            self.assertNotIn("sofr_index_scaled_100000000", canonical_json)
            derived_path = (
                Path(directory)
                / "sofr"
                / "sofr-30d-average"
                / "by-year"
                / "2018-sofr-30d-average.json"
            )
            self.assertIn(
                '"average_30_day_basis_points_scaled_1000": 180000',
                derived_path.read_text(encoding="utf-8"),
            )
            index_path = (
                Path(directory)
                / "sofr"
                / "sofr-index"
                / "by-year"
                / "2018-sofr-index.json"
            )
            self.assertIn(
                '"sofr_index_scaled_100000000": 100000000',
                index_path.read_text(encoding="utf-8"),
            )

    def test_sofr_average_index_only_row_does_not_create_sofr_observation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.updater.NyFedRateDataset(
                dataset_id="sofr",
                path_slug=f"{directory}/sofr",
                rate_type="SOFR",
                api_group="secured",
                api_name="sofr",
                start_date=self.updater.date(2018, 4, 2),
                year_sharded=True,
                api_path="/api/rates/all/search.csv",
            )

            result = self.updater.update_nyfed_from_csv_text(
                SOFR_AVERAGE_INDEX_ONLY_CSV,
                SOFR_SOURCE_URL,
                dataset,
                True,
            )

            self.assertEqual((1, 0, 0, True), result)
            self.assertFalse((dataset.year_dir / "2026-sofr.json").exists())
            average_path = (
                Path(directory)
                / "sofr"
                / "sofr-30d-average"
                / "by-year"
                / "2026-sofr-30d-average.json"
            )
            index_path = (
                Path(directory)
                / "sofr"
                / "sofr-index"
                / "by-year"
                / "2026-sofr-index.json"
            )
            self.assertIn(
                '"average_30_day_basis_points_scaled_1000": 360136',
                average_path.read_text(encoding="utf-8"),
            )
            self.assertIn(
                '"sofr_index_scaled_100000000": 124721652',
                index_path.read_text(encoding="utf-8"),
            )

    def test_sofr_update_reads_current_observation_only_json_shape(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.updater.NyFedRateDataset(
                dataset_id="sofr",
                path_slug=f"{directory}/sofr",
                rate_type="SOFR",
                api_group="secured",
                api_name="sofr",
                start_date=self.updater.date(2018, 4, 2),
                year_sharded=True,
                api_path="/api/rates/all/search.csv",
            )
            dataset.year_dir.mkdir(parents=True)
            (dataset.year_dir / "2018-sofr.json").write_text(
                (
                    "[\n"
                    "  {\n"
                    '    "date": "2018-04-02",\n'
                    '    "rate_basis_points": 180,\n'
                    '    "percentile_1_basis_points": 125,\n'
                    '    "percentile_25_basis_points": 177,\n'
                    '    "percentile_75_basis_points": 189,\n'
                    '    "percentile_99_basis_points": 225,\n'
                    '    "volume_billions": 849\n'
                    "  }\n"
                    "]\n"
                ),
                encoding="utf-8",
            )

            result = self.updater.update_nyfed_from_csv_text(
                SOFR_CSV,
                SOFR_SOURCE_URL,
                dataset,
                True,
            )

            self.assertEqual((2, 1, 2, True), result)
            canonical_json = (dataset.year_dir / "2018-sofr.json").read_text(
                encoding="utf-8"
            )
            self.assertNotIn("average_30_day_basis_points_scaled_1000", canonical_json)
            self.assertNotIn("sofr_index_scaled_100000000", canonical_json)

    def test_sofr_merge_enriches_publication_lag_record(self) -> None:
        partial = self.updater.NyFedReferenceRateRecord(
            date="2026-06-15",
            rate_type="SOFR",
            rate_basis_points=None,
            source_url=SOFR_SOURCE_URL,
            average_30_day_basis_points_scaled_1000=360136,
            average_90_day_basis_points_scaled_1000=363561,
            average_180_day_basis_points_scaled_1000=367923,
            sofr_index_scaled_100000000=124721652,
        )
        complete = self.updater.NyFedReferenceRateRecord(
            date="2026-06-15",
            rate_type="SOFR",
            rate_basis_points=365,
            source_url=SOFR_SOURCE_URL,
            percentile_1_basis_points=359,
            percentile_25_basis_points=363,
            percentile_75_basis_points=370,
            percentile_99_basis_points=374,
            volume_billions=3059,
            average_30_day_basis_points_scaled_1000=360136,
            average_90_day_basis_points_scaled_1000=363561,
            average_180_day_basis_points_scaled_1000=367923,
            sofr_index_scaled_100000000=124721652,
        )

        merged, changed = self.updater.merge_nyfed_records([partial], [complete])

        self.assertTrue(changed)
        self.assertEqual([complete], merged)

    def test_nyfed_update_writes_json_canonical_and_year_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.updater.NyFedRateDataset(
                dataset_id="federal-funds",
                path_slug=f"{directory}/fed-funds",
                rate_type="EFFR",
                api_group="unsecured",
                api_name="effr",
                start_date=self.updater.date(2000, 7, 3),
                year_sharded=True,
            )

            result = self.updater.update_nyfed_from_csv_text(
                FED_FUNDS_CSV,
                FED_FUNDS_SOURCE_URL,
                dataset,
                True,
            )

            self.assertEqual((3, 0, 3, True), result)
            self.assertIn(
                '"record_storage": "by_year"',
                dataset.manifest_path.read_text(encoding="utf-8"),
            )
            self.assertFalse(dataset.legacy_data_path.exists())
            self.assertIn(
                '"date": "2000-07-05"',
                (dataset.year_dir / "2000-fed-funds.json").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertNotIn(
                "rate_type",
                (dataset.year_dir / "2000-fed-funds.json").read_text(
                    encoding="utf-8"
                ),
            )

    def test_non_backfill_treasury_update_fetches_prior_year_boundary(self) -> None:
        args = self.updater.argparse.Namespace(
            start_year=1990,
            end_year=2026,
            backfill=False,
        )

        self.assertEqual([2025, 2026], self.updater.treasury_years_for_args(args))

    def test_conflicting_treasury_record_fails_closed(self) -> None:
        good_record = self.updater.parse_treasury_csv(
            TREASURY_2026_CSV, TREASURY_2026_SOURCE_URL
        )[0]
        bad_rates = dict(good_record.par_yields_basis_points)
        bad_rates["10_year"] = 999
        bad_record = self.updater.TreasuryYieldCurveRecord(
            date=good_record.date,
            par_yields_basis_points=bad_rates,
            source_url=good_record.source_url,
        )

        with self.assertRaises(self.updater.MarketRateUpdateError) as context:
            self.updater.merge_treasury_records([good_record], [bad_record])

        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.CONFLICTING_RECORD,
            context.exception.code,
        )

    def test_duplicate_existing_json_record_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            shard_path = (
                Path(directory) / "fed-funds" / "by-year" / "2000-fed-funds.json"
            )
            shard_path.parent.mkdir(parents=True)
            shard_path.write_text(
                (
                    "[\n"
                    "  {\n"
                    '    "date": "2000-07-03",\n'
                    '    "rate_basis_points": 703\n'
                    "  },\n"
                    "  {\n"
                    '    "date": "2000-07-03",\n'
                    '    "rate_basis_points": 703\n'
                    "  }\n"
                    "]\n"
                ),
                encoding="utf-8",
            )

            with self.assertRaises(self.updater.MarketRateUpdateError) as context:
                self.updater.update_nyfed_from_csv_text(
                    FED_FUNDS_CSV,
                    FED_FUNDS_SOURCE_URL,
                    self.updater.NyFedRateDataset(
                        dataset_id="federal-funds",
                        path_slug=str(shard_path.parents[1]),
                        rate_type="EFFR",
                        api_group="unsecured",
                        api_name="effr",
                        start_date=self.updater.date(2000, 7, 3),
                        year_sharded=True,
                    ),
                    True,
                )

            self.assertEqual(
                self.updater.MarketRateUpdateErrorCode.DUPLICATE_JSON_RECORD,
                context.exception.code,
            )

    def test_duplicate_source_date_fails_closed(self) -> None:
        duplicate_csv = (
            'Date,"3 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","30 Yr"\n'
            "12/31/1990,6.63,6.73,6.82,7.15,7.40,7.68,8.00,8.08,8.26\n"
            "12/31/1990,6.63,6.73,6.82,7.15,7.40,7.68,8.00,8.08,8.26\n"
        )

        with self.assertRaises(self.updater.MarketRateUpdateError) as context:
            self.updater.parse_treasury_csv(duplicate_csv, TREASURY_HISTORICAL_SOURCE_URL)

        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.DUPLICATE_SOURCE_RECORD,
            context.exception.code,
        )

    def test_rejects_non_treasury_source_url(self) -> None:
        with self.assertRaises(self.updater.MarketRateUpdateError) as context:
            self.updater.parse_treasury_csv(
                TREASURY_2026_CSV,
                "https://example.com/daily-treasury-rates.csv/2026/all",
            )

        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.BAD_SOURCE_URL,
            context.exception.code,
        )

    def test_rejects_wrong_nyfed_rate_type_for_dataset(self) -> None:
        with self.assertRaises(self.updater.MarketRateUpdateError) as context:
            self.updater.parse_nyfed_csv(
                FED_FUNDS_CSV,
                FED_FUNDS_SOURCE_URL,
                self.updater.NYFED_DATASET_BY_ID["sofr"],
            )

        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.BAD_SOURCE_URL,
            context.exception.code,
        )

    def test_rejects_unexpected_nyfed_header(self) -> None:
        with self.assertRaises(self.updater.MarketRateUpdateError) as context:
            self.updater.parse_nyfed_csv(
                "observation_date,DFF\n1954-07-01,1.13\n",
                FED_FUNDS_SOURCE_URL,
                self.updater.NYFED_DATASET_BY_ID["federal-funds"],
            )

        self.assertEqual(
            self.updater.MarketRateUpdateErrorCode.INVALID_CSV,
            context.exception.code,
        )


if __name__ == "__main__":
    unittest.main()
