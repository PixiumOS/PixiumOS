/* Pixium start page bridge: the file:// start page keeps its settings through the extension's settings store (same one the + page uses). */
(function () {
  window.addEventListener("message", function (ev) {
    var d = ev.data;
    if (ev.source !== window || !d || d.pixiumBridge !== 1) return;
    if (d.op === "get") {
      browser.runtime.sendMessage({ pixiumGet: 1 }).then(function (s) { window.postMessage({ pixiumBridge: 2, id: d.id, data: s || {} }, "*"); })
        .catch(function () { window.postMessage({ pixiumBridge: 2, id: d.id, data: {} }, "*"); });
    } else if (d.op === "set" && d.data) {
      browser.runtime.sendMessage({ pixiumSet: d.data }).catch(function () {});
    }
  });
})();
try { browser.runtime.onMessage.addListener(function (m) { if (m && m.pixiumPing) return Promise.resolve(true); }); } catch (e) {}
