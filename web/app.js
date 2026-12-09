/* Notepin Studio — interface (vanilla JS, no build step) */
"use strict";

const S = {
  data: null,
  sel: null,
  ui: {},              // per-recording form state
  pop: false,
  tab: "note",
  noteSel: {},         // recording id -> note id shown in preview
  sig: {},             // render signatures, to avoid clobbering inputs
  transcriptCache: {},
  support: {},         // recording id -> {files, vocabulary}
  speakers: {},        // recording id -> {diarized, speakers, timeline} (voices of a meeting/call)
  remote: null,        // tailscale status
  update: null,        // {supported, available, changes, current} from GitHub
};
const NARROW = window.matchMedia("(max-width: 1180px)");
const IS_REMOTE = !["127.0.0.1", "localhost"].includes(location.hostname);

const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const DTF = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });
const DTF_LONG = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const TF = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });
const NF1 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

const ICON = {
  logo: '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="3" y="13" width="4" height="6" rx="2" fill="#2F54C8"/><rect x="10" y="8" width="4" height="16" rx="2" fill="#2F54C8"/><rect x="17" y="4" width="4" height="24" rx="2" fill="#1C2333"/><rect x="24" y="10" width="4" height="12" rx="2" fill="#2F54C8"/></svg>',
  gear: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="10" cy="10" r="2.6"/><path d="M10 1.8v2.1M10 16.1v2.1M18.2 10h-2.1M3.9 10H1.8M15.8 4.2l-1.5 1.5M5.7 14.3l-1.5 1.5M15.8 15.8l-1.5-1.5M5.7 5.7 4.2 4.2"/></svg>',
  folder: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="M2.5 5.5a1.5 1.5 0 0 1 1.5-1.5h3.6l1.8 2h6.6a1.5 1.5 0 0 1 1.5 1.5v7.5a1.5 1.5 0 0 1-1.5 1.5H4a1.5 1.5 0 0 1-1.5-1.5z"/></svg>',
  phone: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5.5" y="2" width="9" height="16" rx="2"/><path d="M9 15h2"/></svg>',
  back: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M12.5 4.5 7 10l5.5 5.5"/></svg>',
  close: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M5 5l10 10M15 5 5 15"/></svg>',
  page: '<svg viewBox="0 0 64 80" fill="none" aria-hidden="true"><rect x="1" y="1" width="62" height="78" rx="4" fill="#fff" stroke="#CBD1DB"/><rect x="10" y="12" width="30" height="5" rx="2" fill="#2F54C8"/><rect x="10" y="24" width="44" height="3" rx="1.5" fill="#D9DDE5"/><rect x="10" y="31" width="40" height="3" rx="1.5" fill="#D9DDE5"/><rect x="10" y="42" width="44" height="14" rx="2" fill="#EAEFFC"/><rect x="10" y="62" width="36" height="3" rx="1.5" fill="#D9DDE5"/></svg>',
};

// ---------------- utils ----------------

async function api(path, opts = {}) {
  const init = { method: opts.method || (opts.body !== undefined ? "POST" : "GET"), headers: {} };
  if (opts.body !== undefined && !(opts.body instanceof FormData)) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  } else if (opts.body instanceof FormData) init.body = opts.body;
  const r = await fetch(path, init);
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error((data && data.detail) || `Erreur ${r.status}`);
  return data;
}

let toastTimer;
function toast(msg, err = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (err ? " err" : "");
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), err ? 6000 : 3000);
}

function fmtDur(ms) {
  if (!ms) return "durée inconnue";
  const s = Math.round(ms / 1000);
  if (s < 60) return `${s} s`;
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}
function clock(sec) {
  sec = Math.round(sec || 0);
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}
function ago(ts) {
  if (!ts) return "jamais";
  const d = Date.now() / 1000 - ts;
  if (d < 50) return "à l'instant";
  if (d < 3600) return `il y a ${Math.round(d / 60)} min`;
  if (d < 86400) return `il y a ${Math.round(d / 3600)} h`;
  return `il y a ${Math.round(d / 86400)} j`;
}
function dayLabel(ms) {
  const d = new Date(ms), now = new Date();
  const start = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(now) - start(d)) / 86400000);
  if (diff === 0) return "Aujourd'hui";
  if (diff === 1) return "Hier";
  const s = DTF.format(d);
  return s.charAt(0).toUpperCase() + s.slice(1);
}
function recTitle(r) {
  if (r.title) return r.title;
  if (r.course) return r.course;
  if (r.start_ms) return `Enregistrement de ${TF.format(new Date(r.start_ms))}`;
  return r.plaud_name || r.id;
}
const firstSentence = (t) => { const m = String(t || "").match(/^.*?[.!?](\s|$)/); return (m ? m[0] : t || "").trim(); };
const by = (k) => (a, b) => (b[k] || 0) - (a[k] || 0);

// ---------------- data access ----------------

const D = () => S.data;
const rec = (id) => D().recordings.find((r) => r.id === id);
const jobsOf = (rid) => D().jobs.filter((j) => j.recording_id === rid).sort((a, b) => b.id - a.id);
const activeJob = (rid, kinds) => jobsOf(rid).find((j) => kinds.includes(j.kind) && (j.status === "queued" || j.status === "running"));
const lastJob = (rid, kinds) => jobsOf(rid).find((j) => kinds.includes(j.kind));
const notesOf = (rid) => D().notes.filter((n) => n.recording_id === rid).sort(by("id"));
const activeCount = () => D().jobs.filter((j) => j.status === "queued" || j.status === "running").length;
const model = (k) => D().models.find((m) => m.key === k);
const skillLabel = (k) => (D().skills.find((s) => s.key === k) || {}).label || k;
const profileOf = (r) => {
  const ps = D().profiles || [];
  return ps.find((p) => p.key === (r && r.profile)) || ps.find((p) => p.key === D().settings.default_profile) || ps[0] || {};
};
// A profile may list its note types ("skills" in profiles.json); otherwise skills declare their profiles.
const skillsFor = (p) => D().skills.filter((s) => (Array.isArray(p.skills) ? p.skills.includes(s.key) : (s.profiles || ["cours"]).includes(p.key)));
function noteDefaults(r) {
  const st = D().settings, p = profileOf(r);
  const d = p.key === "cours" ? { skill: st.default_skill, format: st.default_format }
    : { skill: p.default_skill || st.default_skill, format: p.default_format || st.default_format };
  const list = skillsFor(p);
  if (list.length && !list.some((s) => s.key === d.skill)) d.skill = list[0].key;
  return d;
}
const writerOf = (k) => (D().writers || []).find((w) => w.key === k) || (D().writers || [])[0] || { key: "claude", label: "Claude", sub: "", ready: true };
const writerName = (k) => { const w = writerOf(k); return w.key === "api" ? `${(D().api_presets[w.preset] || {}).label || "API"}${w.model ? " · " + w.model : ""}` : `${w.label} (${w.sub.split(" (")[0]})`; };
const wantsVoices = (r) => (r.diarize === null || r.diarize === undefined ? !!profileOf(r).diarize : !!r.diarize);

function upsert(list, item, key = "id") {
  const i = list.findIndex((x) => x[key] === item[key]);
  if (i >= 0) list[i] = { ...list[i], ...item };
  else list.unshift(item);
}

function uiOf(rid) {
  const st = D().settings;
  if (!S.ui[rid]) {
    const r = rec(rid) || {};
    const nd = noteDefaults(r);
    S.ui[rid] = {
      lang: r.language || st.default_language,
      model: null,
      hotwords: r.hotwords || "",
      diarize: wantsVoices(r),
      thenNote: false,
      skill: nd.skill,
      format: nd.format,
      template: "",
      noteLang: st.note_language,
      instructions: "",
      editTranscript: false,
      editNote: false,
    };
  }
  return S.ui[rid];
}

function supports(m, lang) {
  if (m.role === "diarizer") return false;
  if (lang === "auto") return ["whisper", "nemotron_transcribe", "nemotron_asr", "parakeet", "qwen3_asr", "mock"].includes(m.family);
  return m.langs.includes("*") || m.langs.includes(lang);
}
function suggested(lang) {
  const st = D().settings;
  const order = [st.language_models[lang], st.fallback_model, "qwen3-asr-1.7b", "whisper-large-v3-turbo"];
  for (const k of order) {
    const m = k && model(k);
    if (m && m.usable && supports(m, lang)) return k;
  }
  return "whisper-large-v3-turbo";
}

// ---------------- top bar ----------------

function renderBar() {
  const d = D(), sync = d.sync || {}, live = d.live || {};
  let plaudDot = "", plaudTxt = "";
  if (sync.running) { plaudDot = "busy"; plaudTxt = "Synchronisation avec Plaud"; }
  else if (sync.auth_required) { plaudDot = "err"; plaudTxt = "Plaud non connecté"; }
  else if (sync.ok === false) { plaudDot = "err"; plaudTxt = "Plaud injoignable"; }
  else if (sync.ok) { plaudDot = "ok"; plaudTxt = `Plaud synchronisé ${ago(sync.at)}`; }
  else { plaudTxt = "Plaud"; }
  const n = activeCount();
  const recent = d.jobs.some((j) => j.finished_at && Date.now() / 1000 - j.finished_at < 3600);
  const computing = d.jobs.some((j) => j.lane === "compute" && j.status === "running");
  $("#bar").innerHTML = `
    <div class="brand">${ICONS.logo}<span>Notepin Studio</span></div>
    ${d.mock ? '<span class="tag">mode démo</span>' : ""}
    <div class="spacer"></div>
    <button class="pill" id="b-sync" title="Synchroniser maintenant${sync.error ? ". " + esc(sync.error) : ""}">
      <span class="dot ${plaudDot}"></span><span class="lbl-long">${esc(plaudTxt)}</span><span class="lbl-short">Plaud</span></button>
    ${n || recent || S.pop === "queue" ? `<button class="pill" id="b-queue" aria-expanded="${S.pop === "queue"}">
      <span class="dot ${n ? "busy" : ""}"></span><span class="lbl-long">${n ? `${n} tâche${n > 1 ? "s" : ""} en cours` : "Tâches récentes"}</span><span class="lbl-short num">${n || "✓"}</span></button>` : ""}
    ${S.update && S.update.available && !IS_REMOTE ? `<button class="pill update" id="b-update" title="Voir la mise à jour"><span class="dot ok"></span><span class="lbl-long">Mise à jour disponible</span><span class="lbl-short">MAJ</span></button>` : ""}
    ${computing ? `<span class="pill hide-narrow" id="b-mac" title="${esc(d.system.chip)} : charge pendant la transcription"></span>` : ""}
    ${IS_REMOTE ? "" : `<button class="icon-btn" id="b-phone" title="Accès depuis le téléphone" aria-expanded="${S.pop === "phone"}">${ICON.phone}</button>
    <button class="icon-btn hide-narrow" id="b-out" title="Ouvrir le dossier Notes">${ICON.folder}</button>`}
    <button class="icon-btn" id="b-set" title="Réglages">${ICON.gear}</button>
    ${S.pop === "queue" ? renderPop() : S.pop === "phone" ? renderPhonePop() : ""}`;
  renderMac();
  $("#b-sync").onclick = () => api("/api/sync", { body: {} }).catch((e) => toast(e.message, true));
  const bq = $("#b-queue"); if (bq) bq.onclick = () => { S.pop = S.pop === "queue" ? false : "queue"; renderBar(); };
  const out = $("#b-out"); if (out) out.onclick = () => api("/api/open-output", { body: {} });
  const ph = $("#b-phone");
  if (ph) ph.onclick = async () => {
    S.pop = S.pop === "phone" ? false : "phone";
    if (S.pop === "phone") { S.remote = null; renderBar(); S.remote = await api("/api/remote").catch(() => ({ installed: false })); }
    renderBar();
  };
  const rt = $("#b-remote-toggle");
  if (rt) rt.onclick = async () => {
    rt.disabled = true; rt.textContent = "Patiente…";
    try {
      S.remote = await api("/api/remote", { body: { enable: rt.dataset.enable === "1" } });
      if (S.remote.action_url) window.open(S.remote.action_url, "_blank");
    } catch (e) { toast(e.message, true); }
    renderBar();
  };
  $("#b-set").onclick = openSettings;
  const bu = $("#b-update"); if (bu) bu.onclick = openSettings;
  document.querySelectorAll("[data-cancel]").forEach((b) => (b.onclick = () => cancelJob(+b.dataset.cancel)));
}

function renderMac() {
  const el = $("#b-mac");
  if (!el) return;
  const l = D().live || {};
  const ramPct = l.ram_pct || 0;
  el.innerHTML = `Mac
    <span class="meter" title="Processeur ${Math.round(l.cpu || 0)} %"><i style="width:${Math.min(100, l.cpu || 0)}%"></i></span>
    <span class="num">${Math.round(l.cpu || 0)} %</span>
    <span class="meter" title="Mémoire"><i class="${ramPct > 88 ? "hot" : ""}" style="width:${ramPct}%"></i></span>
    <span class="num">${NF1.format(l.ram_used_gb || 0)} / ${NF1.format(l.ram_total_gb || 0)} Go</span>
    ${l.worker_gb > 0.05 ? `<span class="num" title="Mémoire du moteur de transcription">modèle ${NF1.format(l.worker_gb)} Go</span>` : ""}`;
}

const KIND = { download: "Téléchargement", transcribe: "Transcription", note: "Note", revise: "Retouche", model: "Modèle" };
function jobTitle(j) {
  if (j.kind === "model") return `Modèle ${(model(j.params && j.params.model) || {}).label || ""}`;
  const r = rec(j.recording_id);
  return `${KIND[j.kind]} de ${r ? recTitle(r) : "?"}`;
}
function renderPop() {
  const js = D().jobs.filter((j) => j.status === "queued" || j.status === "running" || (j.finished_at && Date.now() / 1000 - j.finished_at < 3600)).slice(0, 14);
  if (!js.length) return `<div class="pop"><div class="none">Rien en cours. Les tâches apparaissent ici pendant qu'elles tournent.</div></div>`;
  return `<div class="pop">${js.map((j) => `
    <div class="job">
      <div class="top"><span class="what">${esc(jobTitle(j))}</span>
        ${j.status === "running" || j.status === "queued" ? `<button class="btn quiet small" data-cancel="${j.id}">Annuler</button>` : `<span class="st ${j.status === "done" ? "ok" : j.status === "error" ? "err" : ""}">${{ done: "Terminé", error: "Erreur", cancelled: "Annulé" }[j.status] || j.status}</span>`}</div>
      <div class="sub">${esc(j.status === "error" ? j.error : j.stage || "")}${j.detail && j.status === "running" ? `, ${esc(j.detail)}` : ""}</div>
      ${j.status === "running" ? `<div class="bar-progress"><i style="width:${Math.round((j.progress || 0) * 100)}%"></i></div>` : ""}
    </div>`).join("")}</div>`;
}

function renderPhonePop() {
  const r = S.remote;
  let body;
  if (!r) body = `<p class="hint">Vérification de Tailscale…</p>`;
  else if (!r.installed) body = `<p>Pour ouvrir Notepin Studio depuis ton iPhone, n'importe où, installe <strong>Tailscale</strong> sur ce Mac et sur ton iPhone, avec le même compte. Ça crée un réseau privé entre tes appareils : l'appli n'est jamais publique sur Internet.</p>
      <p class="hint">Sur le Mac : <code>brew install --cask tailscale-app</code>, ouvre Tailscale et connecte-toi. Sur l'iPhone : app Tailscale depuis l'App Store. Puis relance Notepin Studio.</p>`;
  else if (!r.running) body = `<p>Tailscale est installé mais pas connecté. Ouvre l'app Tailscale dans la barre des menus et connecte-toi, puis rouvre ce panneau.</p>`;
  else if (r.url) body = `<p>Ouvre cette adresse sur ton iPhone (Tailscale activé) :</p>
      <p><a class="url" href="${esc(r.url)}" target="_blank">${esc(r.url.replace("https://", ""))}</a></p>
      <img class="qr" src="/api/remote/qr.svg?v=${Date.now()}" alt="QR code de l'adresse">
      <p class="hint">Astuce : sur l'iPhone, Partager puis « Sur l'écran d'accueil » pour l'ouvrir comme une app. Le Mac doit rester allumé avec Notepin Studio lancé.</p>
      <div class="actions"><button class="btn small" id="b-remote-toggle" data-enable="0">Couper l'accès à distance</button></div>`;
  else body = `<p>Tailscale est connecté. Active le partage de Notepin Studio avec tes appareils (et seulement eux).</p>
      ${r.action_url ? `<p class="hint">Tailscale demande d'abord d'activer HTTPS sur ton réseau : <a href="${esc(r.action_url)}" target="_blank">autoriser ici</a>, puis réessaie.</p>` : ""}
      <div class="actions"><button class="btn primary small" id="b-remote-toggle" data-enable="1">Activer l'accès depuis le téléphone</button></div>`;
  return `<div class="pop pop-phone"><div class="pad">${body}</div></div>`;
}

async function cancelJob(id) {
  await api(`/api/jobs/${id}/cancel`, { body: {} });
  toast("Tâche annulée");
}

// ---------------- list ----------------

function recStatus(r) {
  // One status per row, the most useful one: what is running, else how far the recording got.
  const t = activeJob(r.id, ["transcribe"]);
  const nj = activeJob(r.id, ["note", "revise"]);
  const dl = activeJob(r.id, ["download"]);
  if (t && t.status === "running") return `<span class="st run num">${Math.round((t.progress || 0) * 100)} %</span>`;
  if (nj) return `<span class="st run">Rédaction…</span>`;
  if (t) return `<span class="st run">En attente</span>`;
  if (dl) return `<span class="st run">Audio…</span>`;
  if (r.transcript_status === "error") return `<span class="st err">Erreur</span>`;
  if (notesOf(r.id).some((n) => n.status === "done")) return `<span class="st ok" title="Note rédigée">${ICONS.page}Note</span>`;
  if (r.transcript_status === "done") return `<span class="st quiet" title="Transcrit">${ICONS.wave}Transcrit</span>`;
  return "";
}

function renderList() {
  const d = D();
  const sync = d.sync || {};
  let html = `<div class="list-head"><h2>Enregistrements</h2><span class="hint num">${d.recordings.length}</span></div>`;
  if (sync.auth_required) {
    html += `<div class="banner"><p><strong>Plaud n'est pas connecté</strong> : tes enregistrements ne peuvent pas arriver.</p>
      <p>Connecte-toi une fois : une fenêtre s'ouvre, puis la page de connexion Plaud dans ton navigateur.</p>
      <button class="btn small" id="b-login">Connecter Plaud</button></div>`;
  } else if (sync.ok === false && sync.error) {
    html += `<div class="banner"><p><strong>Plaud ne répond pas.</strong> Vérifie ta connexion Internet, puis réessaie.</p>
      <p class="hint" title="${esc(sync.error)}">Détail : ${esc(String(sync.error).slice(0, 140))}</p><button class="btn small" id="b-retry">Réessayer</button></div>`;
  }
  const recs = [...d.recordings].sort(by("start_ms"));
  let day = "";
  for (const r of recs) {
    const lbl = r.start_ms ? dayLabel(r.start_ms) : "Sans date";
    if (lbl !== day) { html += `<div class="day">${esc(lbl)}</div>`; day = lbl; }
    const j = activeJob(r.id, ["transcribe", "note", "revise", "download"]);
    html += `<button class="rec" data-id="${esc(r.id)}" aria-current="${S.sel === r.id}">
      <span class="ri" title="${r.source === "upload" ? "Fichier importé" : "Enregistré avec le NotePin"}">${r.source === "upload" ? ICONS.upload : ICONS.pin}</span>
      <span class="t">${esc(recTitle(r))}</span>
      <span class="m num">${r.profile && r.profile !== "cours" ? `<span class="pl">${esc(profileOf(r).label || "")}</span>&ensp;` : ""}${r.start_ms ? TF.format(new Date(r.start_ms)) : ""}&ensp;${fmtDur(r.duration_ms)}${r.source === "upload" ? "&ensp;importé" : ""}</span>
      <span class="s">${recStatus(r)}</span>
      ${j && j.status === "running" ? `<span class="mini"><i style="width:${Math.round((j.progress || 0) * 100)}%"></i></span>` : ""}
    </button>`;
  }
  if (!recs.length && !sync.auth_required) {
    html += `<div class="empty" style="padding:30px 16px">${sync.running ? "Recherche des enregistrements…" : "Aucun enregistrement sur les 30 derniers jours. Synchronise ton NotePin dans l'app Plaud, il apparaîtra ici."}</div>`;
  }
  html += `<label class="drop" id="drop">Glisse un fichier audio ici, ou clique pour en importer un.<input type="file" accept="audio/*,video/*" hidden id="file"></label>`;
  const list = $("#list");
  const scroll = list.scrollTop;
  list.innerHTML = html;
  list.scrollTop = scroll;
  list.querySelectorAll(".rec").forEach((b) => (b.onclick = () => select(b.dataset.id)));
  const login = $("#b-login");
  if (login) login.onclick = () => api("/api/plaud/login", { body: {} }).then((r) => toast(r.opened ? "Terminal ouvert : termine la connexion puis reviens ici." : `Lance dans un terminal : ${r.command}`));
  const retry = $("#b-retry");
  if (retry) retry.onclick = () => api("/api/sync", { body: {} });
  bindDrop();
}

function bindDrop() {
  const drop = $("#drop"), file = $("#file");
  const send = async (f) => {
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    toast(`Import de ${f.name}…`);
    try {
      const r = await api("/api/upload", { body: fd });
      upsert(D().recordings, r);
      select(r.id);
      toast("Fichier importé");
    } catch (e) { toast(e.message, true); }
  };
  file.onchange = () => send(file.files[0]);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); send(e.dataTransfer.files[0]); };
}

function select(id) {
  S.sel = id;
  S.sig = {};
  location.hash = id ? `r=${encodeURIComponent(id)}` : "";
  document.body.classList.toggle("has-sel", !!id);
  renderList();
  renderDetail(true);
  renderPreview(true);
  if (id) { loadSupport(id); loadSpeakers(id); }
  if (NARROW.matches) $(".shell").scrollTop = 0;
}

async function loadSpeakers(rid) {
  const r = rec(rid);
  if (!r || r.transcript_status !== "done" || !r.num_speakers) { delete S.speakers[rid]; return; }
  const want = r.updated_at;
  S.transcriptCache[rid + ":v"] = null;
  try {
    const sp = await api(`/api/recordings/${encodeURIComponent(rid)}/speakers`);
    S.speakers[rid] = { ...sp, v: want };
  } catch { delete S.speakers[rid]; }
  if (rid !== S.sel) return;
  renderTimeline();
  const editing = document.activeElement && document.activeElement.closest(".voices-panel");
  if (editing) loadTranscript(r); else { S.sig.preview = null; renderPreview(true); }
}
const spkMap = (rid) => {
  const m = {};
  ((S.speakers[rid] || {}).speakers || []).forEach((v) => (m[v.label] = v.id));
  return m;
};

async function loadSupport(rid) {
  try {
    S.support[rid] = await api(`/api/recordings/${encodeURIComponent(rid)}/support`);
  } catch { S.support[rid] = { files: [], vocabulary: [] }; }
  if (rid === S.sel) renderSupport();
}

// ---------------- detail ----------------

function renderDetail(force = false) {
  const el = $("#detail");
  if (!S.sel || !rec(S.sel)) {
    const html = welcomeHtml();
    if (force || el.dataset.for !== "" || el.dataset.sig !== html) {
      el.dataset.for = "";
      el.dataset.sig = html;
      el.innerHTML = html;
      bindWelcome(el);
    }
    return;
  }
  const r = rec(S.sel);
  const prof = profileOf(r);
  if (force || el.dataset.for !== r.id || el.dataset.profile !== prof.key) {
    el.dataset.for = r.id;
    el.dataset.profile = prof.key;
    const date = r.start_ms ? DTF_LONG.format(new Date(r.start_ms)) : "";
    el.innerHTML = `<div class="detail">
      <button class="back" id="b-back">${ICON.back}Enregistrements</button>
      <input class="title-input" id="f-title" value="${esc(r.title || "")}" placeholder="${esc(recTitle(r))}" aria-label="Titre">
      <div class="meta">
        <span>${esc(date.charAt(0).toUpperCase() + date.slice(1))}${r.start_ms ? ", " + TF.format(new Date(r.start_ms)) : ""}</span>
        <span class="num">${fmtDur(r.duration_ms)}</span>
        <label>${esc(prof.subject_label || "Sujet")} <input class="course-input" id="f-course" value="${esc(r.course || "")}" placeholder="${esc(prof.subject_placeholder || "")}"></label>
      </div>
      <div class="profile-row">
        <span class="lab">Type</span>
        <div class="seg-ctl profiles" role="radiogroup" aria-label="Type d'enregistrement">
          ${(D().profiles || []).map((p) => `<button role="radio" data-profile="${esc(p.key)}" aria-checked="${p.key === prof.key}" aria-pressed="${p.key === prof.key}">${profileIcon(p.icon)}<span>${esc(p.label)}</span></button>`).join("")}
        </div>
      </div>
      ${prof.show_participants ? `<div class="field participants"><label for="f-parts">Participants <span class="hint">(facultatif)</span></label>
        <input class="input" id="f-parts" value="${esc(r.participants || "")}" placeholder="${esc(prof.participants_placeholder || "ex. Alex, Marie (produit)")}">
        <div class="hint" style="margin-top:5px">Leurs noms aident la transcription et permettent à l'IA de savoir qui est qui.</div></div>` : ""}
      <div class="timeline" id="tl"></div>
      <div class="support" id="support"></div>
      <div class="step" id="step1"></div>
      <div class="step" id="step2"></div>
    </div>`;
    const save = (field) => (e) => {
      const v = e.target.value.trim();
      if ((r[field] || "") === v) return;
      api(`/api/recordings/${encodeURIComponent(r.id)}`, { body: { [field]: v } })
        .then((x) => { upsert(D().recordings, x); renderList(); })
        .catch((err) => toast(err.message, true));
    };
    $("#b-back").onclick = () => select(null);
    $("#f-title").onchange = save("title");
    $("#f-course").onchange = save("course");
    const parts = $("#f-parts"); if (parts) parts.onchange = save("participants");
    el.querySelectorAll("[data-profile]").forEach((b) => (b.onclick = () => setProfile(r, b.dataset.profile)));
  }
  renderTimeline();
  renderSupport();
  renderStep1(force);
  renderStep2(force);
}

async function setProfile(r, key) {
  if (profileOf(r).key === key) return;
  try {
    const x = await api(`/api/recordings/${encodeURIComponent(r.id)}`, { body: { profile: key, diarize: null } });
    upsert(D().recordings, x);
    const u = uiOf(r.id), nd = noteDefaults(x);
    u.skill = nd.skill; u.format = nd.format; u.diarize = wantsVoices(x);
    S.sig = {};
    renderList();
    renderDetail(true);
  } catch (e) { toast(e.message, true); }
}

function setupSteps() {
  const d = D(), sync = d.sync || {}, w = writerOf(d.settings.writer);
  return [
    {
      done: !!sync.ok,
      title: "Connecter ton compte Plaud",
      text: sync.ok ? `Connecté${sync.user && sync.user !== "connecté" ? ` (${sync.user})` : ""}. Les enregistrements synchronisés dans l'app Plaud arrivent tout seuls.`
        : sync.running ? "Vérification en cours…"
        : "Pour récupérer tes enregistrements. Une page de connexion Plaud s'ouvre dans le navigateur.",
      action: sync.ok ? "" : `<button class="btn small primary" data-setup="plaud">Connecter Plaud</button>`,
    },
    {
      done: !!w.ready,
      title: "Choisir qui rédige les notes",
      text: w.ready ? `${writerName(w.key)}.` : "Claude, ChatGPT, une clé API ou un modèle local.",
      action: `<button class="btn small ${w.ready ? "quiet" : "primary"}" data-setup="writer">${w.ready ? "Changer" : "Choisir"}</button>`,
    },
    {
      done: d.recordings.length > 0,
      title: "Ajouter un premier enregistrement",
      text: d.recordings.length ? `${d.recordings.length} enregistrement${d.recordings.length > 1 ? "s" : ""} dans la liste.`
        : "Synchronise ton Plaud dans l'app Plaud (téléphone), ou importe un fichier audio.",
      action: d.recordings.length ? "" : `<button class="btn small" data-setup="import">Importer un fichier audio</button>`,
    },
  ];
}

function welcomeHtml() {
  const steps = setupSteps();
  const left = steps.filter((s) => !s.done).length;
  return `<div class="welcome">
    <div class="hero">${ICONS.hero}</div>
    <h3>${left ? "Bienvenue dans Notepin Studio" : "Tout est prêt"}</h3>
    <p class="lead">${left ? "Ton Plaud enregistre, ton Mac transcrit, l'IA rédige la note. Encore " + left + " étape" + (left > 1 ? "s" : "") + " pour commencer :"
      : "Choisis un enregistrement dans la liste pour le transcrire, puis en faire une note de cours, un compte rendu ou une synthèse."}</p>
    <ol class="setup">${steps.map((s, i) => `<li class="${s.done ? "done" : ""}">
      <span class="ck" aria-hidden="true">${s.done ? ICONS.check : i + 1}</span>
      <div class="tx"><strong>${esc(s.title)}</strong><span>${esc(s.text)}</span></div>
      ${s.action}</li>`).join("")}</ol>
  </div>`;
}

function bindWelcome(el) {
  el.querySelectorAll("[data-setup]").forEach((b) => (b.onclick = () => {
    const k = b.dataset.setup;
    if (k === "plaud") api("/api/plaud/login", { body: {} }).then((r) => toast(r.opened ? "Termine la connexion dans la fenêtre qui s'est ouverte, puis reviens ici." : `Lance dans un Terminal : ${r.command}`));
    else if (k === "writer") openSettings("writer");
    else if (k === "import") $("#file").click();
  }));
}

function renderSupport() {
  const el = $("#support");
  if (!el || !S.sel) return;
  const r = rec(S.sel), u = uiOf(r.id);
  const sup = S.support[r.id] || { files: [], vocabulary: [] };
  const prof = profileOf(r);
  const have = new Set(u.hotwords.split(",").map((w) => w.trim().toLowerCase()).filter(Boolean));
  const fresh = (sup.vocabulary || []).filter((w) => !have.has(w.toLowerCase()));
  el.innerHTML = `
    <div class="sup-h"><span class="lab">${esc(prof.support_label || "Documents")}</span><span class="hint">facultatif</span></div>
    ${sup.files.length ? `<ul class="sup-list">${sup.files.map((f) => `<li>
        ${fileBadge(f.kind)}
        <a href="/api/recordings/${encodeURIComponent(r.id)}/support/${encodeURIComponent(f.name)}" target="_blank">${esc(f.name)}</a>
        <span class="hint num">${f.pages ? `${f.pages} page${f.pages > 1 ? "s" : ""}` : f.kind === "image" ? "image" : ""}</span>
        <button class="icon-x" data-rm="${esc(f.name)}" aria-label="Retirer ${esc(f.name)}" title="Retirer">${ICON.close}</button></li>`).join("")}</ul>` : ""}
    <label class="sup-drop" id="sup-drop">
      <input type="file" multiple hidden id="sup-file" accept=".pdf,.png,.jpg,.jpeg,.heic,.webp,.pptx,.docx,.txt,.md,.tex">
      <span><strong>${sup.files.length ? "Ajouter un autre fichier" : "Ajouter un document"}</strong> : ${esc(prof.support_hint || "")}.</span>
      <span class="hint">${prof.key === "cours" ? "L'IA s'en sert pour les titres, les notations et les schémas, et relie l'oral aux diapos." : "L'IA s'en sert pour l'orthographe des noms, les chiffres exacts et le plan (ordre du jour, grille de questions)."} Ses termes clés aident aussi la transcription.</span>
    </label>
    ${fresh.length && r.transcript_status !== "done" ? `<div class="vocab"><span class="hint">Termes repérés dans les documents :</span>
      ${fresh.slice(0, 18).map((w) => `<span class="chip">${esc(w)}</span>`).join("")}
      <button class="btn small" id="b-vocab">Ajouter au vocabulaire</button></div>` : ""}`;
  const input = $("#sup-file"), drop = $("#sup-drop");
  const send = async (files) => {
    if (!files || !files.length) return;
    const fd = new FormData();
    [...files].forEach((f) => fd.append("files", f));
    toast(`Envoi de ${files.length} fichier${files.length > 1 ? "s" : ""}…`);
    try {
      const res = await api(`/api/recordings/${encodeURIComponent(r.id)}/support`, { body: fd });
      S.support[r.id] = res;
      if (res.errors && res.errors.length) toast(res.errors[0], true); else toast("Support ajouté");
      renderSupport();
    } catch (e) { toast(e.message, true); }
  };
  input.onchange = () => send(input.files);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); send(e.dataTransfer.files); };
  el.querySelectorAll("[data-rm]").forEach((b) => (b.onclick = async (e) => {
    e.preventDefault();
    S.support[r.id] = await api(`/api/recordings/${encodeURIComponent(r.id)}/support/${encodeURIComponent(b.dataset.rm)}`, { method: "DELETE" });
    renderSupport();
  }));
  const bv = $("#b-vocab");
  if (bv) bv.onclick = () => {
    u.hotwords = [...u.hotwords.split(",").map((w) => w.trim()).filter(Boolean), ...fresh.slice(0, 30)].join(", ");
    renderSupport();
    renderStep1(true);
    toast("Termes ajoutés au vocabulaire de l'étape 1");
  };
}

function renderTimeline() {
  const el = $("#tl");
  if (!el) return;
  const r = rec(S.sel);
  const active = activeJob(r.id, ["transcribe", "download"]);
  const tj = lastJob(r.id, ["transcribe"]);
  const plan = tj && tj.result && tj.result.plan;
  const total = (plan && tj.result.total_s) || (r.duration_ms || 0) / 1000;
  let segs = "";
  if (plan) {
    const done = new Set(tj.result.done || []);
    segs = plan.map(([a, b], i) => {
      const cls = done.has(i) ? "done" : tj.result.current === i ? "current" : (tj.status === "running" || tj.status === "queued") ? "queued" : "";
      return `<button class="seg ${cls}" style="flex-grow:${Math.max(b - a, 1)}" data-t="${a}" title="Segment ${i + 1} : ${clock(a)} à ${clock(b)}${done.has(i) ? ", cliquer pour écouter" : ""}" aria-label="Segment ${i + 1}, ${clock(a)} à ${clock(b)}"></button>`;
    }).join("");
  } else {
    segs = `<button class="seg" style="flex-grow:1" data-t="0" title="${r.audio_status === "ready" ? "Écouter" : "Pas encore transcrit"}" aria-label="Enregistrement entier"></button>`;
  }
  const ticks = total ? [0, total / 4, total / 2, (3 * total) / 4, total].map((t) => `<span class="num">${clock(t)}</span>`).join("") : "";
  const sp = S.speakers[r.id];
  let voices = "", legend = "";
  if (sp && sp.diarized && sp.timeline && sp.timeline.length && !active) {
    const span = sp.total_s || total || 1;
    const label = {};
    (sp.speakers || []).forEach((v) => (label[v.id] = v.label));
    voices = `<div class="tl-voices main" aria-label="Qui parle quand">${sp.timeline.filter(([, , k]) => k >= 0).map(([a, b, k]) =>
      `<button style="left:${(a / span) * 100}%;width:${Math.max(((b - a) / span) * 100, 0.25)}%;background:${speakerColor(k)}" data-t="${a}" title="${esc(label[k] || "")}, ${clock(a)}" aria-label="${esc(label[k] || "")} à ${clock(a)}"></button>`).join("")}</div>`;
    legend = `<div class="tl-legend">${(sp.speakers || []).filter((v) => v.id >= 0).map((v) => `<span><i style="background:${speakerColor(v.id)}"></i>${esc(v.label)} <span class="num hint">${Math.round((v.share || 0) * 100)} %</span></span>`).join("")}</div>`;
  }
  let status = "";
  const j = active || activeJob(r.id, ["note", "revise"]);
  if (j) {
    status = `<div class="tl-status"><span class="stage">${esc(j.status === "queued" ? "En attente d'un créneau" : j.stage || "")}</span>
      <span class="detail-txt num">${esc(j.detail || "")}</span><span class="spacer"></span>
      <button class="btn quiet small" data-cancel="${j.id}">Annuler</button></div>
      <div class="bar-progress"><i style="width:${Math.round((j.progress || 0) * 100)}%"></i></div>`;
  } else if (tj && tj.status === "error") {
    status = `<div class="tl-status"><span class="err-txt">La transcription a échoué : ${esc(tj.error || "")}</span></div>`;
  } else if (r.transcript_status === "done" && tj && tj.result) {
    const m = model(tj.result.model);
    status = `<div class="tl-status"><span class="detail-txt">Transcrit avec ${esc(m ? m.label : tj.result.model)}${tj.result.rtf ? `, ${NF1.format(tj.result.rtf)}× plus vite que le temps réel` : ""}. Clique ${sp && sp.diarized ? "une prise de parole" : "un segment"} pour réécouter ce passage.</span></div>`;
  }
  // Once voices are separated, the voices lane is the timeline: the chunk track would only repeat it.
  el.innerHTML = `${voices || `<div class="tl-track">${segs}</div>`}<div class="tl-ticks">${ticks}</div>${legend}${status}`;
  el.querySelectorAll(".seg, .tl-voices button").forEach((s) => (s.onclick = () => play(+s.dataset.t)));
  el.querySelectorAll("[data-cancel]").forEach((b) => (b.onclick = () => cancelJob(+b.dataset.cancel)));
}

function play(t) {
  const r = rec(S.sel);
  if (!r || r.audio_status !== "ready") { toast("L'audio n'est pas encore téléchargé."); return; }
  const p = $("#player");
  const src = `/api/recordings/${encodeURIComponent(r.id)}/audio`;
  if (!p.src.endsWith(src)) p.src = src;
  const go = () => { p.currentTime = t; p.play(); };
  if (p.readyState >= 1) go(); else p.addEventListener("loadedmetadata", go, { once: true });
  toast(`Lecture à ${clock(t)}, clique ailleurs dans la frise pour changer de passage`);
}

function logHtml(j) {
  if (!j || !j.log || !j.log.length) return "";
  return `<div class="log" id="log-${j.id}">${j.log.slice(-14).map((l) => `<div>${esc(l)}</div>`).join("")}</div>`;
}

function renderStep1(force) {
  const el = $("#step1");
  if (!el) return;
  const r = rec(S.sel), u = uiOf(r.id), d = D();
  const act = activeJob(r.id, ["transcribe"]);
  const last = lastJob(r.id, ["transcribe"]);
  const prof = profileOf(r);
  const diar = d.models.find((m) => m.role === "diarizer");
  const sig = [r.id, prof.key, u.diarize, r.num_speakers, r.transcript_status, r.audio_status, act ? act.id + act.status : 0, u.editTranscript, u.lang, u.model, diar && diar.downloaded,
    d.models.map((m) => m.key + m.downloaded + m.usable).join(), JSON.stringify(d.settings.language_models), last && last.status].join("|");
  if (!force && S.sig.step1 === sig) { updateLog("log1", act || last); return; }
  S.sig.step1 = sig;
  const done = r.transcript_status === "done";
  let body = "";
  if (act) {
    body = `<p class="hint">${act.status === "queued" ? "La transcription démarrera dès que le moteur sera libre." : "Transcription en cours sur ton Mac. Tu peux fermer cette page, elle continue."}</p><div id="log1">${logHtml(act)}</div>`;
  } else if (done && !u.editTranscript) {
    const m = model(r.model);
    const missingVoices = prof.diarize && !r.num_speakers;
    body = `<p class="hint">Transcrit en ${esc(d.languages[r.language] || r.language || "?")} avec ${esc(m ? m.label : r.model || "?")}${r.num_speakers ? `, ${r.num_speakers} voix séparées` : ""}.</p>
      ${missingVoices ? `<p class="hint">Cette transcription ne distingue pas les intervenants. Retranscris en cochant « Séparer les voix » pour savoir qui a dit quoi.</p>` : ""}
      <div class="actions"><button class="btn small" id="b-see-tr">Lire la transcription</button>
      ${r.num_speakers ? '<button class="btn small" id="b-see-spk">Nommer les intervenants</button>' : ""}
      <button class="btn quiet small" id="b-redo">${missingVoices ? "Retranscrire en séparant les voix" : "Retranscrire avec un autre modèle"}</button></div>`;
  } else {
    const langs = ["fr", "en", "auto"];
    const others = Object.keys(d.languages).filter((k) => !langs.includes(k));
    const sugg = suggested(u.lang);
    const picked = u.model && model(u.model) && supports(model(u.model), u.lang) && model(u.model).usable ? u.model : sugg;
    u.model = picked;
    const list = d.models.filter((m) => supports(m, u.lang)).sort((a, b) => (b.key === sugg) - (a.key === sugg) || (b.usable - a.usable));
    body = `
      <div class="field"><span class="lab">Langue parlée</span>
        <div class="seg-ctl" role="group" aria-label="Langue parlée">
          ${langs.map((k) => `<button data-lang="${k}" aria-pressed="${u.lang === k}">${esc(d.languages[k])}</button>`).join("")}
          <select id="f-lang-other" aria-label="Autre langue"><option value="">Autre…</option>
            ${others.map((k) => `<option value="${k}" ${u.lang === k ? "selected" : ""}>${esc(d.languages[k])}</option>`).join("")}</select>
        </div></div>
      <div class="field"><span class="lab">Modèle de transcription</span>
        <div class="choices" role="radiogroup">
          ${list.map((m) => {
            const dis = !m.usable;
            return `<label class="choice with-ico ${dis ? "disabled" : ""} ${picked === m.key ? "picked" : ""}">
              <input type="radio" name="model" value="${m.key}" ${picked === m.key ? "checked" : ""} ${dis ? "disabled" : ""}>
              ${vendorTile(m.vendor)}
              <span class="name">${esc(m.label)}<small>${esc(m.vendor)}</small> ${m.key === sugg ? `<span class="tag rec">Conseillé${u.lang !== "auto" ? " en " + esc(d.languages[u.lang]).toLowerCase() : ""}</span>` : ""}</span>
              <span class="desc">${dis ? esc(m.unavailable_reason || `Demande ${m.min_ram_gb} Go de RAM, ton Mac en a ${NF1.format(d.system.ram_gb)}.`) : esc(m.blurb)}</span>
              <span class="right num">${m.builtin ? "intégré" : NF1.format(m.size_gb) + " Go"}<br>${m.downloaded ? `<span class="tag ok">${ICONS.check}Prêt</span>` : m.builtin ? '<span class="tag">Compilé au 1er usage</span>' : '<span class="tag">À télécharger</span>'}</span>
            </label>`;
          }).join("")}
        </div></div>
      <label class="check voices"><input type="checkbox" id="f-diar" ${u.diarize ? "checked" : ""}>
        <span><strong>Séparer les voix</strong> : savoir qui parle quand, jusqu'à ${diar ? diar.max_speakers || 8 : 8} personnes.
        <span class="hint">${prof.diarize ? "Conseillé pour ce type d'enregistrement." : "Utile si plusieurs personnes parlent (questions, débat)."} ${diar ? `${esc(diar.label)}, ${diar.downloaded ? "prêt" : `${NF1.format(diar.size_gb * 1000)} Mo téléchargés au premier usage`}.` : ""}</span></span></label>
      <div class="field"><label for="f-hot">${esc(prof.vocab_label || "Vocabulaire")} <span class="hint">(facultatif)</span></label>
        <input class="input" id="f-hot" value="${esc(u.hotwords)}" placeholder="${esc(prof.vocab_placeholder || "")}">
        <div class="hint" style="margin-top:5px">Aide à bien orthographier les termes techniques${prof.show_participants ? " ; les noms des participants sont ajoutés d'office" : ""}. Séparés par des virgules.</div></div>
      <label class="check"><input type="checkbox" id="f-then" ${u.thenNote ? "checked" : ""}> Rédiger la note juste après, avec les choix de l'étape 2</label>
      <div class="actions"><button class="btn primary" id="b-tr">Transcrire</button>
        ${u.editTranscript ? '<button class="btn quiet" id="b-cancel-edit">Garder la transcription actuelle</button>' : ""}
        <span class="hint">${r.audio_status === "ready" ? "" : "L'audio sera d'abord récupéré depuis Plaud."}${model(picked) && !model(picked).downloaded && !model(picked).builtin ? ` Premier usage : téléchargement de ${NF1.format(model(picked).size_gb)} Go.` : ""}</span></div>
      ${last && last.status === "error" ? `<div id="log1">${logHtml(last)}</div>` : ""}`;
  }
  el.innerHTML = `<div class="step-h"><span class="n ${done && !act ? "ok" : ""}">1</span><h3>Transcription</h3>
    <span class="aside">${act ? "en cours" : ""}</span></div>${body}`;
  el.querySelectorAll("[data-lang]").forEach((b) => (b.onclick = () => { u.lang = b.dataset.lang; u.model = null; renderStep1(true); }));
  const other = $("#f-lang-other");
  if (other) other.onchange = () => { if (other.value) { u.lang = other.value; u.model = null; renderStep1(true); } };
  el.querySelectorAll('input[name="model"]').forEach((i) => (i.onchange = () => { u.model = i.value; renderStep1(true); }));
  const hot = $("#f-hot"); if (hot) hot.oninput = () => (u.hotwords = hot.value);
  const diarBox = $("#f-diar"); if (diarBox) diarBox.onchange = () => { u.diarize = diarBox.checked; };
  const seeSpk = $("#b-see-spk"); if (seeSpk) seeSpk.onclick = () => { S.tab = "transcript"; renderPreview(true); };
  const then = $("#f-then"); if (then) then.onchange = () => { u.thenNote = then.checked; renderStep2(true); };
  const tr = $("#b-tr"); if (tr) tr.onclick = startTranscribe;
  const redo = $("#b-redo"); if (redo) redo.onclick = () => { u.editTranscript = true; if (prof.diarize && !r.num_speakers) u.diarize = true; renderStep1(true); };
  const ce = $("#b-cancel-edit"); if (ce) ce.onclick = () => { u.editTranscript = false; renderStep1(true); };
  const see = $("#b-see-tr"); if (see) see.onclick = () => { S.tab = "transcript"; renderPreview(true); };
}

function noteParams(u) {
  return { skill: u.skill, format: u.format, template: u.template || null, note_language: u.noteLang, instructions: u.instructions, writer: u.writer || D().settings.writer };
}

async function startTranscribe() {
  const r = rec(S.sel), u = uiOf(r.id);
  const body = { language: u.lang, model: u.model, hotwords: u.hotwords, diarize: !!u.diarize };
  if (u.thenNote) body.then_note = noteParams(u);
  try {
    await api(`/api/recordings/${encodeURIComponent(r.id)}/transcribe`, { body });
    u.editTranscript = false;
    toast(u.thenNote ? "Transcription lancée, la note suivra" : "Transcription lancée");
  } catch (e) { toast(e.message, true); }
}

function renderStep2(force) {
  const el = $("#step2");
  if (!el) return;
  const r = rec(S.sel), u = uiOf(r.id), d = D();
  const act = activeJob(r.id, ["note", "revise"]);
  const last = lastJob(r.id, ["note", "revise"]);
  const ready = r.transcript_status === "done";
  const prof = profileOf(r);
  const skills = skillsFor(prof);
  if (skills.length && !skills.some((s) => s.key === u.skill)) u.skill = noteDefaults(r).skill;
  const sig = [r.id, prof.key, ready, act ? act.id + act.status : 0, u.skill, u.format, u.thenNote, u.editNote, d.skills.length, d.templates.length, last && last.status, d.tools.latex, u.writer, JSON.stringify((d.writers || []).map((w) => w.ready)), d.settings.writer,
    notesOf(r.id).filter((x) => x.status === "done").length].join("|");
  if (!force && S.sig.step2 === sig) { updateLog("log2", act || last); return; }
  S.sig.step2 = sig;
  const locked = !ready && !u.thenNote;
  let warn = "";
  const wk = u.writer || d.settings.writer;
  const w = writerOf(wk);
  if (!w.ready) warn = `<p class="err-txt">${esc(writerName(wk))} n'est pas prêt : ${esc(w.reason || "")} <a href="#" id="b-fix-writer">Configurer</a></p>`;
  else if (u.format === "pdf" && !d.tools.latex) warn = `<p class="err-txt">Aucun moteur LaTeX trouvé. Installe Tectonic (<code>brew install tectonic</code>) ou MacTeX pour obtenir un PDF.</p>`;
  const doneNotes = notesOf(r.id).filter((x) => x.status === "done");
  const lastNote = doneNotes[0];
  const body = act ? `<p class="hint">${act.status === "queued" ? "En attente : une autre note est en cours de rédaction." : `${esc(writerName((notesOf(r.id)[0] || {}).writer || wk))} rédige la note${u.format === "pdf" ? " ; le PDF est compilé ensuite" : ""}. Suis son travail ci-dessous.`}</p><div id="log2">${logHtml(act)}</div>`
    : (lastNote && !u.editNote) ? `<p class="hint">Dernière version : ${esc(skillLabel(lastNote.skill))}, rédigée ${esc(ago(lastNote.updated_at))}${lastNote.cost_usd ? ` (${NF1.format(lastNote.cost_usd)} $)` : ""}. Elle s'affiche dans l'aperçu, où tu peux aussi demander une retouche.</p>
      <div class="actions"><button class="btn small" id="b-new-note">Rédiger une autre version</button></div>
      ${last && last.status === "error" ? `<p class="err-txt">Dernière tentative : ${esc(last.error || "")}</p><div id="log2">${logHtml(last)}</div>` : ""}` : `
    <div class="field"><span class="lab">${prof.key === "cours" ? "Type de séance" : "Type de note"}</span>
      <div class="choices" role="radiogroup">
        ${(skills.length ? skills : d.skills).map((s) => `<label class="choice with-ico ${u.skill === s.key ? "picked" : ""}">
          <input type="radio" name="skill" value="${esc(s.key)}" ${u.skill === s.key ? "checked" : ""}>
          <span class="sico">${skillIcon(s.key, s.icon)}</span>
          <span class="name">${esc(s.label)}</span><span class="desc">${esc(firstSentence(s.description))}</span><span class="right"></span></label>`).join("")}
      </div></div>
    <div class="row">
      <div class="field"><span class="lab">Format</span>
        <div class="seg-ctl" role="group" aria-label="Format">
          <button data-fmt="pdf" aria-pressed="${u.format === "pdf"}">PDF LaTeX</button>
          <button data-fmt="markdown" aria-pressed="${u.format === "markdown"}">Markdown</button></div></div>
      <div class="field"><label for="f-nlang">Langue de la note</label>
        <select class="select" id="f-nlang"><option value="fr" ${u.noteLang === "fr" ? "selected" : ""}>Français</option><option value="en" ${u.noteLang === "en" ? "selected" : ""}>English</option></select></div>
    </div>
    ${u.format === "pdf" ? `<div class="field"><label for="f-tpl">Gabarit LaTeX</label>
      <select class="select" id="f-tpl"><option value="">Style Notepin</option>
        ${d.templates.map((t) => `<option value="${esc(t.key)}" ${u.template === t.key ? "selected" : ""}>${esc(t.label)}</option>`).join("")}</select></div>` : ""}
    <div class="field"><label for="f-writer">Rédigé par</label>
      <select class="select" id="f-writer">${(d.writers || []).map((x) => `<option value="${esc(x.key)}" ${x.key === wk ? "selected" : ""} ${x.ready ? "" : "disabled"}>${esc(writerName(x.key))}${x.ready ? "" : " (à configurer)"}${x.key === d.settings.writer ? " · par défaut" : ""}</option>`).join("")}</select>
      <div class="hint" style="margin-top:5px">Claude, ChatGPT ou un autre modèle : à configurer dans <a href="#" id="b-writers">Réglages, Rédaction</a>.</div></div>
    <div class="field"><label for="f-ins">Consignes pour l'IA <span class="hint">(facultatif)</span></label>
      <textarea class="textarea" id="f-ins" placeholder="${prof.key === "cours" ? "ex. Détaille la démonstration du théorème central limite et ajoute un schéma du pipeline de données." : "ex. Mets en avant les risques sur le planning, et rédige l'e-mail de suivi en anglais."}">${esc(u.instructions)}</textarea></div>
    ${warn}
    <div class="actions">${ready ? `<button class="btn primary" id="b-note">Rédiger la note</button>${u.editNote ? '<button class="btn quiet" id="b-keep-note">Annuler</button>' : ""}` : `<span class="hint">${u.thenNote ? "La note sera rédigée avec ces choix dès la fin de la transcription." : "Disponible une fois la transcription terminée."}</span>`}</div>
    ${last && last.status === "error" ? `<p class="err-txt">Dernière tentative : ${esc(last.error || "")}</p><div id="log2">${logHtml(last)}</div>` : ""}`;
  el.className = "step" + (locked ? " locked" : "");
  const n = notesOf(r.id).filter((x) => x.status === "done").length;
  el.innerHTML = `<div class="step-h"><span class="n ${n && !act ? "ok" : ""}">2</span><h3>${esc(prof.note_label || "Note")}</h3>
    <span class="aside">${n ? `${n} version${n > 1 ? "s" : ""}` : ""}</span></div>${body}`;
  el.querySelectorAll('input[name="skill"]').forEach((i) => (i.onchange = () => { u.skill = i.value; renderStep2(true); }));
  el.querySelectorAll("[data-fmt]").forEach((b) => (b.onclick = () => { u.format = b.dataset.fmt; renderStep2(true); }));
  const nl = $("#f-nlang"); if (nl) nl.onchange = () => (u.noteLang = nl.value);
  const tpl = $("#f-tpl"); if (tpl) tpl.onchange = () => (u.template = tpl.value);
  const ins = $("#f-ins"); if (ins) ins.oninput = () => (u.instructions = ins.value);
  const fw = $("#f-writer"); if (fw) fw.onchange = () => { u.writer = fw.value; renderStep2(true); };
  el.querySelectorAll("#b-writers, #b-fix-writer").forEach((a) => (a.onclick = (e) => { e.preventDefault(); openSettings("writer"); }));
  const go = $("#b-note"); if (go) go.onclick = startNote;
  const nn = $("#b-new-note"); if (nn) nn.onclick = () => { u.editNote = true; renderStep2(true); };
  const kn = $("#b-keep-note"); if (kn) kn.onclick = () => { u.editNote = false; renderStep2(true); };
}

async function startNote() {
  const r = rec(S.sel), u = uiOf(r.id);
  try {
    await api(`/api/recordings/${encodeURIComponent(r.id)}/notes`, { body: noteParams(u) });
    toast(`Rédaction lancée : ${skillLabel(u.skill)}`);
    u.editNote = false;
    S.tab = "note";
  } catch (e) { toast(e.message, true); }
}

function updateLog(id, j) {
  const box = $("#" + id);
  if (!box || !j) return;
  const inner = box.querySelector(".log");
  const lines = (j.log || []).slice(-14);
  if (!inner) { box.innerHTML = logHtml(j); return; }
  inner.innerHTML = lines.map((l) => `<div>${esc(l)}</div>`).join("");
  inner.scrollTop = inner.scrollHeight;
}

// ---------------- preview ----------------

function currentNote(rid) {
  const list = notesOf(rid);
  const want = S.noteSel[rid];
  return list.find((n) => n.id === want) || list.find((n) => n.status === "done") || list[0];
}

async function renderPreview(force = false) {
  const el = $("#preview");
  if (!S.sel || !rec(S.sel)) {
    if (force) el.innerHTML = `<div class="pv-body"><div class="pv-empty">${ICON.page}<p>L'aperçu de la note apparaîtra ici.</p></div></div>`;
    return;
  }
  const r = rec(S.sel);
  const notes = notesOf(r.id);
  const note = currentNote(r.id);
  const nj = activeJob(r.id, ["note", "revise"]);
  const sig = [r.id, S.tab, note && note.id, note && note.status, note && note.updated_at, notes.length, r.transcript_status, nj && nj.id, S.tab === "transcript" ? r.updated_at : 0, S.tab === "transcript" && !!S.speakers[r.id]].join("|");
  if (!force && S.sig.preview === sig) return;
  S.sig.preview = sig;

  const head = `<div class="pv-head">
    <div class="seg-ctl" role="tablist">
      <button data-tab="note" aria-pressed="${S.tab === "note"}">Note</button>
      <button data-tab="transcript" aria-pressed="${S.tab === "transcript"}" ${r.transcript_status === "done" ? "" : "disabled"}>Transcription</button></div>
    ${S.tab === "note" && notes.length > 1 ? `<select class="versions" id="f-ver" aria-label="Version de la note">${notes.map((n) =>
      `<option value="${n.id}" ${note && note.id === n.id ? "selected" : ""}>${esc(skillLabel(n.skill))}, ${TF.format(new Date(n.created_at * 1000))}${n.writer && n.writer !== "claude" ? " · " + esc(writerOf(n.writer).label) : ""}${n.status === "error" ? " (échec)" : n.status === "running" ? " (en cours)" : ""}</option>`).join("")}</select>` : ""}
    <span class="spacer"></span>
    ${S.tab === "note" && note && note.status === "done" ? `<a class="btn small hide-narrow" href="/api/notes/${note.id}/file?v=${Math.round(note.updated_at)}" target="_blank">Ouvrir ${note.pdf_path ? "le PDF" : "la note"}</a>
      ${IS_REMOTE ? "" : `<button class="btn quiet small hide-narrow" id="b-reveal">Finder</button>
      <button class="btn quiet small hide-narrow" id="b-work" title="Dossier de travail de Claude (notes.tex, figures, log)">Sources</button>`}` : ""}
  </div>`;

  let body = "";
  if (S.tab === "transcript") {
    body = `<div class="transcript" id="tr-body"><div class="inner">${speakersPanel(r)}<div id="tr-text"><p class="hint">Chargement…</p></div></div></div>`;
  } else if (note && note.status === "done" && note.pdf_path) {
    body = `${NARROW.matches ? `<div class="pv-empty">${ICON.page}<p>${esc(skillLabel(note.skill))}, prête.</p>
        <a class="btn primary" href="/api/notes/${note.id}/file?v=${Math.round(note.updated_at)}" target="_blank">Ouvrir le PDF</a></div>`
      : `<iframe title="Note PDF" src="/api/notes/${note.id}/file?v=${Math.round(note.updated_at)}#view=FitH&navpanes=0&pagemode=none"></iframe>`}
      ${note.session_id ? `<div class="revise"><textarea class="textarea" id="f-rev" rows="1" placeholder="Demander une retouche : « ajoute un exemple sur… »" aria-label="Retouche"></textarea>
      <button class="btn" id="b-rev" ${nj ? "disabled" : ""}>Retoucher</button></div>` : ""}`;
  } else if (note && note.status === "done") {
    body = `<div class="transcript" id="md-body"><div class="inner"><p class="hint">Chargement…</p></div></div>`;
  } else if (nj || (note && note.status === "running")) {
    body = `<div class="pv-empty">${ICON.page}<p>La note est en cours de rédaction. Le PDF s'affichera ici dès qu'il compile.</p></div>`;
  } else {
    body = `<div class="pv-empty">${ICON.page}<p>${r.transcript_status === "done" ? "Aucune note pour l'instant. Choisis un type de note à l'étape 2 et lance la rédaction." : "Transcris d'abord l'enregistrement : la note s'affichera ici."}</p></div>`;
  }
  el.innerHTML = head + `<div class="pv-body">${body}</div>`;
  el.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { S.tab = b.dataset.tab; renderPreview(true); }));
  const ver = $("#f-ver"); if (ver) ver.onchange = () => { S.noteSel[r.id] = +ver.value; renderPreview(true); };
  const rev = $("#b-reveal"); if (rev) rev.onclick = () => api(`/api/notes/${note.id}/reveal`, { body: {} });
  const wk = $("#b-work"); if (wk) wk.onclick = () => api(`/api/notes/${note.id}/workdir`, { body: {} });
  const frev = $("#f-rev");
  if (frev) {
    frev.oninput = () => { frev.style.height = "auto"; frev.style.height = Math.min(frev.scrollHeight + 2, 160) + "px"; };
    frev.onkeydown = (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) $("#b-rev").click(); };
  }
  const brev = $("#b-rev");
  if (brev) brev.onclick = async () => {
    const fb = $("#f-rev").value.trim();
    if (!fb) { toast("Écris d'abord ce qu'il faut changer."); return; }
    try { await api(`/api/notes/${note.id}/revise`, { body: { feedback: fb } }); toast("Retouche lancée"); }
    catch (e) { toast(e.message, true); }
  };
  if (S.tab === "transcript") {
    el.querySelectorAll(".voices-panel [data-spk]").forEach((i) => (i.onchange = () => saveSpeaker(r, +i.dataset.spk, i.value.trim())));
    el.querySelectorAll(".voices-panel .play").forEach((b) => (b.onclick = () => play(+b.dataset.t)));
    loadTranscript(r);
  }
  if ($("#md-body")) {
    const txt = await api(`/api/notes/${note.id}/file`).catch(() => "");
    $("#md-body .inner").innerHTML = `<pre style="white-space:pre-wrap;font:14px/1.6 var(--ui)">${esc(txt)}</pre>`;
  }
}

async function loadTranscript(r) {
  let txt = S.transcriptCache[r.id];
  if (!txt || S.transcriptCache[r.id + ":v"] !== r.updated_at) {
    txt = await api(`/api/recordings/${encodeURIComponent(r.id)}/transcript`).catch(() => "");
    S.transcriptCache[r.id] = txt;
    S.transcriptCache[r.id + ":v"] = r.updated_at;
  }
  const box = $("#tr-text");
  if (!box) return;
  const lines = txt.split("\n");
  const ids = spkMap(r.id);
  const toSec = (t) => t.split(":").map(Number).reduce((a, b) => a * 60 + b, 0);
  let html = "";
  for (const line of lines) {
    let m;
    if ((m = line.match(/^\[([\d:]+)\] \*\*(.+?)\*\* : (.*)$/))) {
      const id = m[2] in ids ? ids[m[2]] : (m[2] === "Voix non identifiée" ? -1 : null);
      html += `<div class="turn"><button class="who" data-t="${toSec(m[1])}" title="Écouter à partir de ${esc(m[1])}" style="--spk:${speakerColor(id)}"><span class="nm">${esc(m[2])}</span><span class="ts num">${esc(m[1])}</span></button><p>${esc(m[3])}</p></div>`;
    } else if ((m = line.match(/^# (.*)/))) html += `<h1>${esc(m[1])}</h1>`;
    else if ((m = line.match(/^## \[([\d:]+) – ([\d:]+)\]/))) {
      const secs = m[1].split(":").map(Number).reduce((a, b) => a * 60 + b, 0);
      html += `<h2><button data-t="${secs}" title="Écouter ce passage">${esc(m[1])} à ${esc(m[2])}</button></h2>`;
    } else if ((m = line.match(/^_(.*)_$/))) html += `<p class="sub">${esc(m[1])}</p>`;
    else if (line.trim()) html += `<p>${esc(line)}</p>`;
  }
  box.innerHTML = html || `<p class="hint">Transcription vide.</p>`;
  box.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => play(+b.dataset.t)));
}

function speakersPanel(r) {
  const sp = S.speakers[r.id];
  if (!sp || !sp.diarized) return "";
  const names = (r.participants || "").split(/[,;\n]/).map((x) => x.replace(/\(.*?\)/g, "").trim()).filter(Boolean);
  const voices = sp.speakers.filter((v) => v.id >= 0);
  return `<div class="voices-panel">
    <div class="vp-h"><strong>Intervenants</strong><span class="hint">Écoute un extrait, puis donne un nom à chaque voix. Le même nom pour deux voix les fusionne.</span></div>
    ${names.length ? `<datalist id="dl-names">${names.map((n) => `<option value="${esc(n)}">`).join("")}</datalist>` : ""}
    ${voices.map((v) => `<div class="vp-row">
      <span class="dot-spk" style="background:${speakerColor(v.id)}"></span>
      <input class="input small" data-spk="${v.id}" value="${esc(v.name)}" placeholder="Intervenant ${v.id + 1}" ${names.length ? 'list="dl-names"' : ""} aria-label="Nom de l'intervenant ${v.id + 1}">
      <span class="share"><i style="width:${Math.round((v.share || 0) * 100)}%;background:${speakerColor(v.id)}"></i></span>
      <span class="num hint pct">${Math.round((v.share || 0) * 100)} %</span>
      <button class="btn quiet small play" data-t="${v.sample_t}" title="Écouter un extrait">▶︎</button>
      <span class="sample">« ${esc(v.sample)} »</span>
    </div>`).join("")}
  </div>`;
}

async function saveSpeaker(r, id, name) {
  try {
    const sp = await api(`/api/recordings/${encodeURIComponent(r.id)}/speakers`, { body: { [id]: name } });
    S.speakers[r.id] = { ...sp, v: r.updated_at };
    toast(name ? `Voix ${id + 1} : ${name}` : `Voix ${id + 1} renommée « Intervenant ${id + 1} »`);
  } catch (e) { toast(e.message, true); }
}

// ---------------- settings ----------------

function openSettings(focus) {
  const d = D(), st = JSON.parse(JSON.stringify(d.settings));
  const sheet = $("#sheet");
  const langs = Object.keys(d.languages);
  const toolRow = (ok, label, fix) => `<div class="tool"><span class="dot ${ok ? "ok" : "err"}"></span>${esc(label)}${ok ? "" : ` <span class="hint">${fix}</span>`}</div>`;
  const modelOpts = (lang, cur) => d.models.filter((m) => supports(m, lang)).map((m) =>
    `<option value="${m.key}" ${cur === m.key ? "selected" : ""} ${m.usable ? "" : "disabled"}>${esc(m.label)}${m.usable ? "" : " (trop lourd)"}</option>`).join("");
  const modelJobs = d.jobs.filter((j) => j.kind === "model" && (j.status === "running" || j.status === "queued"));
  sheet.innerHTML = `<div class="sheet" role="dialog" aria-modal="true" aria-labelledby="set-t">
    <div class="sheet-h"><h2 id="set-t">Réglages</h2>
      <nav class="sheet-nav" aria-label="Sections">${[["s-writer-sec", "Rédaction"], ["s-sec-types", "Enregistrements"], ["s-sec-tr", "Transcription"], ["s-sec-plaud", "Plaud"], ["s-sec-mac", "Ce Mac"]].map(([id, l]) => `<a href="#${id}" data-jump="${id}">${l}</a>`).join("")}</nav>
      <button class="icon-btn" id="s-close" aria-label="Fermer">${ICON.close}</button></div>
    <div class="sheet-b">
      ${S.update && S.update.available ? updateBlock(d) : ""}
      <section id="s-writer-sec"><h3>Rédaction des notes</h3>
        <p class="hint" style="margin:-4px 0 10px">Qui rédige les notes à partir de la transcription. La transcription reste toujours sur ton Mac ; seul son texte est envoyé au service choisi (sauf modèle local).</p>
        <div id="s-writer"></div></section>
      <section><h3>Mise en forme des notes</h3>
        <div class="grid2">
          <div class="field"><label for="s-skill">Type de séance par défaut (cours)</label>
            <select class="select" id="s-skill">${d.skills.filter((s) => (s.profiles || ["cours"]).includes("cours")).map((s) => `<option value="${esc(s.key)}" ${st.default_skill === s.key ? "selected" : ""}>${esc(s.label)}</option>`).join("")}</select></div>
          <div class="field"><label for="s-nl">Langue des notes</label>
            <select class="select" id="s-nl"><option value="fr" ${st.note_language === "fr" ? "selected" : ""}>Français</option><option value="en" ${st.note_language === "en" ? "selected" : ""}>English</option></select></div>
          <div class="field"><label for="s-tex">Moteur LaTeX</label>
            <select class="select" id="s-tex">${[["auto", "Automatique"], ["latexmk", "latexmk + LuaLaTeX (MacTeX)"], ["xelatex", "latexmk + XeLaTeX (MacTeX)"], ["tectonic", "Tectonic"]].map(([k, l]) => `<option value="${k}" ${st.latex_engine === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        </div>
        <p class="hint" style="margin-top:10px">Les PDF sont copiés dans <code>${esc(d.output_dir)}</code>. Les types de note sont les dossiers de <code>skills/</code> : modifie-les ou ajoute les tiens (la ligne <code>profiles:</code> de leur SKILL.md dit pour quels types d'enregistrement ils apparaissent).</p></section>
      <section id="s-sec-types"><h3>Types d'enregistrement</h3>
        <div class="field"><label for="s-prof">Type donné aux nouveaux enregistrements</label>
          <select class="select" id="s-prof" style="max-width:260px">${(d.profiles || []).map((p) => `<option value="${esc(p.key)}" ${st.default_profile === p.key ? "selected" : ""}>${esc(p.label)}</option>`).join("")}</select></div>
        <p class="hint">Chaque type adapte la transcription (séparation des voix), les libellés et les notes proposées : ${(d.profiles || []).map((p) => esc(p.label)).join(", ")}. Tu peux en changer pour chaque enregistrement. Pour créer tes propres types, ajoute un fichier <code>profiles.json</code> (voir le README).</p></section>
      <section><h3>Automatisation</h3>
        <label class="check"><input type="checkbox" id="s-adl" ${st.auto_download ? "checked" : ""}> Télécharger l'audio des nouveaux enregistrements</label>
        <label class="check"><input type="checkbox" id="s-atr" ${st.auto_transcribe ? "checked" : ""}> Les transcrire aussitôt, dans la langue par défaut</label>
        <label class="check"><input type="checkbox" id="s-ant" ${st.auto_note ? "checked" : ""}> Puis rédiger la note par défaut de leur type (compte rendu pour une réunion, note de cours pour un cours…)</label>
        <div class="field"><label for="s-min">Ignorer pour l'automatisation les enregistrements de moins de</label>
          <select class="select" id="s-min" style="max-width:200px">${[0, 2, 5, 10, 20, 30].map((n) => `<option value="${n}" ${st.auto_min_minutes == n ? "selected" : ""}>${n} min</option>`).join("")}</select></div></section>
      <section id="s-sec-tr"><h3>Transcription</h3>
        <div class="grid2">
          <div class="field"><label for="s-dl">Langue par défaut</label>
            <select class="select" id="s-dl">${langs.map((k) => `<option value="${k}" ${st.default_language === k ? "selected" : ""}>${esc(d.languages[k])}</option>`).join("")}</select></div>
          <div class="field"><label for="s-chunk">Taille des segments</label>
            <select class="select" id="s-chunk">${[5, 10, 15, 20].map((n) => `<option value="${n}" ${st.chunk_minutes == n ? "selected" : ""}>${n} min</option>`).join("")}</select></div>
          <div class="field"><label for="s-mfr">Modèle pour le français</label><select class="select" id="s-mfr">${modelOpts("fr", st.language_models.fr)}</select></div>
          <div class="field"><label for="s-men">Modèle pour l'anglais</label><select class="select" id="s-men">${modelOpts("en", st.language_models.en)}</select></div>
          <div class="field"><label for="s-mauto">Modèle en détection auto</label><select class="select" id="s-mauto">${modelOpts("auto", st.language_models.auto)}</select></div>
          <div class="field"><label for="s-fb">Modèle de secours</label><select class="select" id="s-fb">${modelOpts("auto", st.fallback_model)}</select></div>
        </div>
        <label class="check"><input type="checkbox" id="s-heavy" ${st.allow_heavy_models ? "checked" : ""}> Autoriser les modèles plus lourds que la mémoire conseillée (risque de forte lenteur)</label></section>
      <section><h3>Modèles installés</h3>
        ${d.models.map((m) => {
          const j = modelJobs.find((x) => x.params && x.params.model === m.key);
          return `<div class="model-row">${vendorTile(m.vendor)}<span class="name">${esc(m.label)} <small class="hint">${esc(m.vendor)}, ${m.builtin ? "intégré à macOS" : NF1.format(m.size_gb) + " Go"}</small></span>
            <span class="desc">${m.usable ? esc(m.blurb) : esc(m.unavailable_reason || `Demande ${m.min_ram_gb} Go de RAM.`)}</span>
            <span class="act">${m.downloaded ? `<span class="tag ok">Prêt${m.disk_bytes ? `, ${NF1.format(m.disk_bytes / 2 ** 30)} Go` : ""}</span>`
              : j ? `<span class="hint num">${esc(j.detail || j.stage || "en attente")}</span>`
              : `<button class="btn small" data-dl="${m.key}" ${m.usable ? "" : "disabled"}>${m.builtin ? "Préparer" : "Télécharger"}</button>`}</span></div>`;
        }).join("")}</section>
      <section id="s-sec-plaud"><h3>Plaud</h3>
        <div class="grid2">
          <div class="field"><label for="s-poll">Vérifier les nouveaux enregistrements toutes les</label>
            <select class="select" id="s-poll">${[1, 2, 5, 10, 15, 30, 60].map((n) => `<option value="${n}" ${st.poll_minutes == n ? "selected" : ""}>${n} min</option>`).join("")}</select></div>
          <div class="field"><label for="s-look">Remonter jusqu'à</label>
            <select class="select" id="s-look">${[7, 14, 30, 60, 120, 365].map((n) => `<option value="${n}" ${st.lookback_days == n ? "selected" : ""}>${n} jours</option>`).join("")}</select></div>
        </div>
        <p class="hint" style="margin-top:10px">Compte : ${esc(d.sync.user || "non connecté")}. Pour changer de compte : <code>${esc(d.login_command)}</code></p></section>
      <section id="s-sec-mac"><h3>Ce Mac</h3>
        <p class="hint">${esc(d.system.chip)}, ${NF1.format(d.system.ram_gb)} Go de mémoire${d.system.apple_silicon ? "" : ". Attention : les modèles MLX demandent une puce Apple."}
          ${d.service ? " Notepin Studio tourne en arrière-plan et démarre avec ta session." : " Notepin Studio tourne dans une fenêtre Terminal."}</p>
        ${S.update && S.update.available ? "" : updateBlock(d)}
        ${d.service ? '<div class="actions" style="margin:0 0 12px"><button class="btn small" id="s-restart">Redémarrer Notepin Studio</button><span class="hint">Si quelque chose semble bloqué.</span></div>' : ""}
        <div class="tools">
          ${toolRow(d.tools.mlx_audio, "Moteur MLX", "voir README")}
          ${toolRow(d.tools.ffmpeg, "ffmpeg", "brew install ffmpeg")}
          ${toolRow(d.tools.node, "Node.js (Plaud)", "brew install node")}
          ${toolRow(writerOf(d.settings.writer).ready, `Rédaction : ${writerName(d.settings.writer)}`, "voir Rédaction ci-dessous")}
          ${toolRow(!!d.tools.latex, d.tools.latex ? `LaTeX (${d.tools.latex})` : "LaTeX", "brew install tectonic")}
        </div></section>
    </div>
    <div class="sheet-f"><button class="btn primary" id="s-save">Enregistrer</button><button class="btn quiet" id="s-cancel">Annuler</button></div>
  </div>`;
  sheet.hidden = false;
  const close = () => { sheet.hidden = true; sheet.innerHTML = ""; };
  $("#s-close").onclick = close;
  sheet.querySelectorAll("[data-jump]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); $("#" + a.dataset.jump).scrollIntoView({ block: "start", behavior: "smooth" }); }));
  const rs = $("#s-restart");
  if (rs) rs.onclick = async () => {
    rs.disabled = true; rs.textContent = "Redémarrage…";
    await api("/api/restart", { body: {} }).catch(() => {});
    setTimeout(() => location.reload(), 6000);
  };
  $("#s-cancel").onclick = close;
  const su = $("#s-update");
  if (su) su.onclick = async () => {
    su.disabled = true; su.textContent = "Mise à jour…";
    try {
      const r = await api("/api/update", { body: {} });
      if (r.restarting) { toast("Mise à jour installée, redémarrage…"); setTimeout(() => location.reload(), 9000); }
      else toast("Mise à jour installée : relance Notepin Studio.command pour l'appliquer.");
    } catch (e) { toast(e.message, true); su.disabled = false; su.textContent = "Réessayer"; }
  };
  const sc = $("#s-check");
  if (sc) sc.onclick = async () => { sc.disabled = true; sc.textContent = "Vérification…"; await checkUpdate(true); close(); openSettings(); };
  sheet.onclick = (e) => { if (e.target === sheet) close(); };
  sheet.querySelectorAll("[data-dl]").forEach((b) => (b.onclick = async () => {
    await api(`/api/models/${b.dataset.dl}/download`, { body: {} });
    toast("Téléchargement du modèle lancé, suis-le dans les tâches");
    close();
  }));
  $("#s-save").onclick = async () => {
    const v = (id) => $(id).value, c = (id) => $(id).checked;
    const patch = {
      poll_minutes: +v("#s-poll"), lookback_days: +v("#s-look"),
      auto_download: c("#s-adl"), auto_transcribe: c("#s-atr"), auto_note: c("#s-ant"), auto_min_minutes: +v("#s-min"),
      default_language: v("#s-dl"), chunk_minutes: +v("#s-chunk"), allow_heavy_models: c("#s-heavy"), default_profile: v("#s-prof"),
      language_models: { ...st.language_models, fr: v("#s-mfr"), en: v("#s-men"), auto: v("#s-mauto") },
      fallback_model: v("#s-fb"), default_skill: v("#s-skill"), note_language: v("#s-nl"),
      latex_engine: v("#s-tex"),
      writer: st.writer, claude_model: st.claude_model, claude_effort: st.claude_effort,
      codex_model: (st.codex_model || "").trim(), codex_effort: st.codex_effort,
      api_preset: st.api_preset, api_base_url: (st.api_base_url || "").trim(), api_model: (st.api_model || "").trim(),
    };
    try {
      D().settings = await api("/api/settings", { body: patch });
      D().models = await api("/api/models");
      D().writers = (await api("/api/writers")).writers;
      toast("Réglages enregistrés");
      close();
      S.sig = {};
      render();
    } catch (e) { toast(e.message, true); }
  };
  renderWriterSettings(st);
  api("/api/writers").then((x) => { D().writers = x.writers; if ($("#s-writer")) renderWriterSettings(st); }).catch(() => {});
  if (focus === "writer") $("#s-writer-sec").scrollIntoView({ block: "start" }); else $("#s-close").focus();
}

// ---------------- writers (Claude, ChatGPT, API) ----------------

const EFFORTS = [["medium", "Moyen"], ["high", "Élevé"], ["xhigh", "Très élevé"], ["max", "Maximum"]];
const sel = (id, opts, cur) => `<select class="select" id="${id}">${opts.map(([k, l]) => `<option value="${esc(k)}" ${cur === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;

function renderWriterSettings(st) {
  const box = $("#s-writer");
  if (!box) return;
  const d = D(), ws = d.writers || [], presets = d.api_presets || {};
  const w = ws.find((x) => x.key === st.writer) || ws[0] || {};
  const status = (x) => x.ready ? `<span class="tag ok">${ICONS.check}Prêt</span>` : `<span class="tag">À configurer</span>`;
  const keyField = (account, hint, url, optional) => `
    <div class="field"><label for="s-key">Clé API ${optional ? '<span class="hint">(facultative)</span>' : ""}</label>
      <div class="key-row"><input class="input" id="s-key" type="password" autocomplete="off" spellcheck="false" placeholder="${hint ? `Enregistrée (${esc(hint)}) : colle une autre clé pour la remplacer` : "Colle ta clé ici"}">
        <button class="btn small" id="s-key-save" data-account="${esc(account)}">Enregistrer la clé</button>
        ${hint ? `<button class="btn quiet small" id="s-key-del" data-account="${esc(account)}">Supprimer</button>` : ""}</div>
      <div class="hint" style="margin-top:5px">Gardée dans le Trousseau de ton Mac, jamais dans un fichier.${url ? ` <a href="${esc(url)}" target="_blank" rel="noopener">Obtenir une clé</a>.` : ""}</div></div>`;
  let panel = "";
  if (w.engine === "claude") {
    panel = `${w.key === "claude-key" ? keyField("anthropic", w.key_hint, w.key_url) : ""}
      ${!w.installed || (w.key === "claude" && !w.logged_in) ? `<div class="actions" style="margin:4px 0 10px"><button class="btn small" data-login="claude">${w.installed ? "Connecter Claude Code" : "Installer Claude Code"}</button><span class="hint">Une fenêtre Terminal s'ouvre : connecte-toi, puis tape /exit.</span></div>` : ""}
      <div class="grid2"><div class="field"><label for="s-cm">Modèle Claude</label>${sel("s-cm", [["opus", "Opus (le plus soigné)"], ["sonnet", "Sonnet (plus rapide)"], ["fable", "Fable"]], st.claude_model)}</div>
        <div class="field"><label for="s-ce">Effort</label>${sel("s-ce", EFFORTS, st.claude_effort)}</div></div>`;
  } else if (w.engine === "codex") {
    panel = `${w.ready ? `<p class="hint">${esc(w.detail || "Connecté.")}</p>` : `<div class="actions" style="margin:4px 0 10px"><button class="btn small" data-login="codex">${w.installed ? "Se connecter avec ChatGPT" : "Installer Codex et se connecter"}</button><span class="hint">Une fenêtre Terminal s'ouvre, puis la page de connexion ChatGPT.</span></div>`}
      <div class="grid2"><div class="field"><label for="s-xm">Modèle <span class="hint">(facultatif)</span></label><input class="input" id="s-xm" value="${esc(st.codex_model || "")}" placeholder="Celui de Codex par défaut"></div>
        <div class="field"><label for="s-xe">Effort de réflexion</label>${sel("s-xe", [["low", "Faible"], ["medium", "Moyen"], ["high", "Élevé"], ["xhigh", "Très élevé"]], st.codex_effort)}</div></div>`;
  } else if (w.engine === "api") {
    const p = presets[st.api_preset] || {};
    panel = `<div class="grid2"><div class="field"><label for="s-ap">Service</label>${sel("s-ap", Object.entries(presets).map(([k, x]) => [k, x.label]), st.api_preset)}</div>
        ${st.api_preset === "custom" ? `<div class="field"><label for="s-au">Adresse de l'API</label><input class="input" id="s-au" value="${esc(st.api_base_url || "")}" placeholder="https://…/v1"></div>` : `<div class="field"><label>Adresse</label><div class="hint" style="padding-top:8px"><code>${esc(p.base_url || "")}</code></div></div>`}</div>
      ${p.help ? `<p class="hint">${esc(p.help)}</p>` : ""}
      ${p.local ? "" : keyField(`api:${st.api_preset}`, st.api_preset === w.preset ? w.key_hint : null, p.key_url, p.optional_key)}
      <div class="field"><label for="s-am">Modèle</label>
        <div class="key-row"><input class="input" id="s-am" list="dl-models" value="${esc(st.api_model || "")}" placeholder="ex. le nom exact du modèle">
          <button class="btn small" id="s-list">Lister les modèles</button></div>
        <datalist id="dl-models"></datalist>
        <div class="hint" style="margin-top:5px">Choisis un modèle récent et capable (long contexte) : la transcription d'un cours d'1 h 30 fait environ 25 000 mots. Les petits modèles locaux donnent des notes plus pauvres et compilent moins bien.</div></div>`;
  }
  box.innerHTML = `<div class="choices" role="radiogroup">${ws.map((x) => `<label class="choice ${x.key === w.key ? "picked" : ""}">
      <input type="radio" name="writer" value="${esc(x.key)}" ${x.key === w.key ? "checked" : ""}>
      <span class="name">${esc(x.label)}<small>${esc(x.sub)}</small></span><span class="desc">${esc(x.blurb)}${x.ready || x.key !== w.key ? "" : ` <span class="err-txt">${esc(x.reason)}</span>`}</span>
      <span class="right">${status(x)}</span></label>`).join("")}</div>
    <div class="writer-panel">${panel}</div>`;
  box.querySelectorAll('input[name="writer"]').forEach((i) => (i.onchange = () => { st.writer = i.value; renderWriterSettings(st); }));
  const bind = (id, k) => { const el = $("#" + id); if (el) el.oninput = el.onchange = () => (st[k] = el.value); };
  bind("s-cm", "claude_model"); bind("s-ce", "claude_effort"); bind("s-xm", "codex_model"); bind("s-xe", "codex_effort");
  bind("s-au", "api_base_url"); bind("s-am", "api_model");
  const ap = $("#s-ap"); if (ap) ap.onchange = async () => {
    st.api_preset = ap.value; st.api_model = "";
    // The preset decides which stored key is used: save it now so the status and the model list follow.
    await api("/api/settings", { body: { api_preset: st.api_preset, api_model: "" } }).then((x) => (D().settings = { ...D().settings, api_preset: x.api_preset, api_model: x.api_model })).catch(() => {});
    D().writers = (await api("/api/writers").catch(() => ({ writers: D().writers }))).writers;
    renderWriterSettings(st);
  };
  box.querySelectorAll("[data-login]").forEach((b) => (b.onclick = async () => {
    const res = await api(`/api/writers/${b.dataset.login}/login`, { body: {} }).catch((e) => ({ error: e.message }));
    toast(res.opened ? "Termine la connexion dans le Terminal, puis rouvre les Réglages." : `Lance dans un Terminal : ${res.command || res.error}`);
  }));
  const ks = $("#s-key-save"); if (ks) ks.onclick = async () => {
    const key = $("#s-key").value.trim();
    if (!key) { toast("Colle d'abord la clé."); return; }
    try {
      if (st.writer === "api") await api("/api/settings", { body: { api_preset: st.api_preset, api_base_url: st.api_base_url || "" } });
      D().writers = (await api("/api/writers/key", { body: { account: ks.dataset.account, key } })).writers;
      toast("Clé enregistrée dans le Trousseau"); renderWriterSettings(st);
    } catch (e) { toast(e.message, true); }
  };
  const kd = $("#s-key-del"); if (kd) kd.onclick = async () => {
    D().writers = (await api("/api/writers/key", { body: { account: kd.dataset.account, key: "" } })).writers;
    toast("Clé supprimée"); renderWriterSettings(st);
  };
  const ls = $("#s-list"); if (ls) ls.onclick = async () => {
    ls.disabled = true; ls.textContent = "Recherche…";
    try {
      await api("/api/settings", { body: { api_preset: st.api_preset, api_base_url: st.api_base_url || "" } });
      const { models } = await api("/api/writers/api/models");
      $("#dl-models").innerHTML = models.map((m) => `<option value="${esc(m)}">`).join("");
      toast(models.length ? `${models.length} modèles disponibles : clique dans le champ Modèle pour choisir` : "Aucun modèle trouvé");
      $("#s-am").focus();
    } catch (e) { toast(e.message, true); }
    ls.disabled = false; ls.textContent = "Lister les modèles";
  };
}

// ---------------- updates ----------------

function updateBlock(d) {
  const u = S.update;
  const v = `Version ${esc(d.version)}${u && u.current ? ` (${esc(u.current)})` : ""}`;
  if (IS_REMOTE || !u || !u.supported) return `<p class="hint">${v}.</p>`;
  if (u.available) return `<div class="update-box"><p><strong>Mise à jour disponible</strong> : ${u.available} nouveauté${u.available > 1 ? "s" : ""}.</p>
      ${u.changes && u.changes.length ? `<ul>${u.changes.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}
      <div class="actions" style="margin:8px 0 0"><button class="btn primary small" id="s-update">Mettre à jour</button><span class="hint">Tes notes, réglages et modèles sont conservés.</span></div></div>`;
  return `<div class="actions" style="margin:0 0 12px"><span class="hint">${v}${u.error ? `. ${esc(u.error)}` : ", à jour."}</span><button class="btn quiet small" id="s-check">Vérifier</button></div>`;
}

async function checkUpdate(force = false) {
  if (IS_REMOTE) return;
  try { S.update = await api(`/api/update${force ? "?force=true" : ""}`); } catch { S.update = null; }
  renderBar();
}

// ---------------- events ----------------

let raf = 0;
function render() {
  if (raf) return;
  raf = requestAnimationFrame(() => {
    raf = 0;
    renderBar();
    renderList();
    if (!S.sel) renderDetail(false);
    if (S.sel && rec(S.sel)) {
      renderTimeline();
      renderStep1(false);
      renderStep2(false);
      renderPreview(false);
    }
  });
}

function connect() {
  const es = new EventSource("/api/events");
  es.onmessage = (e) => {
    const { type, data } = JSON.parse(e.data);
    const d = D();
    switch (type) {
      case "job":
        upsert(d.jobs, data);
        if (data.kind === "model" && data.status === "done") refreshModels();
        if (data.kind === "transcribe" && data.status === "done") refreshModels();
        render();
        break;
      case "log": {
        const j = d.jobs.find((x) => x.id === data.job_id);
        if (j) {
          j.log = [...(j.log || []), data.line].slice(-80);
          if (j.recording_id === S.sel) {
            updateLog(["note", "revise"].includes(j.kind) ? "log2" : "log1", j);
          }
        }
        break;
      }
      case "recording": {
        upsert(d.recordings, data);
        const sp = S.speakers[data.id];
        if (data.id === S.sel && data.transcript_status === "done" && data.num_speakers && (!sp || sp.v !== data.updated_at)) loadSpeakers(data.id);
        else if (!data.num_speakers) delete S.speakers[data.id];
        render();
        break;
      }
      case "recording_removed":
        d.recordings = d.recordings.filter((r) => r.id !== data.id);
        if (S.sel === data.id) select(null); else render();
        break;
      case "note": upsert(d.notes, data); render(); break;
      case "sync": d.sync = data; render(); break;
      case "stats": d.live = data; renderMac(); break;
      case "settings": d.settings = data; break;
      case "models": refreshModels(); break;
      case "support": if (data.recording_id === S.sel) loadSupport(S.sel); break;
    }
  };
  es.onerror = () => {
    $("#b-sync") && ($("#b-sync").title = "Connexion au serveur perdue, nouvel essai…");
  };
}

async function refreshModels() {
  D().models = await api("/api/models").catch(() => D().models);
  render();
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (!$("#sheet").hidden) { $("#sheet").hidden = true; $("#sheet").innerHTML = ""; }
    else if (S.pop) { S.pop = false; renderBar(); }
  }
  if ((e.key === "ArrowDown" || e.key === "ArrowUp") && document.activeElement && document.activeElement.classList.contains("rec")) {
    e.preventDefault();
    const items = [...document.querySelectorAll(".rec")];
    const i = items.indexOf(document.activeElement) + (e.key === "ArrowDown" ? 1 : -1);
    if (items[i]) { select(items[i].dataset.id); document.querySelector(`.rec[data-id="${CSS.escape(items[i].dataset.id)}"]`).focus(); }
  }
});
document.addEventListener("click", (e) => {
  if (S.pop && !e.target.closest(".pop") && !e.target.closest("#b-queue") && !e.target.closest("#b-phone")) { S.pop = false; renderBar(); }
});

(async function init() {
  try {
    S.data = await api("/api/state");
  } catch (e) {
    document.body.innerHTML = `<div class="empty"><h3>Serveur injoignable</h3><p>Relance Notepin Studio.command.</p></div>`;
    return;
  }
  const m = location.hash.match(/r=([^&]+)/);
  const first = m ? decodeURIComponent(m[1]) : null;
  renderBar();
  renderList();
  const fallback = NARROW.matches ? null : (S.data.recordings[0] || {}).id || null;
  select(first && rec(first) ? first : fallback);
  NARROW.addEventListener("change", () => { S.sig = {}; renderPreview(true); });
  connect();
  checkUpdate();
  setInterval(checkUpdate, 6 * 3600 * 1000);
})();
