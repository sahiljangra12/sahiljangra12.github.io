/* Sahil Lab visit counting: one cookie-free counter (GoatCounter) for every Sahil Lab site.
   lab-bar.js loads this on project sites. A site without the bar adds:
   <script src="https://sahillab.com/assets/lab/visits.js" defer></script>
   Only the page's address and title are sent: never what follows ? or # in the address. */
(function () {
  if (window.top !== window.self) return;                                   // not inside embeds
  // Address -> the name its pages had before the move to sahillab.com, so old and new counts stay together.
  // Local copies are not counted, and neither are learn. and sustainability., which tell visitors so.
  var HOSTS = { "sahillab.com": "", "sahiljangra12.github.io": "", "studio.sahillab.com": "/data-ai-studio", "medbio.sahillab.com": "/medbio-ai" };
  if (!Object.prototype.hasOwnProperty.call(HOSTS, location.hostname)) return;
  var PRE = HOSTS[location.hostname];
  // These sites tell visitors they are not counted here. Change their privacy text before removing them.
  var OFF = ["charm-city-pulse", "billback-baltimore", "blue-jay-buddy", "jhu-sustainability-app"];
  if (OFF.indexOf((location.pathname.split("/")[1] || "").toLowerCase()) >= 0) return;
  if (document.querySelector("script[data-goatcounter]")) return;           // already counted
  window.goatcounter = Object.assign({ path: function () { return PRE + location.pathname; } }, window.goatcounter || {});
  var s = document.createElement("script");
  s.async = true;
  s.setAttribute("data-goatcounter", "https://sahillab.goatcounter.com/count");
  s.src = "https://gc.zgo.at/count.js";
  document.head.appendChild(s);
})();
