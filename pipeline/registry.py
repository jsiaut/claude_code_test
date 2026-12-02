"""Registre unique des énumérations et des mesures (§0, §7.5).

Chaque énumération nommée dans la spec est une contrainte de colonne du schéma
(schema.sql, types ENUM de DuckDB) : une valeur absente d'ici n'existe pas.
schema.sql est engendré depuis ce module (python -m pipeline.schema_gen).
"""

NONE = "none"  # composante sans objet d'une clé primaire (§7)

ENUMS = {
    # §2.2 attributs de preuve
    "filing_status": ["filed", "furnished", "submitted_draft", "correspondence", "unclassified"],
    "assurance_level": ["audited", "reviewed", "unaudited", "not_applicable"],
    "tier": ["A", "B", "C", "D", "E", "F"],
    "stage": ["intent_non_binding", "signed", "available", "drawn_or_paid", "delivered",
              "recognized", "settled", "terminated", NONE],
    "doc_class": ["financial_statements", "notes", "contract", "narrative", "marketing",
                  "pointer", "governance", "non_edgar", "inventory", NONE],
    "resource_kind": ["api_tickers", "api_submissions", "api_companyfacts", "filing_index",
                      "sgml_header", "xbrl_zip", "instance", "linkbase", "schema", "metalinks",
                      "filing_summary", "primary_document", "exhibit", "taxonomy_package",
                      "dataset_archive", "web_page"],
    "parse_state": ["parsed", "parse_failed", "not_parsed"],
    # §2.4 contrepartie
    "counterparty_evidence": ["named", "derivable", "anonymous", NONE],
    "derivation_method": ["contract_parties", "dimension_member_label", "exact_amount_match",
                          "explicit_cross_reference", NONE],
    # §3.1 graphe
    "family": ["financing", "credit_support", "commercial", "customer_consideration", NONE],
    "edge_type": ["equity_primary", "convertible_or_safe", "loan_or_facility", "vendor_credit",
                  "noncash_investment", "lease_financing", "guarantee", "backstop",
                  "residual_value_guarantee", "credit_enhancement", "revenue_recognized",
                  "purchase", "purchase_commitment", "capacity_lease", "prepayment",
                  "equity_or_warrants_to_customer", "credits_to_customer",
                  "cash_incentive_to_customer", NONE],
    "edge_evidence": ["amount", "relation", NONE],
    "link_kind": ["edge", "relation_between_amounts", "sales_channel_chain"],
    "relation_type": ["same_measure", "component_of", "covers", "overlaps", "replaces",
                      "eliminated_with", "transfers_to", NONE],
    "relation_resolution": ["unresolved", "resolved_rule", "resolved_document",
                            "resolved_executor", NONE],
    # §3.2 statut financé
    "financed_status": ["active", "lapsed", "never", "unknown"],
    "financing_policy": ["exposure_outstanding", "ever_financed", NONE],
    # §3.4 conclusion par paire
    "edge_structure": ["financing_only", "commercial_only", "commercial_and_financing",
                       "reciprocal_commercial", NONE],
    "linkage_evidence": ["documented_link", "searched_none_found", "search_incomplete"],
    "link_category": ["L1", "L2", "L3", "L4", "L5", NONE],
    "relationship_conclusion": ["documented_dependency", "commercial_with_financing",
                                "reciprocal_commercial_only", "causality_not_established"],
    # §3.5 nature des montants
    "amount_nature": ["revenue_recognized_gross", "revenue_recognized_net", "purchase_expensed",
                      "purchase_capitalized", "purchase_unspecified", "prepayment",
                      "commitment_unexecuted", "distributor_sale", "management_estimate",
                      "financing_cash", "financing_noncash", "investment_carrying_amount",
                      "fair_value", "guarantee_amount", "lease_payment", "fee", "interest",
                      "consideration_payable_to_customer", "noncash_consideration_received",
                      "capacity_commitment", "other", NONE],
    "amount_origin": ["tagged_reference", "narrative_only", NONE],
    "amount_qualifier": ["exact", "approximately", "at_least", "more_than", "up_to", "at_most",
                         "range", NONE],
    # §7.4 événements
    "event_type": ["commitment", "signing", "availability", "drawdown", "funding",
                   "secondary_purchase", "delivery", "recognition", "repayment", "conversion",
                   "amendment", "expiry", "guarantee_call", "payment", "purchase",
                   "commencement", "impairment", "observable_price_adjustment",
                   "measurement_change", "disposal", "termination", "default", "acceleration",
                   "noncash_contribution", "warrant_vesting", NONE],
    # §5 exposition
    "exposure_block": ["recognized_liabilities", "contractual_outflows", "contingent_obligations",
                       "exposed_assets", NONE],
    "category_id": ["debt", "lease_liability", "financing_obligation", "supplier_finance_program",
                    "earnout", "derivative_credit_support", "debt_maturity",
                    "lease_operating_maturity", "lease_finance_maturity", "lease_not_commenced",
                    "purchase_obligation", "purchase_obligation_supplier_financing",
                    "take_or_pay", "uncalled_commitment", "jv_funding_commitment",
                    "construction_commitment", "power_purchase_agreement", "guarantee",
                    "vie_unconsolidated", "standby_lc", "capacity_backstop",
                    "receivables_transferred", "indemnification", "loss_contingency",
                    "equity_investment", "loan_receivable", "other", NONE],
    "measurement_basis": ["carrying_amount", "principal", "undiscounted", "discounted",
                          "fair_value", "cost", "commitment_cap", "maximum_exposure", "notional",
                          "initial_cap", "outstanding_balance", "equity_method", NONE],
    "seniority": ["senior_secured", "senior_unsecured", "subordinated", "unknown", NONE],
    "recourse": ["full_recourse", "limited_recourse", "non_recourse", "unknown", NONE],
    "elimination_status": ["eliminated", "not_eliminated", "not_applicable", "unknown"],
    "component_kind": ["principal", "interest", "lease_payment", "purchase", "minimum_purchase",
                       "capacity_fee", "termination_payment", "guarantee_cap",
                       "residual_value_guarantee", "support_commitment_contractual",
                       "support_noncontractual", "interest_held", "other", NONE],
    "conditionality": ["firm", "conditional", "optional", NONE],
    "trigger_occurred": ["yes", "no", "unknown", NONE],
    "disclosure_regime": ["tabular", "notes", "narrative", "absent", "unknown"],
    # §6.3 / §7.3
    "recast_cause": ["error_correction_restatement", "error_correction_revision",
                     "accounting_change", "common_control_combination",
                     "discontinued_operations", "segment_change",
                     "presentation_reclassification", "unknown", NONE],
    "standard_application": ["prospective", "retrospective", "modified_retrospective",
                             "full_retrospective", "not_adopted", "unknown"],
    "view": ["as_known", "revised", NONE],
    "period_type": ["instant", "duration"],
    "framework": ["us_gaap", "ifrs", "dei", "srt", "extension", "other"],
    # §7.5 mesures
    "measure_status": ["computed", "bounded", "partial", "not_determinable", "not_applicable",
                       "blocked_overlap"],
    "coverage_state": ["observed", "explicit_zero", "not_disclosed", "not_applicable", "redacted",
                       "not_collected", "not_processed", "parse_failed", "conflicting",
                       "policy_excluded", "unknown"],
    "bound_basis": ["rounding", "asc280_major_customer_completeness", "publication_rule",
                    "untagged_counted_as_absent", "published_contract_value", NONE],
    "period_kind": ["quarter", "fiscal_year", "ytd", "ttm", "instant", "event", "window", NONE],
    "nd_reason": ["not_processed", "search_incomplete", "non_filer", "redacted", "anonymous",
                  "channel_indirect", "parse_failed", "denominator_nonpositive",
                  "denominator_below_threshold", "recast_boundary", "history_left_censored",
                  "term_missing", "not_disclosed", "not_collected", "concept_unresolved",
                  "conflicting", "mixed_currency", "end_offset_exceeded", "no_effect_published",
                  "precondition_not_met", "date_missing", "interval_straddles_threshold",
                  "prior_period_missing", "not_tagged", "no_named_counterparty",
                  "no_financed_pair", "unequal_period_length", "annual_only",
                  "pending_entity", "blocked_overlap", "out_of_first_pass", "mixed_framework",
                  "mixed_perspective", NONE],
    # §8.3 contrôles
    "control_status": ["ok", "mismatch", "not_testable", "tautological"],
    "tolerance_basis": ["declared", "inferred", NONE],
    # §10.2 entités
    "entity_record": ["entity", "membership", "alias"],
    "consolidation_treatment": ["parent", "consolidated_subsidiary", "vie_consolidated",
                                "vie_unconsolidated", "equity_method", "investment_only",
                                "undetermined", NONE],
    "combination_method": ["acquisition", "common_control", "succession", "reorganization",
                           "reverse_recapitalization", NONE],
    "entity_status": ["confirmed", "pending"],
    "resolution_rule": ["same_cik", "ex21", "name_jurisdiction_two_documents", "formerly_known_as",
                        "notes_consolidated", "succession_document", "executor_decision",
                        "config_seed", NONE],
    "group_kind": ["config_group", "lab", "non_filer", "counterparty_group", "joint_venture", NONE],
    "source_perspective": ["reporting_entity", "counterparty", NONE],
    "reporting_scope": ["as_reported", "pro_forma", "as_if_combined", "legacy_only",
                        "legal_entity", "parent_only", NONE],
    # §7.4 observations
    "obs_kind": ["observation", "abstention"],
    "abstention_reason": ["no_relevant_content", "boilerplate_no_event", "financial_parties_only",
                          "no_named_counterparty", "no_amount", "illegible", "out_of_scope_content",
                          "duplicate_of_other_block", "cannot_describe_in_schema", NONE],
    "block_kind": ["related_party_note", "item_404", "item_9a", "item_4_10q", "going_concern",
                   "item_8k_101", "item_8k_102", "item_8k_303", "item_8k_801",
                   "exhibit_header", "exhibit_body", "spacex_annual_note",
                   # bloc `text` de §14
                   "investment_note", "debt_note", "lease_note", "commitments_note", "concentration_text",
                   "item_8k_201", "item_8k_203", "item_8k_302", "lever_note", "revenue_note",
                   # bloc `discovery` de §14 : notes et pièces EX-10 des déposants qui nomment un groupe
                   "discovery_note", "discovery_exhibit_header", "discovery_exhibit_body",
                   # document d'enregistrement de la tête d'un non-déposant (D-0054, point 13)
                   "discovery_item_404", "discovery_entity_list",
                   # sections du prospectus d'un laboratoire qui dépose son document d'enregistrement (D-0077, point 4)
                   "discovery_prospectus_section",
                   # bloc montages : paragraphes autour des termes d'un montage (D-0046)
                   "montage_text",
                   # paragraphes des 6-K des groupes émetteurs privés étrangers (D-0048)
                   "foreign_6k_text",
                   # dépôts propres des entités de SoftBank (D-0058, point 4) : 13D et 13G, leurs pièces EX-99,
                   # formulaires 3 et 4, lignes des tables d'information 13F
                   "ownership_schedule", "ownership_exhibit_header", "ownership_form", "holdings_13f"],
    "signal": ["material_weakness", "going_concern", "covenant_amendment", "covenant_waiver",
               "covenant_breach", "capacity_contract_termination", "auditor_change",
               "nonreliance", "pledged_assets", "contract_termination_other",
               # D-0067, volet 9 : événements propres aux laboratoires, tels qu'écrits
               "commitment_reduction", "exclusivity_end", "guarantee_call", "site_delay", "mark_down", NONE],
    # D-0067, volet 8 : clauses des contrats et capacités, telles qu'écrites (jamais converties ni additionnées)
    "clause_kind": ["vesting_tranche", "term", "maturity", "termination_right", "exclusivity",
                    "minimum_commitment", "delivery_schedule", NONE],
    "capacity_unit": ["MW", "GW", NONE],
    "capacity_kind": ["compute", "hosting", "power", "unspecified", NONE],
    # D-0068, volet 3 : ligne de carnet, telle qu'écrite par le vendeur (descriptive)
    "backlog_basis": ["rpo", "lease", "unspecified", NONE],
    "backlog_statement": ["remaining", "contract_value", "total_contract_value", "change", "excluded",
                          "included_no_amount", NONE],
    # D-0076 : ligne de composante des en-cours et des actifs pas encore en service, telle qu'écrite (descriptive)
    "asset_component": ["it_equipment", "mining_equipment", "manufacturing_equipment", "facilities", "software", "land",
                        "unspecified", NONE],
    "asset_state": ["not_in_service", "under_construction", "at_suppliers", "in_transit", "prepaid", "unspecified", NONE],
    "component_of": ["construction_in_progress", "ppe_class", "property_and_equipment", "other_assets", "unspecified",
                     NONE],
    "component_statement": ["amount", "primarily", "includes", NONE],
    "validation_state": ["valid", "rejected_schema", "rejected_semantic"],
    "price_setting_participation": ["yes", "no", "unknown", NONE],
    # §2.6, §7.6, §11 exclusions
    "exclusion_reason": ["announcement_only", "not_public", "validation_failed",
                         "invalid_aggregate", "financial_parties_only", "not_processed",
                         "not_collected", "parse_failed", "history_left_censored",
                         "unclassified_quarantine", "out_of_scope", "policy_excluded",
                         "conflicting", "pending_entity", "submitted_draft",
                         "superseded_by_tagged", "egress_blocked"],
    "item_kind": ["filing", "document", "block", "observation_line", "fact", "aggregate",
                  "entity", "measure_cell", "query", "period", "group"],
    # §14 chemins (bloc paths) : arêtes d'un cycle actives ensemble ou à moins de quatre trimestres
    "temporal": ["yes", "no", "unknown"],
    # Annexe E
    "annex_e_outcome": ["supported", "not_supported", "refuted", "indeterminate", "compatible",
                        "incompatible", "descriptive"],
}

# Mesures : id -> (rang, termes autorisés, genre de période, section)
# Les termes sont ceux que la définition nomme (§7.5) ; "none" = mesure sans terme.
MEASURES = {
    # §3 circularité
    "financed_status": (1, [NONE], "quarter", "3.2"),
    "documented_revenue_dependency": (1, [NONE], "window", "3.3"),
    "investor_customer_revenue_share": (1, [NONE], "window", "3.3"),
    "noncash_revenue_from_investees": (1, [NONE], "fiscal_year", "3.3"),
    "consideration_to_customer": (1, [NONE], "fiscal_year", "3.3"),
    "documented_backlog_dependency": (1, ["total", "beyond_12m"], "instant", "3.3"),
    "relationship_conclusion": (1, [NONE], "window", "3.4"),
    "named_edge_coverage": (1, ["named", "anonymous", "residual"], "fiscal_year", "3.6"),
    "documented_pair_coverage": (1, ["numerator", "denominator", "combinations"], "window", "3.6"),
    "customer_concentration_anonymous": (1, [NONE], "fiscal_year", "3.6"),
    "supplier_concentration": (2, [NONE], "fiscal_year", "3.6"),
    "visible_pairs_count": (1, [NONE], "window", "3.6"),
    # §4 santé financière
    "revenue_growth": (1, ["yoy", "ttm"], "quarter", "4.2"),
    "gross_margin": (2, [NONE], "quarter", "4.2"),
    "operating_margin": (2, [NONE], "quarter", "4.2"),
    "segment_revenue": (2, [NONE], "quarter", "4.2"),
    "segment_profit": (2, [NONE], "quarter", "4.2"),
    "segment_significant_expenses": (2, [NONE], "quarter", "4.2"),
    "capex_to_revenue": (2, [NONE], "quarter", "4.2"),
    "working_capital": (2, ["receivables", "inventories", "payables", "contract_liabilities",
                            "net", "change"], "instant", "4.2"),
    "liq_cash_to_12m_outflows": (2, ["with", "without"], "instant", "4.3"),
    "liq_undrawn_committed_facilities": (2, [NONE], "instant", "4.3"),
    "liq_principal_due_to_cash": (1, ["horizon_12m", "horizon_24m"], "instant", "4.3"),
    "lev_debt_and_leases_to_operating_income_plus_da": (1, ["debt", "leases"], "ttm", "4.3"),
    "cov_interest_coverage": (2, ["with", "without"], "ttm", "4.3"),
    "cov_pik_interest": (2, [NONE], "quarter", "4.3"),
    "fcf_basic": (1, [NONE], "quarter", "4.4"),
    "fcf_after_finance_leases": (1, [NONE], "quarter", "4.4"),
    "fcf_after_counterparty_financing": (1, [NONE], "quarter", "4.4"),
    "fcf_after_sbc": (2, [NONE], "quarter", "4.4"),
    "sig_going_concern": (1, [NONE], "event", "4.5"),
    "sig_material_weakness": (1, [NONE], "event", "4.5"),
    "sig_auditor_change_or_nonreliance": (1, [NONE], "event", "4.5"),
    "sig_late_filing": (1, [NONE], "event", "4.5"),
    "sig_distress_8k_items": (1, [NONE], "event", "4.5"),
    "sig_covenant_events": (1, [NONE], "event", "4.5"),
    "sig_pledged_assets": (2, [NONE], "event", "4.5"),
    "eq_equity_and_accumulated_deficit": (2, ["equity", "accumulated_deficit"], "instant", "4.6"),
    "eq_diluted_share_count_change": (2, [NONE], "quarter", "4.6"),
    "counterparty_exposure": (1, [NONE], "instant", "4.6"),
    # §5 exposition
    "exposure_matrix": (1, [NONE], "instant", "5.4"),
    "lease_not_commenced_bridge": (1, ["opening", "additions", "commenced", "closing"],
                                   "fiscal_year", "5.2"),
    "capex_cash": (1, [NONE], "quarter", "5.5"),
    "capex_accrual": (2, [NONE], "quarter", "5.5"),
    "finance_lease_additions": (1, [NONE], "quarter", "5.5"),
    "vendor_financed_additions": (1, [NONE], "quarter", "5.5"),
    "stock_paid_additions": (1, [NONE], "quarter", "5.5"),
    "operating_lease_rou_additions": (2, [NONE], "quarter", "5.5"),
    "contract_coverage": (1, [NONE], "window", "2.5"),
    # §6 qualité du résultat
    "earnings_bridge_pretax": (1, ["investment_gain_loss", "dilution_gain", "equity_method_income",
                                   "investment_impairment", "estimate_change_effect",
                                   "capitalized_interest", "bridge_total"], "fiscal_year", "6.2"),
    "earnings_bridge_share": (2, [NONE], "fiscal_year", "6.2"),
    "depreciation_life_published": (1, ["lower", "upper", "point"], "fiscal_year", "6.2"),
    "depreciation_life_change_effect": (2, [NONE], "fiscal_year", "6.2"),
    "implied_useful_life": (2, [NONE], "fiscal_year", "6.2"),
    "cip_share": (2, [NONE], "instant", "6.2"),
    # D-0075 : variation des en-cours ÷ capex décaissé ; intérêts capitalisés ÷ en-cours moyen (trimestre, non annualisé)
    "cip_change_to_capex": (2, [NONE], "quarter", "6.2"),
    "capitalized_interest_to_cip": (2, [NONE], "quarter", "6.2"),
    "cfo_net_income_gap": (2, [NONE], "quarter", "6.2"),
    "sbc_to_cfo": (2, [NONE], "quarter", "6.2"),
    "receivables_collection_period": (1, [NONE], "quarter", "6.2"),
    "customer_advances": (2, [NONE], "instant", "6.2"),
    "capitalized_interest": (2, [NONE], "quarter", "6.2"),
    "rpo_total": (1, [NONE], "instant", "6.2"),
    "rpo_beyond_12m": (2, [NONE], "instant", "6.2"),
    "capex_to_cfo": (1, ["with", "without"], "quarter", "6.2"),
    "lever_restatement": (2, ["published", "restated", "difference"], "fiscal_year", "6.4"),
    # §14 côté prêteur (bloc lender) : trois signaux lus ensemble
    "bdc_fv_to_cost": (2, [NONE], "instant", "14"),
    "bdc_pik_share": (2, [NONE], "instant", "14"),
    "bdc_non_accrual_share": (2, [NONE], "instant", "14"),
    # §14 portefeuille entier des BDC (bloc lender_portfolio, D-0045), par véhicule et date de bilan
    "bdc_portfolio_fv_to_cost": (2, [NONE], "instant", "14"),
    "bdc_portfolio_pik_share": (2, [NONE], "instant", "14"),
    "bdc_portfolio_non_accrual_share": (2, [NONE], "instant", "14"),
    "bdc_portfolio_unfunded_ratio": (2, [NONE], "instant", "14"),
    "bdc_portfolio_software_share": (2, [NONE], "instant", "14"),
    # §14 passif des BDC (bloc lender_liabilities, D-0047) : par véhicule et date de bilan, puis par offre de rachat
    "bdc_liab_asset_coverage": (2, [NONE], "instant", "14"),
    "bdc_liab_debt_to_net_assets": (2, [NONE], "instant", "14"),
    "bdc_liab_liabilities_to_net_assets": (2, [NONE], "instant", "14"),
    "bdc_tender_acceptance_ratio": (2, [NONE], "event", "14"),
    "bdc_tender_demand_ratio": (2, [NONE], "event", "14"),
    # §14 chemins (bloc paths) : cycles orientés de longueur 2 ou 3 entre groupes
    "documented_path": (2, [NONE], "window", "14"),
    # §14 Form D (bloc form_d) : montant vendu par offre, sur le dernier dépôt connu
    "form_d_offering_amount": (2, [NONE], "instant", "14"),
    # D-0058, volet F : valorisation des obligations de SoftBank déclarée par des fonds (Form N-PORT Data Sets)
    "nport_price_to_par": (2, [NONE], "instant", "14"),
    # D-0065 : marques de tiers des non-cotés du modèle (Form N-PORT Data Sets) : valeur par action, valeur détenue
    "nport_equity_mark": (2, [NONE], "instant", "14"),
    "nport_equity_held": (2, [NONE], "instant", "14"),
    # D-0066 : prêts et titres de dette des nœuds évalués par les fonds (valeur ÷ nominal, par catégorie et monnaie)
    "nport_credit_mark": (2, [NONE], "instant", "14"),
    # D-0071, volet A : déclarations de détention (13F ; 13D et 13G), descriptives, à la perspective du déclarant
    "ownership_position": (2, [NONE], "instant", "14"),
    "ownership_stake": (2, [NONE], "event", "14"),
    # D-0086, volet A : positions déclarées au 13F qu'aucune arête ne documente (descriptives, perspective du déclarant)
    "ownership_undocumented": (2, [NONE], "instant", "14"),
    # D-0086, volet B : type de chaque relation d'investissement selon le Bulletin BRI n° 137 (descriptive)
    "investment_relationship_type": (2, [NONE], "window", "14"),
    # D-0060 : OpenAI et Anthropic vus par les déposants (bloc labs) : faits balisés, grand livre par laboratoire
    "lab_tagged_value": (2, [NONE], "window", "14"),
    "lab_ledger": (2, [NONE], "window", "14"),
    # D-0067 : clauses des contrats, capacités et événements propres aux laboratoires (hors annexe F)
    "lab_contract_clause": (2, [NONE], "event", "14"),
    "lab_capacity": (2, [NONE], "event", "14"),
    "lab_event": (2, [NONE], "quarter", "14"),
    # D-0068, volet 3 : loyers à recevoir d'un bailleur, part du carnet contracté attribuée à un client nommé
    "lessor_lease_receipts": (2, [NONE], "instant", "14"),
    "contracted_backlog_share": (2, ["rpo", "lease"], "instant", "14"),
    # D-0076 : composition des en-cours telle qu'écrite (descriptive, jamais divisée ni additionnée)
    "ppe_component_disclosed": (2, ["component", "cip_tagged"], "instant", "6.2"),
    # annexes
    "annex_e_outcome": (1, [NONE], "fiscal_year", "E"),
    "fragility_event": (1, [NONE], "quarter", "F"),
}


def measure_term_pairs():
    out = []
    for m, (_, terms, _, _) in MEASURES.items():
        for t in terms:
            out.append(f"{m}:{t}")
    return out
