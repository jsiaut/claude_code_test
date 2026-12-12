"""D-0099, point 8 : le document principal d'un dépôt est le premier document de son en-tête SGML.

Depuis décembre 2026, la liste de dépôts d'EDGAR désigne la pièce des frais de dépôt, balisée en iXBRL, comme
`primaryDocument` de certains dépôts (`core_type` « XBRL » au lieu du formulaire). L'en-tête SGML fait foi.

Lancement : python3 -m unittest discover -s tests -t .
"""
import json
import pathlib
import tempfile
import unittest
from unittest import mock

import pandas as pd

from pipeline import cache, config, discovery, edgar
from pipeline import entities as E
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


class Entities(unittest.TestCase):
    """Point 13 : entités par extrait de la mise à jour. Une filiale entre par le mot « subsidiary » de son extrait ;
    un nom court suit l'entité que son extrait définit ; sans extrait, un nom reste en attente."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        names = ["APLD ComputeCo 4 LLC", "Sonar", "Samsung Semiconductor", "Samsung Semiconductor, Inc.", "Samsung Electronics",
                 "Samsung Electronics Co., Ltd.", "Samsung Bioepis", "Samsung Bioepis Co., Ltd.", "Blackstone Life Sciences",
                 "a subsidiary of Meta Platforms, Inc.", "Sonar Investment LLC"]
        _, cls.reg = E.build({"meta": {}}, cls.cfg, {n: False for n in names})

    def resolve(self, name):
        return E.resolve(self.reg, name, "2026-12-11")

    def test_entries_quote_their_block(self):
        rows = [c for k in ("confirmed_entities", "own_entities", "entity_aliases") for c in self.cfg[k]
                if c.get("decision") == "D-0099"]
        self.assertEqual(sorted(c.get("name") or c["alias"] for c in rows),
                         ["APLD ComputeCo 4 LLC", "Samsung Bioepis", "Samsung Electronics", "Samsung Semiconductor", "Sonar"])
        for c in rows:
            self.assertRegex(c["block"], r"^[0-9a-f]{64}$")
            self.assertRegex(c["accession"], r"^\d{10}-\d{2}-\d{6}$")
            if "name" in c:                                   # D-0050, point 4 : le mot de l'extrait porte le traitement
                self.assertEqual(c["treatment"], "consolidated_subsidiary")
                self.assertIn("subsidiary", c["quote"])
                self.assertIn(c["name"], c["quote"])
            else:                                             # D-0021 : l'extrait définit le nom court à côté du nom entier
                self.assertIn(f'("{c["alias"]}")', c["quote"])
                self.assertTrue(c["quote"].startswith(c["of"]))

    def test_subsidiaries_enter_their_group(self):
        self.assertEqual(self.resolve("APLD ComputeCo 4 LLC")[1:], ("APLD", "confirmed"))
        self.assertEqual(self.resolve("Sonar")[1:], ("NF:SOFTBANK", "confirmed"))
        # aucune phrase ne définit « Sonar » à côté de la dénomination de l'annexe : pas d'alias, groupe propre (D-0022)
        self.assertEqual(self.resolve("Sonar Investment LLC")[1], "CP:sonar investment llc")

    def test_short_names_follow_their_entity(self):
        for short, full, group in (("Samsung Semiconductor", "Samsung Semiconductor, Inc.", "NF:SAMSUNG"),
                                   ("Samsung Electronics", "Samsung Electronics Co., Ltd.", "NF:SAMSUNG"),
                                   ("Samsung Bioepis", "Samsung Bioepis Co., Ltd.", "CP:samsung bioepis co ltd")):
            self.assertEqual(self.resolve(short), self.resolve(full), short)
            self.assertEqual(self.resolve(short)[1], group, short)

    def test_names_without_extract_stay_pending(self):
        for name in ("Blackstone Life Sciences", "a subsidiary of Meta Platforms, Inc."):
            self.assertEqual(self.resolve(name)[1:], (None, "pending"), name)


class PairUnits(unittest.TestCase):
    """Point 15 : une unité nouvelle dont le déposant est le client d'une paire à recherche complète, et qui nomme son
    fournisseur, se prépare et se lit hors de la frontière de D-0041."""

    def test_selection(self):
        def unit(order, cik, groups):
            return {"order": order, "pass": "A", "rank": 900, "cik": cik, "kind": "note", "adsh": f"a{order}",
                    "doc": "Note", "groups": groups}

        def pair(s, c, reason=None):
            return {"measure": "relationship_conclusion", "subject": s, "counterparty": c,
                    "flags": json.dumps({"search_reason": reason})}

        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            old = [unit(1, "1", "AMZN"), unit(2, "1", "NVDA")]
            new = [unit(4, "1", "NVDA"),           # client d'une paire complète, nomme son fournisseur : retenue
                   unit(5, "1", "AMZN"),           # même client, nomme un groupe sans paire avec lui
                   unit(6, "2", "GOOGL"),          # paire à recherche déjà incomplète
                   unit(7, "3", "AMZN;MSFT"),      # client rattaché par la liste des noms d'EDGAR : retenue
                   unit(8, "1", "NVDA"),           # déjà préparée
                   unit(9, "4", "MSFT")]           # déposant sans paire
            pd.DataFrame(old + new).to_parquet(d / "u.parquet")
            pd.DataFrame(old).to_parquet(d / "u.2026-01-01.parquet")
            pd.DataFrame([{"filer": "ALPHA CORP", "cik": "1"}, {"filer": "Beta, Inc.", "cik": "2"}]).to_parquet(d / "c.parquet")
            cells = [pair("NVDA", "CP:alpha corp"), pair("GOOGL", "CP:beta inc", "not_processed"),
                     pair("AMZN", "CP:gamma llc"), pair("MSFT", "LAB:OPENAI"), pair("MSFT", "NVDA")]
            with mock.patch.object(discovery, "UNITS", d / "u.parquet"), \
                    mock.patch.object(discovery, "CANDIDATES", d / "c.parquet"), \
                    mock.patch.object(discovery, "built_units", lambda: {8: {}}), \
                    mock.patch.object(discovery, "edgar_names", lambda: {"gamma llc": {"3"}}), \
                    mock.patch.object(config, "previous_as_of", lambda: "2026-01-01"):
                self.assertEqual([u["order"] for u in discovery.pair_units(cells)], [4, 7])
                # une unité de l'exécution précédente ne se reprend pas, même non préparée
                self.assertNotIn(2, [u["order"] for u in discovery.pair_units(cells)])
            # première exécution, ou reconstruction : pas d'état précédent, aucune unité de paire
            with mock.patch.object(discovery, "UNITS", d / "u.parquet"), \
                    mock.patch.object(config, "previous_as_of", lambda: None):
                self.assertEqual(discovery.pair_units(cells), [])


ROOT = config.ROOT
TABLES = ROOT / "tables"
AS_OF = "2026-12-12"
MAIN = "2026-12-12T12:33:50Z"       # lecture des groupes et de §14 (points 7 et 12)
FIX = "2026-12-12T16:26:56Z"        # passe de correction : les deux blocs de Netlist (point 14)
PAIRS = "2026-12-12T16:48:45Z"      # unités de paires (point 16) : une lecture, pas une correction

# pièces de lien de l'as_of (préfixe de clé de contenu, ligne) -> catégorie (point 12)
PIECES = {("3f82094e7439", 3): "L3",        # Netlist → Samsung Semiconductor, Inc. : actif d'approvisionnement réglé en titres
          ("8d6b61b8be37", 0): "L3",        # Plug Power → Amazon : actif de contrat du bon de souscription
          ("937326d1abe9", 3): "L3",        # Netlist → Micron : excédent de juste valeur en réduction du revenu de licence
          ("a1dab7582058", 1): "L5",        # NVIDIA → OpenAI : garanties des baux du site de SB Energy
          ("e49c8a2d52eb", 0): "L5"}        # Samsung Semiconductor → Netlist : achat d'actions, condition du contrat


class LoadedTables(unittest.TestCase):
    """Points 12 à 17 : ce que la mise à jour a chargé, et ce que le calcul en retient."""

    @classmethod
    def setUpClass(cls):
        obs = pd.read_parquet(TABLES / "observations.parquet")
        cls.mine = obs[obs["pass_as_of"].astype(str) == AS_OF]
        m = pd.read_parquet(TABLES / "measures.parquet", columns=["measure", "subject", "counterparty", "period_end",
                                                                   "breakdown_key", "value_text", "flags"])
        cls.rc = m[m["measure"] == "relationship_conclusion"]
        cls.paths = m[m["measure"] == "documented_path"]
        cls.annex = m[m["measure"] == "annex_e_outcome"]
        cls.signals = m[m["measure"].str.startswith("sig_")]
        cls.links = pd.read_parquet(TABLES / "links.parquet", columns=["from_group", "to_group"])

    def conclusion(self, s, c):
        r = self.rc[(self.rc["subject"] == s) & (self.rc["counterparty"] == c)]
        self.assertEqual(len(r), 1, (s, c))
        return r.iloc[0]["value_text"], json.loads(r.iloc[0]["flags"])

    def test_the_lines_of_the_run(self):
        self.assertEqual((len(self.mine), self.mine["content_key"].nunique(), set(self.mine["validation_state"])),
                         (214, 114, {"valid"}))
        self.assertEqual(self.mine["kind"].value_counts().to_dict(), {"observation": 122, "abstention": 92})
        # la passe de correction remplace, au chargement, les lignes de ses deux blocs dans la passe principale
        per_pass = {p: (len(r), r["content_key"].nunique()) for p, r in self.mine.groupby("pass_id")}
        self.assertEqual(per_pass, {MAIN: (204, 110), FIX: (5, 2), PAIRS: (5, 2)})
        lists = {n: set((ROOT / "work" / "lists" / f"upd_20261212_{n}.txt").read_text().split())
                 for n in ("groups", "s14", "pairs")}
        self.assertEqual({n: len(k) for n, k in lists.items()}, {"groups": 24, "s14": 88, "pairs": 2})
        self.assertEqual(set(self.mine["content_key"]), lists["groups"] | lists["s14"] | lists["pairs"])
        self.assertEqual(set(self.mine[self.mine["pass_id"] == PAIRS]["content_key"]), lists["pairs"])

    def test_only_the_correction_pass_is_registered(self):
        passes = config.load()["reading"]["correction_passes"]
        self.assertIn(FIX, passes)
        self.assertNotIn(MAIN, passes)
        self.assertNotIn(PAIRS, passes)

    def test_a_deferred_amount_is_not_recognized_revenue(self):
        # point 14 : la redevance initiale versée est une avance ; l'encaissement du trimestre, qui la mêle à la première
        # redevance trimestrielle, un paiement dont le bloc ne dit pas la comptabilisation
        rows = self.mine[(self.mine["pass_id"] == FIX) & (self.mine["kind"] == "observation")]
        got = {(r.content_key[:12], r.line_no): (r.edge_type, r.amount_nature, r.stage, float(r.amount)) for r in rows.itertuples()}
        self.assertEqual(got, {("c40ae7dacd7a", 0): ("purchase_commitment", "commitment_unexecuted", "signed", 898_200_000),
                               ("c40ae7dacd7a", 1): ("prepayment", "prepayment", "drawn_or_paid", 200_000_000),
                               ("822b1f8bfe6e", 0): ("purchase", "purchase_unspecified", "drawn_or_paid", 227_500_000),
                               ("822b1f8bfe6e", 1): ("prepayment", "prepayment", "recognized", 227_500_000)})
        self.assertEqual(set(rows["instrument_key"]), {"netlist:samsung_patent_cross_license_2026"})
        netlist = self.mine[self.mine["group_id"] == "CP:netlist inc"]
        deferred = netlist[(netlist["edge_type"] == "revenue_recognized") & (netlist["stage"] == "drawn_or_paid")]
        self.assertEqual(len(deferred), 0)

    def test_five_link_pieces(self):
        cat = self.mine[self.mine["link_category"].notna()]
        self.assertEqual({(k[:12], n): c for k, n, c in zip(cat["content_key"], cat["line_no"], cat["link_category"])}, PIECES)
        self.assertEqual(set(cat["pass_id"]), {MAIN})
        # point 13 : ce que le calcul en retient. Deux pièces sont citées par une conclusion de paire ; les trois autres
        # lient un déposant hors groupes à une contrepartie sans paire avec lui
        cited = {k for fl in self.rc["flags"] for k in json.loads(fl).get("link_pieces") or []}
        self.assertEqual(sorted(k[:12] for k in cited & set(cat["obs_key"])), ["937326d1abe9", "a1dab7582058"])

    def test_micron_netlist_is_a_new_pair_and_a_new_documented_path(self):
        v, fl = self.conclusion("MU", "CP:netlist inc")
        self.assertEqual((v, fl["edge_structure"], fl["linkage_evidence"], fl["link_categories"], fl["search_reason"]),
                         ("causality_not_established", "financing_only", "documented_link", ["L3"], "search_incomplete"))
        self.assertEqual([k[:12] for k in fl["link_pieces"]], ["937326d1abe9"])
        p = self.paths[self.paths["breakdown_key"] == "MU>CP:netlist inc"]
        self.assertEqual(list(p["value_text"]), ["documented_dependency"])
        v, fl = self.conclusion("SPCX", "CP:globalstar inc")              # lancements sans montant : aucune pièce de lien
        self.assertEqual((v, fl["edge_structure"], fl["link_categories"], fl["search_reason"]),
                         ("causality_not_established", "commercial_only", [], "not_processed"))

    def test_nvidia_openai_keeps_its_conclusion_with_one_more_piece(self):
        v, fl = self.conclusion("NVDA", "LAB:OPENAI")
        self.assertEqual((v, fl["link_categories"]), ("documented_dependency", ["L5"]))
        self.assertEqual(sorted(k[:12] for k in fl["link_pieces"]), ["a1dab7582058", "e288cabcd711"])

    def test_the_pair_units_restore_the_complete_search(self):
        # points 15 et 16 : une note nouvelle du client qui nomme le fournisseur se lit, et la recherche reste complète
        rows = self.mine[self.mine["pass_id"] == PAIRS]
        tempus = rows[rows["content_key"].str.startswith("0986fcaed5a3")]
        self.assertEqual(sorted(float(a) for a in tempus["amount"]), [3_300_000, 3_700_000, 10_100_000, 10_800_000])
        self.assertEqual((set(tempus["amount_nature"]), set(tempus["stage"]), set(tempus["event_type"]), set(tempus["instrument_key"])),
                         ({"interest"}, {"recognized"}, {"payment"}, {"tempus:google_convertible_note"}))
        self.assertTrue(tempus["family"].isna().all() and tempus["edge_type"].isna().all())     # forme de D-0089
        coherent = rows[rows["content_key"].str.startswith("76f3b504a69e")]
        self.assertEqual(list(coherent["abstention_reason"]), ["duplicate_of_other_block"])
        for s, c, expected in (("NVDA", "CP:coherent corp", "causality_not_established"),
                               ("GOOGL", "CP:tempus ai inc", "documented_dependency")):
            v, fl = self.conclusion(s, c)
            self.assertEqual((v, fl["search_reason"]), (expected, None), (s, c))
        e1 = self.annex[(self.annex["subject"] == "NVDA") & (self.annex["counterparty"] == "CP:coherent corp")
                        & (self.annex["breakdown_key"] == "E1|none|none")]
        self.assertEqual(list(e1["value_text"]), ["not_supported"])

    def test_nvidia_reports_a_material_weakness(self):
        # point 7 : Item 4 du 10-Q du trimestre clos le 25 octobre 2026. Dell, au même as_of, n'a aucun signal.
        ends = self.signals["period_end"].astype(str).str[:10]
        nvda = self.signals[(self.signals["subject"] == "NVDA") & (ends == "2026-10-25")]
        self.assertEqual(len(nvda), 7)
        self.assertEqual(list(nvda[nvda["value_text"] == "event"]["measure"]), ["sig_material_weakness"])
        fl = json.loads(nvda[nvda["value_text"] == "event"].iloc[0]["flags"])
        self.assertEqual([(k[:12], k[65:]) for k in fl["observations"]], [("9dd2cb5ac844", MAIN + "/0")])
        dell = self.signals[(self.signals["subject"] == "DELL") & (ends == "2026-10-30")]
        self.assertEqual((len(dell), set(dell["value_text"])), (7, {"no_event"}))

    def test_a_pending_financier_makes_no_edge(self):
        # point 13 : Blackstone Life Sciences reste en attente ; son financement ne fait pas d'arête de BX vers Teva
        teva = self.links[self.links["from_group"].str.contains("teva", na=False) | self.links["to_group"].str.contains("teva", na=False)]
        self.assertEqual({(a, b) for a, b in zip(teva["from_group"], teva["to_group"])},
                         {("CP:teva pharmaceutical industries ltd", "CP:samsung bioepis co ltd")})
        e = pd.read_parquet(TABLES / "entities.parquet", columns=["entity_id", "record_kind", "status"])
        bls = e[(e["entity_id"] == "name:blackstone life sciences") & (e["record_kind"] == "entity")]
        self.assertEqual(list(bls["status"]), ["pending"])


if __name__ == "__main__":
    unittest.main()
