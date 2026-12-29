/**
 * Lazily load defer.js after page load. `downloadJSAtOnload` stays a global
 * for any inline callers; the legacy attachEvent/onload fallbacks are gone
 * because every supported browser has addEventListener.
 */
function downloadJSAtOnload() {
  const element = document.createElement("script");
  element.src = "defer.js";
  element.defer = true;
  document.body.append(element);
}

if (document.readyState === "complete") {
  downloadJSAtOnload();
} else {
  window.addEventListener("load", downloadJSAtOnload, { once: true });
}
