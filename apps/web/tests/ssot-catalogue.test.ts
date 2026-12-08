import assert from "node:assert/strict";
import { test } from "node:test";
import {
  classifyCatalogueReadiness,
  queryAuthoritativeCatalogue,
  type CatalogueSearchableItem,
} from "../src/lib/inventory.ts";

test("classifies research observation vs statutory input ready vs engine accepted (no tax math)", () => {
  // Research observation: no acceptance, no statutory-ready signal.
  assert.equal(
    classifyCatalogueReadiness({ accepted: false, quarantined: false }),
    "RESEARCH_OBSERVATION",
  );
  // Quarantined/held is never inflated, even if other signals exist.
  assert.equal(
    classifyCatalogueReadiness({ accepted: true, quarantined: true, tco_ready_markets: ["AT", "DE"] }),
    "RESEARCH_OBSERVATION",
  );

  // Statutory input readiness comes from explicit upstream signals only (not engine acceptance).
  assert.equal(
    classifyCatalogueReadiness({ accepted: false, quarantined: false, tco_ready_markets: ["AT"] }),
    "STATUTORY_INPUT_READY",
  );
  assert.equal(
    classifyCatalogueReadiness({ accepted: false, quarantined: false, tcoReady: true }),
    "STATUTORY_INPUT_READY",
  );
  assert.equal(
    classifyCatalogueReadiness({ accepted: false, quarantined: false, tcoTier: "TCO_READY" }),
    "STATUTORY_INPUT_READY",
  );

  // Engine acceptance is distinct and driven by engine/adapter acceptance signal.
  assert.equal(
    classifyCatalogueReadiness({ accepted: true, quarantined: false }),
    "ENGINE_ACCEPTED",
  );
  // Engine-accepted record must not be downgraded by missing statutory-ready markets.
  assert.equal(
    classifyCatalogueReadiness({ accepted: true, quarantined: false, tco_ready_markets: [] }),
    "ENGINE_ACCEPTED",
  );
});

test("global filtering and sorting happen across full catalogue before pagination", () => {
  const items: CatalogueSearchableItem[] = [
    { variant_id: "a", make: "Tesla", model: "Model 3", accepted: true, quarantined: false, offers: [{ country: "AT", list_price_minor: 5000000 }] },
    { variant_id: "b", make: "Tesla", model: "Model Y", accepted: true, quarantined: false, offers: [{ country: "AT", list_price_minor: 4000000 }] },
    { variant_id: "c", make: "Tesla", model: "Model S", accepted: true, quarantined: false, offers: [{ country: "AT", list_price_minor: 3000000 }] },
    // Missing price must sort last, never as €0.
    { variant_id: "d", make: "Tesla", model: "Model X", accepted: true, quarantined: false, offers: [] },
    // Different make should be filtered out globally before pagination.
    { variant_id: "e", make: "BYD", model: "Atto 3", accepted: true, quarantined: false, offers: [{ country: "AT", list_price_minor: 1000000 }] },
  ];

  const page1 = queryAuthoritativeCatalogue(items, {
    make: "Tesla",
    market: "",
    readinessState: "ENGINE_ACCEPTED",
    sortBy: "price_asc",
    page: 0,
    pageSize: 2,
  });
  const page2 = queryAuthoritativeCatalogue(items, {
    make: "Tesla",
    market: "",
    readinessState: "ENGINE_ACCEPTED",
    sortBy: "price_asc",
    page: 1,
    pageSize: 2,
  });

  // Filter applied across full set: BYD removed, missing-price Tesla stays included without market filter.
  assert.equal(page1.total, 4);
  assert.deepEqual(page1.items.map((i) => i.variant_id), ["c", "b"]); // cheapest across full set
  assert.deepEqual(page2.items.map((i) => i.variant_id), ["a", "d"]); // then next page; missing price last

  // Market filter excludes items with no matching market offer before pagination.
  const atOnly = queryAuthoritativeCatalogue(items, {
    make: "Tesla",
    market: "AT",
    readinessState: "ENGINE_ACCEPTED",
    sortBy: "price_asc",
    page: 0,
    pageSize: 10,
  });
  assert.equal(atOnly.total, 3);
  assert.deepEqual(atOnly.items.map((i) => i.variant_id), ["c", "b", "a"]);
});

test("fail-closed null handling and no browser tax calculation duplication", () => {
  // Unknown readiness/filter values fail closed.
  assert.equal(classifyCatalogueReadiness({ accepted: undefined, quarantined: undefined }), "RESEARCH_OBSERVATION");
  const unknownFilter = queryAuthoritativeCatalogue(
    [{ variant_id: "x", accepted: true, quarantined: false, offers: [] }],
    { readinessState: "NOT_A_REAL_STATE" as unknown as "all" },
  );
  assert.deepEqual(unknownFilter.items, []);

  // Null/zero price must not be treated as a real cheapest price.
  const items: CatalogueSearchableItem[] = [
    { variant_id: "null-price", accepted: true, quarantined: false, offers: [] },
    { variant_id: "zero-price", accepted: true, quarantined: false, offers: [{ list_price_minor: 0 }] },
    { variant_id: "real-price", accepted: true, quarantined: false, offers: [{ list_price_minor: 2500000 }] },
  ];
  const sorted = queryAuthoritativeCatalogue(items, { sortBy: "price_asc", page: 0, pageSize: 10 });
  assert.deepEqual(sorted.items.map((i) => i.variant_id), ["real-price", "null-price", "zero-price"]);

  // SSOT projection does not compute or expose tax amounts.
  const projected = queryAuthoritativeCatalogue(items, { sortBy: "default", page: 0, pageSize: 10 });
  for (const item of projected.items) {
    const rec = item as Record<string, unknown>;
    assert.equal("nova_eur" in rec, false);
    assert.equal("motor_tax_monthly_eur" in rec, false);
    assert.equal("total_5y_eur" in rec, false);
  }
  // Metadata is present and explicit.
  assert.equal(projected.metadata.authoritative, true);
  assert.equal(projected.metadata.scope, "PUBLIC_ONLY");
});
