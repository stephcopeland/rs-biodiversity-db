// Plain ES6, no framework, no build step. Loaded directly via <script src="app.js">.
//
// Fetches data.json (written by scripts/build_site.py) and renders a
// filterable table of missions, each joined with its linked products.

// Fixed JSON-Schema enums (schema/mission.schema.json / schema/product.schema.json).
// These values are hardcoded here because they are fixed by the schema, unlike
// wildlife_proxies/measurement_categories/sensor_types which live in vocab.yaml
// and are expected to grow.
const PLATFORM_TYPES = [
  { key: "satellite", label: "Satellite" },
  { key: "constellation", label: "Constellation" },
  { key: "airborne", label: "Airborne" },
  { key: "drone", label: "Drone" },
];

const STATUSES = [
  { key: "planned", label: "Planned" },
  { key: "operational", label: "Operational" },
  { key: "degraded", label: "Degraded" },
  { key: "decommissioned", label: "Decommissioned" },
];

const ENVIRONMENTS = [
  { key: "land", label: "Land" },
  { key: "freshwater", label: "Freshwater" },
  { key: "marine", label: "Marine" },
];

const COST_TIERS = [
  { key: "free_open", label: "Free, open" },
  { key: "free_registration", label: "Free, registration required" },
  { key: "research_access", label: "Research access" },
  { key: "commercial", label: "Commercial" },
];

const RESOLUTION_TIERS = [
  { key: "sub_meter", label: "Sub-meter" },
  { key: "meter_to_ten", label: "1-10 meters" },
  { key: "ten_to_hundred", label: "10-100 meters" },
  { key: "hundred_to_km", label: "100 meters - 1 km" },
  { key: "over_km", label: "Over 1 km" },
];

// Module-level state populated once on load, then re-used by every render.
let allMissions = [];
let allProducts = [];
let vocab = {};

function populateSelect(selectEl, options) {
  for (const opt of options) {
    const optionEl = document.createElement("option");
    optionEl.value = opt.key;
    optionEl.textContent = opt.label;
    selectEl.appendChild(optionEl);
  }
}

function populateFilters(data) {
  vocab = data.vocab || {};

  const proxySelect = document.getElementById("filter-proxy");
  const proxyOptions = (vocab.wildlife_proxies || []).map((p) => ({
    key: p.key,
    label: p.label,
  }));
  populateSelect(proxySelect, proxyOptions);

  populateSelect(document.getElementById("filter-platform"), PLATFORM_TYPES);
  populateSelect(document.getElementById("filter-status"), STATUSES);
  populateSelect(document.getElementById("filter-environment"), ENVIRONMENTS);
  populateSelect(document.getElementById("filter-cost"), COST_TIERS);
  populateSelect(document.getElementById("filter-resolution"), RESOLUTION_TIERS);
}

// Products linked to a mission: a product lists the mission in its
// source_missions array. (The mission's own `products` array is kept in
// sync with this by the data entries, but joining off source_missions is
// the more robust direction since it's the field that's required.)
function productsForMission(mission) {
  return allProducts.filter(
    (p) => Array.isArray(p.source_missions) && p.source_missions.includes(mission.id)
  );
}

function proxyLabel(key) {
  const entry = (vocab.wildlife_proxies || []).find((p) => p.key === key);
  return entry ? entry.label : key;
}

function currentFilters() {
  return {
    proxy: document.getElementById("filter-proxy").value,
    platform: document.getElementById("filter-platform").value,
    status: document.getElementById("filter-status").value,
    environment: document.getElementById("filter-environment").value,
    cost: document.getElementById("filter-cost").value,
    resolution: document.getElementById("filter-resolution").value,
  };
}

function missionMatchesFilters(mission, products, filters) {
  if (filters.proxy && !(mission.wildlife_proxies || []).includes(filters.proxy)) {
    return false;
  }
  if (filters.platform && mission.platform_type !== filters.platform) {
    return false;
  }
  if (filters.status && mission.status !== filters.status) {
    return false;
  }
  if (filters.environment && !(mission.environment || []).includes(filters.environment)) {
    return false;
  }
  if (filters.cost && mission.cost_tier !== filters.cost) {
    return false;
  }
  if (filters.resolution) {
    const hasMatchingProduct = products.some(
      (p) => p.resolution && p.resolution.tier === filters.resolution
    );
    if (!hasMatchingProduct) {
      return false;
    }
  }
  return true;
}

function renderAccessLinks(accessList) {
  if (!Array.isArray(accessList) || accessList.length === 0) {
    return "";
  }
  return accessList
    .map((a) => `<a href="${a.url}" target="_blank" rel="noopener">${a.portal}</a>`)
    .join(", ");
}

function renderProductsCell(products) {
  if (products.length === 0) {
    return '<span class="no-products">No linked products</span>';
  }
  const items = products
    .map((p) => {
      const resolution = p.resolution ? p.resolution.plain_text : "";
      const revisit = p.revisit ? p.revisit.plain_text : "";
      const access = renderAccessLinks(p.access);
      return `<li>
        <strong>${p.name}</strong> (${p.status})
        <div class="product-detail">${resolution}${revisit ? " &middot; " + revisit : ""}</div>
        ${access ? `<div class="product-access">${access}</div>` : ""}
      </li>`;
    })
    .join("");
  return `<details><summary>${products.length} product${products.length === 1 ? "" : "s"}</summary><ul class="product-list">${items}</ul></details>`;
}

function renderRow(mission, products) {
  const tr = document.createElement("tr");

  const proxies = (mission.wildlife_proxies || []).map(proxyLabel).join(", ");
  const environments = (mission.environment || []).join(", ");

  tr.innerHTML = `
    <td>${mission.name}</td>
    <td>${mission.platform_type}</td>
    <td>${mission.status}</td>
    <td>${environments}</td>
    <td>${proxies}</td>
    <td>${mission.cost_tier}</td>
    <td>${renderProductsCell(products)}</td>
  `;
  return tr;
}

function render() {
  const filters = currentFilters();
  const tbody = document.querySelector("#results tbody");
  tbody.innerHTML = "";

  let visibleCount = 0;
  for (const mission of allMissions) {
    const products = productsForMission(mission);
    if (!missionMatchesFilters(mission, products, filters)) {
      continue;
    }
    tbody.appendChild(renderRow(mission, products));
    visibleCount += 1;
  }

  document.getElementById("result-count").textContent =
    `Showing ${visibleCount} of ${allMissions.length} mission${allMissions.length === 1 ? "" : "s"}.`;
  document.getElementById("no-results").hidden = visibleCount !== 0;
}

function resetFilters() {
  for (const id of [
    "filter-proxy",
    "filter-platform",
    "filter-status",
    "filter-environment",
    "filter-cost",
    "filter-resolution",
  ]) {
    document.getElementById(id).value = "";
  }
  render();
}

function attachListeners() {
  for (const id of [
    "filter-proxy",
    "filter-platform",
    "filter-status",
    "filter-environment",
    "filter-cost",
    "filter-resolution",
  ]) {
    document.getElementById(id).addEventListener("change", render);
  }
  document.getElementById("filter-reset").addEventListener("click", resetFilters);
}

async function init() {
  const response = await fetch("data.json");
  const data = await response.json();

  allMissions = data.missions || [];
  allProducts = data.products || [];

  populateFilters(data);
  attachListeners();
  render();
}

init();
