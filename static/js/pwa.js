// Makes BesPren installable: registers the service worker, offers an "Install app" button, shows an update notice.
(function () {
  var installEvent = null;
  var standalone = (window.matchMedia && matchMedia("(display-mode: standalone)").matches) || navigator.standalone === true;

  function toast(message, label, onClick) {
    var box = document.createElement("div");
    box.className = "toast";
    box.setAttribute("role", "status");
    var text = document.createElement("span");
    text.textContent = message + " ";
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", onClick);
    box.append(text, button);
    document.body.append(box);
  }

  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
    var hadController = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.register("/sw.js").catch(function () { /* the app still works without it */ });
    navigator.serviceWorker.addEventListener("controllerchange", function () {
      if (hadController) toast("A new version was installed.", "Refresh", function () { location.reload(); });
      hadController = true;
    });
  }

  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault();
    installEvent = e;
    var button = document.getElementById("install-btn");
    if (button) button.hidden = false;
  });
  window.addEventListener("appinstalled", function () {
    var button = document.getElementById("install-btn");
    if (button) button.hidden = true;
    installEvent = null;
  });

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("install-btn");
    if (button) {
      if (installEvent && !standalone) button.hidden = false;
      button.addEventListener("click", function () {
        if (!installEvent) return;
        installEvent.prompt();
        installEvent.userChoice.then(function () { button.hidden = true; installEvent = null; });
      });
    }
    var help = document.getElementById("install-help");          // iPhones can't show an install button
    if (help && /iphone|ipad|ipod/i.test(navigator.userAgent) && !standalone) help.hidden = false;
  });
})();
