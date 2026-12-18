# SPDX-License-Identifier: Apache-2.0

"""Reconcile the IRS monthly table and revenue rulings before publication."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts import archive_irs_pdf_source as archive_source
from scripts import update_section_7520_rates as section
from scripts.afr_update import fetch, parser, store
from scripts.afr_update.constants import AFR_INDEX_URL, DEFAULT_DATASET_DIR, MAX_PDF_BYTES
from scripts.afr_update.errors import AfrUpdateError, AfrUpdateErrorCode
from scripts.afr_update.models import AfrRateRecord

RULING = re.compile(r"Rev\. Rul\. (\d{4})-([1-9]\d{0,2})", re.ASCII)
TABLE_FIVE = re.compile(r"REV\. RUL\. (\d{4}-\d{1,3}) TABLE 5", re.IGNORECASE | re.ASCII)
RATE_HEADING = "Rate Under Section 7520 for "
PERCENT = re.compile(r"(?<![\w.+-])([0-9]{1,3}(?:\.[0-9]{1,2})?)%", re.ASCII)
RATE_INCREMENT_BP = 20
FIRST_SECTION_MONTH = "1996-01"
FIRST_AFR_MONTH = "1997-01"


def ruling_url(record: section.Section7520RateRecord) -> str:
    # The AFR index occasionally omits a ruling listed in the valuation table.
    # Construct only a canonical IRS path and verify its identity after download.
    match = RULING.fullmatch(record.revenue_ruling)
    if match is None:
        raise AfrUpdateError(AfrUpdateErrorCode.BAD_PDF_URL)
    year, number = match.groups()
    return f"https://www.irs.gov/pub/irs-drop/rr-{year[-2:]}-{int(number):02d}.pdf"


def published_section_rate(text: str, afr: AfrRateRecord) -> section.Section7520RateRecord:
    """Read Table 5 directly. Never substitute an estimated or previous rate."""
    lines = parser.normalize_lines(text)
    headers = [(i, match) for i, line in enumerate(lines) if (match := TABLE_FIVE.fullmatch(line))]
    if len(headers) != 1:
        raise AfrUpdateError(AfrUpdateErrorCode.MISSING_FIELD)
    index, ruling = headers[0]
    body = lines[index + 1:]
    # A page break can separate the table label from the valuation month.
    if body and re.fullmatch(r"[0-9]{1,3}", body[0]):
        body = body[1:]
    if not body or not body[0].startswith(RATE_HEADING):
        raise AfrUpdateError(AfrUpdateErrorCode.MISSING_FIELD)
    month = section.parse_valuation_month(body[0].removeprefix(RATE_HEADING))
    if month != afr.effective_month or afr.revenue_ruling != f"Rev. Rul. {ruling.group(1)}":
        raise AfrUpdateError(AfrUpdateErrorCode.CONFLICTING_RECORD)
    # January rulings may continue with unrelated percentages on the same
    # page. Only a complete Table 6 heading for this ruling ends Table 5.
    next_heading = f"REV. RUL. {ruling.group(1)} TABLE 6"
    for position, line in enumerate(body[1:], start=1):
        if line.upper() == next_heading:
            body = body[:position]
            break
    paragraph = " ".join(body[1:])
    values = PERCENT.findall(paragraph)
    if len(values) != 1 or paragraph.count("%") != 1 or "reversionary interest" not in paragraph:
        raise AfrUpdateError(AfrUpdateErrorCode.INVALID_PERCENT)
    rate = section.parse_percent_basis_points(values[0])
    midterm = afr.applicable_federal_rates["mid_term"]["afr_120"]["annual"]
    # A published rate is in 20 basis point increments and must be within
    # half an increment of the annual 120% midterm rate in Table 1.
    if rate % RATE_INCREMENT_BP or abs(rate - midterm) > RATE_INCREMENT_BP // 2:
        raise AfrUpdateError(AfrUpdateErrorCode.CONFLICTING_RECORD)
    return section.Section7520RateRecord(month, midterm, rate, afr.revenue_ruling, afr.source_url)


def check_coverage(months: set[str], first: str, through: str) -> None:
    for year in range(int(first[:4]), int(through[:4]) + 1):
        for number in range(1, 13):
            month = f"{year:04d}-{number:02d}"
            if first <= month <= through and month not in months:
                raise AfrUpdateError(AfrUpdateErrorCode.MISSING_MONTH)


def reconcile(
    root: Path,
    today: date,
    table: list[section.Section7520RateRecord],
    index: list[str],
    download: Callable[[str], bytes],
    extract: Callable[[bytes], str],
    write: bool,
) -> tuple[int, int]:
    section_dir = root / section.DEFAULT_DATA_PATH
    afr_dir = root / DEFAULT_DATASET_DIR
    archive = root / store.DEFAULT_SOURCE_ARCHIVE_DIR
    stored = store.load_existing_records(afr_dir)
    existing = section.load_existing_records(section_dir)
    complete = {r.effective_month for r in stored} & {r.effective_month for r in existing}
    expected = {ruling_url(row): row for row in table}
    if len(expected) != len(table):
        raise AfrUpdateError(AfrUpdateErrorCode.DUPLICATE_SOURCE_RECORD)
    candidates: list[tuple[AfrRateRecord, bytes]] = []
    published = list(table)
    for url in fetch.dedupe_valid_pdf_urls([*index, *expected]):
        row = expected.get(url)
        if (row is None or row.effective_month in complete) and store.source_archive_is_complete(
            url, complete, archive
        ):
            continue
        pdf = download(url)
        if len(pdf) > MAX_PDF_BYTES:
            raise AfrUpdateError(AfrUpdateErrorCode.FETCH_TOO_LARGE)
        if not archive_source.has_pdf_header(pdf):
            raise AfrUpdateError(AfrUpdateErrorCode.PDF_TEXT_EXTRACTION_FAILED)
        text = extract(pdf)
        if row is None and not parser.is_afr_ruling_text(text):
            continue
        record = parser.parse_afr_record(text, url)
        if row is not None and (
            record.effective_month != row.effective_month or record.revenue_ruling != row.revenue_ruling
        ):
            raise AfrUpdateError(AfrUpdateErrorCode.CONFLICTING_RECORD)
        published.append(published_section_rate(text, record))
        candidates.append((record, pdf))

    rates, rates_changed = section.merge_records(existing, published)
    afrs, afr_changed = store.merge_records(stored, [record for record, _ in candidates])
    rate_months = {r.effective_month for r in rates}
    afr_months = {r.effective_month for r in afrs}
    if not rate_months or not afr_months:
        raise AfrUpdateError(AfrUpdateErrorCode.MISSING_MONTH)
    through = max(today.strftime("%Y-%m"), max(rate_months), max(afr_months))
    check_coverage(rate_months, FIRST_SECTION_MONTH, through)
    check_coverage(afr_months, FIRST_AFR_MONTH, through)
    # The IRS page rolls forward. Check archived months too, so a stale
    # supporting value cannot survive after its HTML row disappears.
    by_month = {r.effective_month: r for r in afrs}
    for row in rates:
        if row.effective_month < FIRST_AFR_MONTH:
            continue
        afr = by_month.get(row.effective_month)
        if afr is None:
            raise AfrUpdateError(AfrUpdateErrorCode.MISSING_MONTH)
        annual = afr.applicable_federal_rates["mid_term"]["afr_120"]["annual"]
        expected_rate = (
            (annual + RATE_INCREMENT_BP // 2) // RATE_INCREMENT_BP
        ) * RATE_INCREMENT_BP
        if (
            row.midterm_afr_120_basis_points != annual
            or row.section_7520_rate_basis_points != expected_rate
        ):
            raise AfrUpdateError(AfrUpdateErrorCode.CONFLICTING_RECORD)

    if write:
        for record, pdf in candidates:
            store.archive_monthly_ruling_source(record, pdf, archive)
        if rates_changed:
            section.write_records(section_dir, rates)
        if afr_changed:
            store.write_dataset_files(afr_dir, afrs)
    return len(rates), len(afrs)


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--write", action="store_true")
    options = args.parse_args()
    try:
        html = section.fetch_source_html(section.DEFAULT_SOURCE_URL)
        table = section.parse_section_7520_records(html, section.DEFAULT_SOURCE_URL)
        counts = reconcile(
            Path.cwd(), datetime.now(ZoneInfo("America/New_York")).date(), table,
            fetch.discover_pdf_urls(AFR_INDEX_URL, False), fetch.fetch_pdf_bytes,
            fetch.extract_pdf_text, options.write,
        )
    except (AfrUpdateError, section.UpdateSection7520RatesError) as error:
        print(error.code.value, file=sys.stderr)
        return 1
    except OSError:
        print("io_failed", file=sys.stderr)
        return 1
    print("Section 7520 months:", counts[0], "AFR months:", counts[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
