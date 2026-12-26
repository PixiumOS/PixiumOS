/* ---------- boot ---------- */
apply();
engines=ENGINES;
PXS.get(["glass","engine"]).then(s=>{g={...DEFAULTS,...s.glass};engine=ENGINES[s.engine]?s.engine:"google";apply();buildDrawer();setPH();}).catch(()=>{});
document.getElementById("tiles").remove(); /* visited sites are not shown */
document.getElementById("q").focus();
