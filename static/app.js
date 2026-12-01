/* RSA Lab — front-end logic */
"use strict";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

async function post(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "request failed");
  return data;
}

function errBox(where, e) { $(where).innerHTML = `<p class="err">${esc(e.message)}</p>`; }
function spin(where) { $(where).innerHTML = `<span class="spin"></span>`; }
const kpi = (k, v, cls = "") => `<div class="kpi ${cls}"><div class="k">${k}</div><div class="v">${v}</div></div>`;

/* tabs */
document.querySelectorAll(".tab").forEach((t) =>
  t.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => x.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    $("panel-" + t.dataset.tab).classList.add("active");
  })
);

const App = {
  /* PHI */
  setPhi(p, q) { $("phi-p").value = p; $("phi-q").value = q; App.phi(); },

  async phi() {
    spin("phi-out");
    try {
      const d = await post("/api/phi", { p: $("phi-p").value, q: $("phi-q").value });
      const pretty = (s) => esc(s).replace(/phi/g, "φ").replace(/ x /g, " × ").replace(/ - /g, " − ").replace(/\^(\d+)/g, "<sup>$1</sup>");
      const stat = (k, v) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div></div>`;

      let html = `<div class="hero">
          <div><div class="hero-k">φ(${d.n})</div><div class="hero-v">${d.phi}</div></div>
          <div class="hero-side"><div class="hero-k">n = p × q</div><div class="fac">${d.p} × ${d.q}</div></div>
        </div>`;

      html += `<div class="stats">${stat("p", d.p)}${stat("q", d.q)}${stat("n", d.n)}</div>`;

      const lines = d.steps.map(pretty);
      lines[lines.length - 1] = lines[lines.length - 1].split(/-&gt;/).pop().trim() + `  ·  Δ = ${d.discriminant}`;
      html += `<div class="derive">${lines.map((l) => `<div${l.endsWith(`= ${d.phi}`) ? ' class="hl"' : ""}>${l}</div>`).join("")}</div>`;

      $("phi-out").innerHTML = html;
    } catch (e) { errBox("phi-out", e); }
  },

  /* KEYS */
  renderKeys(d) {
    const valid = d.valid;
    let html = `<div class="kpis">${kpi("n", d.n)}${kpi("φ(n)", d.phi)}${kpi("e", d.e, "violet")}${kpi("d", valid ? d.d : "—", valid ? "good" : "magenta")}</div>`;

    html += `<div class="label">Valid e</div><div class="chips">`;
    d.candidates.forEach((c) => (html += `<span class="pill ok chip-e" onclick="App.useE(${c})">${c}</span>`));
    html += `</div>`;

    if (!valid) {
      html += `<div class="note bad">gcd(e, φ) = ${d.gcd} — invalid e</div>`;
    } else {
      html += `<div class="keybox pub"><span class="tag">public</span> (${d.e}, ${d.n})</div>
        <div class="keybox priv"><span class="tag">private</span> (${d.d}, ${d.n})</div>
        <div class="btn-row" style="margin-top:14px">
          <button class="go ghost" onclick="App.sendToCrypt('${d.p}','${d.q}','${d.e}','${d.d}')">Use keys →</button>
        </div>`;
    }
    $("keys-out").innerHTML = html;

    if (d.table) {
      $("euclid-out").innerHTML = App.euclidTable(d.table, "d");
      $("euclid-card").style.display = "block";
    } else {
      $("euclid-card").style.display = "none";
    }
  },

  euclidTable(t, name) {
    let rows = "";
    t.rows.forEach((r) => {
      rows += `<tr><td>${r.q}</td><td>${r.r1}</td><td>${r.r2}</td><td>${r.r}</td><td>${r.t1}</td><td>${r.t2}</td><td class="hl">${r.t}</td></tr>`;
    });
    rows += `<tr class="final"><td>—</td><td>${t.final.r1}</td><td>${t.final.r2}</td><td>—</td><td>${t.final.t1}</td><td>${t.final.t2}</td><td>—</td></tr>`;
    return `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>q</th><th>r₁</th><th>r₂</th><th>r</th><th>t₁</th><th>t₂</th><th>t</th></tr></thead><tbody>${rows}</tbody></table></div>
       <div class="steps"><div>gcd = <b>${t.gcd}</b>${t.inverse !== null ? ` · ${name} = <b>${t.inverse}</b>` : " · no inverse"}</div></div>`;
  },

  /* key derivation shown above each encrypt/decrypt result */
  keySteps(k, need) {
    const pretty = (s) => esc(s).replace(/phi/g, "φ").replace(/ x /g, " × ").replace(/ - /g, " − ")
      .replace(/-&gt;/g, "→").replace(/\^(-?\d+)/g, "<sup>$1</sup>");
    let html = `<div class="label">Key (${need === "e" ? "public" : "private"})</div>`;
    html += `<div class="derive">${k.steps.map((l) => `<div>${pretty(l)}</div>`).join("")}</div>`;
    if (k.table) html += App.euclidTable(k.table, need);
    html += need === "e"
      ? `<div class="keybox pub"><span class="tag">public</span> (e, n) = (${k.e}, ${k.n})</div>`
      : `<div class="keybox priv"><span class="tag">private</span> (d, n) = (${k.d}, ${k.n})</div>`;
    return html;
  },

  keyInputs() {
    return { p: $("x-p").value, q: $("x-q").value, e: $("x-e").value, d: $("x-d").value };
  },

  useE(e) { $("k-e").value = e; App.keys(); },

  async keys() {
    spin("keys-out");
    try {
      const d = await post("/api/keys", { mode: "primes", p: $("k-p").value, q: $("k-q").value, e: $("k-e").value });
      App.renderKeys(d);
    } catch (e) { errBox("keys-out", e); $("euclid-card").style.display = "none"; }
  },

  async genKeys() {
    spin("keys-out");
    try {
      const d = await post("/api/keys", { mode: "generate", bits: $("k-bits").value });
      $("k-p").value = d.p; $("k-q").value = d.q; $("k-e").value = d.e;
      App.renderKeys(d);
    } catch (e) { errBox("keys-out", e); }
  },

  sendToCrypt(p, q, e, d) {
    $("x-p").value = p; $("x-q").value = q; $("x-e").value = e; $("x-d").value = d;
    document.querySelector('.tab[data-tab="crypt"]').click();
  },

  /* CRYPT */
  modpowSteps(s) {
    if (!s) return "";
    const rows = s.rows.map((r) => `<tr><td>${r.i}</td><td>${r.bit}</td><td style="text-align:left">${r.op}</td><td class="hl">${r.value}</td></tr>`).join("");
    return `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>i</th><th>bit</th><th style="text-align:left">${s.bits}</th><th>value</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${s.truncated ? '<p class="muted">truncated</p>' : ""}`;
  },

  async encrypt() {
    spin("enc-out");
    try {
      const d = await post("/api/encrypt", { message: $("c-msg").value, ...App.keyInputs() });
      $("enc-out").innerHTML = App.keySteps(d.key, "e") +
        `<div class="label">C = M<sup>${d.key.e}</sup> mod ${d.key.n}</div>
         <div class="keybox pub"><span class="tag">C</span> ${d.cipher.join(", ")}</div>
         ${App.modpowSteps(d.steps)}
         <div class="btn-row" style="margin-top:12px"><button class="go ghost" onclick="App.toDecrypt('${d.cipher.join(" ")}')">Decrypt →</button></div>`;
    } catch (e) { errBox("enc-out", e); }
  },

  toDecrypt(c) { $("d-c").value = c; App.decrypt(); },

  async decrypt() {
    spin("dec-out");
    try {
      const d = await post("/api/decrypt", { cipher: $("d-c").value, ...App.keyInputs() });
      let out = App.keySteps(d.key, "d") +
        `<div class="label">M = C<sup>${d.key.d}</sup> mod ${d.key.n}</div>
         <div class="keybox priv"><span class="tag">M</span> ${d.plain.join(", ")}</div>`;
      if (d.text) out += `<div class="keybox pub"><span class="tag">text</span> ${esc(d.text)}</div>`;
      out += App.modpowSteps(d.steps);
      $("dec-out").innerHTML = out;
    } catch (e) { errBox("dec-out", e); }
  },

  /* AUDIT */
  async audit() {
    spin("audit-out");
    try {
      const d = await post("/api/audit", { n: $("a-n").value, e: $("a-e").value, method: $("a-method").value });
      const r = d.result;
      let out = "";
      if (r.ok) {
        out += `<div class="kpis">${kpi("p", r.p)}${kpi("q", r.q)}${kpi("φ(n)", r.phi)}${kpi("d", r.d, "good")}</div>
          <div class="keybox priv"><span class="tag">private</span> (${r.d}, ${r.n})</div>`;
      } else {
        out += `<div class="note ok"><b>Secure</b> · ${esc(r.reason)}</div>`;
      }
      const log = d.trace.map((l) =>
        `<div class="ln"><span class="ms">${l.ms} ms</span><span class="lv ${l.level}">${l.level}</span><span class="tx">${esc(l.msg)}</span></div>`
      ).join("");
      if (log) out += `<div class="console">${log}</div>`;
      $("audit-out").innerHTML = out;
    } catch (e) { errBox("audit-out", e); }
  },

  async weak(kind) {
    spin("audit-out");
    try {
      const d = await post("/api/weakkey", { kind, bits: kind === "close" ? 40 : 36 });
      $("a-n").value = d.n; $("a-e").value = d.e; $("a-method").value = kind === "close" ? "fermat" : "auto";
      $("audit-out").innerHTML = "";
    } catch (e) { errBox("audit-out", e); }
  },
};

window.App = App;
window.addEventListener("DOMContentLoaded", () => { App.phi(); App.keys(); });
