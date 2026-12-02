"""D-0095 : l'item 3.02 des 8-K entre dans le bloc `text`.

Lancement : python3 -m unittest tests.test_d0095 -v
"""
import collections
import pathlib
import tempfile
import unittest
from unittest import mock

import pandas as pd

from pipeline import cache, config, registry, render, text_catalog as TC

ROOT = config.ROOT


def eight_k(*items):
    """Document principal d'un 8-K : une section par item, puis la signature."""
    body = "".join(f"<p>Item {it}. {title}</p><p>{text}</p>" for it, title, text in items)
    return ("<html><body><p>CURRENT REPORT</p>" + body + "<p>SIGNATURE</p><p>Pursuant to the requirements of the "
            "Securities Exchange Act of 1934, the registrant has duly caused this report to be signed.</p></body></html>").encode()


SALE = ("On March 3, 2025, the Company issued and sold 1,000,000 shares of its common stock to Example Capital LLC "
        "for an aggregate purchase price of $25.0 million, in reliance on Section 4(a)(2) of the Securities Act.")


def row(acc, items, cls="other_in_period", form="8-K", date="2025-03-05", group="TEST"):
    return {"accessionNumber": acc, "filingDate": date, "reportDate": date, "acceptanceDateTime": date + "T16:30:00.000Z",
            "form": form, "items": items, "primaryDocument": "doc.htm", "group_id": group, "filer_cik": "0000000001",
            "inv_class": cls}


class Catalog(unittest.TestCase):
    def _blocks(self, rows, docs, fetch=False):
        """Blocs que le catalogue tire d'un inventaire et d'un cache de travail."""
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            pd.DataFrame(rows).to_parquet(d / "inventory.parquet")
            for acc, raw in docs.items():
                cache.write(d / "archives" / "0000000001" / acc / "doc.htm.zst", raw)
            stats = collections.Counter()
            with mock.patch.object(config, "DB_DIR", d), \
                    mock.patch.object(cache, "archive_path", lambda cik, acc, doc: d / "archives" / cik / acc / (doc + ".zst")):
                out = TC.eight_k_blocks(stats, fetch=fetch)
        return out, stats

    def test_the_item_is_one_of_the_text_block(self):
        self.assertEqual(TC.ITEMS_TEXT, {"2.01": "item_8k_201", "2.03": "item_8k_203", "3.02": "item_8k_302"})
        self.assertIn("item_8k_302", registry.ENUMS["block_kind"])
        self.assertEqual(render.TEXT_KIND_FR["item_8k_302"], "8-K item 3.02")

    def test_a_filing_with_only_item_302_gives_its_section(self):
        raw = eight_k(("3.02", "Unregistered Sales of Equity Securities", SALE),
                      ("9.01", "Financial Statements and Exhibits", "(d) Exhibits."))
        out, stats = self._blocks([row("0000000001-25-000001", "3.02,9.01")], {"0000000001-25-000001": raw})
        self.assertEqual([(b["block_kind"], b["item"], b["signal_class"], b["tier"], b["filing_status"]) for b in out],
                         [("item_8k_302", "3.02", 3, "C", "filed")])
        self.assertIn("Example Capital LLC", out[0]["text"])
        self.assertNotIn("Exhibits", out[0]["text"])                          # la section s'arrête à l'item suivant
        self.assertEqual(out[0]["accession"], "0000000001-25-000001")
        self.assertFalse(stats)

    def test_the_other_items_keep_their_blocks_and_no_other_item_enters(self):
        raw = eight_k(("1.01", "Entry into a Material Definitive Agreement", "The Company entered into a purchase agreement."),
                      ("2.03", "Creation of a Direct Financial Obligation", "The Company borrowed $10.0 million."),
                      ("3.02", "Unregistered Sales of Equity Securities", "The information in Item 1.01 is incorporated by reference."),
                      ("5.02", "Departure of Directors", "A director resigned."))
        out, _ = self._blocks([row("0000000001-25-000002", "1.01,2.03,3.02,5.02", cls="8k_first_pass"),
                               row("0000000001-25-000003", "5.02,9.01")],
                              {"0000000001-25-000002": raw, "0000000001-25-000003": raw})
        # 1.01 est un item de la tranche (`catalog`), pas du bloc `text` ; 5.02 n'est lu nulle part
        self.assertEqual(sorted(b["block_kind"] for b in out), ["item_8k_203", "item_8k_302"])
        self.assertEqual({b["accession"] for b in out}, {"0000000001-25-000002"})

    def test_filings_before_a_reverse_merger_stay_out(self):
        raw = eight_k(("3.02", "Unregistered Sales of Equity Securities", SALE))
        out, _ = self._blocks([row("0000000001-21-000001", "3.02", cls="pre_combination", date="2021-01-05")],
                              {"0000000001-21-000001": raw})
        self.assertEqual(out, [])

    def test_a_missing_document_is_counted_when_nothing_is_fetched(self):
        out, stats = self._blocks([row("0000000001-25-000004", "3.02,9.01")], {})
        self.assertEqual(out, [])
        self.assertEqual(stats["8k_primary_missing"], 1)

    def test_an_item_listed_but_absent_from_the_document_is_counted(self):
        raw = eight_k(("8.01", "Other Events", "The Company announced a new product."))
        out, stats = self._blocks([row("0000000001-25-000005", "3.02,8.01")], {"0000000001-25-000005": raw})
        self.assertEqual(out, [])
        self.assertEqual(stats["8k_item_3.02_not_found"], 1)


class Documents(unittest.TestCase):
    def test_the_reading_guide_and_the_runbook_name_the_item(self):
        guide = (ROOT / "work" / "guide_lecture_text.md").read_text(encoding="utf-8")
        self.assertIn("**Item 3.02 des 8-K (D-0095).**", guide)
        for word in ("duplicate_of_other_block", "equity_primary", "D-0078"):
            self.assertIn(word, guide.split("**Item 3.02 des 8-K (D-0095).**")[1].split("\n**")[0])
        self.assertIn("3.02", (ROOT / "RUNBOOK.md").read_text(encoding="utf-8").split("make catalog")[1][:200])
        self.assertIn("3.02", (ROOT / "Makefile").read_text(encoding="utf-8").split("\ncatalog:")[1].split("\n")[0])


if __name__ == "__main__":
    unittest.main()
