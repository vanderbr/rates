# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from scripts import update_monthly_irs_rates as monthly
from scripts.afr_update.errors import AfrUpdateError, AfrUpdateErrorCode

URL = "https://www.irs.gov/pub/irs-drop/rr-26-11.pdf"
SOURCE = Path(__file__).resolve().parents[1] / "fixtures" / "afr_2026_06.txt"
TABLE = """
REV. RUL. 2026-11 TABLE 5
\f 4
Rate Under Section 7520 for June 2026
Applicable federal rate for determining the present value of an
annuity, an interest for life or a term of years, or a remainder or
reversionary interest 5.00%
"""
LATER_TABLES = """
REV. RUL. 2026-11 TABLE 6
Deemed rate of return for transfers to pooled income funds 4.2%
REV. RUL. 2026-11 TABLE 7
Average of the applicable federal mid-term rates 3.87% rounded to 4%.
"""
PDF = b"%PDF-1.7\nfixture\n%%EOF\n"
MONTH = date(2026, 6, 1)


class MonthlyRatesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SOURCE.read_text(encoding="utf-8") + TABLE
        self.afr = monthly.parser.parse_afr_record(self.text, URL)
        self.row = monthly.section.Section7520RateRecord(
            "2026-06", 497, 500, "Rev. Rul. 2026-11", monthly.section.DEFAULT_SOURCE_URL
        )
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("FIRST_SECTION_MONTH", "FIRST_AFR_MONTH"):
            self.enterContext(patch.object(monthly, name, "2026-06"))

    def test_table_five_supports_page_break_and_zero_padded_url(self) -> None:
        rate = monthly.published_section_rate(self.text, self.afr)
        self.assertTrue(rate.has_same_published_values(self.row))
        self.assertEqual(URL, monthly.ruling_url(self.row))
        may = replace(self.row, revenue_ruling="Rev. Rul. 2026-9")
        self.assertTrue(monthly.ruling_url(may).endswith("/rr-26-09.pdf"))

    def test_table_five_ends_before_supplemental_tables(self) -> None:
        # January rulings can include unrelated rates on the same page.
        rate = monthly.published_section_rate(self.text + LATER_TABLES, self.afr)
        self.assertTrue(rate.has_same_published_values(self.row))

    def test_table_boundary_cannot_supply_or_hide_a_rate(self) -> None:
        for case, text in enumerate((
            self.text.replace("5.00%", "") + "\nREV. RUL. 2026-11 TABLE 6\n5.00%",
            self.text + "6.20%\n" + LATER_TABLES,
            self.text + LATER_TABLES.replace("2026-11 TABLE 6", "2026-12 TABLE 6"),
            self.text + LATER_TABLES.replace("TABLE 6", "TABLE 60"),
        )):
            with self.subTest(case=case), self.assertRaises(AfrUpdateError) as caught:
                monthly.published_section_rate(text, self.afr)
            self.assertEqual(AfrUpdateErrorCode.INVALID_PERCENT, caught.exception.code)

    def test_omitted_index_link_is_recovered_and_rerun_needs_no_pdf(self) -> None:
        download = Mock(return_value=PDF)
        extract = Mock(return_value=self.text)
        for _ in range(2):
            result = monthly.reconcile(self.root, MONTH, [self.row], [], download, extract, True)
            self.assertEqual((1, 1), result)
        download.assert_called_once_with(URL)
        extract.assert_called_once_with(PDF)

    def test_archived_month_outside_html_must_match_afr(self) -> None:
        for row in (
            replace(self.row, midterm_afr_120_basis_points=496),
            replace(self.row, section_7520_rate_basis_points=480),
        ):
            with self.subTest(row=row), patch.object(
                monthly.section, "load_existing_records", return_value=[row]
            ), patch.object(
                monthly.store, "load_existing_records", return_value=[self.afr]
            ), self.assertRaises(AfrUpdateError) as caught:
                monthly.reconcile(self.root, MONTH, [], [], Mock(), Mock(), True)
            self.assertEqual(caught.exception.code, AfrUpdateErrorCode.CONFLICTING_RECORD)
            self.assertEqual([], list(self.root.iterdir()))

    def test_ruling_arrives_before_html(self) -> None:
        result = monthly.reconcile(
            self.root, MONTH, [], [URL], lambda _: PDF, lambda _: self.text, True
        )
        self.assertEqual((1, 1), result)
        rows = monthly.section.load_existing_records(self.root / "7520/by-year")
        self.assertTrue(rows[0].has_same_published_values(self.row))

    def test_conflicting_html_or_wrong_ruling_cannot_publish(self) -> None:
        for row in (
            replace(self.row, section_7520_rate_basis_points=480),
            replace(self.row, midterm_afr_120_basis_points=496),
            replace(self.row, revenue_ruling="Rev. Rul. 2026-12"),
            replace(self.row, effective_month="2026-07"),
        ):
            with self.subTest(row=row), self.assertRaises(
                (monthly.section.UpdateSection7520RatesError, AfrUpdateError)
            ):
                monthly.reconcile(self.root, MONTH, [row], [], lambda _: PDF, lambda _: self.text, True)
            self.assertEqual([], list(self.root.iterdir()))

    def test_invalid_or_ambiguous_table_fails_closed(self) -> None:
        for text in (
            self.text + TABLE,
            self.text.replace(TABLE, ""),
            self.text.replace("TABLE 5", "TABLE 4"),
            self.text.replace("2026-11 TABLE 5", "2026-12 TABLE 5"),
            self.text.replace("7520 for June", "7520 for July"),
            self.text.replace("5.00%", "NaN%"),
            self.text.replace("5.00%", "4.99%"),
            self.text.replace("5.00%", "6.00%"),
            self.text.replace("5.00%", "5.00% 6.20%"),
        ):
            with self.assertRaises(AfrUpdateError):
                monthly.published_section_rate(text, self.afr)

    def test_untrusted_url_and_oversized_payload_rejected_before_extraction(self) -> None:
        extract = Mock()
        with self.assertRaises(AfrUpdateError):
            monthly.ruling_url(replace(self.row, revenue_ruling="Rev. Rul. 2026-11/../../x"))
        with self.assertRaises(AfrUpdateError):
            monthly.reconcile(self.root, MONTH, [], ["https://example.org/x.pdf"], Mock(), extract, True)
        with self.assertRaises(AfrUpdateError):
            monthly.reconcile(
                self.root, MONTH, [self.row], [],
                lambda _: bytes(monthly.MAX_PDF_BYTES + 1), extract, True,
            )
        extract.assert_not_called()

    def test_nonfinite_html_percent_is_rejected(self) -> None:
        for value in ("NaN", "Infinity", "-Infinity", "1e999999"):
            with self.assertRaises(monthly.section.UpdateSection7520RatesError):
                monthly.section.parse_percent_basis_points(value)

    def test_coverage_requires_every_month_through_current_month(self) -> None:
        monthly.check_coverage({"2026-12", "2027-01"}, "2026-12", "2027-01")
        for months in ({"2026-12"}, {"2026-12", "2027-02"}):
            with self.assertRaises(AfrUpdateError) as caught:
                monthly.check_coverage(months, "2026-12", "2027-01")
            self.assertEqual(AfrUpdateErrorCode.MISSING_MONTH, caught.exception.code)
