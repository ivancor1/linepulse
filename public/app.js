// LinePulse frontend — passive busyness readout. No reporting, no logins.
const listEl = document.getElementById("list");
const emptyEl = document.getElementById("empty");
const updatedEl = document.getElementById("updated");
const sortBusyBtn = document.getElementById("sort-busy");
const sortNearBtn = document.getElementById("sort-near");

let DATA = { venues: [] };
let sortMode = "busy";
let myPos = null;

const STATUS_ORDER = { packed: 5, busy: 4, lively: 3, quiet: 2, dead: 1, unknown: 0 };

function fmtAgo(iso) {
  if (!iso) return "";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 90) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}

function haversine(a, b) {
  const R = 6371, toR = (d) => (d * Math.PI) / 180;
  const dLat = toR(b.lat - a.lat), dLng = toR(b.lng - a.lng);
  const x = Math.sin(dLat / 2) ** 2 +
    Math.cos(toR(a.lat)) * Math.cos(toR(b.lat)) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(x), Math.sqrt(1 - x));
}

// Build an SVG sparkline of today's usual curve, with the "now" hour marked.
function sparkline(curve) {
  if (!curve || !curve.length) return "";
  const scores = curve.map((c) => (c.score == null ? 0 : c.score));
  const max = Math.max(10, ...scores);
  const W = 100, H = 38, n = scores.length;
  const step = n > 1 ? W / (n - 1) : W;
  let path = "";
  scores.forEach((s, i) => {
    const x = i * step, y = H - (s / max) * (H - 6) - 2;
    path += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y.toFixed(1) + " ";
  });
  // current hour marker
  let marker = "";
  const ci = curve.findIndex((c) => c.current);
  if (ci >= 0) {
    const x = ci * step;
    const s = curve[ci].live != null ? curve[ci].live : scores[ci];
    const y = H - (s / max) * (H - 6) - 2;
    marker = `<line x1="${x}" y1="0" x2="${x}" y2="${H}" stroke="#b388ff" stroke-width="0.8" opacity="0.5"/>` +
             `<circle cx="${x}" cy="${y}" r="2.6" fill="#b388ff"/>`;
  }
  return `<div class="spark"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
    <path d="${path}" fill="none" stroke="#3a3a52" stroke-width="1.4"/>
    ${marker}
  </svg></div>`;
}

function card(v) {
  const st = v.status || "unknown";
  const liveTag = v.is_live
    ? `<span class="live">● LIVE</span>`
    : `<span class="live dim">usual</span>`;
  const info = v.live_info ? `<div class="liveinfo">${v.live_info}</div>` : "";
  const dist = (sortMode === "near" && v._dist != null)
    ? `<div class="dist">${v._dist < 1 ? Math.round(v._dist * 1000) + " m" : v._dist.toFixed(1) + " km"}</div>`
    : "";
  const meta = v.address ? `<p class="meta">${v.address}</p>` : "";
  const stale = (st !== "unknown" && fmtAgo(v.last_seen) && !v.is_live)
    ? `<div class="stale">reading from ${fmtAgo(v.last_seen)}</div>` : "";

  return `<article class="card">
    <div>
      <p class="name">${v.name}</p>${meta}
    </div>
    <div class="right">
      <span class="pill s-${st}"><span class="dot"></span>${v.status_label || "No data"}</span>
      ${liveTag}${info}${dist}
    </div>
    ${sparkline(v.today_curve)}
    ${stale}
  </article>`;
}

function render() {
  let v = [...(DATA.venues || [])];
  if (sortMode === "near" && myPos) {
    v.forEach((x) => {
      x._dist = (x.lat != null && x.lng != null)
        ? haversine(myPos, { lat: x.lat, lng: x.lng }) : Infinity;
    });
    v.sort((a, b) => a._dist - b._dist);
  } else {
    v.sort((a, b) => {
      const d = (STATUS_ORDER[b.status] || 0) - (STATUS_ORDER[a.status] || 0);
      return d !== 0 ? d : (b.score || 0) - (a.score || 0);
    });
  }

  if (!v.length) {
    emptyEl.style.display = "block";
    emptyEl.textContent = "No data yet. Run the scraper.";
    listEl.innerHTML = "";
    listEl.appendChild(emptyEl);
    return;
  }
  emptyEl.style.display = "none";
  listEl.innerHTML = v.map(card).join("");
  updatedEl.textContent = DATA.updated ? "updated " + fmtAgo(DATA.updated) : "";
}

async function load() {
  try {
    const r = await fetch("data.json?_=" + Date.now());
    if (r.ok) DATA = await r.json();
  } catch (e) { /* keep last data */ }
  render();
}

sortBusyBtn.onclick = () => {
  sortMode = "busy";
  sortBusyBtn.classList.add("active");
  sortNearBtn.classList.remove("active");
  render();
};
sortNearBtn.onclick = () => {
  sortMode = "near";
  sortNearBtn.classList.add("active");
  sortBusyBtn.classList.remove("active");
  if (!myPos && navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      (p) => { myPos = { lat: p.coords.latitude, lng: p.coords.longitude }; render(); },
      () => render()
    );
  } else render();
};

load();
setInterval(load, 60000); // refresh the view every minute
