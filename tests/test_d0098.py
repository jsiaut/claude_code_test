"""D-0098 : relecture des pièces de lien déjà classées, sous la règle de D-0097.

Lancement : python3 -m unittest tests.test_d0098 -v
"""
import json
import types
import unittest

import pandas as pd

from pipeline import circularity as C, config

ROOT = config.ROOT
TABLES = ROOT / "tables"
PASS = "2026-12-05T17:06:48Z"       # verdicts et pièces replacées
DATES = "2026-12-05T17:32:31Z"      # trois blocs soumis de nouveau : la date de l'instrument sur quatre pièces
REVIEW = "2026-12-05T15:31:23Z"     # passe de D-0097, qui n'est pas rejugée

# blocs soumis de nouveau (préfixe de clé de contenu) -> catégories de leurs lignes, dans l'ordre des lignes
BLOCKS = {
    "01b0cc82485a": ["L1", "L1"],        # Air Transport Services Group, note du 10-K : L5, L2 et une L1 tombent
    "03b6444eef6f": ["L1", "L3"],        # Astera Labs : trois L3 tombent et se replacent en une pièce
    "0e2905ac966c": ["L1"],              # Cerebras, note du 10-Q : la ligne des tranches ne nomme qu'une partie
    "13434f15f21f": ["L5", "L1"],        # Core Scientific → AMD : l'émission passe de L2 à L5, pièce L1
    "4c0ba6fae891": ["L1"],              # Marvell → Amazon, bon de 2024 : l'acquisition passe de L2 à L1
    "4e4ad2b1a230": [],                  # Akamai, item 3.02 : l'extrait ne nomme qu'Anthropic
    "50359735e08a": ["L5", "L1"],        # AMD → OpenAI, corps du bon : pièce L1
    "5c9b25e566d3": ["L5", "L2"],        # Marvell → Google, item 1.01 : l'émission passe de L2 à L5, pièce L2
    "5d15350bba0f": ["L2"],              # AMD → OpenAI, item 1.01 : pièce L2
    "7a3af0ea4081": ["L5"],              # Amazon → OpenAI, item 8.01 : une même phrase ne donne qu'une pièce
    "7ccf4ce18ec7": [],                  # Cerebras, en-tête du prêt d'OpenAI
    "7d53535e90fe": ["L5", "L3"],        # Cerebras, note du prêt : pièce L3
    "7ed82d3b9774": [],                  # CoreWeave, contrat de crédit : ligne à une seule partie
    "88a28a620f19": ["L1"],              # Startek → Amazon : pièce depuis la phrase qui nomme le déposant
    "92cbbdd046c5": ["L2", "L1"],        # Amazon → Anthropic, contrat d'achat de billets : pièces L2 et L1
    "957804ac3de9": [],                  # Google → Anthropic : capacité de vendeurs tiers, définition caviardée
    "95fe40fb2b54": [],                  # Marvell → Google, corps du bon : « Warrantholder » (règle h)
    "9a02b85dd2eb": ["L1"],              # Marvell → Amazon, bon de 2025 : pièce L1
    "9b7337116fb2": ["L5"],              # ADT : les crédits cloud passent de L2 à L5
    "a5e5274b7956": ["L5", "L1"],        # AMD → Meta, corps du bon : pièces L5 et L1
    "b2e6eb4698cf": ["L2"],              # AMD → Meta, item 1.01 : pièce L2
    "ba75843bbd2f": ["L5"],              # Cerebras, en-tête du bon : « Holder » (règle h), pièce replacée
    "db100f7d6c31": ["L1"],              # Clean Energy → Amazon : pièce depuis la phrase qui nomme le déposant
    "e1a10069b369": [],                  # ADT, investissement de Google : aucun achat lié
    "e288cabcd711": ["L5"],              # NVIDIA → OpenAI, site de Portsmouth : pièce L5
    "efbc858f90f4": [],                  # SpaceX → Anysphere : deux paiements, aucun financement
    "faa727e0c444": ["L5"],              # Amazon → Rivian : pièce depuis le chapeau de la lettre
    "fd333fb1d4e4": ["L1"],              # Cerebras, Item 404 : pièce L1
}
DATED = {"50359735e08a": "2025-10-05", "a5e5274b7956": "2026-02-23", "db100f7d6c31": "2021-04-16"}
MARK = "pièce de lien (D-0098)"


class Rules(unittest.TestCase):
    """Règles b et h : la citation seule nomme les deux parties, et le calcul la relit."""

    ISSUED = ("This Warrant is being issued pursuant to the terms of Amendment Eight to the Master Purchase Agreement by and "
              "between Meta and the Company, dated as of February 23, 2026 (the \"Agreement\").")
    CANCELLED = ("All (x) Warrant Shares that are then unvested or (y) Vested Warrant Shares that are not then exercisable shall be "
                 "automatically cancelled upon the earlier of (i) the early termination of the Agreement for cause by the Company "
                 "or (ii) the Expiration Date.")

    def piece(self, quote):
        o = {"kind": "observation", "validation_state": "valid", "link_category": "L1", "quote": quote, "group_id": "AMD",
             "doc_key": "d", "payer": "Advanced Micro Devices, Inc.", "payee": "Meta Platforms, Inc.",
             "counterparty_name": "Meta Platforms, Inc.", "event_date": "2026-02-23", "knowledge_date": "2026-02-24"}
        pair = types.SimpleNamespace(s="AMD", c="META")
        orig = C.party_groups
        C.party_groups = lambda o_, reg_: {"AMD", "META"}           # parties déjà résolues : le test porte sur l'extrait
        try:
            return bool(C.link_pieces(pair, [o], types.SimpleNamespace(), {"Advanced Micro Devices, Inc."},
                                      {"Meta Platforms, Inc.", "Meta"}))
        finally:
            C.party_groups = orig

    def test_a_clause_that_names_only_the_issuer_is_not_a_piece(self):
        self.assertFalse(self.piece(self.CANCELLED))

    def test_the_passage_starts_at_the_sentence_that_names_the_other_party(self):
        self.assertTrue(self.piece(self.ISSUED + " " + self.CANCELLED))

    def test_a_term_the_calculation_does_not_resolve_names_nobody(self):
        self.assertFalse(self.piece("The Exercisable Warrant Shares shall be exercisable in whole or in part at the option of the "
                                    "Warrantholder, upon the purchase of the Company's products under the Agreement."))


class LoadedTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = pd.read_parquet(TABLES / "observations.parquet")
        m = pd.read_parquet(TABLES / "measures.parquet", columns=["measure", "subject", "counterparty", "breakdown_key",
                                                                   "value_text", "flags"])
        cls.rc = m[m["measure"] == "relationship_conclusion"]
        cls.paths = m[m["measure"] == "documented_path"]
        cls.annex = m[m["measure"] == "annex_e_outcome"]
        cls.mine = cls.obs[cls.obs["pass_id"].isin([PASS, DATES])]
        cls.pieces = cls.mine[cls.mine["link_category"].notna() & cls.mine["note"].fillna("").str.startswith(MARK)]

    def conclusion(self, s, c):
        r = self.rc[(self.rc["subject"] == s) & (self.rc["counterparty"] == c)]
        self.assertEqual(len(r), 1, (s, c))
        return r.iloc[0]["value_text"], json.loads(r.iloc[0]["flags"])

    def outcome(self, s, c, key):
        r = self.annex[(self.annex["subject"] == s) & (self.annex["counterparty"] == c) & (self.annex["breakdown_key"] == key)]
        self.assertEqual(len(r), 1, (s, c, key))
        return r.iloc[0]["value_text"]

    def test_the_lists_and_the_passes(self):
        lists = ROOT / "work" / "lists"
        self.assertEqual(len((lists / "d0098_revue.txt").read_text().split()), 49)
        keys = (lists / "d0098_pieces.txt").read_text().split()
        self.assertEqual(sorted(k[:12] for k in keys), sorted(BLOCKS))
        dated = (lists / "d0098_dates.txt").read_text().split()
        self.assertEqual(sorted(k[:12] for k in dated), sorted(DATED))
        self.assertTrue(set(dated) <= set(keys))
        for p in (PASS, DATES):
            self.assertIn(p, config.load()["reading"]["correction_passes"])
        self.assertEqual(set(self.mine["content_key"]), set(keys))
        self.assertEqual((len(self.mine), set(self.mine["validation_state"])), (140, {"valid"}))
        second = self.mine[self.mine["pass_id"] == DATES]
        self.assertEqual((len(second), set(second["content_key"])), (18, set(dated)))     # la passe la plus récente remplace l'autre

    def test_each_block_carries_its_categories(self):
        for prefix, cats in BLOCKS.items():
            rows = self.mine[self.mine["content_key"].str.startswith(prefix) & self.mine["link_category"].notna()]
            self.assertEqual(list(rows.sort_values("line_no")["link_category"]), cats, prefix)

    def test_the_categories_after_the_review(self):
        cat = self.obs[self.obs["link_category"].notna()]
        # décompte de toute la table, adapté à l'état nouveau : la mise à jour de D-0099 relève cinq pièces (L3 ×3, L5 ×2)
        self.assertEqual(cat["link_category"].value_counts().to_dict(), {"L5": 26, "L1": 24, "L3": 11, "L2": 10})
        cat = cat[cat["pass_as_of"].astype(str) <= "2026-12-02"]                 # l'état que la relecture a laissé
        self.assertEqual(cat["link_category"].value_counts().to_dict(), {"L1": 24, "L5": 24, "L2": 10, "L3": 8})
        # 14 pièces de D-0097, non rejugées ; 29 lignes des blocs soumis de nouveau ; 23 lignes maintenues sans changement de clé
        self.assertEqual(len(cat[cat["pass_id"] == REVIEW]), 14)
        self.assertEqual(len(cat[cat["pass_id"].isin([PASS, DATES])]), 29)
        kept = cat[~cat["pass_id"].isin([PASS, DATES, REVIEW])]
        self.assertEqual((len(kept), kept["content_key"].nunique()), (23, 21))

    def test_a_replaced_piece_is_a_line_of_its_own_without_amount(self):
        self.assertEqual(self.pieces["link_category"].value_counts().to_dict(), {"L1": 8, "L2": 4, "L5": 4, "L3": 2})
        self.assertEqual(self.pieces["content_key"].nunique(), 16)
        self.assertTrue(self.pieces["amount"].isna().all())                      # règle e : aucun montant nouveau
        clauses = self.pieces[self.pieces["link_category"].isin(["L1", "L2"])]
        self.assertEqual(len(clauses), 12)
        for r in clauses.itertuples():
            self.assertIn(r.trigger_description, r.quote, r.content_key[:12])    # déclencheur pris mot pour mot dans la citation
        accounting = self.pieces[self.pieces["link_category"] == "L3"]
        self.assertEqual((set(accounting["stage"]), set(accounting["event_type"])), ({"recognized"}, {"recognition"}))

    def test_a_signing_piece_carries_the_date_of_its_instrument(self):
        signing = self.pieces[self.pieces["event_type"] == "signing"]
        self.assertEqual(len(signing), 15)
        undated = signing[signing["event_date"].isna()]
        # l'Item 404 de Cerebras n'écrit que le mois de l'émission : la pièce garde la fin du mois
        self.assertEqual([(k[:12], str(d)[:10]) for k, d in zip(undated["content_key"], undated["period_end"])],
                         [("fd333fb1d4e4", "2025-12-31")])
        for prefix, date in DATED.items():
            rows = signing[signing["content_key"].str.startswith(prefix)]
            self.assertTrue(len(rows), prefix)
            self.assertEqual({str(d)[:10] for d in rows["event_date"]}, {date}, prefix)
            self.assertEqual(set(rows["pass_id"]), {DATES}, prefix)

    def test_amd_meta_rests_on_three_replaced_pieces(self):
        v, fl = self.conclusion("AMD", "META")
        self.assertEqual((v, fl["edge_structure"], fl["linkage_evidence"], fl["link_categories"]),
                         ("documented_dependency", "commercial_and_financing", "documented_link", ["L1", "L2", "L5"]))
        self.assertEqual(sorted(fl["link_pieces"]), sorted(self.pieces[self.pieces["instrument_key"] == "amd:meta_warrant_2026"]["obs_key"]))
        self.assertEqual(len(fl["link_pieces"]), 3)
        # la ligne d'émission et l'engagement d'achat, classés L2 sans écrire le lien, n'ont plus de catégorie
        old = self.mine[self.mine["content_key"].str.startswith("b2e6eb4698cf") & ~self.mine["note"].fillna("").str.startswith(MARK)]
        self.assertEqual((len(old), int(old["link_category"].notna().sum())), (2, 0))

    def test_google_anthropic_loses_its_documented_dependency(self):
        # règle i : la conclusion suit le calcul. La capacité du contrat est fournie par des vendeurs tiers.
        v, fl = self.conclusion("GOOGL", "LAB:ANTHROPIC")
        self.assertEqual((v, fl["edge_structure"], fl["linkage_evidence"], fl["link_categories"], fl["link_pieces"]),
                         ("commercial_with_financing", "commercial_and_financing", "searched_none_found", [], []))
        self.assertEqual(self.outcome("GOOGL", "LAB:ANTHROPIC", "E1|none|none"), "not_supported")

    def test_the_count_of_conclusions(self):
        # décomptes de toute la table, adaptés à l'état nouveau. D-0099 : deux paires de plus, Micron–Netlist et
        # SpaceX–Globalstar (182 -> 184), et le chemin documenté MU>CP:netlist inc (22 -> 23)
        self.assertEqual(self.rc["value_text"].value_counts().to_dict(),
                         {"causality_not_established": 184, "reciprocal_commercial_only": 49, "commercial_with_financing": 25,
                          "documented_dependency": 19})
        self.assertEqual(self.paths["value_text"].value_counts().to_dict(),
                         {"commercial_with_financing": 47, "reciprocal_commercial_only": 32, "documented_dependency": 23,
                          "causality_not_established": 20})

    def test_the_pairs_whose_pieces_change_keep_their_conclusion(self):
        for s, c, cats in (("AMD", "LAB:OPENAI", ["L1", "L2", "L5"]), ("AMZN", "LAB:ANTHROPIC", ["L1", "L2", "L5"]),
                           ("AMZN", "LAB:OPENAI", ["L1", "L5"]), ("AMZN", "CP:rivian automotive inc / de", ["L5"]),
                           ("CBRS", "LAB:OPENAI", ["L1", "L3", "L5"]), ("CORZ", "AMD", ["L1", "L5"]),
                           ("GOOGL", "CP:adt inc", ["L5"]), ("MRVL", "GOOGL", ["L2", "L5"]), ("NVDA", "LAB:OPENAI", ["L5"])):
            v, fl = self.conclusion(s, c)
            self.assertEqual((v, fl["link_categories"]), ("documented_dependency", cats), (s, c))
        v, fl = self.conclusion("MRVL", "AMZN")                # aucun achat relevé : la structure reste financière seule
        self.assertEqual((v, fl["edge_structure"], fl["link_categories"]), ("causality_not_established", "financing_only", ["L1"]))

    def test_the_cycle_of_amazon_and_clean_energy_gains_a_piece(self):
        p = self.paths[self.paths["breakdown_key"] == "AMZN>CP:clean energy fuels corp"]
        self.assertEqual(list(p["value_text"]), ["documented_dependency"])
        fl = json.loads(p.iloc[0]["flags"])
        self.assertEqual((fl["linkage_evidence"], fl["link_categories"]), ("documented_link", ["L1"]))

    def test_the_chronology_of_the_amd_warrants_stays_compatible(self):
        # E.4 s'arrête à la première ligne de signature sans date : les pièces replacées portent celle du bon
        for c in ("LAB:OPENAI", "META"):
            self.assertEqual(self.outcome("AMD", c, "E4|none|commitment"), "compatible", c)


class Documents(unittest.TestCase):
    def test_the_reading_guides_carry_the_rule(self):
        guide = (ROOT / "work" / "guide_lecture_text.md").read_text(encoding="utf-8")
        title = "**Toute pièce de lien (D-0098).**"
        self.assertIn(title, guide)
        body = guide.split(title)[1].split("\n**")[0]
        for word in ("toutes les familles", "nomme les deux parties", "désigne les deux choses liées", "écrit la relation",
                     "sans montant", "`L2` seulement si", "tiers", "caviardée", "Warrantholder", "`event_date`"):
            self.assertIn(word, body)
        self.assertIn("D-0098", (ROOT / "work" / "guide_lecture_discovery.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
