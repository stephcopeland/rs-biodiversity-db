// Characterization tests for the product/mission filter-matching logic in
// site/src/app.js (productRowMatchesFilters, missionMatchesFilters,
// hasMissionLevelFilter). Runs the real app.js against a small fixture
// dataset via a minimal DOM shim (dom-shim.js) -- no browser, no new
// dependency: Node's built-in test runner (`node --test`, Node >= 18).
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const { createDocument } = require("./dom-shim.js");

const APP_JS_PATH = path.join(__dirname, "..", "src", "app.js");
const APP_JS_SOURCE = fs.readFileSync(APP_JS_PATH, "utf8");

// Two missions chosen so no single filter value matches both -- this is
// what distinguishes "some mission satisfies every active filter together"
// from "the union of missions covers every filter independently" (the bug
// shape a flipped match direction would reintroduce).
const MISSION_SATELLITE_DECOMMISSIONED = {
  id: "sat-a",
  name: "Satellite A",
  platform_type: "satellite",
  status: "decommissioned",
  environment: ["land"],
};
const MISSION_DRONE_OPERATIONAL = {
  id: "sat-b",
  name: "Drone B",
  platform_type: "drone",
  status: "operational",
  environment: ["marine"],
};

function product(overrides) {
  return {
    id: "p",
    name: "Product",
    source_missions: [],
    status: "released",
    status_date: "2020-01-01",
    formats: ["GeoTIFF"],
    wildlife_proxies: [],
    resolution: { value_m: 10, tier: "meter_to_ten", plain_text: "10 m" },
    revisit: { value_days: 1, plain_text: "daily" },
    coverage: { type: "global", regions: ["global"] },
    ready_to_use: true,
    availability: "public",
    limitations: [],
    access: [],
    sources: [],
    last_verified: "2020-01-01",
    verified_by: "test",
    review_status: "agent-verified",
    ...overrides,
  };
}

const DATA = {
  missions: [MISSION_SATELLITE_DECOMMISSIONED, MISSION_DRONE_OPERATIONAL],
  products: [
    product({ id: "p-satellite", name: "Satellite product", source_missions: ["sat-a"], availability: "public" }),
    product({ id: "p-drone", name: "Drone product", source_missions: ["sat-b"], availability: "commercial" }),
    product({ id: "p-mixed", name: "Mixed product", source_missions: ["sat-a", "sat-b"], availability: "public" }),
  ],
  vocab: { wildlife_proxies: [] },
};

// Loads app.js fresh into its own VM context against `data`, waits for
// init() to finish, and returns {context, dom} so a test can set filter
// values and re-run context.render()/context.resetFilters().
async function loadApp(data) {
  const dom = createDocument();
  const context = {
    document: dom.document,
    fetch: async () => ({ ok: true, json: async () => data }),
    console,
    setTimeout,
    Number,
  };
  vm.createContext(context);
  vm.runInContext(APP_JS_SOURCE, context, { filename: "app.js" });
  // app.js calls init() once itself at load; call it again and await it so
  // the test has a deterministic point at which allMissions/allProducts and
  // the first render are guaranteed to be populated.
  await context.init();
  return { context, dom };
}

function rowCount(dom) {
  return dom.getOrCreate("__tbody").children.length;
}

test("renders one row per product with no filters active", async () => {
  const { dom } = await loadApp(DATA);
  assert.equal(rowCount(dom), 3);
  assert.equal(dom.getOrCreate("result-count").textContent, "Showing 3 of 3 products.");
});

test("availability filter checks the product directly", async () => {
  const { context, dom } = await loadApp(DATA);
  dom.getOrCreate("filter-availability").value = "commercial";
  context.render();
  assert.equal(rowCount(dom), 1); // only p-drone

  dom.getOrCreate("filter-availability").value = "public";
  context.render();
  assert.equal(rowCount(dom), 2); // p-satellite, p-mixed
});

test("platform filter matches if ANY source mission has that platform", async () => {
  const { context, dom } = await loadApp(DATA);
  dom.getOrCreate("filter-platform").value = "satellite";
  context.render();
  // p-satellite (sat-a) and p-mixed (includes sat-a) match; p-drone does not.
  assert.equal(rowCount(dom), 2);
});

test("combined mission filters require ONE mission to satisfy all of them together", async () => {
  const { context, dom } = await loadApp(DATA);
  // sat-a is satellite/decommissioned, sat-b is drone/operational -- no
  // single mission is both satellite AND operational.
  dom.getOrCreate("filter-platform").value = "satellite";
  dom.getOrCreate("filter-status").value = "operational";
  context.render();
  assert.equal(rowCount(dom), 0, "p-mixed must not match by combining sat-a's platform with sat-b's status");
});

test("reset filters restores all rows", async () => {
  const { context, dom } = await loadApp(DATA);
  dom.getOrCreate("filter-availability").value = "commercial";
  context.render();
  assert.equal(rowCount(dom), 1);

  context.resetFilters();
  assert.equal(rowCount(dom), 3);
});
