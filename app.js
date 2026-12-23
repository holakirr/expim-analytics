const $ = selector => document.querySelector(selector);
const period = $('#period'), form = $('#entry'), modal = $('dialog');
const money = n => (n / 100).toLocaleString('ru-RU', {maximumFractionDigits: 2}) + '\u00a0₽';
const pct = (n, base) => base ? (100 * n / base).toLocaleString('ru-RU', {maximumFractionDigits: 2}) + '%' : '—';
const date = d => d.split('-').reverse().join('.');
const sum = (rows, key) => rows.reduce((acc, r) => acc + r[key], 0);
const profit = n => `<b class="${n < 0 ? 'negative' : ''}">${money(n)}</b>`;
let data, group = 'product', request = 0;
const product = id => data.products.find(p => p.id === id).name;

function table(headers, rows) {
  const head = headers.map(h => `<th>${h}</th>`).join('');
  const body = rows.map(row => '<tr>' + row.map((c,i) => `<td data-label="${headers[i]}">${c}</td>`).join('') + '</tr>').join('');
  return `<div class="scroll"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>
    ${body ? '' : '<p>Нет операций за этот период</p>'}</div>`;
}

function breakdown() {
  const groups = new Map();
  for (const s of data.sales) {
    const key = group === 'product' ? product(s.product) : s.market;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(s);
  }
  const rows = [...groups].sort((a,b) => sum(b[1],'profit') - sum(a[1],'profit'));
  const label = group === 'product' ? 'Товар' : 'Площадка';
  $('#groups').innerHTML = table([label,'Шт.','Выручка','FIFO','Расходы','Прибыль','Маржа'],
    rows.map(([name, list]) => [name, sum(list,'qty'), money(sum(list,'revenue')), money(sum(list,'cost')),
      money(sum(list,'fees')), profit(sum(list,'profit')), pct(sum(list,'profit'),sum(list,'revenue'))]));
  for (const b of document.querySelectorAll('[data-group]')) {
    b.setAttribute('aria-pressed', b.dataset.group === group);
    b.onclick = () => { group = b.dataset.group; breakdown(); };
  }
}

function render() {
  const {sales, receipts, start, end} = data;
  const total = key => sum(sales, key);
  const value = r => r.balance * r.price;
  const stock = receipts.filter(r => r.balance);
  const inventory = stock.reduce((n,r) => n + value(r), 0);
  const fees = [['Комиссия','commission'],['Логистика','shipping'],['Реклама','ads']]
    .sort((a,b) => total(b[1])-total(a[1]));
  const card = (href, title, amount, hint) => `<a class="card" href="#${href}"><span>${title}</span>
    <b>${money(amount)}</b><small>${hint}</small></a>`;
  const detail = s => `<details><summary>Расчёт</summary><div>${s.lots.map(l =>
    `Партия №${l.receipt} от ${date(l.day)}<br>${l.qty} × ${money(l.price)} = ${money(l.qty*l.price)}`).join('<br>')}
    <hr>Комиссия ${money(s.commission)}<br>Логистика ${money(s.shipping)}<br>Реклама ${money(s.ads)}
    <hr>${money(s.revenue)} − ${money(s.cost)} − ${money(s.fees)} = ${profit(s.profit)}</div></details>`;
  $('#dashboard').innerHTML = `
    <div class="cards">
    ${card('journal','Прибыль',total('profit'),'Маржинальность ' + pct(total('profit'),total('revenue')))}
    ${card('journal','Выручка',total('revenue'),'Продано ' + total('qty') + ' шт.')}
    ${card('expenses','Расходы',total('fees'),total('revenue') ? pct(total('fees'),total('revenue')) + ' выручки' : 'Без себестоимости')}
    ${card('stock','В остатках',inventory,sum(stock,'balance') + ' шт. на ' + date(end))}
    </div>
    <div class="split">
      <section><div class="line"><h2>Рентабельность продаж</h2>
      <div class="segment"><button data-group="product">Товары</button><button data-group="market">Площадки</button></div></div>
      <div id="groups"></div><p>Себестоимость по FIFO за период составляет ${money(total('cost'))}.</p></section>
      <section id="expenses"><h2>Структура расходов</h2>
      ${fees.map(([name,key]) => `<div class="line"><span>${name}</span><b>${money(total(key))}
      <small> · ${pct(total(key),total('fees'))}</small></b></div>
      <div class="bar"><i style="width:${100 * total(key)/(total('fees') || 1)}%"></i></div>`).join('')}</section>
    </div>
    <section id="journal"><h2>Продажи</h2><p>Откройте расчёт, чтобы увидеть партии и расходы по продаже.</p>
    ${table(['Дата','Площадка','Товар','Шт.','Цена','Выручка','FIFO','Расходы','Прибыль','Детали'],
    sales.map(s => [date(s.day),s.market,product(s.product),s.qty,money(s.price),money(s.revenue),
      money(s.cost),money(s.fees),profit(s.profit),detail(s)]))}</section>
    <section id="stock"><h2>Остатки на ${date(end)}</h2><p>Включены партии, поступившие до начала периода.</p>
    ${table(['Товар','Партии по закупочной цене','Остаток','Стоимость'],data.products.map(p => {
      const lots = stock.filter(r => r.product === p.id);
      return [p.name,lots.map(r => `№${r.id} · ${date(r.day)} · ${r.balance} × ${money(r.price)}`).join('<br>') || '—',
        sum(lots,'balance') + ' шт.', money(lots.reduce((n,r) => n+value(r),0))];
    }))}</section>
    <section><h2>Поступления за период</h2>
    ${table(['Партия','Дата','Товар','Шт.','Цена','Сумма','Осталось, шт.'],
      receipts.filter(r => r.day >= start).map(r => ['№'+r.id,date(r.day),product(r.product),
        r.qty,money(r.price),money(r.price*r.qty),r.balance]))}</section>`;
  breakdown();
}

async function api(query, options) {
  const response = await fetch('/api' + query, options);
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Ошибка запроса');
  return result;
}

async function load(query='', message='') {
  const id = ++request;
  try {
    const result = await api(query);
    if (id !== request) return;
    data = result;
    period.elements.start.value = data.start;
    period.elements.end.value = data.end;
    form.elements.product.innerHTML = data.products.map(p => `<option value="${p.id}">${p.name}</option>`).join('');
    render();
    $('#notice').textContent = message;
  } catch (e) {
    if (id !== request) return;
    $('#dashboard').replaceChildren();
    $('#notice').textContent = message + ' Отчёт не загружен. ' + e.message;
  }
}
period.onsubmit = e => {
  e.preventDefault();
  load('?' + new URLSearchParams(new FormData(period)));
};
$('#all').onclick = () => load();
$('#new').onclick = () => {
  if (!data) return;
  form.reset();
  form.elements.day.value = data.end;
  $('#error').textContent = '';
  form.elements.type.onchange();
  modal.showModal();
};
$('#close').onclick = () => modal.close();
form.elements.type.onchange = () => {
  const hide = form.elements.type.value === 'receipt';
  for (const el of form.querySelectorAll('.sell')) {
    el.hidden = hide;
    if (el.tagName === 'FIELDSET') el.disabled = hide;
  }
};
form.onsubmit = async e => {
  e.preventDefault();
  const body = Object.fromEntries(new FormData(form));
  for (const key of ['qty','product']) body[key] = Number(body[key]);
  for (const key of ['price','commission','shipping','ads']) {
    if (key in body) body[key] = Math.round(Number(body[key])*100);
  }
  $('#save').disabled = true;
  try {
    await api('', {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    modal.close();
    const start = body.day < data.start ? body.day : data.start;
    const end = body.day > data.end ? body.day : data.end;
    await load('?' + new URLSearchParams({start,end}), 'Операция сохранена.');
  } catch (e) {
    $('#error').textContent = e.message;
  } finally {
    $('#save').disabled = false;
  }
};
load();
