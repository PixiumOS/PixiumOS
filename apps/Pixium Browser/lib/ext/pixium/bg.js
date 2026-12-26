/* Pixium settings store (used by the + page and by the start page via bridge.js).
   Settings are kept in a cookie AND in storage.local: temporary add-on storage may be wiped between runs, the cookie lives in the profile. */
(function () {
  var CU = "https://pixium.example.com/", CN = "pixiumstate", KEYS = ["glass", "engine"], q = Promise.resolve();
  function readCookie() {
    return browser.cookies.get({ url: CU, name: CN }).then(function (c) { try { return c ? JSON.parse(decodeURIComponent(c.value)) : {}; } catch (e) { return {}; } }).catch(function () { return {}; });
  }
  function readStore() { return browser.storage.local.get(KEYS).catch(function () { return {}; }); }
  function load() { return Promise.all([readStore(), readCookie()]).then(function (r) { return Object.assign({}, r[0], r[1]); }); }
  function doSave(o) {
    return load().then(function (cur) {
      var n = Object.assign({}, cur); KEYS.forEach(function (k) { if (o[k] !== undefined) n[k] = o[k]; });
      return Promise.all([
        browser.storage.local.set(n).catch(function () {}),
        browser.cookies.set({ url: CU, name: CN, value: encodeURIComponent(JSON.stringify(n)), expirationDate: Math.floor(Date.now() / 1000) + 315360000, secure: true, sameSite: "strict" }).catch(function () {})
      ]);
    });
  }
  browser.runtime.onMessage.addListener(function (m) {
    if (m && m.pixiumGet) return load();
    if (m && m.pixiumSet) { q = q.then(function () { return doSave(m.pixiumSet); }).catch(function () {}); return q.then(function () { return true; }); }
  });
  var PAT = "file:///*/pixium_browser/ext/pixium/newtab.html", done = {};
  function check() {
    browser.tabs.query({ url: PAT }).then(function (tabs) {
      tabs.forEach(function (t) {
        browser.tabs.sendMessage(t.id, { pixiumPing: 1 }).catch(function () {
          if (t.status === "complete" && !done[t.id]) { done[t.id] = 1; browser.tabs.reload(t.id); }
        });
      });
    }).catch(function () {});
  }
  check(); setTimeout(check, 1500); setTimeout(check, 4000); setTimeout(check, 9000);
})();
