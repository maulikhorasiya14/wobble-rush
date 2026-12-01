// Translations. English is written in the page and the code itself (it's the
// fallback); other languages live in static/i18n/<lang>.json as flat
// {key: text} maps. Text can hold {name} placeholders.
//
//   t("menu.play", "PLAY")             -> the text in the current language
//   <b data-i18n="menu.play">PLAY</b>  -> translated by applyI18n()
//   <input data-i18n-placeholder="...">, <button data-i18n-title="...">
export const LANGS = [
  { code: "en", name: "English" },
  { code: "hi", name: "हिन्दी" },
  { code: "pt-BR", name: "Português (Brasil)" },
  { code: "id", name: "Bahasa Indonesia" },
];

let lang = "en";
let dict = {};

/** The best language for this browser, if we have it. */
export function detectLang() {
  for (const want of navigator.languages || [navigator.language || "en"]) {
    const w = want.toLowerCase();
    const hit = LANGS.find((l) => l.code.toLowerCase() === w) || LANGS.find((l) => w.startsWith(l.code.split("-")[0].toLowerCase()));
    if (hit) return hit.code;
  }
  return "en";
}

/** Load a language (falls back to English if its file can't be loaded). */
export async function setLang(code) {
  lang = LANGS.some((l) => l.code === code) ? code : "en";
  dict = {};
  if (lang !== "en") {
    try {
      const res = await fetch(`/static/i18n/${lang}.json`);
      if (res.ok) dict = await res.json();
    } catch { /* English it is */ }
  }
  document.documentElement.lang = lang;
  return lang;
}

export function currentLang() { return lang; }

export function t(key, fallback = key, vars = null) {
  let text = dict[key] ?? fallback;
  if (vars) text = text.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
  return text;
}

/** Translate every tagged element under ``root`` (keeps the English as the fallback). */
export function applyI18n(root = document) {
  for (const el of root.querySelectorAll("[data-i18n]")) {
    if (!el.dataset.en) el.dataset.en = el.textContent;
    el.textContent = t(el.dataset.i18n, el.dataset.en);
  }
  for (const el of root.querySelectorAll("[data-i18n-placeholder]")) {
    if (!el.dataset.enPh) el.dataset.enPh = el.placeholder;
    el.placeholder = t(el.dataset.i18nPlaceholder, el.dataset.enPh);
  }
  for (const el of root.querySelectorAll("[data-i18n-title]")) {
    if (!el.dataset.enTitle) el.dataset.enTitle = el.title;
    el.title = t(el.dataset.i18nTitle, el.dataset.enTitle);
  }
}
