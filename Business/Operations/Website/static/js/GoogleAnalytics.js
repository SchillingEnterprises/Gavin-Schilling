"use strict";

/**
 * Legacy Google Analytics (Universal Analytics) loader.
 *
 * Contract preserved exactly: window.GoogleAnalyticsObject === "ga", a
 * queued window.ga(...), create for the existing property, the GTM
 * container require, and one pageview.
 *
 * DECISION (documented, not forced): Universal Analytics stopped
 * processing hits on July 1, 2023, so this loader no longer records
 * data. Migrating to GA4 requires a GA4 measurement ID (G-...), which
 * only the property owner can supply; inventing one would send data
 * to the wrong property. The loader is kept (rather than deleted) so
 * the ga() queue contract other pages may call does not break, and so
 * swapping in a G- ID later is a one-line change. See the Dec 30, 2026
 * JS perfection report.
 */
(() => {
  const TRACKING_ID = "UA-84234707-3";
  const GTM_CONTAINER_ID = "GTM-MFZG64F";
  const SCRIPT_URL = "https://www.google-analytics.com/analytics.js";

  window.GoogleAnalyticsObject = "ga";
  window.ga =
    window.ga ||
    function ga(...args) {
      (window.ga.q = window.ga.q || []).push(args);
    };
  window.ga.l = Date.now();

  const script = document.createElement("script");
  script.async = true;
  script.src = SCRIPT_URL;
  // The original snippet dereferenced the first <script>'s parentNode,
  // which throws on pages with no script element; fall back to <head>.
  const firstScript = document.getElementsByTagName("script")[0];
  if (firstScript?.parentNode) {
    firstScript.parentNode.insertBefore(script, firstScript);
  } else {
    document.head?.append(script);
  }

  window.ga("create", TRACKING_ID, "auto");
  window.ga("require", GTM_CONTAINER_ID);
  window.ga("send", "pageview");
})();
