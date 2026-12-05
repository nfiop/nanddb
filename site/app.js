// The parts browser: loads database.json (and, when a part is opened, provenance.json)
// written beside this page by utils/build_site.py. Filters, sort order and the open
// part are kept in the URL, so a view can be linked to.
"use strict";

const NA = "n/a";
const S = { rows: [], cols: {}, meta: {}, prov: null, provLoading: null, sort: { key: "vendor", dir: 1 }, all: false, shown: [] };
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const blank = (v) => v === null || v === undefined || v === "";
const isNA = (v) => v === NA;

// ------------------------------------------------------------------ formatting
function bits(totalBytes) {
  if (blank(totalBytes) || isNA(totalBytes)) return "";
  const b = totalBytes * 8;
  for (const [unit, size] of [["Tbit", 2 ** 40], ["Gbit", 2 ** 30], ["Mbit", 2 ** 20], ["Kbit", 2 ** 10]]) {
    if (b >= size) return `${+(b / size).toFixed(2)} ${unit}`;
  }
  return `${b} bit`;
}

function cell(v) {
  if (blank(v)) return "";
  if (isNA(v)) return `<span class="na" title="Does not apply to this part">n/a</span>`;
  return esc(v);
}

// Two values shown as one ("2.7–3.6", "2048 + 64"): n/a only when both are.
function pair(a, b, sep) {
  if (isNA(a) && isNA(b)) return cell(NA);
  if (blank(a) && blank(b)) return "";
  return `${blank(a) || isNA(a) ? "?" : esc(a)}${sep}${blank(b) || isNA(b) ? "?" : esc(b)}`;
}

const num = (v) => (blank(v) || isNA(v) ? null : +v);

// "8 / 512 · on-chip": the ECC strength, and whether the part runs it itself
function ecc(r) {
  const on = r.on_chip_ecc === "yes" ? ` <span class="muted">on-chip</span>` : "";
  if (blank(r.ecc_bits)) return on ? `<span class="muted">on-chip</span>` : "";
  return `${esc(r.ecc_bits)} / ${blank(r.ecc_step_b) ? "?" : esc(r.ecc_step_b)}${on}`;
}

// The compact view's columns: label, how to show a part's value, what to sort by.
const COMPACT = [
  { key: "vendor", label: "Vendor" },
  { key: "device_name", label: "Part number", cls: "mono part" },
  { key: "interface", label: "Interface" },
  { key: "bus_width", label: "Width" },
  { key: "cell_type", label: "Cell" },
  { key: "density", label: "Density", show: (r) => (blank(r.total_size_b) ? cell(r.datasheet_capacity) : bits(r.total_size_b)), sortv: (r) => num(r.total_size_b), cls: "num", title: "total_size_b (datasheet_capacity where it is missing)" },
  { key: "vcc", label: "Vcc (V)", show: (r) => pair(r.vcc_min_v, r.vcc_max_v, "–"), sortv: (r) => num(r.vcc_max_v), cls: "num", title: "vcc_min_v – vcc_max_v" },
  { key: "page", label: "Page + spare", show: (r) => pair(r.page_size_b, r.oob_size_b, " + "), sortv: (r) => num(r.page_size_b), cls: "num", title: "page_size_b + oob_size_b, in bytes" },
  { key: "pages_per_block", label: "Pages/block", cls: "num" },
  { key: "block_count", label: "Blocks", cls: "num" },
  { key: "ecc", label: "ECC", show: (r) => ecc(r), sortv: (r) => num(r.ecc_bits), cls: "num", title: "ecc_bits / ecc_step_b, and on_chip_ecc" },
  { key: "id_bytes", label: "ID bytes", cls: "mono" },
  { key: "package", label: "Package", cls: "wrap" },
];

function columns() {
  if (!S.all) return COMPACT;
  return Object.keys(S.rows[0]).map((k) => ({
    key: k, label: k, code: true,
    cls: (k === "device_name" ? "mono part" : k === "id_bytes" ? "mono" : S.cols[k] && S.cols[k].type.startsWith("number") ? "num" : k === "notes" || k === "package" ? "wrap" : ""),
  }));
}

const showv = (c, r) => (c.show ? c.show(r) : cell(r[c.key]));
function sortv(c, r) {
  if (c.sortv) return c.sortv(r);
  const v = r[c.key];
  return blank(v) || isNA(v) ? null : v;
}

// ------------------------------------------------------------------ filtering
const norm = (s) => String(s || "").toUpperCase().replace(/[^0-9A-Z]/g, "");

function matches(r, f) {
  if (f.vendor && r.vendor !== f.vendor) return false;
  if (f.interface && r.interface !== f.interface) return false;
  if (f.cell && r.cell_type !== f.cell) return false;
  if (f.width && r.bus_width !== f.width) return false;
  if (f.density && String(r.total_size_b) !== f.density) return false;
  if (f.id && (blank(r.id_bytes) || isNA(r.id_bytes))) return false;
  if (f.q) {
    const q = norm(f.q);
    const ids = /^\s*([0-9a-f]{2}\s*)+$/i.test(f.q) ? norm(r.id_bytes).startsWith(q) : false;
    if (!(norm(r.device_name).includes(q) || ids || String(r.package || "").toUpperCase().includes(f.q.trim().toUpperCase()))) return false;
  }
  return true;
}

function filters() {
  return {
    q: $("q").value, vendor: $("f-vendor").value, interface: $("f-interface").value, cell: $("f-cell").value,
    density: $("f-density").value, width: $("f-width").value, id: $("f-id").checked,
  };
}

// ------------------------------------------------------------------ table
function render() {
  const f = filters();
  const cols = columns();
  const sc = cols.find((c) => c.key === S.sort.key) || cols[0];
  const rows = S.rows.filter((r) => matches(r, f));
  rows.sort((a, b) => {
    const x = sortv(sc, a), y = sortv(sc, b);
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;   // unknown last
    const d = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true });
    return d * S.sort.dir || a.device_name.localeCompare(b.device_name, undefined, { numeric: true });
  });
  S.shown = rows;

  $("parts").querySelector("thead").innerHTML = "<tr>" + cols.map((c) => {
    const on = c.key === sc.key;
    const help = c.title || (S.cols[c.key] ? S.cols[c.key].html.replace(/<[^>]+>/g, "") : "");
    return `<th scope="col" class="${(c.cls || "").includes("num") ? "num" : ""}" aria-sort="${on ? (S.sort.dir > 0 ? "ascending" : "descending") : "none"}">` +
      `<button type="button" data-key="${esc(c.key)}" title="${esc(help)}">${c.code ? `<code>${esc(c.label)}</code>` : esc(c.label)}` +
      `<span class="arrow" aria-hidden="true">${on ? (S.sort.dir > 0 ? "▲" : "▼") : ""}</span></button></th>`;
  }).join("") + "</tr>";

  $("parts").querySelector("tbody").innerHTML = rows.map((r, i) => "<tr>" + cols.map((c) => {
    if (c.key === "device_name") {
      return `<td class="${c.cls}"><a href="${esc(partURL(r))}" data-i="${i}">${esc(r.device_name)}</a></td>`;
    }
    const v = showv(c, r);
    const t = c.cls && c.cls.includes("wrap") && !blank(r[c.key]) ? ` title="${esc(r[c.key])}"` : "";
    return `<td class="${c.cls || ""}"${t}>${v}</td>`;
  }).join("") + "</tr>").join("");

  $("empty").hidden = rows.length > 0;
  $("count").textContent = rows.length === S.rows.length ? `${rows.length} parts` : `${rows.length} of ${S.rows.length} parts`;
  $("toggle-cols").setAttribute("aria-pressed", String(S.all));
  $("toggle-cols").textContent = S.all ? "Fewer columns" : "All columns";
  saveURL();
}

// ------------------------------------------------------------------ URL state
function partURL(r) {
  const u = new URL(location.href);
  u.searchParams.set("part", `${r.vendor}/${r.device_name}`);
  return u.pathname + u.search;
}

function saveURL(part) {
  const f = filters();
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v) u.set(k, v === true ? "1" : v);
  if (S.all) u.set("cols", "all");
  if ($("lk-id").value.trim()) u.set("id_lookup", $("lk-id").value.trim());
  if (S.sort.key !== "vendor" || S.sort.dir !== 1) u.set("sort", (S.sort.dir < 0 ? "-" : "") + S.sort.key);
  const open = part !== undefined ? part : new URLSearchParams(location.search).get("part");
  if (open) u.set("part", open);
  const s = u.toString();
  history.replaceState(null, "", location.pathname + (s ? "?" + s : ""));
}

function loadURL() {
  const u = new URLSearchParams(location.search);
  $("q").value = u.get("q") || "";
  for (const [k, id] of [["vendor", "f-vendor"], ["interface", "f-interface"], ["cell", "f-cell"], ["density", "f-density"], ["width", "f-width"]]) {
    $(id).value = u.get(k) || "";
  }
  $("f-id").checked = u.get("id") === "1";
  if (u.get("id_lookup")) { $("lk-id").value = u.get("id_lookup"); $("lookup").open = true; }
  S.all = u.get("cols") === "all";
  const s = u.get("sort");
  if (s) S.sort = { key: s.replace(/^-/, ""), dir: s.startsWith("-") ? -1 : 1 };
  return u.get("part");
}

// ------------------------------------------------------------------ detail view
function loadProvenance() {
  if (!S.provLoading) {
    S.provLoading = fetch("provenance.json").then((r) => (r.ok ? r.json() : null)).catch(() => null).then((p) => (S.prov = p));
  }
  return S.provLoading;
}

const repoFile = (path) => `https://github.com/${S.meta.repo}/blob/${S.meta.branch}/${path}`;

function sourceText(f, files) {
  const [, , replaced, file, rev, page, rule] = f;
  const name = files[file];
  let s = name === "calculated" ? "Calculated" : `<span class="file">${esc(name)}</span>${rev ? ` (${esc(rev)})` : ""}${page ? `, page ${esc(page)}` : ""}`;
  s += rule ? `: ${esc(rule)}` : "";
  if (replaced) s += ` <span class="replaced">(replaced ${esc(replaced)})</span>`;
  return s;
}

function renderDetail(r) {
  const p = S.prov && S.prov.parts[`${r.vendor}\t${r.device_name}`];
  const files = S.prov ? S.prov.files : [];
  let h = "";
  if (!S.prov) {
    h += `<p class="d-note">${S.provLoading ? "Loading where each value came from…" : ""}</p>`;
  } else if (p && p.d.length) {
    h += `<div class="d-datasheets"><h3>Datasheet</h3><ul>` + p.d.map(([file, rev, how]) =>
      `<li><span class="file">${esc(files[file])}</span>${rev ? ` (${esc(rev)})` : ""}<span class="how">${esc(how)}</span></li>`).join("") + "</ul></div>";
  } else {
    h += `<p class="d-note">No datasheet is matched to this part.</p>`;
  }
  const bySection = {};
  for (const k of Object.keys(r)) {
    if (k === "vendor" || k === "device_name") continue;
    const sec = (S.cols[k] && S.cols[k].section) || "Other";
    (bySection[sec] = bySection[sec] || []).push(k);
  }
  for (const [sec, keys] of Object.entries(bySection)) {
    h += `<section><h3>${esc(sec)}</h3><dl>`;
    for (const k of keys) {
      const v = r[k];
      const fills = p ? p.f.filter((f) => f[0] === k) : [];
      let src = "";
      if (!blank(v) && S.prov) {
        src = fills.length
          ? fills.map((f) => `<p class="src">${sourceText(f, files)}</p>`).join("")
          : `<p class="src">From the source the part was added from (<a href="${esc(repoFile("vendors.csv"))}">vendors.csv</a>)</p>`;
      }
      const help = S.cols[k] ? `<span class="help">${S.cols[k].html}</span>` : "";
      const extra = k === "total_size_b" && !blank(v) && !isNA(v) ? ` <span class="muted">(${bits(v)})</span>` : "";
      h += `<div class="d-row"><dt><code>${esc(k)}</code>${help}</dt><dd><span class="val">${cell(v)}${extra}</span>${src}</dd></div>`;
    }
    h += "</dl></section>";
  }
  $("d-body").innerHTML = h;
}

function openPart(r) {
  if (!r) return;
  $("d-vendor").textContent = r.vendor;
  $("d-part").textContent = r.device_name;
  renderDetail(r);
  saveURL(`${r.vendor}/${r.device_name}`);
  if (!$("detail").open) $("detail").showModal();
  $("d-body").scrollTop = 0;
  if (!S.prov) loadProvenance().then(() => { if ($("d-part").textContent === r.device_name) renderDetail(r); });
}

function findPart(key) {
  const i = key.indexOf("/");
  if (i < 0) return null;
  const v = key.slice(0, i), d = key.slice(i + 1);
  return S.rows.find((r) => r.vendor === v && r.device_name === d) || null;
}

// ------------------------------------------------------------------ ID lookup
// lookup.json (utils/build_site.py): maker codes, the classic device-code rule, and each
// part's status in the Linux reports.
const LINUX = {
  "supported": ["ok", "Linux: supported"], "name-only": ["ok", "Linux: probably supported (by name)"],
  "missing-id": ["no", "Linux: missing"], "id-differs": ["no", "Linux: missing (its entry is another die)"],
  "missing-noid": ["no", "Linux: probably missing"], "misdetected": ["no", "Linux: detected as another device"],
  "detected": ["ok", "Linux: detected (ID table)"], "detected-differently": ["no", "Linux: detected, other geometry"],
};

function parseId(s) {
  const t = s.replace(/0x/gi, " ").replace(/[^0-9a-f]/gi, " ").trim();
  if (!t) return [];
  const parts = t.split(/\s+/);
  const bytes = parts.length === 1 && parts[0].length > 2 ? parts[0].match(/../g) || [] : parts;
  return bytes.every((b) => /^[0-9a-f]{1,2}$/i.test(b)) ? bytes.map((b) => b.toUpperCase().padStart(2, "0")) : null;
}

function linuxText(r) {
  const st = S.lookup && S.lookup.linux[`${r.vendor}\t${r.device_name}`];
  if (st && LINUX[st[0]]) {
    const [cls, txt] = LINUX[st[0]];
    return `<span class="lin-${cls}">${txt}</span>${st[1] ? ` <span class="muted">(${esc(st[1])})</span>` : ""}`;
  }
  if (r.interface === "parallel" && !blank(r.onfi_version) && !isNA(r.onfi_version)) return `<span class="lin-ok">Linux: reads its ONFI parameter page</span>`;
  return "";
}

function classic(code) {
  const L = S.lookup;
  const hi = code >> 4, lo = code & 15;
  if (!(hi in L.kind) || !(lo in L.size) || (hi === 15 && lo !== 1 && lo !== 2) || (hi === 13 && (lo === 1 || lo === 2))) return null;
  const [v, w] = L.kind[hi];
  return `${L.size[lo]} MiB per chip enable, ${v} V, ${w}`;
}

function renderLookup() {
  const out = $("lk-out");
  const id = parseId($("lk-id").value);
  if (id === null) { out.innerHTML = `<p class="lk-note">Type hex bytes, e.g. <code>EF AA 21</code>.</p>`; return; }
  if (id.length < 2) { out.innerHTML = id.length ? `<p class="lk-note">Add the device byte (at least two bytes).</p>` : ""; return; }
  const hits = [];
  for (const r of S.rows) {
    if (blank(r.id_bytes) || isNA(r.id_bytes)) continue;
    const db = r.id_bytes.split(" ");
    const n = Math.min(db.length, id.length);
    if (n < 2 || db.slice(0, n).join(" ") !== id.slice(0, n).join(" ")) continue;
    hits.push({ r, n, kind: db.length === id.length ? "the same ID" : db.length < id.length ? `the first ${n} bytes (the database has ${db.length})` : `the ${n} bytes typed (the database has ${db.length})` });
  }
  hits.sort((a, b) => b.n - a.n || a.r.vendor.localeCompare(b.r.vendor) || a.r.device_name.localeCompare(b.r.device_name, undefined, { numeric: true }));
  let h = "";
  const makers = (S.lookup && S.lookup.makers[id[0]]) || [];
  h += `<p class="lk-note">Maker code <code>${id[0]}</code>: ${makers.length ? esc(makers.join(", ")) : "not a maker code of the database's vendors"}.`;
  // the classic device-code table is for parallel chips: not shown when every match is SPI
  if (S.lookup && !S.lookup.own_codes.includes(id[0]) && !(hits.length && hits.every((x) => (x.r.interface || "").startsWith("SPI")))) {
    const c = classic(parseInt(id[1], 16));
    if (c) h += ` If it is a parallel chip, the classic device code <code>${id[1]}</code> means ${c}.`;
  }
  h += "</p>";
  if (!hits.length) {
    h += `<p class="lk-note">No part in the database has this ID.</p>`;
  } else {
    h += `<p class="lk-note">${hits.length} part${hits.length > 1 ? "s" : ""} with a matching ID${hits.length > 50 ? " (the first 50 shown)" : ""}:</p>`;
    h += `<div class="lk-table"><table><thead><tr><th>Part</th><th>ID bytes</th><th>Matches</th><th>Density</th><th>Interface</th><th>Linux</th></tr></thead><tbody>`;
    for (const { r, n, kind } of hits.slice(0, 50)) {
      const db = r.id_bytes.split(" ");
      const idHtml = `<span class="hit">${db.slice(0, n).join(" ")}</span>${db.length > n ? " " + db.slice(n).join(" ") : ""}`;
      h += `<tr><td><a href="${esc(partURL(r))}" data-lk="${esc(r.vendor + "/" + r.device_name)}"><span class="muted">${esc(r.vendor)}</span> <span class="mono">${esc(r.device_name)}</span></a></td>` +
        `<td class="mono">${idHtml}</td><td>${kind}</td><td>${blank(r.total_size_b) ? cell(r.datasheet_capacity) : bits(r.total_size_b)}</td>` +
        `<td>${esc(r.interface || "")}</td><td>${linuxText(r)}</td></tr>`;
    }
    h += "</tbody></table></div>";
  }
  out.innerHTML = h;
}

// ------------------------------------------------------------------ CSV of the shown parts
function csvOf(rows) {
  const keys = Object.keys(S.rows[0]);
  const q = (v) => (blank(v) ? "" : /[",\n\r]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  return [keys.join(","), ...rows.map((r) => keys.map((k) => q(r[k])).join(","))].join("\n") + "\n";
}

// ------------------------------------------------------------------ start
function fillSelect(id, values, label = (v) => v) {
  const sel = $(id);
  for (const v of values) sel.add(new Option(label(v), v));
}

const uniq = (xs) => [...new Set(xs.filter((x) => !blank(x) && !isNA(x)))];
const byText = (a, b) => String(a).localeCompare(String(b), undefined, { numeric: true });

async function start() {
  const get = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u}: HTTP ${r.status}`); return r.json(); });
  try {
    [S.rows, S.cols, S.meta] = await Promise.all([get("database.json"), get("columns.json"), get("meta.json")]);
    S.lookup = await get("lookup.json").catch(() => null);
  } catch (e) {
    $("summary").textContent = `The database couldn't be loaded (${e.message}).`;
    return;
  }
  $("repo-link").href = `https://github.com/${S.meta.repo}`;
  $("summary").innerHTML = `${S.meta.parts} raw NAND flash parts from ${S.meta.vendors} vendors, each value traced to the datasheet or vendor source it came from. ` +
    `Blank means not known yet; <span class="na">n/a</span> means it doesn't apply to the part. ` +
    `<span class="muted">Built ${esc(S.meta.built)} from commit <a href="https://github.com/${esc(S.meta.repo)}/commit/${esc(S.meta.commit)}"><code>${esc(S.meta.commit)}</code></a>.</span>`;

  fillSelect("f-vendor", uniq(S.rows.map((r) => r.vendor)).sort(byText));
  fillSelect("f-interface", uniq(S.rows.map((r) => r.interface)).sort(byText));
  fillSelect("f-cell", uniq(S.rows.map((r) => r.cell_type)).sort(byText));
  fillSelect("f-width", uniq(S.rows.map((r) => r.bus_width)).sort(byText));
  fillSelect("f-density", uniq(S.rows.map((r) => r.total_size_b)).sort((a, b) => a - b).map(String), (v) => bits(+v));

  const part = loadURL();
  render();
  if ($("lk-id").value) renderLookup();
  if (part) openPart(findPart(part));

  $("filters").addEventListener("input", render);
  $("filters").addEventListener("reset", () => setTimeout(render));
  $("toggle-cols").addEventListener("click", () => { S.all = !S.all; render(); });
  $("parts").querySelector("thead").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-key]");
    if (!b) return;
    const k = b.dataset.key;
    S.sort = { key: k, dir: S.sort.key === k ? -S.sort.dir : 1 };
    render();
  });
  $("parts").querySelector("tbody").addEventListener("click", (e) => {
    const a = e.target.closest("a[data-i]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    openPart(S.shown[+a.dataset.i]);
  });
  $("dl-filtered").addEventListener("click", (e) => {
    const a = e.currentTarget;
    if (a.href.startsWith("blob:")) URL.revokeObjectURL(a.href);
    a.href = URL.createObjectURL(new Blob([csvOf(S.shown)], { type: "text/csv" }));
  });
  $("lk-id").addEventListener("input", () => { renderLookup(); saveURL(); });
  $("lk-out").addEventListener("click", (e) => {
    const a = e.target.closest("a[data-lk]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    openPart(findPart(a.dataset.lk));
  });
  $("d-close").addEventListener("click", () => $("detail").close());
  $("detail").addEventListener("close", () => saveURL(""));
  $("detail").addEventListener("click", (e) => { if (e.target === $("detail")) $("detail").close(); });
  $("d-copy").addEventListener("click", () => {
    navigator.clipboard.writeText(location.href).then(() => {
      $("d-copy").textContent = "Copied";
      setTimeout(() => ($("d-copy").textContent = "Copy link"), 1500);
    });
  });
}

start();
