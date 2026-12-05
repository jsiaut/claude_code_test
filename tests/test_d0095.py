"""D-0095 : l'item 3.02 des 8-K entre dans le bloc `text`.

Lancement : python3 -m unittest tests.test_d0095 -v
"""
import collections
import pathlib
import tempfile
import unittest
from unittest import mock

import pandas as pd

from pipeline import cache, config, entities as E, registry, render, text_catalog as TC

ROOT = config.ROOT
TABLES = ROOT / "tables"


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


# blocs `item_8k_302` cités par la décision (clés de contenu)
ANTHROPIC = "be534f18201a6afd84f7e9754ba1023eab7dc374a8873dddbffaa0a2417175e8"       # 8-K du 25 novembre 2026
CORE_SCIENTIFIC = "13434f15f21fae6b3d823146bea5e841d59b486e1d6a76869b287d5369e53a0f"  # 8-K du 28 juillet 2026
AKAMAI = "4e4ad2b1a230c98f28bdc3cef7949076a2890c5d6ac73f6bbcda2f0d2efc6156"           # 8-K du 24 septembre 2026
MARVELL_NVIDIA = "c5e89a26639670288d10b5ec2dd15006db48fcbff8b6d06c8db8ecc3a35a781f"   # 8-K du 31 mars 2026
APPLIED_SEPA = "bff0c8c2a2023b2d66416948d61371afb2aa7a2ce8439f512cadc3f5896032fe"     # 8-K du 10 septembre 2024
WORLD_LABS_CLOSING = "dbd05e4c362df55002c144b2fd9f8b314508afcd97238fb95679a4c97672b4f1"
KUVARE_CLOSING = "4c6ad573e871a1e176e6d692e8e423e9f4f702b774df61fedf1f878dfb81bbda"
CORRECTION_PASS = "2026-12-02T13:44:53Z"
BLUE_OWL_PIPE = "783a83e666f55a3e3e582c82444e5c0edde6a8179fc759d6e0eb035fa1a530b7"            # 8-K du 21 mai 2021
SECOND_CORRECTION_PASS = "2026-12-02T14:06:41Z"


class LoadedTables(unittest.TestCase):
    """Points 7 et suivants : les 126 blocs lus sont chargés, avec les corrections de la passe `repass_d0095`."""

    @classmethod
    def setUpClass(cls):
        obs = pd.read_parquet(TABLES / "observations.parquet")
        cls.obs = obs[(obs["block_kind"] == "item_8k_302") & (obs["validation_state"] == "valid")]

    def _lines(self, key):
        rows = self.obs[(self.obs["content_key"] == key) & (self.obs["kind"] == "observation")]
        self.assertTrue(len(rows), key)
        return rows

    def test_every_block_of_the_list_is_loaded(self):
        keys = (ROOT / "work" / "lists" / "d0095_302.txt").read_text().split()
        self.assertEqual(len(keys), 126)
        self.assertEqual(set(self.obs["content_key"]), set(keys))
        # 45 lignes lues, et la pièce de lien replacée dans l'item de Core Scientific (D-0098)
        self.assertEqual(self.obs["kind"].value_counts().to_dict(), {"abstention": 97, "observation": 46})
        self.assertEqual(self.obs[self.obs["kind"] == "abstention"]["abstention_reason"].value_counts().to_dict(),
                         {"duplicate_of_other_block": 71, "out_of_scope_content": 20, "no_named_counterparty": 3,
                          "boilerplate_no_event": 2, "no_relevant_content": 1})

    def test_the_private_placement_of_anthropic_is_completed(self):
        rows = self._lines(ANTHROPIC)
        self.assertEqual(len(rows), 8)
        self.assertEqual(set(rows["stage"]), {"drawn_or_paid"})
        self.assertEqual({str(d)[:10] for d in rows["event_date"]}, {"2026-11-20"})
        total = rows[rows["counterparty_evidence"] == "anonymous"]
        self.assertEqual([(float(a), k) for a, k in zip(total["amount"], total["instrument_key"])],
                         [(26_000_000_000.0, "anthropic:class_n_cpp_2026")])
        named = rows[rows["counterparty_evidence"] == "named"]
        self.assertEqual(sorted(named["counterparty_name"]),
                         ["Advanced Micro Devices, Inc.", "Broadcom Inc.", "Google LLC", "Micron Technology, Inc.",
                          "Microsoft Corporation", "NVIDIA Corporation", "TSMC Partners, Ltd."])
        self.assertTrue(named["amount"].isna().all())                   # l'item n'écrit pas la part de chacun
        self.assertEqual(len(set(named["instrument_key"])), 7)

    def test_the_warrant_of_core_scientific_names_amd_and_its_tranches(self):
        rows = self._lines(CORE_SCIENTIFIC)
        # la ligne d'émission écrit « in connection with its entry into the Leases » : L5, et non plus L2 (D-0098)
        issue = rows[rows["event_type"].eq("signing") & rows["amount"].notna()]
        self.assertEqual(list(issue["link_category"]), ["L5"])
        r = issue.iloc[0]
        self.assertEqual((r["counterparty_name"], r["family"], float(r["amount"]), r["unit"], r["amount_qualifier"]),
                         ("Advanced Micro Devices, Inc.", "customer_consideration", 30_000_000.0, "shares", "up_to"))
        for name in ("Core Scientific, Inc.", "Advanced Micro Devices, Inc."):     # l'extrait nomme les deux parties (§3.4)
            self.assertIn(name, r["quote"])
        self.assertIn("megawatt", r["trigger_description"])

    def test_the_statement_of_akamai_names_only_anthropic(self):
        r = self._lines(AKAMAI).iloc[0]
        self.assertEqual(r["instrument_key"], "akam:anthropic_warrant")
        self.assertTrue(pd.isna(r["link_category"]))        # un extrait à une seule partie ne porte pas de catégorie (D-0098)
        self.assertIn("in consideration of Anthropic's entry into Project Plan 3", r["quote"])
        self.assertNotIn("Company", r["quote"])

    def test_the_preferred_stock_sold_to_nvidia_by_marvell(self):
        r = self._lines(MARVELL_NVIDIA).iloc[0]
        self.assertEqual((r["counterparty_name"], r["family"], r["edge_type"], float(r["amount"]), r["stage"]),
                         ("NVIDIA Corporation", "financing", "convertible_or_safe", 2_000_000_000.0, "drawn_or_paid"))

    def test_the_correction_pass_is_the_one_loaded(self):
        self.assertIn(CORRECTION_PASS, config.load()["reading"]["correction_passes"])
        fixed = (ROOT / "work" / "lists" / "repass_d0095.txt").read_text().split()
        self.assertEqual(len(fixed), 6)
        rows = self.obs[self.obs["content_key"].isin(fixed)]
        self.assertEqual(set(rows["pass_id"]), {CORRECTION_PASS})
        self.assertEqual(len(rows), 7)
        # la convention d'Applied Digital garde la clé de ses lignes déjà au modèle
        self.assertEqual(set(self._lines(APPLIED_SEPA)["instrument_key"]), {"apld:yorkville_sepa_2024"})
        # une société acquise sans le mot « filiale » dans l'extrait : traitement indéterminé (D-0058)
        for key in (WORLD_LABS_CLOSING, KUVARE_CLOSING):
            self.assertEqual(list(self._lines(key)["consolidation_treatment"]), ["undetermined"])
        self.assertNotIn("consolidated_subsidiary", set(self.obs["consolidation_treatment"].dropna()))
        notes = " ".join(self.obs[self.obs["instrument_key"] == "amd:convertible_notes_2026_2_125"]["note"])
        self.assertEqual(notes.count("2,125 %"), 3)
        self.assertNotIn("2 125 %", notes)

    def test_the_filer_is_not_named_by_a_short_name_unknown_to_the_registry(self):
        # point 8 : « Blue Owl », receveur du placement privé de 2021, faisait naître une entité en attente
        self.assertIn(SECOND_CORRECTION_PASS, config.load()["reading"]["correction_passes"])
        self.assertEqual((ROOT / "work" / "lists" / "repass_d0095b.txt").read_text().split(), [BLUE_OWL_PIPE])
        r = self._lines(BLUE_OWL_PIPE).iloc[0]
        self.assertEqual((r["payee"], r["pass_id"], float(r["amount"])), ("the Company", SECOND_CORRECTION_PASS, 1_500_000_000.0))
        ent = pd.read_parquet(TABLES / "entities.parquet", columns=["record_kind", "normalized_name", "status"])
        self.assertFalse(((ent["normalized_name"] == "blue owl") & (ent["status"] == "pending")).any())
        # « Northern Data », en attente depuis une ligne de 2021, suit désormais son alias
        self.assertFalse(((ent["normalized_name"] == "northern data") & (ent["status"] == "pending")).any())


class Entities(unittest.TestCase):
    """Entités par extrait (point 7) : une société acquise entre dans son groupe à la réalisation, pas avant."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        names = ["World Labs", "World Labs Technologies, Inc.", "Celestial", "Celestial AI Inc.",
                 "Kuvare Insurance Services LP", "Atalaya", "Northern Data", "Prima Capital Advisors Holdings LLC"]
        _, cls.reg = E.build({"meta": {}}, cls.cfg, {n: False for n in names})

    def group(self, name, date):
        return E.resolve(self.reg, name, date)[1]

    def test_entries_quote_their_block(self):
        rows = [c for k in ("confirmed_entities", "own_entities", "entity_aliases") for c in self.cfg[k]
                if c.get("decision") == "D-0095"]
        self.assertEqual(len(rows), 7)
        for c in rows:
            self.assertRegex(c["block"], r"^[0-9a-f]{64}$")
            self.assertRegex(c["accession"], r"^\d{10}-\d{2}-\d{6}$")
            self.assertTrue(c["quote"].strip())
            if "name" in c:
                self.assertEqual(c["treatment"], "undetermined")           # aucun extrait n'écrit « subsidiary »
                self.assertNotIn("subsidiar", c["quote"].lower())
                self.assertRegex(c["valid_from"], r"^20\d{2}-\d{2}-\d{2}$")

    def test_an_acquired_company_enters_its_group_at_closing(self):
        for name, group, before, closing in (("World Labs Technologies, Inc.", "AMD", "2026-11-12", "2026-11-13"),
                                             ("Celestial AI Inc.", "MRVL", "2026-02-01", "2026-02-02"),
                                             ("Kuvare Insurance Services LP", "OWL", "2024-06-30", "2024-07-01")):
            self.assertTrue(self.group(name, before).startswith("CP:"), name)
            self.assertEqual(self.group(name, closing), group, name)

    def test_aliases_follow_their_entity(self):
        self.assertEqual(self.group("World Labs", "2026-09-26"), "CP:world labs technologies inc")
        self.assertEqual(self.group("World Labs", "2026-11-13"), "AMD")
        self.assertEqual(self.group("Celestial", "2026-02-02"), "MRVL")
        self.assertEqual(self.group("Atalaya", "2024-07-16"), "CP:atalaya capital management lp")    # achat d'actifs
        self.assertEqual(self.group("Northern Data", "2021-05-26"), "CP:northern data ag")
        self.assertEqual(self.group("Prima Capital Advisors Holdings LLC", "2024-06-06"),
                         "CP:prima capital advisors holdings llc")


if __name__ == "__main__":
    unittest.main()
