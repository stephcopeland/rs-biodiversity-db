// Plain ES6, no framework, no build step. Loaded directly via <script src="app.js">.
//
// Fetches data.json (written by scripts/build_site.py) and renders a
// filterable table of PRODUCTS, each joined with its source mission(s).
// Products are the primary row because they're what an ecologist actually
// wants to use; the mission (platform, status, dates) is shown as general
// context in its own column.
//
// Filtering model: wildlife-proxy, resolution, revisit, and availability
// filters check the product itself directly. Platform type, status, and
// environment describe the mission, so a product matches an active
// mission-level filter if at least one of its source missions satisfies
// ALL active mission-level filters together (mirrors the old product-level
// matching rule, just from the other direction).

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

const AVAILABILITY = [
  { key: "public", label: "Public" },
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
  "filter-availability",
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
  populateSelect(document.getElementById("filter-availability"), AVAILABILITY);
  populateSelect(document.getElementById("filter-resolution"), RESOLUTION_TIERS);
  populateSelect(document.getElementById("filter-revisit"), REVISIT_BANDS);
}

// Missions a product derives from, in source_missions order.
function missionsForProduct(product) {
  const ids = Array.isArray(product.source_missions) ? product.source_missions : [];
  return ids.map((id) => allMissions.find((m) => m.id === id)).filter(Boolean);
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
    availability: document.getElementById("filter-availability").value,
    resolution: document.getElementById("filter-resolution").value,
    revisit: document.getElementById("filter-revisit").value,
  };
}

// True if this product satisfies every active product-level filter
// (proxy, resolution, revisit, availability).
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
  if (filters.availability && product.availability !== filters.availability) {
    return false;
  }
  return true;
}

function hasMissionLevelFilter(filters) {
  return Boolean(filters.platform || filters.status || filters.environment);
}

// True if a single mission satisfies every active mission-level filter.
function missionMatchesFilters(mission, filters) {
  if (filters.platform && mission.platform_type !== filters.platform) {
    return false;
  }
  if (filters.status && mission.status !== filters.status) {
    return false;
  }
  if (filters.environment && !(mission.environment || []).includes(filters.environment)) {
    return false;
  }
  return true;
}

function productRowMatchesFilters(product, missions, filters) {
  if (!productMatchesFilters(product, filters)) {
    return false;
  }
  // Mission-level filters: at least one source mission must match ALL of
  // them together. A product with no resolvable source missions cannot
  // match an active mission-level filter.
  if (hasMissionLevelFilter(filters)) {
    return missions.some((m) => missionMatchesFilters(m, filters));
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

// General mission context for a product row: name, platform, status, dates;
// full summary tucked in a <details> since ecologists come here for the
// product, not the mission.
function renderMissionCell(missions) {
  if (missions.length === 0) {
    return '<span class="no-products">No linked mission</span>';
  }
  const items = missions
    .map((m) => {
      const platform = escapeHtml(labelFor(PLATFORM_TYPES, m.platform_type));
      const status = escapeHtml(labelFor(STATUSES, m.status));
      return `<li>
        <div class="mission-name">${escapeHtml(m.name)}</div>
        <div class="product-detail">${platform} &middot; ${status}</div>
        ${renderMissionDates(m)}
        ${m.summary ? `<details><summary>Mission summary</summary><p class="mission-summary">${escapeHtml(m.summary)}</p></details>` : ""}
      </li>`;
    })
    .join("");
  return `<ul class="product-list">${items}</ul>`;
}

// Each limitation links to the source (by source_id) it was taken from,
// looked up in this product's own sources list.
function renderLimitations(limitations, sources) {
  const list = Array.isArray(limitations) ? limitations : [];
  if (list.length === 0) {
    return '<span class="muted">None documented</span>';
  }
  const sourceList = Array.isArray(sources) ? sources : [];
  const items = list
    .map((l) => {
      const source = sourceList.find((s) => s.id === l.source_id);
      const href = source ? safeUrl(source.url) : "";
      const citation = source
        ? href
          ? ` <a href="${href}" target="_blank" rel="noopener">[${escapeHtml(source.title || source.url)}]</a>`
          : ` [${escapeHtml(source.title || "")}]`
        : "";
      return `<li>${escapeHtml(l.description)}${citation}</li>`;
    })
    .join("");
  return `<ul class="product-list">${items}</ul>`;
}

function renderRow(product, missions) {
  const tr = document.createElement("tr");

  const proxies = (product.wildlife_proxies || []).map((k) => escapeHtml(proxyLabel(k))).join(", ");
  const status = escapeHtml(labelFor(PRODUCT_STATUSES, product.status));
  const statusDate = product.status_date ? ` since ${escapeHtml(product.status_date)}` : "";
  const resolution = product.resolution ? escapeHtml(product.resolution.plain_text) : "";
  const resolutionTier = product.resolution && product.resolution.tier
    ? ` <span class="muted">(${escapeHtml(labelFor(RESOLUTION_TIERS, product.resolution.tier))})</span>`
    : "";
  const revisit = product.revisit ? escapeHtml(product.revisit.plain_text) : "";
  const revisitBandLabel = product.revisit
    ? ` <span class="muted">(${escapeHtml(labelFor(REVISIT_BANDS, revisitBand(product.revisit.value_days)))})</span>`
    : "";
  const formats = (product.formats || []).map(escapeHtml).join(", ") || "unknown";
  const ready = product.ready_to_use
    ? "Ready to use (a finished product you can load directly)"
    : "Needs further processing before use";
  const access = renderAccessLinks(product.access);

  tr.innerHTML = `
    <td class="product-cell">
      <div class="mission-name">${escapeHtml(product.name)}</div>
      ${status}${statusDate}
      ${product.summary ? `<p class="product-summary">${escapeHtml(product.summary)}</p>` : ""}
      <div class="product-detail">${renderProcessingLevel(product)}</div>
      <div class="product-detail"><strong>Formats:</strong> ${formats} &middot; ${ready}</div>
    </td>
    <td class="mission-cell">${renderMissionCell(missions)}</td>
    <td>${proxies}</td>
    <td>${resolution}${resolutionTier}</td>
    <td>${revisit}${revisitBandLabel}</td>
    <td>${renderCoverage(product.coverage, false)}</td>
    <td>${escapeHtml(labelFor(AVAILABILITY, product.availability))}</td>
    <td>${renderLimitations(product.limitations, product.sources)}</td>
    <td>
      ${access ? `<div class="product-access"><strong>Access:</strong> ${access}</div>` : ""}
      ${renderReviewStatus(product.review_status)}
      <div class="verification">Last verified: ${escapeHtml(product.last_verified || "unknown")}</div>
      ${renderSources(product.sources)}
    </td>
  `;
  return tr;
}

function render() {
  const filters = currentFilters();
  const tbody = document.querySelector("#results tbody");
  tbody.innerHTML = "";

  let visibleCount = 0;
  for (const product of allProducts) {
    const missions = missionsForProduct(product);
    if (!productRowMatchesFilters(product, missions, filters)) {
      continue;
    }
    tbody.appendChild(renderRow(product, missions));
    visibleCount += 1;
  }

  document.getElementById("result-count").textContent =
    `Showing ${visibleCount} of ${allProducts.length} product${allProducts.length === 1 ? "" : "s"}.`;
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
