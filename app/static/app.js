(function () {
  "use strict";

  function progressRoot() {
    return document.getElementById("job-progress");
  }

  function stopPolling(root) {
    if (!root) {
      return;
    }
    root.removeAttribute("hx-get");
    root.removeAttribute("hx-trigger");
    root.removeAttribute("hx-swap");
  }

  function buildErrorCard(message) {
    var card = document.createElement("div");
    card.className = "card analysis-error";
    card.setAttribute("role", "alert");
    card.setAttribute(
      "style",
      "color: #991b1b; background: #fee2e2; border-color: #fecaca;"
    );

    var heading = document.createElement("h2");
    heading.textContent = "网络错误";

    var code = document.createElement("p");
    code.textContent = "错误码：NETWORK_ERROR";

    var description = document.createElement("p");
    description.textContent = "说明：" + message;

    var hint = document.createElement("p");
    hint.textContent = "建议：请检查网络连接后重试。";

    var links = document.createElement("p");
    var home = document.createElement("a");
    home.href = "/";
    home.textContent = "返回首页";
    links.appendChild(home);
    links.appendChild(document.createTextNode(" · "));
    var retry = document.createElement("a");
    retry.href = "/";
    retry.textContent = "重试";
    links.appendChild(retry);

    card.appendChild(heading);
    card.appendChild(code);
    card.appendChild(description);
    card.appendChild(hint);
    card.appendChild(links);
    return card;
  }

  function handleNetworkError() {
    var root = progressRoot();
    if (!root) {
      return;
    }
    stopPolling(root);
    root.replaceChildren(
      buildErrorCard("网络请求失败，无法获取分析进度。")
    );
  }

  document.addEventListener("htmx:responseError", handleNetworkError);
  document.addEventListener("htmx:sendError", handleNetworkError);
})();
