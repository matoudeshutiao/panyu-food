// 文字图例使用普通链接，键盘和触摸屏都能进入相应分类。
for (const chart of document.querySelectorAll('[data-chart]')) {
  const arcs = Array.from(chart.querySelectorAll('.slice'));
  const keys = Array.from(chart.querySelectorAll('.key a'));
  const name = chart.querySelector('.dial-copy span');
  const count = chart.querySelector('.dial-copy strong');
  const initial = {label: name.textContent, count: count.textContent};

  function highlight(key) {
    const display = key ? key.dataset : initial;
    name.textContent = display.label;
    count.textContent = display.count;
    chart.classList.toggle('inspecting', Boolean(key));
    keys.forEach((item, i) => {
      item.classList.toggle('chosen', item === key);
      arcs[i].classList.toggle('chosen', item === key);
    });
  }

  const restore = () => highlight(keys.find(k => k.matches(':focus-visible')));
  keys.forEach((key, i) => {
    for (const element of [key, arcs[i]]) {
      element.addEventListener('pointerenter', () => highlight(key));
      element.addEventListener('pointerleave', restore);
    }
    key.addEventListener('focus', () => highlight(key));
    key.addEventListener('blur', () => highlight(null));
    arcs[i].addEventListener('click', () => key.click());
  });
}

// 编目页只更新本地预览。表单仍由原来的提交按钮统一保存。
const editing = document.querySelector('.cataloging .edit');
if (editing) {
  const preview = document.querySelector('.preview .cover');
  const style = editing.elements.namedItem('cover');
  const original = preview.classList.contains('original');
  function updateCover() {
    const field = name => editing.elements.namedItem(name).value.trim();
    const title = field('title') || '书名';
    const skin = style.selectedOptions[0]?.value;
    if (skin && /^[a-z]+$/.test(skin) && !preview.classList.contains(skin)) {
      preview.parentElement.className = 'stage s-' + skin;
      preview.className = 'cover ' + skin + (original ? ' original' : '');
      preview.querySelector('img').src = '/static/' + skin + '.svg';
    }
    preview.classList.toggle('english', /^[\x00-\x7f]/.test(title));
    const heading = preview.querySelector('.ct');
    heading.classList.toggle('long', title.length > 7);
    heading.textContent = title;
    preview.querySelector('.ca').textContent = (field('author') || '作者') + ' 著';
    preview.querySelector('.cp').textContent = field('publisher') || '出版社';
  }
  editing.addEventListener('input', updateCover);
  editing.addEventListener('change', updateCover);
  updateCover();
}
