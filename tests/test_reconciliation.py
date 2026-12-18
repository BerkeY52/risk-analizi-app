"""Regression checks for the Streamlit app's amount-only matching rules."""
import ast
from pathlib import Path
import unittest

import numpy as np
import pandas as pd


def load_rules():
    # Importing app.py starts the UI and stops at login. Isolate its pure functions.
    source = Path(__file__).resolve().parents[1] / "app.py"
    tree = ast.parse(source.read_text(encoding="utf-8-sig"))
    names = {"parse_amount", "recon_amount_only"}
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    scope = {"np": np, "pd": pd}
    exec(compile(tree, str(source), "exec"), scope)
    return scope["recon_amount_only"]


match = load_rules()


def reconcile(invoices, receipts, tolerance=0):
    return match(pd.DataFrame({"Toplam": invoices}), None, "Toplam",
                 pd.DataFrame({"__abs": receipts}), tolerance)


class ReconciliationTests(unittest.TestCase):
    def test_demo(self):
        result = reconcile([10000, 12000, 11500, 15000, 14000, 16000],
                           [5000, 4500, 12000, 8000, 3000], 200)
        self.assertEqual([m["FaturaTutar"] for m in result["matches"]], [12000])
        self.assertEqual(len(result["unmatched_invoices"]), 5)
        self.assertEqual(len(result["bank_without_invoice"]), 4)

    def test_turkish_decimal(self):
        self.assertEqual(len(reconcile(["1.250,50"], [1250.5])["matches"]), 1)

    def test_receipt_used_only_once(self):
        result = reconcile([100, 100], [100])
        self.assertEqual(len(result["matches"]), 1)
        self.assertEqual(len(result["unmatched_invoices"]), 1)

    def test_closest_available_receipt(self):
        result = reconcile([100], [96, 101], 5)
        self.assertEqual(result["matches"][0]["BankaTutar"], 101)
        self.assertEqual(result["bank_without_invoice"][0]["BankaTutar"], 96)

    def test_inclusive_tolerance(self):
        for value in (95, 105):
            self.assertEqual(len(reconcile([100], [value], 5)["matches"]), 1)
        self.assertFalse(reconcile([100], [105.01], 5)["matches"])

    def test_no_sales(self):
        self.assertEqual(len(reconcile([], [30, 40])["bank_without_invoice"]), 2)


if __name__ == "__main__":
    unittest.main()
