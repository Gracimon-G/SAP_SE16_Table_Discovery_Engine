import unittest
import os
from build_sqlite_db import build_sqlite_database
from search_sqlite import SAPTableFinderSQLite

class TestSAPTableFinderSQLite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ensure database is built
        build_sqlite_database("sap_tables.db")
        cls.finder = SAPTableFinderSQLite("sap_tables.db")

    def test_direct_match_fb03(self):
        """Test Direct T-Code routing for FB03."""
        res = self.finder.search("FB03")
        self.assertEqual(res["match_type"], "direct_tcode")
        matched_tables = [r["table"] for r in res["results"]]
        self.assertIn("BKPF", matched_tables)
        self.assertIn("BSEG", matched_tables)

    def test_direct_match_va03(self):
        """Test Direct T-Code routing for VA03."""
        res = self.finder.search("VA03")
        self.assertEqual(res["match_type"], "direct_tcode")
        matched_tables = [r["table"] for r in res["results"]]
        self.assertIn("VBAK", matched_tables)
        self.assertIn("VBAP", matched_tables)

    def test_direct_match_table_name(self):
        """Test Direct Table lookup for BKPF."""
        res = self.finder.search("BKPF")
        self.assertEqual(res["match_type"], "direct_table")
        self.assertEqual(res["results"][0]["table"], "BKPF")
        self.assertEqual(res["results"][0]["module"], "FI")
        self.assertTrue(len(res["results"][0]["key_fields"]) > 0)

    def test_direct_match_field_name(self):
        """Test Direct Field lookup for BSTNK."""
        res = self.finder.search("BSTNK")
        self.assertEqual(res["match_type"], "direct_field")
        matched_tables = [r["table"] for r in res["results"]]
        self.assertIn("VBAK", matched_tables)

    def test_bm25_gl_and_cost_center(self):
        """Test BM25 search for General Ledger and Cost Center."""
        res = self.finder.search("general ledger account and cost center", top_k=5)
        self.assertEqual(res["match_type"], "bm25_search")
        matched_tables = [r["table"] for r in res["results"]]
        self.assertTrue(
            any(t in matched_tables for t in ["FAGLFLEXA", "FAGLFLEXT", "BSEG", "BKPF", "GLT0", "SKB1"]),
            f"Expected GL tables in {matched_tables}"
        )

    def test_bm25_purchase_order(self):
        """Test BM25 search for purchase order."""
        res = self.finder.search("purchase order number", top_k=5)
        self.assertEqual(res["match_type"], "bm25_search")
        matched_tables = [r["table"] for r in res["results"]]
        self.assertTrue(
            any(t in matched_tables for t in ["EKPO", "EBAN", "RESB", "MSEG", "EKKN", "VBAK"]),
            f"Expected purchase order tables in {matched_tables}"
        )

    def test_multi_field_intersect(self):
        """Test semicolon delimited multi-field intersection."""
        res = self.finder.search("vendor; material")
        self.assertEqual(res["match_type"], "multi_field_intersect")
        matched_tables = [r["table"] for r in res["results"]]
        # Usually things like EKPO, BSEG, LIPS, MSEG have both Vendor and Material
        self.assertTrue(len(matched_tables) > 0, "Expected some relationship tables for vendor and material")

    def test_module_filter_single_module(self):
        """Test filtering by single module (e.g. SD)."""
        res = self.finder.search("order", top_k=10, modules=["SD"])
        self.assertEqual(res["match_type"], "bm25_search")
        self.assertEqual(res["filter_modules"], ["SD"])
        for r in res["results"]:
            self.assertEqual(r["module"], "SD", f"Table {r['table']} is in module {r['module']}, expected SD")

    def test_module_filter_multi_module(self):
        """Test filtering by multiple modules (e.g. ['FI', 'CO'])."""
        res = self.finder.search("document", top_k=15, modules=["FI", "CO"])
        self.assertEqual(res["match_type"], "bm25_search")
        self.assertIn("FI", res["filter_modules"])
        self.assertIn("CO", res["filter_modules"])
        for r in res["results"]:
            self.assertIn(r["module"], ["FI", "CO"], f"Table {r['table']} has unexpected module {r['module']}")

    def test_get_modules_list(self):
        """Test retrieving list of all available modules with counts."""
        mods = self.finder.get_modules()
        mod_codes = [m["module"] for m in mods]
        self.assertIn("FI", mod_codes)
        self.assertIn("SD", mod_codes)
        self.assertIn("MM", mod_codes)
        self.assertIn("CO", mod_codes)

if __name__ == "__main__":
    unittest.main()
