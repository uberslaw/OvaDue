"""Smoke checks for .xlsm discovery/import and Dec04-style snapshot dates."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd
from openpyxl import Workbook

from ovadue.load import read_snapshot, select_report_files
from ovadue.store import (
    discover_pending_files,
    extract_snapshot_date,
    read_excel_file,
    sync_imports,
)


def _write_sample_xlsm(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(
        [
            "HPOrderNo",
            "ProductNumber",
            "OrderedQuantity",
            "ShipToAddr",
            "ShipToCountry",
            "ShipToHPRegion",
            "Status",
            "PlannedDeliveryDate",
            "HPReceiveDate",
            "MM_MH_Model",
            "MM_MH_Category",
            "MM_MH_Type",
            "MM_MH_Series",
            "OTD Days",
            "Standard LT",
            "PurchaseOrderNo",
        ]
    )
    sheet.append(
        [
            "H1",
            "P1",
            2,
            "1 Test St Brisbane",
            "Australia",
            "APAC",
            "Open",
            "2026-12-20",
            "2026-11-01",
            "ZBook",
            "Notebook",
            "Notebook",
            "ZBook",
            10,
            "6 - 8 WK",
            "PO1",
        ]
    )
    workbook.save(path)


class XlsmImportTests(unittest.TestCase):
    def test_extract_snapshot_date_dec04(self) -> None:
        parsed = extract_snapshot_date(
            "HP Backorder Report Dec04.xlsm",
            reference=pd.Timestamp("2026-12-07"),
        )
        self.assertEqual(parsed, pd.Timestamp("2026-12-04"))

    def test_discover_and_read_xlsm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            uploads = root / "uploads"
            uploads.mkdir()
            sample = uploads / "HP Backorder Report Dec04.xlsm"
            _write_sample_xlsm(sample)

            pending = discover_pending_files(root)
            self.assertEqual([path.name for path in pending], [sample.name])

            frame = read_excel_file(sample)
            self.assertIn("HPOrderNo", frame.columns)
            self.assertEqual(len(frame), 1)

            signature, warnings = sync_imports(root)
            self.assertEqual(warnings, [])
            self.assertEqual(signature[1], 1)
            self.assertFalse(sample.exists())
            archived = list((root / "imported data").glob("*.xlsm"))
            self.assertEqual(len(archived), 1)

    def test_load_prefers_xlsm_over_xls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            xlsm = data_dir / "osreport_ArupBacklog_2026-12-04_0800.xlsm"
            xls = data_dir / "osreport_ArupBacklog_2026-12-04_0800.xls"
            _write_sample_xlsm(xlsm)
            xls.write_bytes(b"placeholder")
            chosen = select_report_files(data_dir)
            self.assertEqual(chosen, [xlsm])
            frame = read_snapshot(xlsm)
            self.assertEqual(frame.iloc[0]["HPOrderNo"], "H1")


if __name__ == "__main__":
    unittest.main()
