"""D-0097 : revue des pièces de lien des titres remis à des clients.

Lancement : python3 -m unittest tests.test_d0097 -v
"""
import json
import types
import unittest

import pandas as pd

from pipeline import circularity as C, config

ROOT = config.ROOT
TABLES = ROOT / "tables"
PASS = "2026-12-05T15:31:23Z"

# blocs qui reçoivent une pièce (préfixe de clé de contenu) -> catégories attendues, dans l'ordre des lignes
PIECES = {
    "2368e1ff3464": ["L5", "L1"],        # Akamai → Anthropic, item 1.01 du 8-K du 24 septembre 2026
    "c908ef3b6c58": ["L5", "L1"],        # Applied Digital → CoreWeave, item 1.01 du 8-K du 2 juin 2025
    "e852b95cc847": ["L5"],              # Applied Digital → CoreWeave, bon du bâtiment 4
    "a52ad856dd8e": ["L5"],              # Backblaze → CoreWeave, item 1.01 du 8-K du 23 juin 2026
    "409aa916b5cb": ["L3"],              # Plug Power → Amazon : la ligne de l'actif de contrat reçoit la catégorie
    "48e9647f56ea": ["L2", "L1"],        # RUM Group → Anthropic, fenêtre du bon
    "af02b92f1f43": ["L5", "L1"],        # Marvell → Arm : la ligne d'émission reçoit L5, la clause d'acquisition L1
    "8473dfde55e1": ["L5"],              # SB Energy → OpenAI, bon modifié du S-1
    "2f533fd0af9e": ["L1"],              # SB Energy → OpenAI, première tranche
    "a9f1edbff3d2": ["L3"],              # SB Energy → OpenAI, note 17
}
TAGGED = {"409aa916b5cb", "af02b92f1f43"}      # blocs où une ligne existante, à montant, reçoit la catégorie


class Rules(unittest.TestCase):
    """Règle c : une pièce est un extrait qui porte le lien et nomme les deux parties."""

    def piece(self, quote, group="BLZE", payer="the Company", payee="CoreWeave, Inc."):
        o = {"kind": "observation", "validation_state": "valid", "link_category": "L1", "quote": quote, "group_id": group,
             "doc_key": "d", "payer": payer, "payee": payee, "counterparty_name": payee, "event_date": "2026-06-16",
             "knowledge_date": "2026-06-23"}
        reg = types.SimpleNamespace()
        pair = types.SimpleNamespace(s="BLZE", c="CRWV")
        orig = C.party_groups
        C.party_groups = lambda o_, reg_: {"BLZE", "CRWV"}          # parties déjà résolues : le test porte sur l'extrait
        try:
            return bool(C.link_pieces(pair, [o], reg, {"Backblaze, Inc."}, {"CoreWeave, Inc.", "CoreWeave"}))
        finally:
            C.party_groups = orig

    def test_an_extract_naming_both_parties_is_a_piece(self):
        self.assertTrue(self.piece("In connection with the entry into the MSA, on June 16, 2026, the Company issued to CoreWeave "
                                   "(1) a Common Stock Purchase Warrant"))

    def test_a_vesting_clause_that_names_only_the_customer_is_not_a_piece(self):
        # clause d'acquisition du bon additionnel de Backblaze : l'émetteur n'y est pas nommé
        self.assertFalse(self.piece("The Additional Warrant will vest and become exercisable in tranches as described therein based "
                                    "upon contracted-for storage capacity, up to 100% of the number of the Additional Warrant Shares, "
                                    "provided that no Additional Warrant Shares will be issued in the event CoreWeave exceeds the "
                                    "minimum contracted-for storage capacity required."))

    def test_an_accounting_sentence_without_the_filer_is_not_a_piece(self):
        self.assertFalse(self.piece("The increase in RPOs as of June 30, 2026 was primarily attributable to the CoreWeave Agreement "
                                    "entered into on June 16, 2026, with an aggregate contract value of approximately $335.1 million, "
                                    "less approximately $21.7 million attributable to the fair value of warrants issued to the customer."))


class LoadedTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = pd.read_parquet(TABLES / "observations.parquet")
        m = pd.read_parquet(TABLES / "measures.parquet", columns=["measure", "subject", "counterparty", "breakdown_key",
                                                                   "value_text", "flags"])
        cls.rc = m[m["measure"] == "relationship_conclusion"]
        cls.paths = m[m["measure"] == "documented_path"]
        cls.e1 = m[(m["measure"] == "annex_e_outcome") & (m["breakdown_key"] == "E1|none|none")]

    def conclusion(self, s, c):
        r = self.rc[(self.rc["subject"] == s) & (self.rc["counterparty"] == c)]
        self.assertEqual(len(r), 1, (s, c))
        return r.iloc[0]["value_text"], json.loads(r.iloc[0]["flags"])

    def test_the_lists_and_the_pass(self):
        self.assertEqual(len((ROOT / "work" / "lists" / "d0097_revue.txt").read_text().split()), 38)
        keys = (ROOT / "work" / "lists" / "d0097_pieces.txt").read_text().split()
        self.assertEqual(sorted(k[:12] for k in keys), sorted(PIECES))
        self.assertIn(PASS, config.load()["reading"]["correction_passes"])
        rows = self.obs[self.obs["pass_id"] == PASS]
        self.assertEqual((len(rows), rows["content_key"].nunique(), set(rows["validation_state"])), (61, 10, {"valid"}))

    def test_each_piece_is_loaded_with_its_category(self):
        for prefix, cats in PIECES.items():
            rows = self.obs[self.obs["content_key"].str.startswith(prefix) & self.obs["link_category"].notna()].sort_values("line_no")
            self.assertEqual(list(rows["link_category"]), cats, prefix)
            self.assertEqual(set(rows["family"]), {"customer_consideration"}, prefix)
            new = rows if prefix not in TAGGED else rows[rows["amount"].isna()]
            self.assertTrue(new["amount"].isna().all(), prefix)                   # règle e : une pièce n'ajoute aucun montant
        tagged = self.obs[self.obs["content_key"].str.startswith(tuple(TAGGED)) & self.obs["link_category"].notna()
                          & self.obs["amount"].notna()]
        self.assertEqual(sorted(tagged["link_category"]), ["L3", "L5"])

    def test_a_clause_copies_its_trigger_word_for_word(self):
        rows = self.obs[(self.obs["pass_id"] == PASS) & self.obs["link_category"].isin(["L1", "L2"]) & self.obs["amount"].isna()]
        self.assertEqual(len(rows), 6)
        for r in rows.itertuples():
            self.assertIn(r.trigger_description, r.quote, r.content_key[:12])

    def test_three_pairs_become_documented_dependencies(self):
        for s, c, cats in (("AKAM", "LAB:ANTHROPIC", ["L1", "L5"]), ("APLD", "CRWV", ["L1", "L5"]), ("BLZE", "CRWV", ["L5"])):
            v, fl = self.conclusion(s, c)
            self.assertEqual((v, fl["edge_structure"], fl["linkage_evidence"], fl["link_categories"]),
                             ("documented_dependency", "commercial_and_financing", "documented_link", cats), (s, c))
            self.assertTrue(all(k.split("/")[1] == PASS for k in fl["link_pieces"]), (s, c))
            p = self.paths[self.paths["breakdown_key"] == f"{s}>{c}"]
            self.assertEqual(list(p["value_text"]), ["documented_dependency"], (s, c))
        self.assertEqual(self.rc["value_text"].value_counts().to_dict(),
                         {"causality_not_established": 182, "reciprocal_commercial_only": 49, "commercial_with_financing": 24,
                          "documented_dependency": 20})

    def test_a_link_without_a_commercial_edge_changes_no_conclusion(self):
        v, fl = self.conclusion("MRVL", "NF:SOFTBANK")
        self.assertEqual((v, fl["edge_structure"], fl["linkage_evidence"]), ("causality_not_established", "financing_only", "documented_link"))

    def test_only_backblaze_has_an_e1_outcome_to_change(self):
        # E.1 ne porte que sur les paires où F est active : Akamai et Applied Digital n'y sont pas
        e1 = {(r.subject, r.counterparty): r.value_text for r in self.e1.itertuples()}
        self.assertEqual(e1.get(("BLZE", "CRWV")), "supported")
        self.assertNotIn(("AKAM", "LAB:ANTHROPIC"), e1)
        self.assertNotIn(("APLD", "CRWV"), e1)

    def test_earlier_categories_are_kept(self):
        # règle b : pas de reclassement, y compris pour les lignes de D-0095
        keep = self.obs[self.obs["link_category"].notna() & (self.obs["pass_id"] != PASS)]
        self.assertEqual(keep["link_category"].value_counts().to_dict(), {"L1": 26, "L5": 19, "L2": 18, "L3": 9})
        corz = self.obs[self.obs["content_key"].str.startswith("13434f15f21f") & self.obs["link_category"].notna()]
        self.assertEqual(list(corz["link_category"]), ["L2"])
        akam = self.obs[self.obs["content_key"].str.startswith("4e4ad2b1a230") & self.obs["link_category"].notna()]
        self.assertEqual(list(akam["link_category"]), ["L5"])
        _, fl = self.conclusion("AKAM", "LAB:ANTHROPIC")
        self.assertFalse(any(k.startswith("4e4ad2b1a230") for k in fl["link_pieces"]))       # extrait qui ne nomme qu'Anthropic



class Documents(unittest.TestCase):
    def test_the_reading_guides_carry_the_rule(self):
        guide = (ROOT / "work" / "guide_lecture_text.md").read_text(encoding="utf-8")
        title = "**Pièce de lien d'un titre remis à un client (D-0097).**"
        self.assertIn(title, guide)
        body = guide.split(title)[1].split("\n**")[0]
        for word in ("`L5`", "`L1`", "`L2`", "`L3`", "nomme les deux parties", "sans montant", "mot pour mot"):
            self.assertIn(word, body)
        self.assertIn("D-0097", (ROOT / "work" / "guide_lecture_discovery.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
