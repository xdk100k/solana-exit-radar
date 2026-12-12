"use strict";

const $ = (id) => document.getElementById(id);

function fmtUsd(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return "not reported";
  if (Math.abs(v) >= 1e6) return "$" + (v / 1e6).toFixed(2) + "M";
  if (Math.abs(v) >= 1e3) return "$" + (v / 1e3).toFixed(1) + "K";
  return "$" + v.toFixed(2);
}
function fmtPrice(v) {
  if (v === null || v === undefined) return "not reported";
  if (v >= 1) return "$" + v.toFixed(4);
  if (v >= 0.01) return "$" + v.toFixed(5);
  return "$" + v.toPrecision(3);
}
function fmtPct(v, digits = 2) {
  if (v === null || v === undefined) return "not reported";
  return v.toFixed(digits) + "%";
}
function authorityText(v) {
  if (v === "yes") return "⚠️ still active";
  if (v === "no") return "✅ revoked";
  return "not reported";
}
function honeypotText(v) {
  if (v === true) return "🛑 flagged as honeypot";
  if (v === false) return "✅ not flagged";
  return "unknown";
}
function factRows(pairs) {
  return pairs.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
}
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function fetchJson(url) {
  const res = await fetch(url);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (HTTP ${res.status})`);
  return data;
}

function drawChart(candles) {
  const canvas = $("chart");
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height, pad = 44;
  ctx.clearRect(0, 0, W, H);
  $("chart-empty").classList.toggle("hidden", candles.length > 0);
  canvas.classList.toggle("hidden", candles.length === 0);
  if (!candles.length) return;

  const highs = candles.map((c) => c[2]), lows = candles.map((c) => c[3]);
  let max = Math.max(...highs), min = Math.min(...lows);
  if (max === min) { max *= 1.01; min *= 0.99; }
  const y = (p) => pad + (1 - (p - min) / (max - min)) * (H - 2 * pad);
  const step = (W - 2 * pad) / candles.length;
  const bodyW = Math.max(2, step * 0.6);

  ctx.strokeStyle = "#2a313c"; ctx.fillStyle = "#9aa7b4";
  ctx.font = "12px system-ui"; ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const p = min + (max - min) * (i / 4);
    ctx.beginPath(); ctx.moveTo(pad, y(p)); ctx.lineTo(W - pad, y(p)); ctx.stroke();
    ctx.fillText(fmtPrice(p), 2, y(p) + 4);
  }
  candles.forEach((c, i) => {
    const [, open, high, low, close] = c;
    const x = pad + step * i + step / 2;
    const up = close >= open;
    ctx.strokeStyle = ctx.fillStyle = up ? "#3fb950" : "#f85149";
    ctx.beginPath(); ctx.moveTo(x, y(high)); ctx.lineTo(x, y(low)); ctx.stroke();
    const top = y(Math.max(open, close)), bottom = y(Math.min(open, close));
    ctx.fillRect(x - bodyW / 2, top, bodyW, Math.max(1, bottom - top));
  });
}

function render(data) {
  $("results").classList.remove("hidden");
  $("sample-banner").classList.toggle("hidden", data.data_source !== "demo");

  const verdict = data.decision.verdict;
  const verdictEl = $("verdict");
  verdictEl.textContent = verdict;
  verdictEl.className = verdict.toLowerCase();
  $("reasons").innerHTML = data.decision.reasons
    .map((r) => `<li class="${r.severity}">${escapeHtml(r.text)}</li>`).join("");
  $("disclaimer").textContent = data.decision.disclaimer;

  const t = data.token;
  $("token-title").textContent = `${t.name ?? "Unknown token"} (${t.symbol ?? "?"})`;
  $("token-facts").innerHTML = factRows([
    ["Mint address", escapeHtml(t.address ?? "—")],
    ["Price", fmtPrice(t.price_usd)],
    ["Market cap", fmtUsd(t.market_cap_usd)],
    ["FDV", fmtUsd(t.fdv_usd)],
    ["Total liquidity (top pools)", fmtUsd(data.exit.total_reserve_in_usd)],
    ["24h volume", fmtUsd(t.volume_24h_usd)],
  ]);

  const info = data.info;
  $("info-facts").innerHTML = factRows([
    ["Mint authority", authorityText(info.mint_authority)],
    ["Freeze authority", authorityText(info.freeze_authority)],
    ["Honeypot flag", honeypotText(info.is_honeypot)],
    ["Holders", info.holder_count ?? "not reported"],
    ["Top 10 holders", fmtPct(info.top10_holder_pct, 1)],
    ["Developer holding", fmtPct(info.developer_holding_pct, 1)],
    ["GT Score", info.gt_score === null || info.gt_score === undefined
      ? "not reported" : info.gt_score.toFixed(0) + " / 100"],
  ]);

  const e = data.exit;
  $("exit-facts").innerHTML = factRows([
    ["You sell (spot value)", fmtUsd(e.sell_usd)],
    ["Estimated price impact", fmtPct(e.impact_pct)],
    ["Marginal price move after your sell", fmtPct(e.marginal_price_change_pct, 1)],
    ["Gross received (before pool fee)", fmtUsd(e.gross_received_usd)],
    [`Assumed pool fee (${e.assumed_fee_pct}%)`, "−" + fmtUsd(e.assumed_fee_usd)],
    ["Net received (estimate)", fmtUsd(e.net_received_usd)],
    ["Total exit cost vs spot", fmtPct(e.total_cost_pct)],
    ["Max sell for ≤2% impact", fmtUsd(e.max_sell_2pct_usd)],
    ["Max sell for ≤5% impact", fmtUsd(e.max_sell_5pct_usd)],
  ]);
  $("assumptions").innerHTML = e.assumptions
    .map((a) => `<li>${escapeHtml(a)}</li>`).join("");

  const tbody = document.querySelector("#pools-table tbody");
  tbody.innerHTML = e.per_pool.map((p) => {
    const pool = data.pools.find((x) => x.address === p.address) || {};
    return `<tr>
      <td>${escapeHtml(p.name ?? "—")}</td>
      <td>${escapeHtml(p.dex ?? "—")}</td>
      <td class="num">${fmtUsd(p.reserve_in_usd)}</td>
      <td class="num">${fmtUsd(pool.volume_24h_usd)}</td>
      <td class="num">${fmtPct(p.impact_pct_if_solo, 1)}</td>
    </tr>`;
  }).join("") || `<tr><td colspan="5">No pools found.</td></tr>`;

  drawChart(data.ohlcv || []);
  $("endpoints").textContent =
    "Data source: " + (data.data_source === "demo"
      ? "SAMPLE demo data (no API call)."
      : "CoinGecko onchain API — " + data.endpoints_used.join(" · "));
  $("results").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function run(url, btn) {
  $("error").classList.add("hidden");
  btn.disabled = true;
  const original = btn.textContent;
  btn.textContent = "Checking…";
  try {
    render(await fetchJson(url));
  } catch (err) {
    const el = $("error");
    el.textContent = err.message;
    el.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = original;
  }
}

$("analyze-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const address = $("address").value.trim();
  const size = $("size").value;
  run(`/api/analyze?address=${encodeURIComponent(address)}&size_usd=${encodeURIComponent(size)}`,
      $("analyze-btn"));
});

document.querySelectorAll("[data-demo]").forEach((btn) => {
  btn.addEventListener("click", () => {
    run(`/api/demo?scenario=${btn.dataset.demo}&size_usd=${encodeURIComponent($("size").value)}`, btn);
  });
});

// Deep link: ?address=<mint>&size=<usd> pre-fills the form and runs the
// live analysis immediately, so a verdict can be shared as a URL.
const params = new URLSearchParams(location.search);
if (params.get("address")) {
  $("address").value = params.get("address");
  if (params.get("size")) $("size").value = params.get("size");
  $("analyze-form").requestSubmit();
}

// Show server mode so visitors know whether live analysis is available.
fetchJson("/api/health").then((h) => {
  const banner = $("mode-banner");
  if (!h.live_mode_available) {
    banner.textContent =
      "Demo mode: no CoinGecko API key is configured on this server yet, " +
      "so live lookups are disabled. The sample scenarios below show the full flow.";
    banner.classList.remove("hidden");
  }
}).catch(() => {});
