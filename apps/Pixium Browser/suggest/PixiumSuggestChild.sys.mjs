// Passes the start page's question to the browser and the answer back.
export class PixiumSuggestChild extends JSWindowActorChild {
  handleEvent(event) {
    let d;
    try { d = JSON.parse(event.detail); } catch (e) { return; }
    const answer = r => {
      const win = this.contentWindow;
      if (win) win.dispatchEvent(new win.CustomEvent("PixiumSuggestResult", { detail: JSON.stringify({ id: d.id, r }) }));
    };
    this.sendQuery("PixiumSuggest", d).then(answer, () => answer(null)).catch(() => {});
  }
}
