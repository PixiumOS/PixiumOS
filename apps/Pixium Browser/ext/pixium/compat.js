// Pixium compat shim - runs in the page's own JS world ("world": "MAIN") before any page script.
(function () {
  "use strict";
  // If Firefox did not honour world:MAIN we are in the isolated world: do nothing rather than half-work.
  if (typeof window.wrappedJSObject !== "undefined" || window.__pixiumCompat) return;
  var nav = Navigator.prototype;
  function def(o, k, v) { try { Object.defineProperty(o, k, { get: function () { return v; }, configurable: true, enumerable: true }); } catch (e) {} }

  // Mozilla's own sites (addons.mozilla.org ...) must see real Firefox so "Add to Firefox" works.
  if (/(^|\.)(mozilla\.org|mozilla\.net|mozilla\.com|firefox\.com)$/.test(location.hostname)) {
    var v = "@FF_VER@";
    def(nav, "userAgent", "Mozilla/5.0 (X11; Linux x86_64; rv:" + v + ".0) Gecko/20100101 Firefox/" + v + ".0");
    def(nav, "appVersion", "5.0 (X11)");
    return;
  }
  window.__pixiumCompat = true;
  var MAJOR = "153", FULL = "153.0.0.0";
  var brands = [{ brand: "Not.A/Brand", version: "99" }, { brand: "Chromium", version: MAJOR }, { brand: "Google Chrome", version: MAJOR }];
  var fullList = [{ brand: "Not.A/Brand", version: "99.0.0.0" }, { brand: "Chromium", version: FULL }, { brand: "Google Chrome", version: FULL }];
  var low = { brands: brands, mobile: false, platform: "Linux" };
  var uad = {
    brands: brands, mobile: false, platform: "Linux",
    getHighEntropyValues: function (hints) {
      var all = { architecture: "x86", bitness: "64", model: "", platformVersion: "6.8.0", uaFullVersion: FULL,
                  fullVersionList: fullList, wow64: false, formFactors: ["Desktop"] }, out = { brands: brands, mobile: false, platform: "Linux" };
      (hints || []).forEach(function (h) { if (h in all) out[h] = all[h]; });
      return Promise.resolve(out);
    },
    toJSON: function () { return low; }
  };
  try { Object.defineProperty(uad, Symbol.toStringTag, { value: "NavigatorUAData" }); } catch (e) {}
  def(nav, "userAgentData", uad);
  def(nav, "vendor", "Google Inc.");
  def(nav, "productSub", "20030107");
  if (!window.chrome) {
    try {
      Object.defineProperty(window, "chrome", { value: {
        app: { isInstalled: false, InstallState: { DISABLED: "disabled", INSTALLED: "installed", NOT_INSTALLED: "not_installed" },
               RunningState: { CANNOT_RUN: "cannot_run", READY_TO_RUN: "ready_to_run", RUNNING: "running" } },
        csi: function () { return { startE: Date.now(), onloadT: Date.now(), pageT: performance.now(), tran: 15 }; },
        loadTimes: function () { return { requestTime: performance.timeOrigin / 1000, connectionInfo: "h2", npnNegotiatedProtocol: "h2", wasNpnNegotiated: true }; }
      }, configurable: true, enumerable: true, writable: true });
    } catch (e) {}
  }
})();
