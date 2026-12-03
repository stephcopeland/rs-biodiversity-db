// Plain ES6, no framework, no build step. Loaded directly via <script src="app.js">.
//
// Fetches data.json (written by scripts/build_site.py) and renders a
// filterable table of missions, each joined with its linked products.
//
// Filtering model (per the design spec): the wildlife-proxy, resolution-tier,
// and revisit filters run on PRODUCTS, not on the mission's own summary tags.
// A mission is shown only if at least one of its linked products satisfies
// all of the active product-level filters at once. This stops a mission from
// matching e.g. "human disturbance at 10-100 m" just because one product is
// tagged human_disturbance (at 2 km) and a different product is 25 m.
// Platform type, status, environment, and cost tier describe the mission
// itself and are checked against the mission record.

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

const PRODUCT_STATUSES = [
  { key: "released", label: "Released" },
  { key: "provisional", label: "Provisional" },
  { key: "in_development", label: "In development" },
  { key: "planned", label: "Planned" },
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

// Revisit bands, derived from a product's revisit.value_days (see revisitBand()).
const REVISIT_BANDS = [
  { key: "daily", label: "Daily or more often (1 day or less)" },
  { key: "weekly", label: "Up to weekly (over 1, up to 7 days)" },
  { key: "monthly", label: "Up to monthly (over 7, up to 31 days)" },
  { key: "over_month", label: "Less often than monthly (over 31 days)" },
  { key: "none", label: "No fixed schedule (on demand, campaign, or irregular)" },
];

const COVERAGE_TYPES = [
  { key: "global", label: "Global" },
  { key: "regional", label: "Regional" },
  { key: "tasking", label: "On request (tasking)" },
  { key: "campaign", label: "Campaign" },
];

const DATE_CONFIDENCE = [
  { key: "confirmed", label: "confirmed" },
  { key: "estimated", label: "estimated" },
];

const REVIEW_STATUSES = [
  {
    key: "agent-verified",
    label: "Agent-verified",
    description:
      "Checked against its sources by the verifier agent; not yet reviewed by a person.",
  },
  {
    key: "human-reviewed",
    label: "Human-reviewed",
    description: "A person reviewed and merged this entry.",
  },
  {
    key: "human-fact-checked",
    label: "Human fact-checked",
    description: "A person checked each fact against its cited source.",
  },
];

const ACCESS_METHODS = [
  { key: "web_download", label: "web download" },
  { key: "api", label: "API" },
  { key: "gee", label: "Google Earth Engine" },
  { key: "planetary_computer", label: "Planetary Computer" },
  { key: "cloud_bucket", label: "cloud bucket" },
  { key: "other", label: "other" },
];

const FILTER_IDS = [
  "filter-proxy",
  "filter-platform",
  "filter-status",
  "filter-environment",
  "filter-cost",
  "filter-resolution",
  "filter-revisit",
];

// Module-level state populated once on load, then re-used by every render.
let allMissions = [];
let allProducts = [];
let vocab = {};

// Escape a value for interpolation into HTML text or a quoted attribute.
function escapeHtml(value) {
  if (value === null || value === undefined) {
    return "";
  }
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Only allow http(s) links in href attributes; anything else (javascript:,
// data:, etc.) is dropped. The returned value is already HTML-escaped.
function safeUrl(url) {
  const s = String(url || "").trim();
  return /^https?:\/\//i.test(s) ? escapeHtml(s) : "";
}

function labelFor(table, key) {
  const entry = table.find((item) => item.key === key);
  return entry ? entry.label : key;
}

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
  populateSelect(document.getElementById("filter-revisit"), REVISIT_BANDS);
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

// Map a revisit.value_days number (or null) onto a REVISIT_BANDS key.
function revisitBand(valueDays) {
  if (valueDays === null || valueDays === undefined || Number.isNaN(Number(valueDays))) {
    return "none";
  }
  const d = Number(valueDays);
  if (d <= 1) return "daily";
  if (d <= 7) return "weekly";
  if (d <= 31) return "monthly";
  return "over_month";
}

function currentFilters() {
  return {
    proxy: document.getElementById("filter-proxy").value,
    platform: document.getElementById("filter-platform").value,
    status: document.getElementById("filter-status").value,
    environment: document.getElementById("filter-environment").value,
    cost: document.getElementById("filter-cost").value,
    resolution: document.getElementById("filter-resolution").value,
    revisit: document.getElementById("filter-revisit").value,
  };
}

function hasProductLevelFilter(filters) {
  return Boolean(filters.proxy || filters.resolution || filters.revisit);
}

// True if this single product satisfies every active product-level filter.
function productMatchesFilters(product, filters) {
  if (filters.proxy && !(product.wildlife_proxies || []).includes(filters.proxy)) {
    return false;
  }
  if (filters.resolution && !(product.resolution && product.resolution.tier === filters.resolution)) {
    return false;
  }
  if (filters.revisit) {
    const valueDays = product.revisit ? product.revisit.value_days : null;
    if (revisitBand(valueDays) !== filters.revisit) {
      return false;
    }
  }
  return true;
}

function missionMatchesFilters(mission, products, filters) {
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
  // Product-level filters: at least one linked product must match ALL of
  // them together. A mission with no linked products cannot match an
  // active product-level filter.
  if (hasProductLevelFilter(filters)) {
    return products.some((p) => productMatchesFilters(p, filters));
  }
  return true;
}

function renderAccessLinks(accessList) {
  if (!Array.isArray(accessList) || accessList.length === 0) {
    return "";
  }
  return accessList
    .map((a) => {
      const portal = escapeHtml(a.portal);
      const method = a.method ? ` (${escapeHtml(labelFor(ACCESS_METHODS, a.method))})` : "";
      const href = safeUrl(a.url);
      return href
        ? `<a href="${href}" target="_blank" rel="noopener">${portal}</a>${method}`
        : `${portal}${method}`;
    })
    .join(", ");
}

function renderSources(sources) {
  const list = Array.isArray(sources) ? sources : [];
  if (list.length === 0) {
    return '<span class="muted">No sources listed</span>';
  }
  const items = list
    .map((s) => {
      const title = escapeHtml(s.title || s.url);
      const href = safeUrl(s.url);
      const accessed = s.accessed ? ` <span class="muted">(accessed ${escapeHtml(s.accessed)})</span>` : "";
      return `<li>${href ? `<a href="${href}" target="_blank" rel="noopener">${title}</a>` : title}${accessed}</li>`;
    })
    .join("");
  return `<details class="sources"><summary>${list.length} source${list.length === 1 ? "" : "s"}</summary><ul>${items}</ul></details>`;
}

function renderReviewStatus(reviewStatus) {
  const entry = REVIEW_STATUSES.find((r) => r.key === reviewStatus);
  const label = entry ? entry.label : reviewStatus || "Not set";
  const title = entry ? ` title="${escapeHtml(entry.description)}"` : "";
  return `<span class="review-status"${title}>${escapeHtml(label)}</span>`;
}

function renderVerification(entry) {
  return `<div class="verification">Review: ${renderReviewStatus(entry.review_status)} &middot; Last verified: ${escapeHtml(entry.last_verified || "unknown")}</div>`;
}

function renderMissionDates(mission) {
  const start = mission.start_date ? escapeHtml(mission.start_date) : "unknown";
  let end;
  if (mission.end_date) {
    end = escapeHtml(mission.end_date);
  } else if (mission.status === "planned") {
    end = "";
  } else {
    end = "ongoing";
  }
  const confidence = mission.date_confidence
    ? ` (${escapeHtml(labelFor(DATE_CONFIDENCE, mission.date_confidence))})`
    : "";
  const range = mission.status === "planned" && !mission.end_date
    ? `Planned start ${start}`
    : `${start} to ${end}`;
  return `<div class="mission-dates"><strong>Dates:</strong> ${range}${confidence}</div>`;
}

function renderCoverage(coverage, includeDescription) {
  if (!coverage) {
    return "";
  }
  const type = coverage.type ? escapeHtml(labelFor(COVERAGE_TYPES, coverage.type)) : "";
  const description = includeDescription && coverage.description ? ` ${escapeHtml(coverage.description)}` : "";
  const regions = Array.isArray(coverage.regions) && coverage.regions.length
    ? ` <span class="muted">Regions: ${coverage.regions.map(escapeHtml).join("; ")}</span>`
    : "";
  return `<strong>Coverage:</strong> ${type}.${description}${regions}`;
}

function renderProcessingLevel(product) {
  const providerLabel = product.provider_level_label ? escapeHtml(product.provider_level_label) : "unknown";
  const normalized = product.normalized_level ? escapeHtml(product.normalized_level) : "unknown";
  return `<strong>Processing level:</strong> ${providerLabel} (normalized: ${normalized})`;
}

function renderProductsCell(products) {
  if (products.length === 0) {
    return '<span class="no-products">No linked products</span>';
  }
  const items = products
    .map((p) => {
      const status = escapeHtml(labelFor(PRODUCT_STATUSES, p.status));
      const statusDate = p.status_date ? ` since ${escapeHtml(p.status_date)}` : "";
      const proxies = (p.wildlife_proxies || []).map((k) => escapeHtml(proxyLabel(k))).join(", ");
      const resolution = p.resolution ? escapeHtml(p.resolution.plain_text) : "";
      const resolutionTier = p.resolution && p.resolution.tier
        ? ` <span class="muted">(${escapeHtml(labelFor(RESOLUTION_TIERS, p.resolution.tier))})</span>`
        : "";
      const revisit = p.revisit ? escapeHtml(p.revisit.plain_text) : "";
      const revisitBandLabel = p.revisit
        ? ` <span class="muted">(${escapeHtml(labelFor(REVISIT_BANDS, revisitBand(p.revisit.value_days)))})</span>`
        : "";
      const formats = (p.formats || []).map(escapeHtml).join(", ") || "unknown";
      const ready = p.ready_to_use
        ? "Ready to use (a finished product you can load directly)"
        : "Needs further processing before use";
      const access = renderAccessLinks(p.access);
      return `<li>
        <strong>${escapeHtml(p.name)}</strong> &mdash; ${status}${statusDate}
        ${p.summary ? `<p class="product-summary">${escapeHtml(p.summary)}</p>` : ""}
        <div class="product-detail"><strong>Wildlife proxies:</strong> ${proxies || "none listed"}</div>
        <div class="product-detail">${renderProcessingLevel(p)}</div>
        <div class="product-detail"><strong>Formats:</strong> ${formats} &middot; ${ready}</div>
        <div class="product-detail"><strong>Resolution:</strong> ${resolution}${resolutionTier}</div>
        <div class="product-detail"><strong>Revisit:</strong> ${revisit}${revisitBandLabel}</div>
        <div class="product-detail">${renderCoverage(p.coverage, false)}</div>
        ${access ? `<div class="product-access"><strong>Access:</strong> ${access}</div>` : ""}
        <div class="product-detail">${renderSources(p.sources)}</div>
        ${renderVerification(p)}
      </li>`;
    })
    .join("");
  return `<details><summary>${products.length} product${products.length === 1 ? "" : "s"}</summary><ul class="product-list">${items}</ul></details>`;
}

function renderRow(mission, products) {
  const tr = document.createElement("tr");

  const proxies = (mission.wildlife_proxies || []).map((k) => escapeHtml(proxyLabel(k))).join(", ");
  const environments = (mission.environment || [])
    .map((e) => escapeHtml(labelFor(ENVIRONMENTS, e)))
    .join(", ");
  const access = renderAccessLinks(mission.access);

  tr.innerHTML = `
    <td class="mission-cell">
      <div class="mission-name">${escapeHtml(mission.name)}</div>
      ${mission.summary ? `<p class="mission-summary">${escapeHtml(mission.summary)}</p>` : ""}
      ${renderMissionDates(mission)}
      <div class="mission-coverage">${renderCoverage(mission.coverage, true)}</div>
      ${access ? `<div class="mission-access"><strong>Access:</strong> ${access}</div>` : ""}
    </td>
    <td>${escapeHtml(labelFor(PLATFORM_TYPES, mission.platform_type))}</td>
    <td>${escapeHtml(labelFor(STATUSES, mission.status))}</td>
    <td>${environments}</td>
    <td>${proxies}</td>
    <td>${escapeHtml(labelFor(COST_TIERS, mission.cost_tier))}</td>
    <td>${renderProductsCell(products)}</td>
    <td>
      ${renderReviewStatus(mission.review_status)}
      <div class="verification">Last verified: ${escapeHtml(mission.last_verified || "unknown")}</div>
      ${renderSources(mission.sources)}
    </td>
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
  for (const id of FILTER_IDS) {
    document.getElementById(id).value = "";
  }
  render();
}

function attachListeners() {
  for (const id of FILTER_IDS) {
    document.getElementById(id).addEventListener("change", render);
  }
  document.getElementById("filter-reset").addEventListener("click", resetFilters);
}

function showLoadError(err) {
  const message =
    "Could not load the database (data.json): " +
    (err && err.message ? err.message : String(err)) +
    ". If you opened index.html directly from your disk (a file:// address), " +
    "your browser blocks it from loading data.json. Serve the folder instead, " +
    "for example: python -m http.server --directory site/dist " +
    "and then open http://localhost:8000 in your browser.";
  const el = document.getElementById("load-error");
  if (el) {
    el.textContent = message;
    el.hidden = false;
  }
  const count = document.getElementById("result-count");
  if (count) {
    count.textContent = "No data loaded.";
  }
  if (typeof console !== "undefined") {
    console.error(message);
  }
}

async function init() {
  let data;
  try {
    const response = await fetch("data.json");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    data = await response.json();
  } catch (err) {
    showLoadError(err);
    return;
  }

  allMissions = data.missions || [];
  allProducts = data.products || [];

  populateFilters(data);
  attachListeners();
  render();
}

init();
