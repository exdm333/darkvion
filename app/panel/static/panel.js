const $ = selector => document.querySelector(selector);
const tg = window.Telegram?.WebApp;
const list = $('#list'), search = $('input'), dialog = $('dialog');
const statusText = $('p'), refresh = $('#refresh'), more = $('#more');
const roles = { user: 'Пользователь', owner: 'Владелец', admin: 'Администратор' };
const dates = new Intl.DateTimeFormat('ru', { dateStyle: 'short', timeStyle: 'short' });
tg?.ready();
tg?.expand();

for (let i = 0; i < 38; i++) {
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'M50 170 C220 '+(220-i*6)+' 220 '+(-125+i*10)+' 430 '+(80-i*3));
  path.setAttribute('opacity', .22 + i/90);
  $('#wave').append(path);
}

function node(tag, text = '', cls = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}

function icon(id, cls = '') {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '/static/icons.svg#' + id);
  svg.setAttribute('class', cls);
  svg.append(use);
  return svg;
}

function avatar(user) {
  const initials = [user.first_name, user.last_name].map(s => Array.from(s || '')[0]).join('');
  const el = node('span', initials.toUpperCase(), 'avatar');
  if (!initials) el.append(icon('users'));
  el.style.setProperty('--h', [165,211,272,32,340][user.telegram_id % 5]);
  return el;
}

function details(user, name) {
  const article = $('article');
  const title = node('h2', name);
  title.id = 'name';
  article.replaceChildren(avatar(user), title, node('em', user.username ? '@'+user.username : 'Без username'));
  for (const [symbol, label, value] of [
    ['hash', 'Telegram ID', user.telegram_id],
    ['shield-check', 'Роль', roles[user.role]],
    ['badge-check', 'Статус', user.is_blocked ? 'Заблокирован' : 'Не заблокирован'],
    ['globe', 'Язык', user.language_code.toUpperCase()],
    ['calendar-days', 'Регистрация', dates.format(new Date(user.created_at))],
    ['clock-3', 'Активность', dates.format(new Date(user.last_activity))]
  ]) {
    const field = node('footer');
    field.append(icon(symbol), label, node('span', value));
    article.append(field);
  }
  dialog.showModal();
  tg?.BackButton?.show();
}

function row(user, index) {
  const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || 'Без имени';
  const button = node('button', '', 'row');
  button.style.animationDelay = Math.min(index, 8)*32 + 'ms';
  const info = node('span', '', 'info');
  info.append(node('b', name), node('em', (user.username ? '@'+user.username+' · ' : '')+'ID '+user.telegram_id));
  button.append(avatar(user), info);
  if (user.is_blocked) button.append(icon('circle-slash', 'blocked'));
  else if (user.role !== 'user') button.append(icon('shield-check', 'badge'));
  button.append(icon('chevron-right'));
  button.onclick = () => details(user, name);
  return button;
}

let controller, timer;
async function load(append = false) {
  clearTimeout(timer);
  controller?.abort();
  controller = new AbortController();
  const { signal } = controller;
  refresh.classList.add('busy');
  more.hidden = true;
  statusText.textContent = 'Загрузка…';
  if (!append) list.replaceChildren();
  try {
    const params = new URLSearchParams({ q: search.value, offset: list.childElementCount });
    const res = await fetch('/api/users?' + params, {
      signal, headers: { 'X-Telegram-Init-Data': tg?.initData || '' }
    });
    if ([401,403].includes(res.status)) {
      list.replaceChildren();
      $('#total').textContent = '—';
      $('#today').textContent = 'Сегодня';
      statusText.textContent = res.status === 403 ? 'Доступ только для владельца бота.' :
        'Откройте панель заново через /admin в Telegram.';
      return;
    }
    if (!res.ok) throw Error();
    const data = await res.json();
    if (signal.aborted) return;
    $('#total').textContent = data.total.toLocaleString('ru');
    $('#today').textContent = '+' + data.today + ' сегодня';
    list.append(...data.items.map(row));
    more.hidden = !data.more;
    statusText.textContent = list.childElementCount ? '' :
      (search.value ? 'Никого не нашли. Попробуйте другой запрос.' : 'Пользователей пока нет.');
  } catch {
    if (!signal.aborted) statusText.textContent = 'Не удалось загрузить список. Нажмите «Обновить».';
  } finally {
    if (!signal.aborted) refresh.classList.remove('busy');
  }
}

search.oninput = () => {
  controller?.abort();
  clearTimeout(timer);
  more.hidden = true;
  timer = setTimeout(load, 250);
};
refresh.onclick = () => load();
more.onclick = () => load(true);
$('#close').onclick = () => dialog.close();
dialog.onclick = event => { if (event.target === dialog) dialog.close(); };
dialog.onclose = () => tg?.BackButton?.hide();
tg?.BackButton?.onClick(() => dialog.close());
load();
