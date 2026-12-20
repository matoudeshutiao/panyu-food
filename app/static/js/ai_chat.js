// AI 美食助手悬浮对话窗
(function () {
  var fab = document.getElementById("ai-fab");
  var panel = document.getElementById("ai-panel");
  if (!fab || !panel) {
    return;
  }
  var closeBtn = panel.querySelector(".ai-close");
  var list = document.getElementById("ai-messages");
  var form = document.getElementById("ai-form");
  var input = document.getElementById("ai-input");
  var history = [];
  var pending = false;

  function fmt(value) {
    return Number.isInteger(value) ? String(value) : Number(value).toFixed(1);
  }

  function setOpen(open) {
    panel.classList.toggle("hidden", !open);
    fab.setAttribute("aria-expanded", String(open));
    if (open) {
      setTimeout(function () { input.focus(); }, 50);
    }
  }

  fab.addEventListener("click", function () {
    setOpen(panel.classList.contains("hidden"));
  });
  closeBtn.addEventListener("click", function () { setOpen(false); });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !panel.classList.contains("hidden")) {
      setOpen(false);
    }
  });

  function addMessage(role, text, meta) {
    var wrap = document.createElement("div");
    wrap.className = "ai-msg " + role;
    var p = document.createElement("p");
    p.textContent = text;
    wrap.appendChild(p);

    if (meta) {
      if (meta.source) {
        var badge = document.createElement("span");
        badge.className = "ai-badge";
        badge.textContent = meta.source === "ai" ? "AI 生成" : "本地规则版";
        wrap.appendChild(badge);
      }
      if (meta.foods && meta.foods.length) {
        var links = document.createElement("div");
        links.className = "ai-foods";
        meta.foods.forEach(function (food) {
          var link = document.createElement("a");
          link.href = "/foods/" + food.food_id;
          var price = food.price_min === food.price_max
            ? "¥" + fmt(food.price_min)
            : "¥" + fmt(food.price_min) + "-" + fmt(food.price_max);
          link.textContent = food.name + " " + price;
          links.appendChild(link);
        });
        wrap.appendChild(links);
      }
    }
    list.appendChild(wrap);
    list.scrollTop = list.scrollHeight;
    return wrap;
  }

  function send(text) {
    text = (text || "").trim();
    if (!text || pending) {
      return;
    }
    pending = true;
    addMessage("user", text);
    input.value = "";
    var typing = addMessage("bot", "正在想想…");
    typing.classList.add("typing");

    fetch("/api/ai/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history: history.slice(-6) }),
    })
      .then(function (resp) {
        // 服务端返回非 JSON（例如旧进程没有该接口时的 404 页面）时给出明确提示
        return resp.text().then(function (text) {
          try {
            return JSON.parse(text);
          } catch (err) {
            return {
              code: -1,
              message: "服务返回异常（HTTP " + resp.status + "），请重启 run.py 后再试。",
            };
          }
        });
      })
      .then(function (data) {
        typing.remove();
        if (data.code !== 0 || !data.data) {
          addMessage("bot", data.message || "助手暂时无法回答，请稍后再试。");
          return;
        }
        addMessage("bot", data.data.answer, {
          source: data.data.source,
          foods: data.data.foods || [],
        });
        history.push({ role: "user", content: text });
        history.push({ role: "assistant", content: data.data.answer });
      })
      .catch(function () {
        typing.remove();
        addMessage("bot", "无法连接服务，请确认服务已启动后重试。");
      })
      .then(function () { pending = false; });
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    send(input.value);
  });
  panel.querySelectorAll("[data-ai-q]").forEach(function (btn) {
    btn.addEventListener("click", function () { send(btn.dataset.aiQ); });
  });
})();
