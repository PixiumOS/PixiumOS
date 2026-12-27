// Browser-side source for the start page suggestions: history, bookmarks and the search service (no AI).
import { PlacesUtils } from "resource://gre/modules/PlacesUtils.sys.mjs";
import { setTimeout, clearTimeout } from "resource://gre/modules/Timer.sys.mjs";

const SERVICES = [
  "https://suggestqueries.google.com/complete/", "https://duckduckgo.com/ac/", "https://api.bing.com/osjson",
  "https://search.brave.com/api/suggest", "https://ac.ecosia.org/autocomplete", "https://en.wikipedia.org/w/api.php",
];
let places = [], loaded = 0;

async function local(q) {
  if (Date.now() - loaded > 5000) {
    const db = await PlacesUtils.promiseDBConnection();
    const rows = await db.executeCached(
      `SELECT h.url AS url,
              IFNULL((SELECT title FROM moz_bookmarks WHERE fk = h.id AND title NOTNULL LIMIT 1), h.title) AS title,
              EXISTS(SELECT 1 FROM moz_bookmarks WHERE fk = h.id) AS bm
       FROM moz_places h
       WHERE h.hidden = 0 AND (h.visit_count > 0 OR h.foreign_count > 0)
       ORDER BY h.frecency DESC LIMIT 3000`);
    places = rows.map(r => ({ url: r.getResultByName("url"), title: r.getResultByName("title") || "", bm: !!r.getResultByName("bm") }))
      .filter(p => /^https?:/.test(p.url));
    loaded = Date.now();
  }
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return places.filter(p => { const s = (p.title + " " + p.url).toLowerCase(); return words.every(w => s.includes(w)); }).slice(0, 4);
}

export class PixiumSuggestParent extends JSWindowActorParent {
  async receiveMessage({ data }) {
    const page = this.manager.documentURI?.spec || "";
    const added = WebExtensionPolicy.getByID("newtab@pixium.local")?.getURL("newtab.html");
    if (!/^file:.*\/pixium_browser\/ext\/pixium\/newtab\.html/.test(page) && !(added && page.startsWith(added))) return null;
    const q = String(data.q || "").slice(0, 200);
    if (data.kind === "local") return local(q);
    if (data.kind === "online" && SERVICES.some(s => String(data.base).startsWith(s))) {
      const stop = new AbortController(), t = setTimeout(() => stop.abort(), 4000);
      try {
        const r = await fetch(data.base + encodeURIComponent(q), { credentials: "omit", signal: stop.signal });
        return await r.json();
      } finally { clearTimeout(t); }
    }
    return null;
  }
}
