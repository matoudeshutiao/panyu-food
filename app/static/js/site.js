for (const el of document.querySelectorAll('[data-auto]')) {
  el.addEventListener('change', () => el.form.requestSubmit());
}
for (const el of document.querySelectorAll('[data-expand]')) {
  el.onclick = () => {
    const target = document.getElementById(el.dataset.expand);
    target.hidden = !target.hidden;
    el.setAttribute('aria-expanded', String(!target.hidden));
  };
}
for (const el of document.querySelectorAll('[data-dismiss]')) {
  const close = () => el.parentElement.remove();
  el.onclick = close;
  setTimeout(close,5200);
}
for (const el of document.querySelectorAll('[data-sample]')) {
  el.onclick = () => {
    el.form.elements.username.value = el.dataset.sample;
    el.form.elements.password.value = el.dataset.sample === 'admin' ? 'admin123' : '123456';
    el.form.querySelector('.btn').focus();
  };
}
for (const el of document.querySelectorAll('form[data-confirm]')) {
  el.onsubmit = () => window.confirm(el.dataset.confirm);
}
for (const el of document.querySelectorAll('[data-save]')) {
  el.onclick = () => {
    const dialog = document.getElementById('savebox');
    const form = dialog.querySelector('form');
    for (const old of form.querySelectorAll('[data-filter]')) old.remove();
    for (const [key,value] of new FormData(document.getElementById('lookup'))) {
      const input = document.createElement('input');
      input.type = 'hidden';
      input.name = key;
      input.value = value;
      input.dataset.filter = '1';
      form.append(input);
    }
    dialog.showModal();
  };
}
document.querySelector('[data-close]')?.addEventListener('click', e => e.target.closest('dialog').close());
document.addEventListener('click', e => {
  for (const el of document.querySelectorAll('.dropdown[open]')) {
    if (!el.contains(e.target)) el.open=false;
  }
});

const banner = document.querySelector('.hero');
if (banner) {
  const orb = banner.querySelector('.orb');
  const motion = matchMedia('(prefers-reduced-motion: no-preference) and (pointer:fine)');
  banner.onpointermove = event => {
    if (!motion.matches) return;
    const pos=banner.getBoundingClientRect();
    const dx=((event.clientX-pos.left)/pos.width-.5)*13;
    const dy=((event.clientY-pos.top)/pos.height-.5)*8;
    orb.style.transform='translate('+dx+'px,'+dy+'px)';
  };
  banner.onpointerleave = () => {orb.style.transform=''};
  const field = document.querySelector('[data-searchfield]');
  if (field) {
    const resize = () => {field.placeholder=innerWidth<641?'搜索书名、作者等':'搜索书名、作者、出版社或 ISBN'};
    resize();
    window.addEventListener('resize',resize);
  }
}

const unfinished=document.getElementById('unfinished');
if(unfinished) unfinished.onchange=()=>{
  document.querySelectorAll('.mission.done').forEach(card=>card.hidden=unfinished.checked);
};
const printer=document.getElementById('print-log');
if(printer) printer.onclick=()=>window.print();

const switcher = document.getElementById('view');
const gallery = document.querySelector('.grid');
if (gallery && switcher) {
  switcher.hidden = false;
  function changeView(list) {
    gallery.classList.toggle('as-list', list);
    for (const item of gallery.querySelectorAll('.extra')) item.hidden = !list;
    switcher.setAttribute('aria-pressed', String(list));
    switcher.querySelector('span').textContent = list ? '书架视图' : '列表视图';
  }
  try {changeView(sessionStorage.getItem('book-view')==='list')} catch {}
  switcher.onclick=()=>{
    const list = !gallery.classList.contains('as-list');
    changeView(list);
    try {sessionStorage.setItem('book-view',list?'list':'grid')} catch {}
  };
}
