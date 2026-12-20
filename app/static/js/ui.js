// 管理后台标签页切换：没有 JS 时所有面板保持可见，启用后只显示当前面板
document.querySelectorAll('[data-tabbar]').forEach(function (bar) {
  var buttons = Array.prototype.slice.call(bar.querySelectorAll('[data-tab]'));
  var panels = buttons
    .map(function (btn) { return document.getElementById(btn.dataset.tab); })
    .filter(Boolean);
  if (panels.length < 2) {
    return;
  }
  function show(key) {
    buttons.forEach(function (btn) {
      btn.setAttribute('aria-selected', String(btn.dataset.tab === key));
    });
    panels.forEach(function (panel) {
      panel.hidden = panel.id !== key;
    });
  }
  buttons.forEach(function (btn) {
    btn.addEventListener('click', function () { show(btn.dataset.tab); });
  });
  show(buttons[0].dataset.tab);
});

// 导航里的「今天吃什么」：跳到首页 #recommend 时自动打开推荐弹窗
function openRecommendFromHash() {
  if (location.hash !== '#recommend') {
    return;
  }
  var button = document.getElementById('recommend-btn');
  if (button) {
    button.click();
    history.replaceState(null, '', location.pathname + location.search);
  }
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', openRecommendFromHash);
} else {
  openRecommendFromHash();
}
