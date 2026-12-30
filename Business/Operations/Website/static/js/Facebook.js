"use strict";

/**
 * Facebook JavaScript SDK loader (fb-comments / fb-like XFBML plugins).
 *
 * The previous version loaded sdk.js three times, called FB.init three
 * times (twice with the long-removed Graph API v2.7), and called an
 * undefined updateStatusCallback, which threw a ReferenceError as soon
 * as the SDK arrived. It also enabled #loginbutton/#feedbutton, which
 * do not exist in the templates that load this file.
 *
 * This version loads the SDK exactly once over HTTPS, initializes once
 * with xfbml parsing (the plugins' contract), and only touches the
 * login/feed buttons if a page actually provides them. The Graph API
 * version is pinned to v24.0 (supported until February 2028); note
 * Meta has been retiring social plugins, so whether comments/like
 * render also depends on the app's settings in Meta for Developers,
 * which only the app owner can change.
 */
(() => {
  const APP_ID = "561430954040905";
  const SDK_VERSION = "v24.0";

  window.fbAsyncInit = () => {
    if (!window.FB) {
      return;
    }
    window.FB.init({
      appId: APP_ID,
      xfbml: true,
      version: SDK_VERSION
    });

    const buttons = document.querySelectorAll("#loginbutton, #feedbutton");
    if (buttons.length > 0) {
      buttons.forEach((button) => button.removeAttribute("disabled"));
      if (typeof window.updateStatusCallback === "function") {
        window.FB.getLoginStatus(window.updateStatusCallback);
      }
    }
  };

  if (document.getElementById("facebook-jssdk")) {
    return;
  }
  const script = document.createElement("script");
  script.id = "facebook-jssdk";
  script.async = true;
  script.src = "https://connect.facebook.net/en_US/sdk.js";
  const firstScript = document.getElementsByTagName("script")[0];
  if (firstScript?.parentNode) {
    firstScript.parentNode.insertBefore(script, firstScript);
  } else {
    document.head?.append(script);
  }
})();
