/**
 * Start the Bootstrap carousel when jQuery and the carousel plugin are
 * present; silently no-op otherwise instead of throwing on pages that load
 * this file without them.
 */
if (window.jQuery?.fn?.carousel) {
  window.jQuery(".carousel").carousel({ interval: 4000 });
}
