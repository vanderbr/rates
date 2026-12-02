# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
import hashlib
import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATED_FILE_NAMES = {".DS_Store"}
GENERATED_DIR_NAMES = {"__pycache__"}
SINGLE_FILE_DATASETS = {
    "actuarial/life-expectancy-by-age": {
        "life-expectancy-by-age.json",
        "manifest.json",
        "metadata.json",
    },
    "actuarial/mortality-table-2000cm": {
        "manifest.json",
        "metadata.json",
        "mortality-table-2000cm.json",
    },
    "actuarial/mortality-table-2010cm": {
        "manifest.json",
        "metadata.json",
        "mortality-table-2010cm.json",
    },
    "annual-gift-exclusion": {
        "annual-gift-exclusion.json",
        "manifest.json",
        "metadata.json",
    },
    "estate-gift-tax-exemption": {
        "estate-gift-tax-exemption.json",
        "manifest.json",
        "metadata.json",
    },
    "gst-exemption": {"gst-exemption.json", "manifest.json", "metadata.json"},
    "noncitizen-spouse-gift-exclusion": {
        "manifest.json",
        "metadata.json",
        "noncitizen-spouse-gift-exclusion.json",
    },
}
INTEREST_RATE_SHARDED_DATASETS = {
    "actuarial/table-b",
    "actuarial/table-d",
    "actuarial/table-h",
    "actuarial/table-r2",
    "actuarial/table-s",
    "actuarial/table-u1",
    "actuarial/table-u2",
    "actuarial/table-z",
}
TABLE_SHARDED_DATASETS = {
    "actuarial/2015-vbt",
}
YEAR_SHARDED_DATASETS = {
    "7520",
    "afr",
    "fed-funds",
    "treasury/treasury-yield-curve",
    "sofr",
    "sofr/sofr-30d-average",
    "sofr/sofr-90d-average",
    "sofr/sofr-180d-average",
    "sofr/sofr-index",
}
DATASET_METADATA_FILES = {
    "7520": "metadata.json",
    "afr": "metadata.json",
    "fed-funds": "metadata.json",
    "treasury/treasury-yield-curve": "metadata.json",
    "sofr": "metadata.json",
    "sofr/sofr-30d-average": "metadata.json",
    "sofr/sofr-90d-average": "metadata.json",
    "sofr/sofr-180d-average": "metadata.json",
    "sofr/sofr-index": "metadata.json",
}
YEAR_SHARDED_MANIFEST = "manifest.json"
DISALLOWED_LEGACY_PATHS = {
    "federal-funds",
    "irs",
    "market",
    "section-7520",
    "table-2001",
}
ANNUAL_IRS_DATASETS = {
    "annual-gift-exclusion",
    "estate-gift-tax-exemption",
    "gst-exemption",
    "noncitizen-spouse-gift-exclusion",
}
STATIC_API_LOOKUPS = {
    "section-7520-rates": ("7520", "by-month", "effective_month", "{month}"),
    "applicable-federal-rates": ("afr", "by-month", "effective_month", "{month}"),
    "annual-gift-exclusion": (
        "annual-gift-exclusion",
        "by-year",
        "period_start_date",
        "{year}",
    ),
    "estate-gift-tax-exemption": (
        "estate-gift-tax-exemption",
        "by-year",
        "period_start_date",
        "{year}",
    ),
    "gst-exemption": ("gst-exemption", "by-year", "period_start_date", "{year}"),
    "noncitizen-spouse-gift-exclusion": (
        "noncitizen-spouse-gift-exclusion",
        "by-year",
        "period_start_date",
        "{year}",
    ),
    "treasury-yield-curve": (
        "treasury/treasury-yield-curve",
        "by-date",
        "date",
        "{date}",
    ),
    "federal-funds": ("fed-funds", "by-date", "date", "{date}"),
    "sofr": ("sofr", "by-date", "date", "{date}"),
    "sofr-30d-average": ("sofr/sofr-30d-average", "by-date", "date", "{date}"),
    "sofr-90d-average": ("sofr/sofr-90d-average", "by-date", "date", "{date}"),
    "sofr-180d-average": ("sofr/sofr-180d-average", "by-date", "date", "{date}"),
    "sofr-index": ("sofr/sofr-index", "by-date", "date", "{date}"),
}
TREASURY_SOURCE_URL_TEMPLATE = (
    "https://home.treasury.gov/resource-center/data-chart-center/"
    "interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
)
TREASURY_CURRENT_MONTH_SOURCE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/"
    "interest-rates/current-month/par-yield-curve/csv/current-month.csv"
)
TREASURY_HISTORICAL_SOURCE_URL = (
    "https://home.treasury.gov/resource-center/data-chart-center/"
    "interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-1990-2023.csv"
)
DISALLOWED_SOURCE_PATTERNS = (
    re.compile(
        r"https://home\.treasury\.gov/resource-center/data-chart-center/"
        r"interest-rates(?!/)"
    ),
    re.compile(r"https://uscode\.house\.gov/"),
    re.compile(r"https://www\.irs\.gov/instructions/i709"),
    re.compile(r"https://www\.newyorkfed\.org/markets/reference-rates/sofr"),
)


class RepositoryLayoutTests(unittest.TestCase):
    def test_expected_dataset_directories_exist(self) -> None:
        for dataset_path in SINGLE_FILE_DATASETS:
            self.assertTrue((REPO_ROOT / dataset_path).is_dir(), dataset_path)
        for dataset_path in INTEREST_RATE_SHARDED_DATASETS:
            self.assertTrue((REPO_ROOT / dataset_path).is_dir(), dataset_path)
            self.assertTrue(
                (REPO_ROOT / dataset_path / "by-interest-rate").is_dir(),
                dataset_path,
            )
            self.assertTrue((REPO_ROOT / dataset_path / "protobuf").is_dir(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "manifest.json").is_file(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "metadata.json").is_file(), dataset_path)
            self.assertFalse((REPO_ROOT / dataset_path / "rates.json").exists(), dataset_path)
        for dataset_path in TABLE_SHARDED_DATASETS:
            self.assertTrue((REPO_ROOT / dataset_path).is_dir(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "by-table").is_dir(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "protobuf").is_dir(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "manifest.json").is_file(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "metadata.json").is_file(), dataset_path)
            self.assertFalse((REPO_ROOT / dataset_path / "rates.json").exists(), dataset_path)
        for dataset_path in YEAR_SHARDED_DATASETS:
            self.assertTrue((REPO_ROOT / dataset_path).is_dir(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "by-year").is_dir(), dataset_path)
            self.assertTrue((REPO_ROOT / dataset_path / "protobuf").is_dir(), dataset_path)
            self.assertTrue(
                (REPO_ROOT / dataset_path / YEAR_SHARDED_MANIFEST).is_file(),
                dataset_path,
            )
            self.assertFalse((REPO_ROOT / dataset_path / "rates.json").exists(), dataset_path)
            metadata_file = DATASET_METADATA_FILES.get(dataset_path)
            if metadata_file is not None:
                self.assertTrue(
                    (REPO_ROOT / dataset_path / metadata_file).is_file(),
                    dataset_path,
                )

    def test_year_sharded_dataset_roots_only_contain_contract_files(self) -> None:
        for dataset_path in INTEREST_RATE_SHARDED_DATASETS:
            dataset_dir = REPO_ROOT / dataset_path
            self.assertEqual(
                {"by-interest-rate", "manifest.json", "metadata.json", "protobuf"},
                {path.name for path in dataset_dir.iterdir()},
                dataset_path,
            )
        for dataset_path in TABLE_SHARDED_DATASETS:
            dataset_dir = REPO_ROOT / dataset_path
            self.assertEqual(
                {"by-table", "manifest.json", "metadata.json", "protobuf"},
                {path.name for path in dataset_dir.iterdir()},
                dataset_path,
            )
        for dataset_path in YEAR_SHARDED_DATASETS:
            dataset_dir = REPO_ROOT / dataset_path
            expected_entries = {"by-year", YEAR_SHARDED_MANIFEST, "protobuf"}
            metadata_file = DATASET_METADATA_FILES.get(dataset_path)
            if metadata_file is not None:
                expected_entries.add(metadata_file)
            for child_dataset_path in YEAR_SHARDED_DATASETS:
                child_parent = str(Path(child_dataset_path).parent)
                if child_parent == dataset_path:
                    expected_entries.add(Path(child_dataset_path).name)
            actual_entries = {
                path.name
                for path in dataset_dir.iterdir()
                if path.name not in GENERATED_FILE_NAMES
            }
            self.assertEqual(expected_entries, actual_entries, dataset_path)

    def test_generated_local_files_are_not_present(self) -> None:
        for path in REPO_ROOT.rglob("*"):
            if ".git" in path.parts:
                continue
            if path.name in GENERATED_FILE_NAMES:
                raise AssertionError(str(path))
            if path.is_dir():
                self.assertNotIn(path.name, GENERATED_DIR_NAMES, str(path))

    def test_no_legacy_dataset_directories_remain(self) -> None:
        for dataset_path in DISALLOWED_LEGACY_PATHS:
            self.assertFalse((REPO_ROOT / dataset_path).exists(), dataset_path)

    def test_annual_irs_metadata_uses_revenue_procedure_sources(self) -> None:
        for dataset_path in ANNUAL_IRS_DATASETS:
            metadata = self.load_json_object(REPO_ROOT / dataset_path / "metadata.json")
            applies_to = metadata.get("applies_to")
            if not isinstance(applies_to, str) or applies_to == "":
                raise AssertionError(dataset_path)
            source_urls = metadata.get("source_urls")
            if not isinstance(source_urls, list) or len(source_urls) == 0:
                raise AssertionError(dataset_path)
            for source_url in source_urls:
                if not isinstance(source_url, str):
                    raise AssertionError(dataset_path)
                self.assertTrue(
                    source_url.startswith("https://www.irs.gov/pub/irs-drop/rp-"),
                    dataset_path,
                )
                self.assertTrue(source_url.endswith(".pdf"), dataset_path)

    def test_published_shape_contract_is_versioned_per_dataset(self) -> None:
        index = self.load_json_object(REPO_ROOT / "index.json")
        datasets = index.get("datasets")
        if not isinstance(datasets, list):
            raise AssertionError("index.json")

        for dataset in datasets:
            if not isinstance(dataset, dict):
                raise AssertionError("index.json")
            dataset_path = dataset.get("dataset_path")
            dataset_id = dataset.get("dataset_id")
            manifest_path = dataset.get("manifest_path")
            if (
                not isinstance(dataset_path, str)
                or not isinstance(dataset_id, str)
                or not isinstance(manifest_path, str)
            ):
                raise AssertionError("index.json")

            manifest = self.load_json_object(REPO_ROOT / manifest_path)
            metadata = self.load_json_object(REPO_ROOT / dataset_path / "metadata.json")
            schema_path = REPO_ROOT / "schemas" / "v1" / f"{dataset_id}.schema.json"

            self.assertEqual(dataset_id, manifest.get("dataset_id"), dataset_path)
            self.assertEqual(dataset_id, metadata.get("dataset_id"), dataset_path)
            self.assertEqual(1, manifest.get("schema_version"), dataset_path)
            self.assertEqual(1, metadata.get("schema_version"), dataset_path)
            schema_id = manifest.get("schema_id")
            self.assertEqual(schema_id, metadata.get("schema_id"), dataset_path)
            if not isinstance(schema_id, str):
                raise AssertionError(dataset_path)
            self.assertTrue(schema_id.startswith("rates."), dataset_path)
            self.assertTrue(schema_id.endswith(".v1"), dataset_path)
            self.assertTrue(schema_path.is_file(), dataset_path)
            proto = manifest.get("proto")
            if not isinstance(proto, dict):
                raise AssertionError(dataset_path)
            proto_file = proto.get("file")
            if not isinstance(proto_file, str):
                raise AssertionError(dataset_path)
            self.assertTrue(proto_file.startswith("proto/rates/v1/"), dataset_path)

    def test_treasury_metadata_uses_current_month_and_archive_sources(self) -> None:
        metadata = self.load_json_object(
            REPO_ROOT / "treasury" / "treasury-yield-curve" / "metadata.json"
        )

        self.assertNotIn("source_url", metadata)
        self.assertEqual(
            TREASURY_CURRENT_MONTH_SOURCE_URL, metadata.get("current_month_source_url")
        )
        self.assertEqual(
            TREASURY_SOURCE_URL_TEMPLATE,
            metadata.get("source_url_template"),
        )
        self.assertEqual(2024, metadata.get("source_url_template_first_year"))
        self.assertEqual(
            TREASURY_HISTORICAL_SOURCE_URL, metadata.get("historical_source_url")
        )

    def test_public_source_citations_do_not_use_context_pages(self) -> None:
        paths = [REPO_ROOT / "README.md"]
        paths.extend((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
        paths.extend(REPO_ROOT.glob("*/metadata.json"))
        paths.extend(REPO_ROOT.glob("*/*/metadata.json"))

        for path in paths:
            text = path.read_text(encoding="utf-8")
            for pattern in DISALLOWED_SOURCE_PATTERNS:
                self.assertIsNone(pattern.search(text), str(path))

    def test_single_file_datasets_only_contain_expected_json_files(self) -> None:
        for dataset_path, expected_files in SINGLE_FILE_DATASETS.items():
            actual_files = {
                path.name for path in (REPO_ROOT / dataset_path).iterdir() if path.is_file()
            }
            self.assertEqual(expected_files, actual_files, dataset_path)
            manifest = self.load_json_object(REPO_ROOT / dataset_path / "manifest.json")
            self.assertEqual("single_file", manifest.get("record_storage"), dataset_path)
            self.assert_proto_reference(manifest, dataset_path)
            records_entry = manifest.get("records")
            if not isinstance(records_entry, dict):
                raise AssertionError(dataset_path)
            records_path = records_entry.get("path")
            if not isinstance(records_path, str):
                raise AssertionError(dataset_path)
            self.assertNotEqual("rates.json", records_path, dataset_path)
            self.assert_records_do_not_have_source_url(
                self.load_json_list(REPO_ROOT / dataset_path / records_path),
                dataset_path,
            )
            if dataset_path in ANNUAL_IRS_DATASETS:
                self.assert_records_do_not_have_applies_to(
                    self.load_json_list(REPO_ROOT / dataset_path / records_path),
                    dataset_path,
                )
            self.assert_artifact_entry(REPO_ROOT / dataset_path, records_entry, dataset_path)
            protobuf_path = records_entry.get("protobuf_path")
            if not isinstance(protobuf_path, str):
                raise AssertionError(dataset_path)
            self.assertEqual(
                {Path(protobuf_path).name},
                {
                    path.name
                    for path in (REPO_ROOT / dataset_path / "protobuf").glob("*.pb")
                },
                dataset_path,
            )

    def test_year_shards_match_canonical_json_records(self) -> None:
        for dataset_path in YEAR_SHARDED_DATASETS:
            dataset_dir = REPO_ROOT / dataset_path
            manifest = self.load_json_object(dataset_dir / YEAR_SHARDED_MANIFEST)
            self.assert_proto_reference(manifest, dataset_path)
            manifest_years = manifest.get("years")
            if not isinstance(manifest_years, list):
                raise AssertionError(dataset_path)

            canonical_records: list[object] = []
            expected_by_year: dict[str, list[object]] = {}
            for year_entry in manifest_years:
                if not isinstance(year_entry, dict):
                    raise AssertionError(dataset_path)
                year = year_entry.get("year")
                if not isinstance(year, str):
                    raise AssertionError(dataset_path)
                shard_path = year_entry.get("path")
                expected_filename = self.year_shard_filename(dataset_path, year)
                if shard_path != f"by-year/{expected_filename}":
                    raise AssertionError(dataset_path)
                self.assert_artifact_entry(dataset_dir, year_entry, dataset_path)
                year_records = self.load_json_list(dataset_dir / str(shard_path))
                self.assert_records_do_not_have_source_url(
                    year_records, f"{dataset_path}/{year}"
                )
                self.assert_sorted_unique_dates(year_records, f"{dataset_path}/{year}")
                expected_by_year[year] = year_records
                canonical_records.extend(year_records)

            self.assert_sorted_unique_dates(canonical_records, dataset_path)

            actual_year_files = sorted(path.name for path in (dataset_dir / "by-year").glob("*.json"))
            self.assertEqual(
                [
                    self.year_shard_filename(dataset_path, year)
                    for year in sorted(expected_by_year.keys())
                ],
                actual_year_files,
                dataset_path,
            )
            for year, expected_records in expected_by_year.items():
                actual_records = self.load_json_list(
                    dataset_dir / "by-year" / self.year_shard_filename(dataset_path, year)
                )
                self.assert_records_do_not_have_source_url(
                    actual_records, f"{dataset_path}/{year}"
                )
                self.assert_sorted_unique_dates(actual_records, f"{dataset_path}/{year}")
                self.assertEqual(expected_records, actual_records, f"{dataset_path}/{year}")

            expected_protobuf_files = sorted(
                Path(str(year_entry.get("protobuf_path"))).name
                for year_entry in manifest_years
                if isinstance(year_entry, dict)
            )
            actual_protobuf_files = sorted(
                path.name for path in (dataset_dir / "protobuf").glob("*.pb")
            )
            self.assertEqual(expected_protobuf_files, actual_protobuf_files, dataset_path)
            self.assertEqual(len(canonical_records), manifest.get("record_count"), dataset_path)
            if canonical_records:
                first_record = canonical_records[0]
                last_record = canonical_records[-1]
                if not isinstance(first_record, dict) or not isinstance(last_record, dict):
                    raise AssertionError(dataset_path)
                first_key = self.record_sort_key(first_record)
                last_key = self.record_sort_key(last_record)
                self.assert_manifest_boundary(manifest, first_key, "first", dataset_path)
                self.assert_manifest_boundary(manifest, last_key, "last", dataset_path)

    def test_interest_rate_shards_match_manifests(self) -> None:
        for dataset_path in INTEREST_RATE_SHARDED_DATASETS:
            dataset_dir = REPO_ROOT / dataset_path
            manifest = self.load_json_object(dataset_dir / "manifest.json")
            self.assert_proto_reference(manifest, dataset_path)
            shards = manifest.get("shards")
            rate_field = manifest.get("rate_field")
            if not isinstance(shards, list) or not isinstance(rate_field, str):
                raise AssertionError(dataset_path)

            expected_files: list[str] = []
            record_count = 0
            for shard in shards:
                if not isinstance(shard, dict):
                    raise AssertionError(dataset_path)
                rate_basis_points = shard.get(rate_field)
                path = shard.get("path")
                shard_count = shard.get("record_count")
                if not isinstance(rate_basis_points, int) or not isinstance(path, str):
                    raise AssertionError(dataset_path)
                if not isinstance(shard_count, int):
                    raise AssertionError(dataset_path)
                expected_path = f"by-interest-rate/{rate_basis_points:05d}-basis-points.json"
                self.assertEqual(expected_path, path, dataset_path)
                self.assert_artifact_entry(dataset_dir, shard, dataset_path)
                expected_files.append(Path(path).name)

                records = self.load_json_list(dataset_dir / path)
                self.assert_records_do_not_have_source_url(records, f"{dataset_path}/{path}")
                self.assertEqual(shard_count, len(records), f"{dataset_path}/{path}")
                record_count += len(records)
                for record in records:
                    if not isinstance(record, dict):
                        raise AssertionError(dataset_path)
                    if rate_field in record:
                        self.assertEqual(
                            rate_basis_points,
                            record.get(rate_field),
                            dataset_path,
                        )

            self.assertEqual(record_count, manifest.get("record_count"), dataset_path)
            actual_files = sorted(
                path.name for path in (dataset_dir / "by-interest-rate").glob("*.json")
            )
            self.assertEqual(sorted(expected_files), actual_files, dataset_path)
            expected_protobuf_files = sorted(
                Path(str(shard.get("protobuf_path"))).name
                for shard in shards
                if isinstance(shard, dict)
            )
            actual_protobuf_files = sorted(
                path.name for path in (dataset_dir / "protobuf").glob("*.pb")
            )
            self.assertEqual(expected_protobuf_files, actual_protobuf_files, dataset_path)

    def test_table_shards_match_manifests(self) -> None:
        for dataset_path in TABLE_SHARDED_DATASETS:
            dataset_dir = REPO_ROOT / dataset_path
            manifest = self.load_json_object(dataset_dir / "manifest.json")
            self.assert_proto_reference(manifest, dataset_path)
            tables = manifest.get("tables")
            if not isinstance(tables, list):
                raise AssertionError(dataset_path)

            expected_files: list[str] = []
            expected_protobuf_files: list[str] = []
            table_ids: list[str] = []
            for table_entry in tables:
                if not isinstance(table_entry, dict):
                    raise AssertionError(dataset_path)
                table_id = table_entry.get("table_id")
                path = table_entry.get("path")
                if not isinstance(table_id, str) or not isinstance(path, str):
                    raise AssertionError(dataset_path)
                self.assertEqual(f"by-table/{table_id}.json", path, dataset_path)
                self.assert_artifact_entry(dataset_dir, table_entry, dataset_path)
                table = self.load_json_object(dataset_dir / path)
                self.assertEqual(table_id, table.get("table_id"), dataset_path)
                self.assertEqual(table_entry.get("table_identity"), table.get("table_identity"), dataset_path)
                self.assertEqual(table_entry.get("source"), table.get("source"), dataset_path)
                self.assertEqual(table_entry.get("structure"), table.get("structure"), dataset_path)
                self.assertEqual(table_entry.get("age_basis"), table.get("age_basis"), dataset_path)
                expected_files.append(Path(path).name)
                expected_protobuf_path = table_entry.get("protobuf_path")
                if not isinstance(expected_protobuf_path, str):
                    raise AssertionError(dataset_path)
                expected_protobuf_files.append(Path(expected_protobuf_path).name)
                table_ids.append(table_id)

            self.assertEqual(sorted(table_ids), table_ids, dataset_path)
            self.assertEqual(len(table_ids), manifest.get("record_count"), dataset_path)
            actual_files = sorted(path.name for path in (dataset_dir / "by-table").glob("*.json"))
            self.assertEqual(sorted(expected_files), actual_files, dataset_path)
            actual_protobuf_files = sorted(
                path.name for path in (dataset_dir / "protobuf").glob("*.pb")
            )
            self.assertEqual(sorted(expected_protobuf_files), actual_protobuf_files, dataset_path)

    def test_static_api_latest_endpoints_match_canonical_records(self) -> None:
        api_index = self.load_json_object(REPO_ROOT / "api" / "v1" / "index.json")
        self.assertEqual("rates.api_index.v1", api_index.get("schema_id"))
        self.assertEqual(1, api_index.get("schema_version"))
        datasets = api_index.get("datasets")
        if not isinstance(datasets, list):
            raise AssertionError("api/v1/index.json")

        expected_dataset_ids = set()
        for dataset_path in ANNUAL_IRS_DATASETS:
            manifest = self.load_json_object(REPO_ROOT / dataset_path / "manifest.json")
            dataset_id = manifest.get("dataset_id")
            if not isinstance(dataset_id, str):
                raise AssertionError(dataset_path)
            expected_dataset_ids.add(dataset_id)
        for dataset_path in YEAR_SHARDED_DATASETS:
            manifest = self.load_json_object(REPO_ROOT / dataset_path / "manifest.json")
            dataset_id = manifest.get("dataset_id")
            if not isinstance(dataset_id, str):
                raise AssertionError(dataset_path)
            expected_dataset_ids.add(dataset_id)

        actual_latest_dataset_ids: set[str] = set()
        api_entries_by_dataset_id: dict[str, dict[str, object]] = {}
        for dataset in datasets:
            if not isinstance(dataset, dict):
                raise AssertionError("api/v1/index.json")
            dataset_id_value = dataset.get("dataset_id")
            if isinstance(dataset_id_value, str):
                api_entries_by_dataset_id[dataset_id_value] = dataset
            latest = dataset.get("latest")
            if latest is None:
                continue
            dataset_id = dataset.get("dataset_id")
            dataset_path = dataset.get("dataset_path")
            if not isinstance(dataset_id, str) or not isinstance(dataset_path, str):
                raise AssertionError("api/v1/index.json")
            if not isinstance(latest, dict):
                raise AssertionError(dataset_id)
            latest_path = latest.get("path")
            canonical_record_path = latest.get("canonical_record_path")
            record_key = latest.get("record_key")
            if (
                not isinstance(latest_path, str)
                or not isinstance(canonical_record_path, str)
                or not isinstance(record_key, str)
            ):
                raise AssertionError(dataset_id)

            api_latest = self.load_json_object(REPO_ROOT / "api" / "v1" / latest_path)
            canonical_records = self.load_json_list(REPO_ROOT / canonical_record_path)
            if len(canonical_records) == 0:
                raise AssertionError(dataset_id)
            canonical_latest = canonical_records[-1]
            if not isinstance(canonical_latest, dict):
                raise AssertionError(dataset_id)
            self.assertEqual("rates.api_latest.v1", api_latest.get("schema_id"), dataset_id)
            self.assertEqual(1, api_latest.get("schema_version"), dataset_id)
            self.assertEqual(record_key, self.record_sort_key(canonical_latest), dataset_id)
            self.assertEqual(canonical_latest, api_latest.get("record"), dataset_id)
            self.assertEqual(canonical_record_path, api_latest.get("canonical_record_path"), dataset_id)

            latest_file = REPO_ROOT / "api" / "v1" / latest_path
            self.assertEqual(latest_file.stat().st_size, latest.get("bytes"), dataset_id)
            self.assertEqual(self.sha256(latest_file), latest.get("sha256"), dataset_id)
            actual_latest_dataset_ids.add(dataset_id)

        self.assertEqual(expected_dataset_ids, actual_latest_dataset_ids)

        for dataset_id, (
            dataset_path,
            route_name,
            key_field,
            key_template,
        ) in STATIC_API_LOOKUPS.items():
            entry = api_entries_by_dataset_id.get(dataset_id)
            if entry is None:
                raise AssertionError(dataset_id)
            lookup = entry.get("lookup")
            if not isinstance(lookup, dict):
                raise AssertionError(dataset_id)
            self.assertEqual(
                f"datasets/{dataset_id}/{route_name}/{key_template}.json",
                lookup.get("path_template"),
                dataset_id,
            )
            self.assertEqual(key_field, lookup.get("key_field"), dataset_id)
            canonical_records = self.canonical_records_for_dataset(dataset_path)
            self.assertEqual(len(canonical_records), lookup.get("record_count"), dataset_id)
            grouped_records: dict[str, list[dict[object, object]]] = {}
            if canonical_records:
                first_record = canonical_records[0]
                last_record = canonical_records[-1]
                if not isinstance(first_record, dict) or not isinstance(last_record, dict):
                    raise AssertionError(dataset_id)
                self.assertEqual(
                    self.api_lookup_key(first_record, key_field, key_template),
                    lookup.get("first_key"),
                    dataset_id,
                )
                self.assertEqual(
                    self.api_lookup_key(last_record, key_field, key_template),
                    lookup.get("last_key"),
                    dataset_id,
                )

            lookup_dir = REPO_ROOT / "api" / "v1" / "datasets" / dataset_id / route_name
            lookup_files = sorted(lookup_dir.glob("*.json"))
            seen_keys: set[str] = set()
            for record in canonical_records:
                if not isinstance(record, dict):
                    raise AssertionError(dataset_id)
                record_key = self.api_lookup_key(record, key_field, key_template)
                seen_keys.add(record_key)
                grouped_records.setdefault(record_key, []).append(record)

            self.assertEqual(len(grouped_records), len(lookup_files), dataset_id)
            self.assertEqual(len(grouped_records), lookup.get("file_count"), dataset_id)

            for record_key, expected_records in grouped_records.items():
                api_record_path = lookup_dir / f"{record_key}.json"
                api_record = self.load_json_object(api_record_path)
                self.assertEqual(1, api_record.get("schema_version"), dataset_id)
                self.assertEqual(dataset_id, api_record.get("dataset_id"), dataset_id)
                self.assertEqual(record_key, api_record.get("record_key"), dataset_id)
                if key_template == "{year}":
                    self.assertEqual("rates.api_records.v1", api_record.get("schema_id"), dataset_id)
                    self.assertEqual(expected_records, api_record.get("records"), dataset_id)
                    canonical_paths = api_record.get("canonical_record_paths")
                    if not isinstance(canonical_paths, list) or len(canonical_paths) == 0:
                        raise AssertionError(dataset_id)
                else:
                    self.assertEqual("rates.api_record.v1", api_record.get("schema_id"), dataset_id)
                    self.assertEqual(expected_records[0], api_record.get("record"), dataset_id)
            if key_template != "{year}":
                self.assertEqual(len(canonical_records), len(seen_keys), dataset_id)

    def api_lookup_key(
        self, record: dict[object, object], key_field: str, key_template: str
    ) -> str:
        value = record.get(key_field)
        if not isinstance(value, str):
            raise AssertionError(key_field)
        if key_template == "{year}":
            return value[:4]
        return value

    def canonical_records_for_dataset(self, dataset_path: str) -> list[object]:
        manifest = self.load_json_object(REPO_ROOT / dataset_path / "manifest.json")
        storage = manifest.get("record_storage")
        if storage == "single_file":
            records = manifest.get("records")
            if not isinstance(records, dict):
                raise AssertionError(dataset_path)
            records_path = records.get("path")
            if not isinstance(records_path, str):
                raise AssertionError(dataset_path)
            return self.load_json_list(REPO_ROOT / dataset_path / records_path)
        if storage == "by_year":
            years = manifest.get("years")
            if not isinstance(years, list):
                raise AssertionError(dataset_path)
            all_records: list[object] = []
            for year in years:
                if not isinstance(year, dict):
                    raise AssertionError(dataset_path)
                path = year.get("path")
                if not isinstance(path, str):
                    raise AssertionError(dataset_path)
                all_records.extend(self.load_json_list(REPO_ROOT / dataset_path / path))
            return all_records
        raise AssertionError(dataset_path)

    def load_json_list(self, path: Path) -> list[object]:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, list):
            raise AssertionError(str(path))
        return value

    def load_json_object(self, path: Path) -> dict[str, object]:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise AssertionError(str(path))
        return value

    def assert_sorted_unique_dates(self, records: list[object], label: str) -> None:
        dates: list[str] = []
        for record in records:
            if not isinstance(record, dict):
                raise AssertionError(label)
            record_date = self.record_sort_key(record)
            if record_date is None:
                raise AssertionError(label)
            dates.append(record_date)
        self.assertEqual(sorted(dates), dates, label)
        self.assertEqual(len(set(dates)), len(dates), label)

    def record_sort_key(self, record: dict[object, object]) -> str | None:
        date = record.get("date")
        if isinstance(date, str):
            return date
        effective_month = record.get("effective_month")
        if isinstance(effective_month, str):
            return effective_month
        period_start_date = record.get("period_start_date")
        if isinstance(period_start_date, str):
            return period_start_date
        return None

    def assert_records_do_not_have_source_url(
        self, records: list[object], label: str
    ) -> None:
        for record in records:
            if not isinstance(record, dict):
                raise AssertionError(label)
            self.assertNotIn("source_url", record, label)

    def assert_records_do_not_have_applies_to(
        self, records: list[object], label: str
    ) -> None:
        for record in records:
            if not isinstance(record, dict):
                raise AssertionError(label)
            self.assertNotIn("applies_to", record, label)

    def assert_artifact_entry(
        self, dataset_dir: Path, entry: dict[object, object], label: str
    ) -> None:
        path = entry.get("path")
        protobuf_path = entry.get("protobuf_path")
        if not isinstance(path, str) or not isinstance(protobuf_path, str):
            raise AssertionError(label)
        json_path = dataset_dir / path
        pb_path = dataset_dir / protobuf_path
        self.assertTrue(json_path.is_file(), label)
        self.assertTrue(pb_path.is_file(), label)
        self.assertEqual(json_path.stat().st_size, entry.get("bytes"), label)
        self.assertEqual(pb_path.stat().st_size, entry.get("protobuf_bytes"), label)
        self.assertEqual(self.sha256(json_path), entry.get("sha256"), label)
        self.assertEqual(self.sha256(pb_path), entry.get("protobuf_sha256"), label)

    def sha256(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def assert_proto_reference(self, manifest: dict[str, object], label: str) -> None:
        proto = manifest.get("proto")
        if not isinstance(proto, dict):
            raise AssertionError(label)
        proto_file = proto.get("file")
        proto_message = proto.get("message")
        if not isinstance(proto_file, str) or not isinstance(proto_message, str):
            raise AssertionError(label)
        self.assertTrue((REPO_ROOT / proto_file).is_file(), label)
        self.assertTrue(proto_message.startswith("rates.v1."), label)

    def year_shard_filename(self, dataset_path: str, year: str) -> str:
        if dataset_path == "7520":
            return f"{year}-section-7520-rates.json"
        return f"{year}-{Path(dataset_path).name}.json"

    def assert_manifest_boundary(
        self,
        manifest: dict[str, object],
        expected: str | None,
        boundary: str,
        dataset_path: str,
    ) -> None:
        date_key = f"{boundary}_date"
        month_key = f"{boundary}_effective_month"
        actual = manifest.get(date_key)
        if actual is None:
            actual = manifest.get(month_key)
        self.assertEqual(expected, actual, dataset_path)


if __name__ == "__main__":
    unittest.main()
