# Handover: global expansion kick-off (Claude, 2026-12-14)

**Owner request:** expand beyond AT/DE to other regions, with location-based features (USA, Canada, Philippines). Plan it, then work through issues and PRs. [OWNER_DECISION]

**Done in this session**
- Issue #387 opened: GLOBAL EXPANSION — multi-market database and location-aware calculator. [TRACE_EXECUTION]
- This docs PR: `docs/expansion/GLOBAL_EXPANSION_PLAN.md` (design + roadmap P0–P7), `docs/expansion/AGENT_AUDIT_CHECKLIST.md`, a roadmap entry, and this handover. [TRACE_EXECUTION]

**Facts the next agent needs** [STATIC_READ]
- The engine seam exists: `engine/countries/base.py` `CountryAdapter` + `country-packs/<CODE>/` + `_ADAPTERS`.
- The blocker for new markets is the gateway: `scripts/shadow_gateway.py` hard-codes `("AT", "DE")` in `view()` and `estimate()`, and the web app assumes EUR and metric units.
- The CH draft pack is PR #382 (waiting for owner decisions).

**Next step (P1):** a market registry `country-packs/markets.json`, read by the gateway, the exporter and the web app. AT/DE output must stay identical. Run the checklist in section A.

**Open owner decisions:** see section 6 of the plan.
