"""D-0099, point 8 : le document principal d'un dépôt est le premier document de son en-tête SGML.

Depuis décembre 2026, la liste de dépôts d'EDGAR désigne la pièce des frais de dépôt, balisée en iXBRL, comme
`primaryDocument` de certains dépôts (`core_type` « XBRL » au lieu du formulaire). L'en-tête SGML fait foi.

Lancement : python3 -m unittest discover -s tests -t .
"""
import pathlib
import tempfile
import unittest
from unittest import mock

import pandas as pd

from pipeline import cache, config, edgar
from pipeline import lender_liabilities as LL


def header(*docs):
    """En-tête SGML tel qu'EDGAR le sert dans `-index-headers.html` : HTML qui enveloppe le SGML échappé."""
    out = ["<HTML><HEAD><TITLE>SEC EDGAR Submission</TITLE>\n<!--\n<SEC-HEADER>x.hdr.sgml : 20261204\n"
           "<TYPE>SC TO-I\n-->\n</HEAD><BODY><PRE>\n&lt;/SEC-HEADER&gt;\n"]
    for seq, (typ, name) in enumerate(docs, 1):
        out.append(f"&lt;DOCUMENT&gt;\n&lt;TYPE&gt;{typ}\n&lt;SEQUENCE&gt;{seq}\n&lt;FILENAME&gt;{name}\n&lt;TEXT&gt;\n"
                   f"<a href=\"{name}\">Document {seq} - file: {name}</a><br>\n&lt;/DOCUMENT&gt;\n")
    return "".join(out).encode()


class MainDocument(unittest.TestCase):
    def docs(self, *docs):
        return edgar.parse_sgml_header(header(*docs))["documents"]

    def test_first_document_of_the_form(self):
        d = self.docs(("SC TO-I", "d1dsctoi.htm"), ("EX-99.(A)(1)(I)", "d1dex99a1i.htm"), ("EX-FILING FEES", "d1dexfilingfees.htm"))
        self.assertEqual(edgar.main_document(d, "SC TO-I"), "d1dsctoi.htm")

    def test_amendment_form_and_case(self):
        d = self.docs(("SC TO-I/A", "d2dsctoia.htm"), ("EX-FILING FEES", "d2dexfilingfees.htm"))
        self.assertEqual(edgar.main_document(d, "sc to-i/a"), "d2dsctoia.htm")

    def test_first_document_not_of_the_form(self):
        d = self.docs(("EX-FILING FEES", "fees.htm"), ("SC TO-I", "main.htm"))
        self.assertIsNone(edgar.main_document(d, "SC TO-I"))

    def test_sequence_must_be_one(self):
        self.assertIsNone(edgar.main_document([{"TYPE": "S-1", "SEQUENCE": "2", "FILENAME": "a.htm"}], "S-1"))
        self.assertEqual(edgar.main_document([{"TYPE": "S-1", "FILENAME": "a.htm"}], "S-1"), "a.htm")

    def test_no_documents(self):
        self.assertIsNone(edgar.main_document([], "8-K"))
        self.assertIsNone(edgar.main_document(None, "8-K"))


class FakeClient:
    """Client qui sert des en-têtes préparés et compte ses requêtes."""

    def __init__(self, bodies):
        self.bodies, self.urls = bodies, []

    def get(self, url):
        self.urls.append(url)
        for key, body in self.bodies.items():
            if key in url:
                return body, {}
        raise AssertionError("requête inattendue : " + url)


CFG = {"tenders": {"window": ["2022-10-01", "2026-12-12"], "initial_form": "SC TO-I", "amendment_form": "SC TO-I/A"}}


def inv_row(acc, form, doc, core, date="2026-08-21"):
    return {"cik": "0000000001", "entity": "Fonds", "form": form, "accession": acc, "filing_date": date,
            "primary_document": doc, "items": "", "acceptance": date + "T17:00:00.000Z", "core_type": core}


class TenderInventory(unittest.TestCase):
    def run_fix(self, rows, bodies):
        client = FakeClient(bodies)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "CACHE", pathlib.Path(tmp)), \
                mock.patch.object(config, "as_of", lambda *a: "2026-12-12"):
            inv, fixed, odd = LL.main_documents(pd.DataFrame(rows), client, CFG)
            again = FakeClient({})          # seconde passe : tout vient du cache, aucune requête
            inv2, fixed2, _ = LL.main_documents(pd.DataFrame(rows), again, CFG)
        self.assertEqual(again.urls, [])
        self.assertEqual(list(inv2["primary_document"]), list(inv["primary_document"]))
        self.assertEqual(fixed2, fixed)
        return inv.set_index("accession"), fixed, odd, client

    def test_fee_exhibit_replaced_by_first_document(self):
        rows = [inv_row("0001-26-000001", "SC TO-I", "d1dexfilingfees.htm", "XBRL"),
                inv_row("0001-26-000002", "SC TO-I/A", "d2dexfilingfees.htm", "XBRL"),
                inv_row("0001-26-000003", "SC TO-I", "d3dsctoi.htm", "SC TO-I"),
                inv_row("0001-26-000004", "8-K", "d4d8k.htm", "XBRL")]
        bodies = {"000126000001": header(("SC TO-I", "d1dsctoi.htm"), ("EX-FILING FEES", "d1dexfilingfees.htm")),
                  "000126000002": header(("SC TO-I/A", "d2dsctoia.htm"), ("EX-FILING FEES", "d2dexfilingfees.htm"))}
        inv, fixed, odd, client = self.run_fix(rows, bodies)
        self.assertEqual(fixed, 2)
        self.assertEqual(odd, [])
        self.assertEqual(inv.loc["0001-26-000001", "primary_document"], "d1dsctoi.htm")
        self.assertEqual(inv.loc["0001-26-000001", "listed_document"], "d1dexfilingfees.htm")
        self.assertEqual(inv.loc["0001-26-000002", "primary_document"], "d2dsctoia.htm")
        # un dépôt que la liste désigne par son formulaire, et un autre formulaire, ne coûtent aucune requête
        self.assertEqual(inv.loc["0001-26-000003", "primary_document"], "d3dsctoi.htm")
        self.assertEqual(inv.loc["0001-26-000004", "primary_document"], "d4d8k.htm")
        self.assertEqual(len(client.urls), 2)
        self.assertTrue(all(u.endswith("-index-headers.html") for u in client.urls))

    def test_header_without_document_of_the_form_is_left_and_counted(self):
        rows = [inv_row("0001-26-000005", "SC TO-I", "fees.htm", "XBRL")]
        bodies = {"000126000005": header(("EX-FILING FEES", "fees.htm"), ("SC TO-I", "main.htm"))}
        inv, fixed, odd, _ = self.run_fix(rows, bodies)
        self.assertEqual(fixed, 0)
        self.assertEqual(inv.loc["0001-26-000005", "primary_document"], "fees.htm")
        self.assertEqual([o["error"] for o in odd], ["first_document_not_of_form"])

    def test_filing_after_as_of_is_ignored(self):
        rows = [inv_row("0001-26-000006", "SC TO-I", "fees.htm", "XBRL", date="2026-12-14")]
        inv, fixed, odd, client = self.run_fix(rows, {})
        self.assertEqual((fixed, odd, client.urls), (0, [], []))

    def test_cache_is_the_archive_cache(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "CACHE", pathlib.Path(tmp)), \
                mock.patch.object(config, "as_of", lambda *a: "2026-12-12"):
            p = cache.archive_path("0000000001", "0001-26-000007", "0001-26-000007-index-headers.html")
            cache.write(p, header(("SC TO-I", "main.htm"), ("EX-FILING FEES", "fees.htm")))
            client = FakeClient({})
            inv, fixed, _ = LL.main_documents(pd.DataFrame([inv_row("0001-26-000007", "SC TO-I", "fees.htm", "XBRL")]),
                                              client, CFG)
        self.assertEqual((fixed, client.urls, inv["primary_document"][0]), (1, [], "main.htm"))


class AnnouncementQueue(unittest.TestCase):
    """Point 9 : la file des annonces se copie avant sa première réécriture ; une relance repart de la copie."""

    def write(self, path, units):
        path.write_text("".join('{"unit": "%s", "accession": "%s"}\n' % (u, u.split("/")[0]) for u in units))

    def test_second_pass_reads_the_dated_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            units = pathlib.Path(tmp) / "bdc_announcement_units.jsonl"
            self.write(units, ["0001-26-000001/a.htm#0", "0001-26-000002/b.htm#0"])
            with mock.patch.object(LL, "UNITS", units), mock.patch.object(config, "previous_as_of", lambda: "2026-12-02"):
                first = [u["unit"] for u in LL.previous_units()]
                copy = units.with_name("bdc_announcement_units.2026-12-02.jsonl")
                self.assertTrue(copy.exists())
                self.write(units, ["0001-26-000001/a.htm#0"])           # une passe récrit la file, une unité en moins
                second = [u["unit"] for u in LL.previous_units()]
        self.assertEqual(first, ["0001-26-000001/a.htm#0", "0001-26-000002/b.htm#0"])
        self.assertEqual(second, first)

    def test_without_previous_as_of_the_live_file_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            units = pathlib.Path(tmp) / "bdc_announcement_units.jsonl"
            self.write(units, ["0001-26-000001/a.htm#0"])
            with mock.patch.object(LL, "UNITS", units), mock.patch.object(config, "previous_as_of", lambda: None):
                got = [u["unit"] for u in LL.previous_units()]
                self.assertEqual(list(pathlib.Path(tmp).iterdir()), [units])
        self.assertEqual(got, ["0001-26-000001/a.htm#0"])

    def test_no_file_no_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            units = pathlib.Path(tmp) / "bdc_announcement_units.jsonl"
            with mock.patch.object(LL, "UNITS", units), mock.patch.object(config, "previous_as_of", lambda: "2026-12-02"):
                self.assertEqual(LL.previous_units(), [])


class ProrationWording(unittest.TestCase):
    """Point 10 : « on a pro rated basis » est une phrase de réduction au prorata, que finalize fait trancher."""

    SENTENCE = ("The Offer expired at 12:01 a.m., Eastern Time, on December 4, 2026 and, the Company accepted for purchase "
                "approximately 55.0% of the Units of the Company that were validly tendered and not withdrawn prior to the "
                "expiration of the Offer on a pro rated basis.")

    def test_pro_rated_is_a_proration_sentence(self):
        self.assertTrue(LL.PRO_RX.search(self.SENTENCE))

    def test_other_wordings(self):
        for w in ("pro rata", "pro-rata", "prorata", "prorated", "proration", "pro-rated", "pro ration", "pro rating",
                  "oversubscribed", "Pro Rated"):
            self.assertTrue(LL.PRO_RX.search(f"Units were accepted on a {w} basis."), w)
        for w in ("All Units validly tendered were accepted for purchase.", "The program rates are unchanged."):
            self.assertIsNone(LL.PRO_RX.search(w), w)


if __name__ == "__main__":
    unittest.main()
