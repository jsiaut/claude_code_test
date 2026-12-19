"""D-0100 : mise à jour au 2026-12-19.

Entités par extrait (point 12), passe de correction de trois lignes (point 13), ce que les tables chargent
et que le calcul en retient (point 14), et l'affichage d'un taux au grand livre des laboratoires (point 15).

Lancement : python3 -m unittest discover -s tests -t .
"""
import json
import unittest
from decimal import Decimal

import pandas as pd

from pipeline import config
from pipeline import entities as E
from pipeline import render as R

ROOT = config.ROOT
TABLES = ROOT / "tables"
AS_OF = "2026-12-19"
MAIN = "2026-12-19T08:26:12Z"       # lecture des groupes, des corps de pièces et de §14 (points 8, 9 et 11)
FIX = "2026-12-19T12:18:05Z"        # passe de correction : trois blocs (point 13)


class Entities(unittest.TestCase):
    """Point 12 : une filiale entre au registre par le mot « subsidiary » de son extrait ; une holding sans extrait
    garde son groupe propre (D-0022) ; un nom court que nul bloc lu ne définit, et une désignation descriptive,
    restent en attente."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        names = ["Raylan Finance LLC", "CoreWeave Financing DDTL IV-V, LLC", "CW Financing DDTL IV-V Holdco, LLC",
                 "APLD AEX HOLDINGS LLC", "Raylan Data LLC", "Raylan Data", "Raylan", "a supplier", "an SPE", "the SPE",
                 "the lessee"]
        _, cls.reg = E.build({"meta": {}}, cls.cfg, {n: False for n in names})

    def resolve(self, name):
        return E.resolve(self.reg, name, "2026-12-18")

    def test_entries_quote_their_block(self):
        rows = [c for k in ("confirmed_entities", "own_entities", "entity_aliases") for c in self.cfg[k]
                if c.get("decision") == "D-0100"]
        self.assertEqual(sorted(c["name"] for c in rows), ["CoreWeave Financing DDTL IV-V, LLC", "Raylan Finance LLC"])
        for c in rows:
            self.assertRegex(c["block"], r"^[0-9a-f]{64}$")
            self.assertRegex(c["accession"], r"^\d{10}-\d{2}-\d{6}$")
            self.assertEqual(c["treatment"], "consolidated_subsidiary")      # D-0050, point 4
            self.assertIn("subsidiary", c["quote"])
            self.assertIn(c["name"], c["quote"])

    def test_subsidiaries_enter_their_group(self):
        self.assertEqual(self.resolve("Raylan Finance LLC")[1:], ("WULF", "confirmed"))
        self.assertEqual(self.resolve("CoreWeave Financing DDTL IV-V, LLC")[1:], ("CRWV", "confirmed"))
        self.assertEqual(self.resolve("Raylan Data LLC")[1:], ("WULF", "confirmed"))          # au registre avant D-0100

    def test_holdings_without_extract_keep_their_own_group(self):
        self.assertEqual(self.resolve("CW Financing DDTL IV-V Holdco, LLC")[1], "CP:cw financing ddtl iv-v holdco llc")
        self.assertEqual(self.resolve("APLD AEX HOLDINGS LLC")[1], "CP:apld aex holdings llc")

    def test_short_names_and_descriptions_stay_pending(self):
        for name in ("Raylan Data", "Raylan", "a supplier", "an SPE", "the SPE", "the lessee"):
            self.assertEqual(self.resolve(name)[1:], (None, "pending"), name)


class LoadedTables(unittest.TestCase):
    """Points 13 et 14 : ce que la mise à jour a chargé, et ce que le calcul en retient."""

    @classmethod
    def setUpClass(cls):
        obs = pd.read_parquet(TABLES / "observations.parquet")
        cls.obs = obs
        cls.mine = obs[obs["pass_as_of"].astype(str) == AS_OF]
        m = pd.read_parquet(TABLES / "measures.parquet", columns=["measure", "subject", "counterparty", "period_end",
                                                                   "breakdown_key", "value", "value_text", "unit", "flags"])
        cls.rc = m[m["measure"] == "relationship_conclusion"]
        cls.annex = m[m["measure"] == "annex_e_outcome"]
        cls.signals = m[m["measure"].str.startswith("sig_")]
        cls.matrix = m[m["measure"] == "exposure_matrix"]
        cls.ledger = m[m["measure"] == "lab_ledger"]
        cls.links = pd.read_parquet(TABLES / "links.parquet", columns=[
            "link_kind", "family", "edge_type", "from_group", "to_group", "amount", "unit", "instrument_key",
            "evidence_keys", "elimination_status"])

    def line(self, prefix, no):
        r = self.mine[self.mine["content_key"].str.startswith(prefix) & (self.mine["line_no"] == no)]
        self.assertEqual(len(r), 1, (prefix, no))
        return r.iloc[0]

    def test_the_lines_of_the_run(self):
        self.assertEqual((len(self.mine), self.mine["content_key"].nunique(), set(self.mine["validation_state"])),
                         (130, 64, {"valid"}))
        self.assertEqual(self.mine["kind"].value_counts().to_dict(), {"observation": 87, "abstention": 43})
        # la passe de correction remplace, au chargement, les lignes de ses trois blocs dans la passe de lecture
        per_pass = {p: (len(r), r["content_key"].nunique()) for p, r in self.mine.groupby("pass_id")}
        self.assertEqual(per_pass, {MAIN: (106, 61), FIX: (24, 3)})
        self.assertEqual({k[:12] for k in self.mine[self.mine["pass_id"] == FIX]["content_key"]},
                         {"e2f7b1954c5d", "6c7b8c2f6820", "0dfe1766e11b"})

    def test_only_the_correction_pass_is_registered(self):
        passes = config.load()["reading"]["correction_passes"]
        self.assertIn(FIX, passes)
        self.assertNotIn(MAIN, passes)

    def test_a_flow_or_an_undrawn_facility_is_not_a_recognized_liability(self):
        # point 13 : le bloc d'exposition ne se pose que sur un montant dû, engagé ou garanti à la date de la ligne
        repaid, revolver = self.line("e2f7b1954c5d", 3), self.line("6c7b8c2f6820", 9)
        self.assertEqual((repaid["event_type"], float(repaid["amount"]), repaid["category_id"], repaid["instrument_key"]),
                         ("repayment", 12_793_000_000, "debt", "avgo:senior_notes"))
        self.assertEqual((revolver["event_type"], float(revolver["amount"]), revolver["measurement_basis"],
                          revolver["instrument_key"]), ("availability", 2_000_000_000, "commitment_cap", "micron:revolver_2025"))
        for r in (repaid, revolver):
            self.assertTrue(pd.isna(r["exposure_block"]))
        obs = self.mine[self.mine["kind"] == "observation"]
        wrong = obs[(obs["exposure_block"] == "recognized_liabilities")
                    & ((obs["event_type"] == "repayment") | (obs["stage"] == "available"))]
        self.assertEqual(len(wrong), 0)
        # la matrice d'exposition ne porte donc ni l'un ni l'autre
        cited = {k.split("obs:")[1] for k in self.matrix["breakdown_key"] if "obs:" in k}
        self.assertNotIn(repaid["obs_key"], cited)
        self.assertNotIn(revolver["obs_key"], cited)
        self.assertIn(self.line("e2f7b1954c5d", 2)["obs_key"], cited)       # l'émission de 4,5 Md$ de l'exercice y reste
        self.assertIn(self.line("6c7b8c2f6820", 8)["obs_key"], cited)       # les baux en location-financement aussi

    def test_one_key_for_the_guarantee_to_the_special_purpose_entity(self):
        # point 13 : la garantie de 43 Md$ du 10-K reprend la clé posée par le 8-K du 26 octobre sur le même montage
        rvg = self.line("0dfe1766e11b", 0)
        self.assertEqual((float(rvg["amount"]), rvg["edge_type"], rvg["instrument_key"]),
                         (43_000_000_000, "residual_value_guarantee", "avgo:ai_rack_lease_backstop_2026"))
        same = self.obs[self.obs["instrument_key"] == "avgo:ai_rack_lease_backstop_2026"]
        self.assertEqual({k[:12] for k in same["content_key"]}, {"d5df56f64f5e", "0dfe1766e11b"})
        self.assertEqual(int((self.obs["instrument_key"] == "avgo:spe_ai_rack_rvg").sum()), 0)

    def test_no_link_piece_in_the_run(self):
        self.assertEqual(int(self.mine["link_category"].notna().sum()), 0)

    def test_the_backstop_fee_is_a_line_without_family_and_without_edge(self):
        # point 11 : au plus 656,25 M$ de paiements à Google en contrepartie de son soutien aux baux d'Anthropic
        fee = self.line("b02006a5b6ab", 0)
        self.assertEqual((float(fee["amount"]), fee["amount_nature"], fee["stage"], fee["instrument_key"]),
                         (656_250_000, "fee", "signed", "wulf:justified_google_backstop"))
        self.assertTrue(pd.isna(fee["family"]) and pd.isna(fee["edge_type"]))                  # forme de D-0089
        self.assertFalse(self.links["evidence_keys"].str.contains(fee["obs_key"], regex=False, na=False).any())

    def test_the_interest_sharing_is_credit_support_and_makes_no_pair(self):
        # points 8 et 12 : Anthropic prend 1,6875 % du coût d'intérêt des obligations de Raylan Finance
        e = self.links[(self.links["from_group"] == "LAB:ANTHROPIC") & (self.links["to_group"] == "WULF")
                       & (self.links["family"] == "credit_support")]
        self.assertEqual([(t, float(a), u, k) for t, a, u, k in zip(e["edge_type"], e["amount"], e["unit"], e["instrument_key"])],
                         [("credit_enhancement", 0.016875, "pure", "wulf:raylan_notes_anthropic_interest_sharing")])
        # une arête de soutien de crédit ne fait vivre aucune paire : aucune paire (Anthropic, TeraWulf)
        self.assertEqual(len(self.rc[(self.rc["subject"] == "LAB:ANTHROPIC") & (self.rc["counterparty"] == "WULF")]), 0)
        # la paire TeraWulf–Anthropic garde sa structure et sa conclusion
        r = self.rc[(self.rc["subject"] == "WULF") & (self.rc["counterparty"] == "LAB:ANTHROPIC")]
        self.assertEqual(len(r), 1)
        fl = json.loads(r.iloc[0]["flags"])
        self.assertEqual((r.iloc[0]["value_text"], fl["edge_structure"], fl["linkage_evidence"], fl["link_categories"],
                          len(fl["edges"])), ("causality_not_established", "commercial_only", "searched_none_found", [], 6))
        # le grand livre des laboratoires porte la part d'intérêt, en unité pure
        cell = self.ledger[self.ledger["breakdown_key"].str.contains("wulf:raylan_notes_anthropic_interest_sharing", regex=False)]
        self.assertEqual([(s, c, float(v), u) for s, c, v, u in zip(cell["subject"], cell["counterparty"], cell["value"], cell["unit"])],
                         [("WULF", "LAB:ANTHROPIC", 0.016875, "pure")])

    def test_the_parent_guarantee_is_eliminated(self):
        # point 12 : CoreWeave, Inc. garantit sa filiale emprunteuse, entrée au registre : arêtes intragroupe, éliminées
        g = self.links[self.links["instrument_key"] == "crwv:ddtl_4_5_limited_guarantee"]
        self.assertEqual(len(g), 3)
        self.assertEqual({(a, b, s) for a, b, s in zip(g["from_group"], g["to_group"], g["elimination_status"])},
                         {("CRWV", "CRWV", "eliminated")})

    def test_the_facility_cap_is_counted_once(self):
        # point 12 : le plafond du DDTL 4.5 est écrit par l'item 1.01 et par le contrat ; aucune arête ne le porte
        cap = self.mine[(self.mine["instrument_key"] == "crwv:ddtl_4_5") & (self.mine["amount"].astype(float) == 4_347_000_000)]
        self.assertEqual(len(cap), 2)
        edges = self.links[self.links["instrument_key"] == "crwv:ddtl_4_5"]
        self.assertEqual(len(edges), 3)
        self.assertTrue(edges["amount"].isna().all())
        cited = {k.split("obs:")[1] for k in self.matrix["breakdown_key"] if "obs:" in k}
        self.assertFalse(set(cap["obs_key"]) & cited)

    def test_micron_financing_enters_its_new_quarter(self):
        # point 14 : le trimestre clos le 3 décembre ouvre E.1 aux deux paires dont Micron finance la contrepartie
        def e1(c):
            r = self.annex[(self.annex["subject"] == "MU") & (self.annex["counterparty"] == c)
                           & (self.annex["breakdown_key"] == "E1|none|none")]
            return list(r["value_text"])
        self.assertEqual(e1("CP:netlist inc"), ["supported"])
        self.assertEqual(e1("LAB:ANTHROPIC"), ["not_supported"])

    def test_three_new_periods_without_event(self):
        ends = self.signals["period_end"].astype(str).str[:10]
        for g, end in (("AVGO", "2026-11-01"), ("MU", "2026-12-03"), ("ORCL", "2026-11-30")):
            s = self.signals[(self.signals["subject"] == g) & (ends == end)]
            self.assertEqual((len(s), set(s["value_text"])), (7, {"no_event"}), g)

    def test_pending_names_of_the_run(self):
        e = pd.read_parquet(TABLES / "entities.parquet", columns=["entity_id", "record_kind", "ref", "status"])
        ent = e[e["record_kind"] == "entity"].set_index("entity_id")["status"]
        for k in ("name:raylan data", "name:a supplier", "name:an spe", "name:spe", "name:lessee"):
            self.assertEqual(ent[k], "pending", k)
        member = e[e["record_kind"] == "membership"].set_index("entity_id")["ref"]
        self.assertEqual(member["name:raylan finance llc"], "WULF")
        self.assertEqual(member["name:coreweave financing ddtl iv-v llc"], "CRWV")
        self.assertEqual(member["name:cw financing ddtl iv-v holdco llc"], "CP:cw financing ddtl iv-v holdco llc")
        self.assertEqual(member["name:apld aex holdings llc"], "CP:apld aex holdings llc")


class LedgerDisplay(unittest.TestCase):
    """Point 15 : la nature « interest » a son libellé ; un taux du grand livre garde les décimales de sa pièce,
    quatre au plus ; une part balisée garde la sienne."""

    CELL = {"measure": "lab_ledger", "subject": "WULF", "counterparty": "LAB:ANTHROPIC", "period_start": "none",
            "period_end": "2026-12-16", "view": "as_known", "as_of": AS_OF, "term": "none", "breakdown_key": "k",
            "financing_policy": "none", "constant_perimeter": "none", "variant": "none", "status": "computed",
            "nd_reason": None, "value_text": None, "unit": "pure"}

    def shown(self, value, **over):
        return R.lab_value(R.Tokens(None, "synthesis.md"), dict(self.CELL, value=Decimal(value), **over))

    def test_interest_has_a_label(self):
        self.assertEqual(R.LAB_NAT_FR["interest"], "intérêts")

    def test_a_ledger_rate_keeps_the_decimals_of_its_exhibit(self):
        self.assertEqual(self.shown("0.016875"), "1,6875 %")
        self.assertEqual(self.shown("0.250000"), "25,0 %")           # une décimale au moins
        self.assertEqual(self.shown("0.01234567"), "1,2346 %")       # quatre au plus

    def test_a_tagged_share_keeps_one_decimal(self):
        self.assertEqual(self.shown("0.016875", measure="lab_tagged_value"), "1,7 %")
        self.assertEqual(self.shown("0.270000", measure="lab_tagged_value"), "27,0 %")

    def test_the_rendered_line(self):
        for name in ("synthesis.md", "audit/synthesis.md"):
            lines = [x for x in (ROOT / name).read_text(encoding="utf-8").splitlines()
                     if "wulf:raylan_notes_anthropic_interest_sharing" in x]
            self.assertEqual(len(lines), 1, name)
            self.assertIn("| rehaussement de crédit | intérêts | 1,6875 % | 2026-12-16 |", lines[0])


if __name__ == "__main__":
    unittest.main()
