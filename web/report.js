"use strict";
const $ = (id) => document.getElementById(id);
const D = JSON.parse($("data").textContent);
const esc = (v) =>
  String(v).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const paths = {
  overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  payments: "M3 6h18v13H3z M3 10h18 M6 15h4",
  merchants: "M4 10v10h16V10 M3 10l2-6h14l2 6 M3 10a3 3 0 006 0 3 3 0 006 0 3 3 0 006 0 M10 20v-5h4v5",
  accounts:
    "M16 21v-2a5 5 0 00-5-5H7a5 5 0 00-5 5v2 M13 7a4 4 0 11-8 0 4 4 0 018 0 M17 4a4 4 0 010 7 M18 14a5 5 0 014 5v2",
  budgets: "M11 3a9 9 0 109 10h-9z M15 2v7h7a8 8 0 00-7-7z",
  review: "M12 2l9 4v6c0 5-5 9-9 10-4-1-9-5-9-10V6z M12 8v5 M12 17h.01",
  info: "M22 12a10 10 0 11-20 0 10 10 0 0120 0 M12 11v6 M12 7h.01",
  filter: "M3 7h3m4 0h11M3 17h11m4 0h3M6 5h4v4H6zM14 15h4v4h-4z",
  date: "M3 5h18v16H3z M3 10h18 M7 3v4 M17 3v4",
  export: "M12 3v11m-4-4 4 4 4-4 M4 15v5h16v-5",
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M5 5l14 14M5 19L19 5",
  spend: "M4 7V5a2 2 0 012-2h12v4 M4 7h16v14H4z M20 12h-6v4h6",
  check: "M22 12a10 10 0 11-20 0 10 10 0 0120 0 M7 12l3 3 7-7",
  flag: "M12 3l10 18H2z M12 10v4m0 3v.1",
};
const icon = (k) =>
  `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const titles = {
  overview: "Spending overview",
  payments: "Transactions",
  merchants: "Merchant performance",
  accounts: "Customer spending",
  budgets: "Category budgets",
  review: "Review queue",
};
const pages = {
  overview: "Overview",
  payments: "Transactions",
  merchants: "Merchants",
  accounts: "Customers",
  budgets: "Budgets",
  review: "Review queue",
};
const keys = { city: "City", segment: "Customer segment", method: "Payment method", cat: "Category" };
const colors = ["#087f74", "#5579ce", "#f2b354", "#967bce", "#4fb7cc", "#e7846d", "#82b374", "#93a2ae"];
const periods = [...new Set(D.budgets.map((r) => r[0]))].sort();
const cats = [...new Set(D.budgets.map((r) => r[1]))].sort();
const color = (c) => colors[cats.indexOf(c) % colors.length];
const label = (i, full = false) =>
  new Date(periods[i] + "-01T00:00:00Z").toLocaleDateString("en-GB", {
    month: "short",
    year: full ? "numeric" : undefined,
    timeZone: "UTC",
  });
const range = (lo, hi) => (lo === hi ? label(hi, true) : label(lo, true) + " – " + label(hi, true));
const nf = new Intl.NumberFormat("en-IN"),
  moneyFmt = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fmt = (v) => nf.format(v),
  money = (v) => (v < 0 ? "−" : "") + "₹" + moneyFmt.format(Math.abs(v) / 100);
function short(v, d = 2) {
  const a = Math.abs(v / 100),
    [div, suffix] = a >= 1e7 ? [1e7, " Cr"] : a >= 1e5 ? [1e5, " L"] : a >= 1e3 ? [1000, "k"] : [1, ""];
  return (v < 0 ? "−" : "") + "₹" + (a / div).toFixed(d).replace(/\.0+$|(\.\d*?)0+$/, "$1") + suffix;
}
const pct = (v, b) => (b ? (100 * v) / b : null),
  percent = (v, d = 1) => (v == null ? "—" : v.toFixed(d) + "%");
const accCode = (id) => "BZ-" + String(id).padStart(4, "0"),
  payCode = (id) => "FZ-" + String(id).padStart(6, "0");
const reasonNames = ["Possible duplicate", "Unusual amount", "Rapid attempts"];
const reasons = (r) => reasonNames.filter((_, i) => r.bits & (1 << i));
const data = D.rows.map(([id, ts, acc, mid, met, amount, refund, bits, typical, gap, span]) => {
  const [segment, city] = D.accounts[acc],
    [merchant, cat] = D.merchants[mid];
  const time = new Date(ts * 1000).toISOString().slice(0, 19).replace("T", " ");
  return {
    id,
    acc,
    mid,
    segment,
    city,
    merchant,
    cat,
    method: D.methods[met],
    time,
    idx: periods.indexOf(time.slice(0, 7)),
    amount: Math.abs(amount),
    ok: amount > 0,
    refund,
    net: Math.max(0, amount) - refund,
    bits,
    typical,
    gap,
    span,
  };
});
const byId = new Map(data.map((r) => [r.id, r]));
const state = {
  page: "overview",
  hi: periods.length - 1,
  n: Math.min(12, periods.length),
  filters: {},
  metric: "net",
};
let s = state,
  rows = [],
  prior = [],
  lo,
  prevOK,
  viewList = [],
  tableData = [],
  pageNo = 0,
  sortKey = "",
  dir = -1,
  q = "",
  status = "",
  focus = null;
let reviewed = new Set(),
  stored = true;
const storageKey = "FinZow:" + D.fingerprint;
try {
  reviewed = new Set(JSON.parse(localStorage.getItem(storageKey) || "[]"));
} catch {
  stored = false;
}
function agg(list) {
  let net = 0,
    gross = 0,
    refund = 0,
    paid = 0,
    flag = 0,
    active = new Set();
  for (const r of list) {
    if (r.ok) {
      paid++;
      active.add(r.acc);
      gross += r.amount;
    }
    net += r.net;
    refund += r.refund;
    flag += +!!r.bits;
  }
  return {
    net,
    gross,
    refund,
    paid,
    flag,
    count: list.length,
    active: active.size,
    rate: pct(paid, list.length),
    refundPct: pct(refund, gross),
    avg: paid ? net / paid : 0,
  };
}
function group(list, k) {
  let map = new Map();
  for (const r of list) {
    if (!map.has(r[k])) map.set(r[k], []);
    map.get(r[k]).push(r);
  }
  return Array.from(map, ([key, rr]) => ({ ...agg(rr), key, rr, first: rr[0] })).sort(
    (a, b) => b.net - a.net,
  );
}
const matches = (r) => Object.entries(s.filters).every(([k, v]) => !v || r[k] === v);
const navbutton = (k) =>
  `<button data-page="${k}" class="navBtn ${s.page === k ? "active" : ""}">${icon(k)}${pages[k]}${k === "review" ? "<sup>" + fmt(rows.filter((r) => r.bits && !reviewed.has(r.id)).length) + "</sup>" : ""}</button>`;
function reset() {
  pageNo = 0;
  sortKey = "";
  dir = -1;
  q = "";
  status = "";
  focus = null;
}
function go(p) {
  s.page = p;
  reset();
  document.body.classList.remove("opened");
  render();
  window.scrollTo(0, 0);
}
function render() {
  lo = s.hi - s.n + 1;
  prevOK = lo >= s.n;
  const valid = data.filter(matches);
  rows = valid.filter((r) => r.idx >= lo && r.idx <= s.hi);
  prior = prevOK ? valid.filter((r) => r.idx >= lo - s.n && r.idx < lo) : [];
  const active = Object.keys(s.filters).filter((k) => s.filters[k]);
  $("nav").innerHTML =
    '<div class="label">Analytics</div>' +
    Object.keys(pages).slice(0, 4).map(navbutton).join("") +
    '<div class="label">Controls</div>' +
    navbutton("budgets") +
    navbutton("review");
  $("heading").textContent = titles[s.page];
  $("subtitle").textContent =
    range(lo, s.hi) + (prevOK ? "   vs   " + range(lo - s.n, lo - 1) : "   ·   No complete prior period");
  $("date").innerHTML = icon("date") + (s.n === 1 ? label(s.hi, true) : s.n + " months");
  $("filter").innerHTML = icon("filter") + "Filters" + (active.length ? " (" + active.length + ")" : "");
  $("download").innerHTML = icon("export") + 'Export<span class="labelBtn">CSV</span>';
  $("chips").innerHTML =
    active.map((k) => `<button data-remove="${k}">${esc(s.filters[k])} ×</button>`).join("") +
    (focus ? `<button data-remove="focus">${esc(focus.name)} ×</button>` : "");
  $("source").textContent =
    D.label +
    "   ·   INR   /   IST   ·   " +
    fmt(rows.length) +
    " attempts in selection   ·   " +
    (s.page === "review"
      ? stored
        ? "Review status saved in this browser."
        : "Review status lasts for this session."
      : "Refunds are attributed to the original purchase month.");
  $("view").innerHTML = "";
  if (s.page === "overview") overview();
  else listPage();
}
function spark(values) {
  const min = Math.min(...values),
    max = Math.max(...values);
  const pts = values
    .map((v, i) =>
      [(i * 90) / Math.max(1, values.length - 1) + 2, 30 - (25 * (v - min)) / (max - min || 1)].join(","),
    )
    .join(" ");
  return `<svg class="spark" viewBox="0 0 94 34" aria-hidden="true"><polyline fill="none" stroke="#179787" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/></svg>`;
}
function metrics(list, old, defs) {
  const a = agg(list),
    b = agg(old),
    months = group(list, "idx");
  const series = Array.from({ length: s.n }, (_, i) => months.find((g) => g.key === lo + i) || agg([]));
  return (
    '<div class="kpis">' +
    defs
      .map(([key, name, ic, format]) => {
        const v = a[key],
          w = b[key],
          pp = ["rate", "refundPct"].includes(key);
        const d = prevOK && v != null && w != null ? (pp ? v - w : pct(v - w, w)) : null;
        const badge = d == null ? "No baseline" : (d > 0 ? "+" : "") + d.toFixed(1) + (pp ? " pp" : "%");
        return `<article class="kpi"><div class="row">${icon(ic)}${name}</div>
    <div class="value" title="${format === short ? money(v) : format(v)}">${format(v)}</div>
    <div class="spread"><span class="badge ${d === null || d === 0 ? "" : d > 0 ? "up" : "down"}" title="Change from the preceding equal period">${badge}</span>${s.n > 1 ? spark(series.map((m) => m[key] ?? 0)) : ""}</div></article>`;
      })
      .join("") +
    "</div>"
  );
}
const standard = [
  ["net", "Net spend", "spend", short],
  ["count", "Transactions", "payments", fmt],
  ["active", "Active customers", "accounts", fmt],
  ["rate", "Approval rate", "check", percent],
];
const head = (name, subtitle = "", actions = "") =>
  `<div class="panelHead"><div><h2>${name}</h2>${subtitle ? "<small>" + subtitle + "</small>" : ""}</div>${actions}</div>`;
const avatar = (name, c) =>
  `<span class="avatar" style="color:${color(c)};background:${color(c)}17">${esc(name.slice(0, 2).toUpperCase())}</span>`;
const see = (p) => `<button class="link" data-page="${p}">View all</button>`;
function overview() {
  const mer = group(rows, "mid").slice(0, 5),
    flagged = rows.filter((r) => r.bits && !reviewed.has(r.id)).reverse();
  const sg = group(rows, "cat"),
    a = agg(rows);
  let offset = 0;
  const donut = sg
    .map((g) => {
      const v = (100 * g.net) / (a.net || 1),
        gap = sg.length === 1 ? 0 : Math.min(0.7, v * 0.12);
      const tag = `<circle data-cat="${esc(g.key)}" cx="90" cy="90" r="72" pathLength="100" fill="none" stroke="${color(g.key)}" stroke-width="19" stroke-dasharray="${v - gap} ${100 - v + gap}" stroke-dashoffset="${-offset}" transform="rotate(-90 90 90)"><title>${esc(g.key)} · ${money(g.net)}</title></circle>`;
      offset += v;
      return tag;
    })
    .join("");
  $("view").innerHTML =
    metrics(rows, prior, standard) +
    `<div class="grid"><article class="panel">
 ${head("Payment trends", "", `<div class="segment"><button data-metric="net">Spend</button><button data-metric="count">Volume</button></div>`)}
 <div class="legend"><span><i class="lineMark"></i>${range(lo, s.hi)}</span>${prevOK ? '<span><i class="lineMark dashed"></i>' + range(lo - s.n, lo - 1) + "</span>" : ""}<button id="monthly" class="link">Monthly growth</button></div>
 <div id="plot"></div></article>
 <article class="panel">${head("Spend by category")}
 <div class="donut"><svg viewBox="0 0 180 180">${donut}</svg><div class="center"><small>Net spend</small><b>${short(a.net)}</b></div></div>
 <div class="catList">${sg.map((g) => `<button data-cat="${esc(g.key)}" title="${money(g.net)}"><span class="catName"><i class="dot" style="background:${color(g.key)}"></i>${esc(g.key)}</span><b>${percent(pct(g.net, a.net), 0)}</b></button>`).join("")}</div></article></div>
 <div class="grid"><article class="panel">${head("Top merchants", "Ranked by net spend", see("merchants"))}
 <div class="scroll"><table class="topTable"><thead><tr><th>Merchant</th><th>Transactions</th><th>Approval</th><th>Net spend</th></tr></thead><tbody>
 ${mer.map((g) => `<tr tabindex="0" data-merchant="${g.key}" class="clickable"><td><div class="merchant">${avatar(g.first.merchant, g.first.cat)}<div><b>${esc(g.first.merchant)}</b><small>${esc(g.first.cat)}</small></div></div></td><td>${fmt(g.count)}</td><td>${percent(g.rate)}</td><td><b>${short(g.net)}</b></td></tr>`).join("")}</tbody></table></div>
 ${mer.length ? "" : '<div class="empty">No payments in this selection.</div>'}</article>
 <article class="panel">${head("Needs review", fmt(flagged.length) + " open payments", see("review"))}
 ${
   flagged
     .slice(0, 5)
     .map(
       (r) =>
         `<div class="review clickable" tabindex="0" data-id="${r.id}"><div class="merchant"><span class="avatar">${icon("flag")}</span><div><b>${esc(r.merchant)}</b><small>${reasons(r)[0]}</small></div></div><div><b>${short(r.amount)}</b><small>${r.time.slice(0, 10)}</small></div></div>`,
     )
     .join("") || '<div class="empty">No pending reviews in this selection.</div>'
 }</article></div>`;
  $("monthly").onclick = monthlyDetails;
  drawChart();
}
function drawChart() {
  if (!$("plot")) return;
  const el = $("plot"),
    width = Math.max(280, el.clientWidth - 25),
    h = el.clientHeight - 14;
  document
    .querySelectorAll("[data-metric]")
    .forEach((b) => b.classList.toggle("selected", b.dataset.metric === s.metric));
  const isCash = s.metric === "net",
    daily = s.n === 1;
  const length = daily
    ? new Date(Date.UTC(+periods[lo].slice(0, 4), +periods[lo].slice(5), 0)).getUTCDate()
    : s.n;
  function series(list, start) {
    const n = daily
      ? new Date(Date.UTC(+periods[start].slice(0, 4), +periods[start].slice(5), 0)).getUTCDate()
      : length;
    const v = Array(Math.min(n, length)).fill(0);
    list.forEach((r) => {
      const j = daily ? Number(r.time.slice(8, 10)) - 1 : r.idx - start;
      if (j < v.length) v[j] += isCash ? r.net : 1;
    });
    return v;
  }
  const now = series(rows, lo),
    then = prevOK ? series(prior, lo - s.n) : [],
    max = Math.max(...now, ...then, 1);
  const base = Math.pow(10, Math.floor(Math.log10(max / 4))),
    step = Math.max(1, Math.ceil((Math.ceil((max / 4 / base) * 2) * base) / 2));
  const left = width < 420 ? 53 : 65,
    dx = (width - left - 20) / (length - 1),
    bottom = h - 34;
  const x = (i) => left + dx * i,
    y = (v) => bottom - ((bottom - 19) * v) / (step * 4);
  const line = (v) => v.map((a, i) => (i ? "L" : "M") + x(i) + " " + y(a)).join(" ");
  const every = Math.max(1, Math.ceil(length / Math.floor((width - left) / 42)));
  el.innerHTML = `<svg viewBox="0 0 ${width} ${h}" role="img" aria-label="${isCash ? "Net spend" : "Transaction volume"} trend">
 <defs><linearGradient id="tint" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#289d89" stop-opacity=".23"/><stop offset="100%" stop-color="#289d89" stop-opacity=".01"/></linearGradient></defs>
 ${[0, 1, 2, 3, 4].map((i) => `<path d="M${left} ${y(i * step)}H${width - 17}" stroke="#e4ebeb" stroke-dasharray="4 4"/><text x="${left - 10}" y="${y(i * step) + 4}" text-anchor="end">${isCash ? short(i * step, 2) : fmt(i * step)}</text>`).join("")}
 <path d="${line(now)} L${x(length - 1)} ${bottom} H${left} Z" fill="url(#tint)"/>
 <path d="${line(then)}" fill="none" stroke="#98a6be" stroke-dasharray="5 5" stroke-width="2.2"/>
 <path d="${line(now)}" fill="none" stroke="#087f74" stroke-linejoin="round" stroke-width="3"/>
 ${now
   .map(
     (
       v,
       i,
     ) => `<circle cx="${x(i)}" cy="${y(v)}" r="${length > 15 ? 2.6 : 4.4}" fill="#087f74" stroke="white" stroke-width="1.7"/>
 ${i % every ? "" : `<text x="${x(i)}" y="${h - 8}" text-anchor="middle">${daily ? i + 1 : label(lo + i)}</text>`}
 <rect x="${x(i) - dx * 0.5}" width="${dx}" height="${bottom}" fill="transparent" data-index="${i}"/>`,
   )
   .join("")}</svg>`;
  el.onpointermove = (e) => {
    if (!e.target.hasAttribute("data-index")) {
      $("tip").style.display = "none";
      return;
    }
    const i = +e.target.dataset.index,
      format = isCash ? money : fmt;
    const name = (j) => (daily ? i + 1 + " " + label(j, true) : label(j + i, true));
    const delta = i
      ? pct(now[i] - now[i - 1], now[i - 1])
      : then.length && (!daily || then.length === length)
        ? pct(now[0] - then.at(-1), then.at(-1))
        : null;
    $("tip").innerHTML =
      `<strong>${name(lo)} · ${format(now[i])}</strong>${then[i] != null ? "<br>" + name(lo - s.n) + " · " + format(then[i]) : ""}${delta != null ? "<br>" + (daily ? "Day" : "Month") + " change " + (delta > 0 ? "+" : "") + percent(delta) : ""}`;
    Object.assign($("tip").style, {
      display: "block",
      left: Math.max(4, Math.min(innerWidth - 250, e.clientX + 12)) + "px",
      top: Math.max(2, e.clientY - 100) + "px",
    });
  };
  el.onpointerleave = () => ($("tip").style.display = "none");
}

const option = (v, name, sel) =>
  `<option value="${esc(v)}" ${v === sel ? "selected" : ""}>${esc(name)}</option>`;
const statusName = (r) =>
  !r.ok ? "Declined" : r.refund === r.amount ? "Refunded" : r.refund ? "Partial refund" : "Approved";
const mark = (r) => (reviewed.has(r.id) ? "Reviewed" : "Open");
const badge = (name, cls = "") => `<span class="badge ${cls}">${esc(name)}</span>`;
const isNarrow = () => ["city", "method", "segment"].some((k) => s.filters[k]);
const forFocus = (list) => (focus ? list.filter((r) => r[focus.k] === focus.v) : list);
function budgets() {
  const total = group(rows, "cat");
  return cats
    .filter((c) => !s.filters.cat || c === s.filters.cat)
    .map((c) => {
      const g = total.find((x) => x.key === c) || agg([]);
      const plan = D.budgets.reduce(
        (n, [p, k, v]) => n + (p >= periods[lo] && p <= periods[s.hi] && k === c ? v : 0),
        0,
      );
      return { ...g, cat: c, plan, used: pct(g.net, plan), diff: g.net - plan };
    })
    .sort((a, b) => b.used - a.used);
}
function listPage() {
  let rr = forFocus(rows),
    old = forFocus(prior),
    title = pages[s.page],
    choices = [],
    desc = "",
    defs = standard;
  if (s.page === "review") {
    rr = rr.filter((r) => r.bits);
    old = old.filter((r) => r.bits);
    desc = "Select a payment for the evidence and review status.";
    choices = ["Open", "Reviewed", ...reasonNames];
    defs = [
      ["flag", "Flagged", "flag", fmt],
      ["gross", "Flagged value", "spend", short],
      ["active", "Customers", "accounts", fmt],
      ["avg", "Mean net spend", "payments", short],
    ];
  } else if (s.page === "payments") {
    desc = "Select any row to inspect the payment.";
    choices = ["Approved", "Declined", "Refunded", "Partial refund", "Flagged"];
    defs = [standard[0], standard[1], ["refund", "Refunds", "spend", short], standard[3]];
  } else if (s.page === "budgets") {
    desc = "Category plans cover all cities, methods and segments.";
  } else desc = "Select a row to explore its transactions.";
  const search = `<div class="tools"><input type="search" id="search" value="${esc(q)}" aria-label="Search table" placeholder="Search ${s.page === "review" ? "payments" : title.toLowerCase()}…">${choices.length ? '<select id="status" aria-label="Status">' + option("", "All statuses", status) + choices.map((c) => option(c, c, status)).join("") + "</select>" : ""}</div>`;
  $("view").innerHTML =
    metrics(rr, old, defs) +
    `<article class="panel">${head(title, desc, search)}<div id="results"></div></article>`;
  if (s.page === "budgets" && isNarrow()) {
    $("view").innerHTML =
      `<article class="panel empty">Plans are set at category level. Clear city, method and segment filters to compare against budget.<br><br><button id="clearNarrow">Show category budgets</button></article>`;
    viewList = [];
    return;
  }
  if (s.page === "budgets") tableData = budgets();
  else if (s.page === "merchants" || s.page === "accounts") {
    const mm = s.page === "merchants";
    tableData = group(rr, mm ? "mid" : "acc").map((g) => ({
      ...g,
      name: mm ? g.first.merchant : accCode(g.key),
      cat: g.first.cat,
      city: g.first.city,
      segment: g.first.segment,
      last: g.rr.at(-1).time.slice(0, 10),
    }));
  } else tableData = rr.slice().reverse();
  $("search").oninput = (e) => {
    q = e.target.value;
    pageNo = 0;
    table();
  };
  if ($("status"))
    $("status").onchange = (e) => {
      status = e.target.value;
      pageNo = 0;
      table();
    };
  table();
}
function columns() {
  const net = ["net", "Net spend", (r) => "<b>" + money(r.net) + "</b>"],
    count = ["count", "Attempts", (r) => fmt(r.count)],
    amt = ["amount", "Amount", (r) => money(r.amount)];
  const rate = ["rate", "Approval", (r) => percent(r.rate)],
    flag = ["flag", "Flags"],
    name = ["name", s.page === "accounts" ? "Customer" : "Merchant", (r) => "<b>" + esc(r.name) + "</b>"];
  if (s.page === "merchants")
    return [
      name,
      ["cat", "Category"],
      net,
      count,
      ["active", "Customers"],
      rate,
      ["refundPct", "Refund rate", (r) => percent(r.refundPct)],
      flag,
    ];
  if (s.page === "accounts")
    return [
      name,
      ["segment", "Segment"],
      ["city", "City"],
      net,
      count,
      rate,
      ["last", "Last attempt"],
      flag,
    ];
  if (s.page === "budgets")
    return [
      ["cat", "Category"],
      net,
      ["plan", "Budget", (r) => money(r.plan)],
      ["diff", "Variance", (r) => badge(money(r.diff), r.diff > 0 ? "down" : "up")],
      ["used", "Used", (r) => percent(r.used)],
      [
        "usedBar",
        "Utilisation",
        (r) =>
          `<div class="track"><span class="${r.used > 100 ? "over" : ""}" style="width:${Math.min(100, r.used)}%"></span></div>`,
      ],
    ];
  const common = [
    ["id", "Payment", (r) => "<b>" + payCode(r.id) + "</b>"],
    ["time", "Date & time"],
    ["merchant", "Merchant"],
    ["acc", "Customer", (r) => accCode(r.acc)],
  ];
  return s.page === "review"
    ? [
        ...common,
        amt,
        ["bits", "Signal", (r) => reasons(r).join(" · ")],
        ["mark", "Review", (r) => badge(mark(r), reviewed.has(r.id) ? "up" : "down")],
      ]
    : [
        ...common,
        ["method", "Method"],
        amt,
        ["refund", "Refund", (r) => money(r.refund)],
        ["status", "Status", (r) => badge(statusName(r), !r.ok ? "down" : r.refund ? "" : "up")],
        ["bits", "Review", (r) => (r.bits ? mark(r) : "—")],
      ];
}
function table() {
  let cols = columns(),
    txt = q.trim().toLowerCase();
  viewList = tableData.filter((r) => {
    if (
      status &&
      !(s.page === "review"
        ? mark(r) === status || reasons(r).includes(status)
        : status === "Flagged"
          ? r.bits
          : status === "Approved"
            ? r.ok
            : statusName(r) === status)
    )
      return false;
    if (!txt) return true;
    return [
      r.cat,
      r.name,
      r.segment,
      r.city,
      r.merchant,
      r.method,
      r.time,
      r.id && payCode(r.id),
      r.acc && accCode(r.acc),
      r.bits && reasons(r).join(" "),
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase()
      .includes(txt);
  });
  const getter = (r) =>
    sortKey === "status"
      ? statusName(r)
      : sortKey === "mark"
        ? mark(r)
        : sortKey === "usedBar"
          ? r.used
          : r[sortKey];
  if (sortKey)
    viewList.sort((a, b) => {
      const x = getter(a),
        y = getter(b);
      return dir * (x > y ? 1 : x < y ? -1 : 0);
    });
  const size = 12,
    n = viewList.length;
  pageNo = Math.max(0, Math.min(pageNo, Math.ceil(n / size) - 1));
  const start = pageNo * size;
  $("results").innerHTML =
    `<div class="scroll"><table><thead><tr>${cols.map(([k, name]) => `<th><button data-sort="${k}">${name}${k === sortKey ? (dir === 1 ? " ↑" : " ↓") : ""}</button></th>`).join("")}</tr></thead>
 <tbody>${viewList
   .slice(start, start + size)
   .map(
     (r, j) =>
       `<tr class="clickable" tabindex="0" data-row="${start + j}">${cols.map(([k, , fn]) => "<td>" + (fn ? fn(r) : esc(r[k])) + "</td>").join("")}</tr>`,
   )
   .join("")}</tbody></table></div>
 ${n ? "" : '<div class="empty">No matching records. Try a broader filter.</div>'}
 <div class="pager"><span>${n ? fmt(start + 1) + "–" + fmt(Math.min(start + size, n)) + " of " + fmt(n) : "0 records"}</span><div class="row"><button data-step="-1" ${!start ? "disabled" : ""}>Previous</button><button data-step="1" ${start + size >= n ? "disabled" : ""}>Next</button></div></div>`;
}
function modal(title, html) {
  $("dialogTitle").textContent = title;
  $("inside").innerHTML = html;
  if (!$("dialog").open) $("dialog").showModal();
  $("dialog").scrollTop = 0;
}
const kv = (k, v) => `<div class="spread"><span>${esc(k)}</span><b>${esc(v)}</b></div>`;
function inspect(r) {
  const hints = [];
  if (r.bits & 1)
    hints.push("Same account, merchant and amount as an approved payment " + r.gap + " seconds earlier.");
  if (r.bits & 2)
    hints.push(
      "This ticket was " +
        (r.amount / r.typical).toFixed(1) +
        "× the account’s prior category average of " +
        money(r.typical) +
        ".",
    );
  if (r.bits & 4) hints.push("Four attempts from this account within " + r.span + " seconds.");
  modal(
    payCode(r.id),
    `<h2>${esc(r.merchant)}</h2><p>${esc(r.cat)} · ${r.time} IST</p>
 ${kv("Customer", accCode(r.acc) + " · " + r.city)}${kv("Method", r.method)}${kv("Status", statusName(r))}${kv("Attempted amount", money(r.amount))}${kv("Refund", money(r.refund))}${kv("Net spend", money(r.net))}
 ${hints.length ? `<div class="reason"><b>${reasons(r).join(" · ")}</b>${hints.map((t) => "<p>" + t + "</p>").join("")}</div><small>Review signals are for investigation only. Status is local to this browser.</small>` : ""}
 <div class="actions"><button data-customer="${r.acc}">Customer history</button>${hints.length ? `<button class="primary" data-toggle="${r.id}">${reviewed.has(r.id) ? "Reopen" : "Mark reviewed"}</button>` : ""}</div>`,
  );
}
function detail(k, v, name) {
  const list = rows.filter((r) => r[k] === v),
    a = agg(list),
    items = group(list, "cat");
  modal(
    name,
    `<p>${range(lo, s.hi)} · ${fmt(a.count)} transactions</p>
 ${kv("Net spend", money(a.net))}${kv("Average per approval", money(a.avg))}${kv("Approval rate", percent(a.rate))}${kv("Refunds", money(a.refund))}${kv("Flagged payments", a.flag)}
 <br><h3>Top categories</h3>${items
   .slice(0, 4)
   .map((g) => kv(g.key, money(g.net)))
   .join("")}
 <div class="actions"><button id="drill" class="primary">View transactions</button></div>`,
  );
  $("drill").onclick = () => {
    $("dialog").close();
    reset();
    s.page = "payments";
    focus = { k, v, name };
    render();
    window.scrollTo(0, 0);
  };
}
function pickDates() {
  const opts = (i) => periods.map((p, j) => option(j, label(j, true), i)).join("");
  modal(
    "Reporting period",
    `<label>From<select id="from">${opts(lo)}</select></label><label>Through<select id="through">${opts(s.hi)}</select></label><small>Comparisons use the immediately preceding period of equal length.</small><div class="actions"><button id="allTime">All months</button><button id="apply" class="primary">Apply dates</button></div>`,
  );
  $("allTime").onclick = () => {
    $("from").value = 0;
    $("through").value = periods.length - 1;
  };
  $("apply").onclick = () => {
    const l = +$("from").value,
      h = +$("through").value;
    if (l > h) {
      $("from").setCustomValidity("Choose a start month before or equal to the end month.");
      $("from").reportValidity();
      return;
    }
    s.n = h - l + 1;
    s.hi = h;
    pageNo = 0;
    $("dialog").close();
    render();
  };
}
function pickFilters() {
  modal(
    "Filter payments",
    Object.entries(keys)
      .map(
        ([k, n]) =>
          `<label>${n}<select id="f_${k}">${option("", "All", s.filters[k])}${[
            ...new Set(data.map((r) => r[k])),
          ]
            .sort()
            .map((v) => option(v, v, s.filters[k]))
            .join("")}</select></label>`,
      )
      .join("") +
      '<div class="actions"><button id="clear">Clear filters</button><button id="apply" class="primary">Apply filters</button></div>',
  );
  function apply(clear) {
    s.filters = {};
    if (!clear) for (const k of Object.keys(keys)) if ($("f_" + k).value) s.filters[k] = $("f_" + k).value;
    reset();
    $("dialog").close();
    render();
  }
  $("clear").onclick = () => apply(true);
  $("apply").onclick = () => apply(false);
}
function download() {
  const view = s.page;
  if (view === "budgets" && isNarrow()) {
    pickFilters();
    return;
  }
  let hdr, body;
  if (view === "overview") {
    hdr = [
      "month",
      "attempts",
      "approved",
      "active_accounts",
      "gross_inr",
      "refund_inr",
      "net_inr",
      "flags",
      "growth_pct",
    ];
    body = monthlyData().map((a) => [
      a.period,
      a.count,
      a.paid,
      a.active,
      a.gross / 100,
      a.refund / 100,
      a.net / 100,
      a.flag,
      a.growth?.toFixed(2) ?? "",
    ]);
  } else if (view === "merchants" || view === "accounts") {
    hdr = [
      view === "accounts" ? "account" : "merchant",
      "segment_or_category",
      "attempts",
      "approvals",
      "customers",
      "net_inr",
      "refund_inr",
      "flags",
    ];
    body = viewList.map((g) => [
      g.name,
      view === "accounts" ? g.segment : g.cat,
      g.count,
      g.paid,
      g.active,
      g.net / 100,
      g.refund / 100,
      g.flag,
    ]);
  } else if (view === "budgets") {
    hdr = ["category", "net_inr", "plan_inr", "variance_inr", "used_pct"];
    body = viewList.map((g) => [g.cat, g.net / 100, g.plan / 100, g.diff / 100, g.used.toFixed(2)]);
  } else {
    hdr = [
      "payment",
      "timestamp_ist",
      "account",
      "segment",
      "city",
      "merchant",
      "category",
      "method",
      "amount_inr",
      "status",
      "refund_inr",
      "net_inr",
      "signals",
      "review",
    ];
    body = viewList.map((r) => [
      payCode(r.id),
      r.time,
      accCode(r.acc),
      r.segment,
      r.city,
      r.merchant,
      r.cat,
      r.method,
      r.amount / 100,
      statusName(r),
      r.refund / 100,
      r.net / 100,
      reasons(r).join(" | "),
      r.bits ? mark(r) : "",
    ]);
  }
  const csv = [hdr, ...body]
    .map((row) => row.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(","))
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8;" }));
  a.download = `FinZow-${view}-${periods[lo]}-${periods[s.hi]}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}

document.addEventListener("click", (e) => {
  const el = e.target.closest("button,[data-id],[data-cat],[data-row],[data-merchant]");
  if (!el) return;
  const d = el.dataset;
  if (d.page) go(d.page);
  if (d.metric) {
    s.metric = d.metric;
    drawChart();
  }
  if (d.cat) {
    s.filters.cat = d.cat;
    reset();
    render();
  }
  if (d.remove) {
    if (d.remove === "focus") focus = null;
    else delete s.filters[d.remove];
    pageNo = 0;
    render();
  }
  if (d.id) inspect(byId.get(+d.id));
  if (d.merchant) detail("mid", +d.merchant, D.merchants[d.merchant][0]);
  if (d.customer) detail("acc", +d.customer, accCode(d.customer));
  if (d.row !== undefined) {
    const r = viewList[+d.row];
    if (s.page === "merchants") detail("mid", r.key, r.name);
    else if (s.page === "accounts") detail("acc", r.key, r.name);
    else if (s.page === "budgets") detail("cat", r.cat, r.cat);
    else inspect(r);
  }
  if (d.toggle) {
    const id = +d.toggle;
    if (reviewed.has(id)) reviewed.delete(id);
    else reviewed.add(id);
    try {
      localStorage.setItem(storageKey, JSON.stringify([...reviewed]));
    } catch {
      stored = false;
    }
    $("dialog").close();
    render();
  }
  if (d.sort) {
    dir = sortKey === d.sort ? -dir : 1;
    sortKey = d.sort;
    pageNo = 0;
    table();
  }
  if (d.step) {
    pageNo += Number(d.step);
    table();
  }
  if (el.id === "clearNarrow") {
    for (const k of ["segment", "method", "city"]) delete s.filters[k];
    render();
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") document.body.classList.remove("opened");
  if (e.key === "Enter" && e.target.classList.contains("clickable")) e.target.click();
});
$("dataset").innerHTML = esc(D.label) + "<span>" + range(0, periods.length - 1) + "</span>";
$("info").innerHTML = icon("info") + "Metric guide";
$("info").onclick = () =>
  modal(
    "Metric guide",
    `<p><b>${esc(D.label)}</b> · ${fmt(data.length)} commercial payment attempts. The report uses INR and local India time.</p>
<p><b>Net spend</b> equals approved amounts less full and partial refunds. Declined payments contribute zero. ₹1 L equals ₹1 lakh and ₹1 Cr equals ₹1 crore.</p>
<p><b>Transactions</b> include all attempts. Approval rate divides approvals by attempts. Active customers have at least one approval. Refund rate divides refunded value by gross approved value.</p>
<p><b>Comparisons</b> use the preceding equal period. Changes in rates use percentage points (pp). Hover over the trend to see changes between adjacent months.</p>
<p><b>Review queue</b> checks for repeat payments within five minutes, unusually large tickets, and bursts of four attempts within ten minutes. Open a row to see the details. Review status is browser-local.</p>
<p><b>Exports</b> contain monthly totals on Overview and all matching rows on other pages. Search and status filters apply to the table. Summary cards use the report dates and filters.</p>`,
  );
$("date").onclick = pickDates;
$("filter").onclick = pickFilters;
$("download").onclick = download;
$("menu").innerHTML = icon("menu");
$("menu").onclick = () => document.body.classList.add("opened");
$("shade").onclick = () => document.body.classList.remove("opened");
$("close").innerHTML = icon("close");
$("close").onclick = () => $("dialog").close();
window.addEventListener("resize", drawChart);
render();

function monthlyData() {
  let previous = lo ? agg(data.filter((r) => r.idx === lo - 1 && matches(r))).net : 0;
  return periods.slice(lo, s.hi + 1).map((period, i) => {
    const a = agg(rows.filter((r) => r.idx === lo + i));
    const growth = pct(a.net - previous, previous);
    previous = a.net;
    return { ...a, period, growth };
  });
}
function monthlyDetails() {
  const items = monthlyData()
    .reverse()
    .map(
      (r) =>
        `<tr><td>${r.period}</td><td>${fmt(r.count)}</td><td>${money(r.net)}</td><td>${badge(r.growth == null ? "—" : (r.growth > 0 ? "+" : "") + percent(r.growth, 2), r.growth == null ? "" : r.growth >= 0 ? "up" : "down")}</td></tr>`,
    )
    .join("");
  modal(
    "Monthly growth",
    `<p>Change in net spend from the previous calendar month. A dash indicates a missing or zero baseline.</p><div class="scroll"><table><thead><tr><th>Month</th><th>Attempts</th><th>Net spend</th><th>Growth</th></tr></thead><tbody>${items}</tbody></table></div><div class="actions"><button id="monthlyCsv" class="primary">Export months</button></div>`,
  );
  $("monthlyCsv").onclick = download;
}
