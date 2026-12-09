/* Notepin Studio — icônes originales (trait 1,5, 24×24). Aucun logo de marque. */
"use strict";

const SV = (body, vb = "0 0 24 24") =>
  `<svg viewBox="${vb}" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;

window.ICONS = {
  // Logo : un pin (cercle) où le son devient des lignes de texte.
  logo: `<svg viewBox="0 0 64 64" aria-hidden="true">
      <rect width="64" height="64" rx="15" fill="#2F54C8"/>
      <circle cx="32" cy="32" r="21" fill="#fff"/>
      <rect x="17.5" y="28" width="3.6" height="8" rx="1.8" fill="#2F54C8"/>
      <rect x="23.2" y="24" width="3.6" height="16" rx="1.8" fill="#2F54C8"/>
      <rect x="28.9" y="20" width="3.6" height="24" rx="1.8" fill="#1C2333"/>
      <rect x="35" y="25" width="11.5" height="3" rx="1.5" fill="#1C2333"/>
      <rect x="35" y="30.5" width="8.5" height="3" rx="1.5" fill="#2F54C8"/>
      <rect x="35" y="36" width="10.5" height="3" rx="1.5" fill="#2F54C8"/>
    </svg>`,

  // Types de séance
  skill: {
    "cours-magistral": SV('<path d="M6.5 8.5h11l-1.6 3.5H8.1z"/><path d="M12 12v7.5M8.5 19.5h7"/><path d="M12 8.5V5.8"/><circle cx="12" cy="4.4" r="1.4"/>'),
    "cours-ia-data": SV('<circle cx="5.5" cy="7" r="2"/><circle cx="5.5" cy="17" r="2"/><circle cx="12" cy="12" r="2.2"/><circle cx="18.5" cy="7" r="2"/><circle cx="18.5" cy="17" r="2"/><path d="M7.3 7.9l2.8 2.8M7.3 16.1l2.8-2.8M13.9 10.7l2.8-2.8M13.9 13.3l2.8 2.8"/>'),
    "cours-maths": SV('<path d="M15.5 4.2c-1.9-.6-3.3.3-3.5 2.3l-1 11c-.2 2-1.6 2.9-3.5 2.3"/><path d="M15 12.5h4.5M17.25 10.25v4.5"/>'),
    "td-exercices": SV('<rect x="5" y="4.5" width="12" height="16" rx="2"/><path d="M8 4.5V3.5h6v1"/><path d="M8 10.5l1.6 1.6L13 8.7"/><path d="M8 16h5"/><path d="M19.5 9.5l-4.8 8.3-1.9.6.2-2 4.8-8.3z"/>'),
    "seminaire": SV('<rect x="9.25" y="3.5" width="5.5" height="10" rx="2.75"/><path d="M6.5 11.5a5.5 5.5 0 0 0 11 0"/><path d="M12 17v3.5M9 20.5h6"/>'),
    "fiche-revision": SV('<rect x="4.5" y="7.5" width="12" height="13" rx="2"/><path d="M8 4.5h9.5a2 2 0 0 1 2 2V17"/><path d="M11.3 10.3 9.3 14h3l-2 3.7"/>'),
    // Réunions, appels, entretiens
    reunion: SV('<circle cx="12" cy="7.5" r="2.6"/><circle cx="5.5" cy="10" r="2"/><circle cx="18.5" cy="10" r="2"/><path d="M7.5 19.5v-1.2a4.5 4.5 0 0 1 9 0v1.2"/><path d="M2.5 18.5v-.6A3 3 0 0 1 6.6 15M21.5 18.5v-.6a3 3 0 0 0-4.1-2.9"/>'),
    appel: SV('<path d="M6.6 3.8 9 3.5l1.6 4.1-2 1.4a11 11 0 0 0 6.4 6.4l1.4-2 4.1 1.6-.3 2.4a2 2 0 0 1-2.1 1.8A15.5 15.5 0 0 1 4.8 5.9a2 2 0 0 1 1.8-2.1z"/><path d="M14.5 3.8a6 6 0 0 1 5.7 5.7M14.3 7a3 3 0 0 1 2.7 2.7"/>'),
    entretien: SV('<path d="M3.5 6.5a2 2 0 0 1 2-2h7a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2H8.5l-3 2.5v-2.5a2 2 0 0 1-2-2z"/><path d="M17.5 9h1a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2v2.5l-3-2.5h-3.5a2 2 0 0 1-2-2v-.5"/>'),
    recap: SV('<rect x="5" y="3.5" width="14" height="17" rx="2"/><path d="M8.5 8.5l1.2 1.2 2-2.2M8.5 13l1.2 1.2 2-2.2M8.5 17.5h.01"/><path d="M13.5 9h2.5M13.5 13.5h2.5M11.5 17.5h4.5"/>'),
    verbatim: SV('<path d="M5 7.5h14M5 11.5h10M5 15.5h12"/><path d="M5 19.5h7"/><path d="M19 13.5l1.5 1.5-1.5 1.5"/>'),
    default: SV('<path d="M7 3.5h7l4 4v13H7z"/><path d="M14 3.5v4h4M9.5 12h6M9.5 15.5h6"/>'),
  },

  // Divers
  pin: SV('<circle cx="12" cy="10" r="5.5"/><path d="M10.2 10h.01M12 8v4M13.8 9v2"/><path d="M12 15.5V20"/>'),
  upload: SV('<path d="M12 15V4.5M8 8.5l4-4 4 4"/><path d="M5 14.5v3a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-3"/>'),
  wave: SV('<path d="M4 12h1.5M8 8.5v7M11 5.5v13M14 8v8M17 10.5v3M20 12h-.5"/>'),
  page: SV('<path d="M7 3.5h7l4 4v13H7z"/><path d="M14 3.5v4h4M9.5 12h6M9.5 15.5h4"/>'),
  check: SV('<path d="M5 12.5l4.2 4.2L19 7"/>'),
  chip: SV('<rect x="6.5" y="6.5" width="11" height="11" rx="2"/><path d="M9.5 3.5v3M14.5 3.5v3M9.5 17.5v3M14.5 17.5v3M3.5 9.5h3M3.5 14.5h3M17.5 9.5h3M17.5 14.5h3"/>'),
  sparkle: SV('<path d="M12 4v4M12 16v4M4 12h4M16 12h4"/><path d="M12 9.5l.9 1.6 1.6.9-1.6.9-.9 1.6-.9-1.6-1.6-.9 1.6-.9z"/>'),
};

// Pastilles fournisseurs : une initiale sur un fond doux (pas de logo).
window.VENDOR_TILE = {
  Mistral: { letter: "M", bg: "#FFF0E3", fg: "#B4500E" },
  NVIDIA: { letter: "N", bg: "#ECF6E4", fg: "#3D7412" },
  OpenAI: { letter: "O", bg: "#EEF0F3", fg: "#1C2333" },
  Alibaba: { letter: "A", bg: "#F1ECFD", fg: "#5B3FB0" },
  Apple: { icon: "chip", bg: "#EEF0F3", fg: "#1C2333" },
  Test: { letter: "T", bg: "#EEF0F3", fg: "#687083" },
};

// Badges de type de fichier
window.FILE_BADGE = {
  pdf: { label: "PDF", fg: "#B4380B", bg: "#FCEEE7" },
  pptx: { label: "PPT", fg: "#9A6412", bg: "#FBF2E2" },
  docx: { label: "DOC", fg: "#2443A6", bg: "#EAEFFC" },
  image: { label: "IMG", fg: "#17825A", bg: "#E6F4EE" },
  heic: { label: "IMG", fg: "#17825A", bg: "#E6F4EE" },
  txt: { label: "TXT", fg: "#4A5263", bg: "#EEF0F3" },
  md: { label: "MD", fg: "#4A5263", bg: "#EEF0F3" },
  tex: { label: "TEX", fg: "#4A5263", bg: "#EEF0F3" },
};

window.vendorTile = function (vendor) {
  const t = window.VENDOR_TILE[vendor] || { letter: (vendor || "?").charAt(0).toUpperCase(), bg: "#EEF0F3", fg: "#1C2333" };
  const inner = t.icon ? window.ICONS[t.icon] : `<span>${t.letter}</span>`;
  return `<span class="vtile" style="background:${t.bg};color:${t.fg}" title="${vendor || ""}">${inner}</span>`;
};

window.fileBadge = function (kind) {
  const b = window.FILE_BADGE[kind] || { label: (kind || "?").slice(0, 3).toUpperCase(), fg: "#4A5263", bg: "#EEF0F3" };
  return `<span class="fbadge" style="background:${b.bg};color:${b.fg}">${b.label}</span>`;
};

window.skillIcon = function (key, iconName) {
  const set = window.ICONS.skill;
  return set[iconName] || set[key] || set.default;
};

// Types d'enregistrement (profils)
window.profileIcon = function (icon) {
  const set = window.ICONS.skill;
  return set[icon] || (icon === "cours" ? set["cours-magistral"] : set.default);
};

// Couleurs des voix (séparation des intervenants), lisibles sur fond blanc.
window.SPEAKER_COLORS = ["#2F54C8", "#D2552B", "#17825A", "#7A4FE0", "#A86A12", "#0F7A72", "#B83280", "#4A5263"];
window.speakerColor = function (id) {
  return id == null || id < 0 ? "#9AA1B0" : window.SPEAKER_COLORS[id % window.SPEAKER_COLORS.length];
};

// Illustration d'accueil : pin → son → page
window.ICONS.hero = `<svg viewBox="0 0 220 84" fill="none" aria-hidden="true">
  <circle cx="34" cy="42" r="24" fill="#EAEFFC"/>
  <circle cx="34" cy="42" r="14" fill="#fff" stroke="#2F54C8" stroke-width="2"/>
  <path d="M29 42v.01M34 37v10M39 39.5v5" stroke="#2F54C8" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M66 42h18" stroke="#CBD1DB" stroke-width="2" stroke-linecap="round" stroke-dasharray="1 6"/>
  <g stroke="#2F54C8" stroke-width="3" stroke-linecap="round">
    <path d="M96 38v8M104 31v22M112 26v32M120 33v18M128 39v6"/>
  </g>
  <path d="M140 42h18" stroke="#CBD1DB" stroke-width="2" stroke-linecap="round" stroke-dasharray="1 6"/>
  <rect x="168" y="14" width="40" height="56" rx="5" fill="#fff" stroke="#1C2333" stroke-width="2"/>
  <rect x="175" y="22" width="18" height="4" rx="2" fill="#2F54C8"/>
  <path d="M175 33h26M175 40h22M175 47h26" stroke="#CBD1DB" stroke-width="2.4" stroke-linecap="round"/>
  <rect x="175" y="54" width="26" height="9" rx="2" fill="#EAEFFC"/>
</svg>`;
