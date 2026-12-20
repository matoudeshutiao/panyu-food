/* 首页「今天吃什么」：调用推荐接口，弹窗展示结果 */
(function () {
  var button = document.getElementById("recommend-btn");
  var modal = document.getElementById("recommend-modal");
  if (!button || !modal) {
    return;
  }

  var body = modal.querySelector(".modal-body");
  var again = modal.querySelector(".again");
  var closeBtn = modal.querySelector(".modal-close");
  var tag = button.dataset.tag || "";

  // 数据来自数据库，统一转义，避免拼 HTML 时被注入
  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function draw() {
    body.innerHTML = '<p class="modal-loading">正在挑选…</p>';
    var url = "/api/recommend" + (tag ? "?tag=" + encodeURIComponent(tag) : "");

    fetch(url)
      .then(function (resp) {
        return resp.json();
      })
      .then(function (data) {
        if (data.code !== 0 || !data.data) {
          body.innerHTML =
            '<p class="modal-empty">' + escapeHtml(data.message || "没有找到合适的美食") + "</p>";
          return;
        }
        var food = data.data.food;
        var tags = food.tags
          .map(function (name) {
            return '<span class="pill">' + escapeHtml(name) + "</span>";
          })
          .join("");
        var rating = food.avg_rating
          ? "★ " + food.avg_rating.toFixed(1)
          : "暂无评分";
        var distance = food.distance !== null ? Math.round(food.distance) + " 米" : "";
        function money(value) {
          return Number.isInteger(value) ? String(value) : value.toFixed(1);
        }
        var priceText = food.price_min === food.price_max
          ? "¥" + money(food.price_min)
          : "¥" + money(food.price_min) + " - ¥" + money(food.price_max);

        body.innerHTML =
          "<h3>" + escapeHtml(food.name) + "</h3>" +
          '<p class="price">' + priceText + "</p>" +
          '<p class="modal-meta"><span class="rating">' + rating + "</span>" +
          (distance ? '<span class="distance">' + distance + "</span>" : "") +
          "</p>" +
          '<div class="card-tags">' + tags + "</div>" +
          '<p class="modal-reason">推荐理由：' + escapeHtml(data.data.reason) + "</p>" +
          '<a class="modal-link" href="/foods/' + food.food_id + '">去看看 →</a>';
      })
      .catch(function () {
        body.innerHTML = '<p class="modal-empty">网络异常，请稍后再试</p>';
      });
  }

  function open() {
    modal.classList.remove("hidden");
    draw();
  }

  function close() {
    modal.classList.add("hidden");
  }

  button.addEventListener("click", open);
  again.addEventListener("click", draw);
  closeBtn.addEventListener("click", close);
  modal.addEventListener("click", function (event) {
    if (event.target === modal) {
      close();
    }
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      close();
    }
  });
})();
