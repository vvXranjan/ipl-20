// Plain old script, so it runs even where the page's modules cannot.
(function () {
  function say(text) {
    if (document.documentElement.getAttribute("data-ready") || document.querySelector(".error[role=alert]")) return;
    var p = document.createElement("p");
    p.className = "error"; p.setAttribute("role", "alert"); p.textContent = text;
    var main = document.querySelector("main"); main.insertBefore(p, main.firstChild);
  }
  if (location.protocol === "file:") say("This page needs its local server. Close it and open start.command (Mac) or start.bat (Windows) in the project folder.");
  else if (!("noModule" in document.createElement("script")) || !window.ResizeObserver || !Element.prototype.replaceChildren) say("This browser is too old for the interactive charts. Please update it, or use a recent Safari, Chrome, Firefox or Edge.");
  else setTimeout(function () { say("This is taking longer than it should. Check your connection and reload the page."); }, 30000);
})();
