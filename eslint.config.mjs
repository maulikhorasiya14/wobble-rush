// Catches real mistakes (undefined names, unused code, unreachable branches).
// Formatting is left alone. Run with: npx eslint@9
const browser = [
  "window", "document", "navigator", "location", "history", "localStorage", "sessionStorage", "screen",
  "console", "fetch", "performance", "setTimeout", "clearTimeout", "setInterval", "clearInterval",
  "requestAnimationFrame", "cancelAnimationFrame", "queueMicrotask", "structuredClone",
  "URL", "URLSearchParams", "Blob", "File", "Image", "Path2D", "OffscreenCanvas", "ImageData",
  "WebSocket", "Worker", "AudioContext", "Response", "Request", "Headers", "AbortController",
  "Event", "CustomEvent", "KeyboardEvent", "PointerEvent", "HTMLElement", "HTMLInputElement", "HTMLButtonElement", "Element", "Option",
  "ResizeObserver", "matchMedia",
  "addEventListener", "removeEventListener", "innerWidth", "innerHeight", "devicePixelRatio",
  "self", "caches", "clients", "postMessage", "alert", "confirm", "prompt", "crypto", "TextEncoder", "TextDecoder",
];

export default [
  { ignores: ["game/static/vendor/**", ".venv/**"] },
  {
    files: ["game/static/js/**/*.js"],
    languageOptions: {
      ecmaVersion: 2022,
      sourceType: "module",
      globals: Object.fromEntries(browser.map((name) => [name, "readonly"])),
    },
    rules: {
      "no-undef": "error",
      "no-unused-vars": ["error", { args: "none", caughtErrors: "none" }],
      "no-dupe-keys": "error",
      "no-dupe-args": "error",
      "no-duplicate-case": "error",
      "no-const-assign": "error",
      "no-unreachable": "error",
      "no-self-assign": "error",
      "no-redeclare": "error",
      "no-debugger": "error",
      "valid-typeof": "error",
      "use-isnan": "error",
    },
  },
];
