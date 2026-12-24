/* The panel works without this file: it adds reading a chart by pointer or arrows, fresh numbers and opening a card in place. */
(() => {
  const byId = id => document.getElementById(id);
  const read = id => { const source = byId(id); return source ? JSON.parse(source.textContent) : []; };

  // A column chart holds 48 texts; a line holds [x, text] pairs, because a line can have holes.
  function show(chart, index) {
    const items = read(chart.dataset.scrub), output = byId(chart.dataset.output);
    if (!items.length || !output) return;
    if (!output.dataset.rest) output.dataset.rest = output.textContent;
    const at = Math.max(0, Math.min(items.length - 1, index)), item = items[at];
    chart.dataset.at = at;
    const mark = chart.querySelector('.mark'), cross = chart.querySelector('.cross');
    if (mark) { mark.setAttribute('transform', `translate(${at * chart.viewBox.baseVal.width / items.length})`); mark.style.opacity = 1; }
    if (cross) { cross.setAttribute('transform', `translate(${item[0]})`); cross.style.opacity = 1; }
    output.textContent = Array.isArray(item) ? item[1] : item;
  }
  function rest(chart) {
    const output = byId(chart.dataset.output);
    chart.querySelectorAll('.mark, .cross').forEach(mark => { mark.style.opacity = 0; });
    delete chart.dataset.at;
    if (output && output.dataset.rest) output.textContent = output.dataset.rest;
  }
  function nearest(chart, event) {
    const box = chart.getBoundingClientRect(), share = (event.clientX - box.left) / box.width, items = read(chart.dataset.scrub);
    if (!Array.isArray(items[0])) return Math.floor(share * items.length);
    const x = share * chart.viewBox.baseVal.width;
    return items.reduce((best, item, index) => Math.abs(item[0] - x) < Math.abs(items[best][0] - x) ? index : best, 0);
  }
  document.addEventListener('pointermove', event => {
    const chart = event.target.closest('[data-scrub]');
    if (chart) show(chart, nearest(chart, event));
    const cell = event.target.closest('[data-say]');
    if (cell) {
      const output = byId(cell.dataset.output);
      if (!output.dataset.rest) output.dataset.rest = output.textContent;
      output.textContent = cell.dataset.say;
    }
  });
  document.addEventListener('pointerout', event => {
    const chart = event.target.closest('[data-scrub]');
    if (chart && !chart.contains(event.relatedTarget)) rest(chart);
    const cell = event.target.closest('[data-say]');
    if (cell && !event.relatedTarget?.closest?.('[data-say]')) byId(cell.dataset.output).textContent = byId(cell.dataset.output).dataset.rest;
  });
  document.addEventListener('keydown', event => {
    const chart = event.target.closest?.('[data-scrub]');
    if (!chart || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    const last = read(chart.dataset.scrub).length - 1, step = event.key === 'ArrowLeft' ? -1 : 1;
    show(chart, chart.dataset.at === undefined ? last : Number(chart.dataset.at) + step);
  });
  document.addEventListener('focusout', event => { if (event.target.matches?.('[data-scrub]')) rest(event.target); });

  // Pointing at AWG, TCP or MESH dims the other two on the dial.
  document.addEventListener('pointerover', event => {
    const dial = document.querySelector('.dial');
    if (!dial) return;
    const kind = event.target.closest('[data-kind]')?.dataset.kind;
    dial.classList.toggle('dim', Boolean(kind));
    dial.querySelectorAll('.part').forEach(part => part.classList.toggle('lit', part.dataset.kind === kind));
  });

  // Quick replies and the preview of an announcement.
  document.addEventListener('click', event => {
    const phrase = event.target.closest('[data-fill]');
    if (!phrase) return;
    const text = phrase.closest('form').querySelector('textarea');
    if (text.readOnly) return;
    text.value = text.value.trim() ? text.value.trimEnd() + '\n' + phrase.dataset.fill : phrase.dataset.fill;
    text.focus();
  });
  document.addEventListener('input', event => {
    const target = event.target.dataset.mirror && byId(event.target.dataset.mirror);
    if (!target) return;
    if (!target.dataset.rest) target.dataset.rest = target.id === 'shown-title' ? 'Заголовок' : 'Здесь появится текст объявления.';
    target.textContent = event.target.value || target.dataset.rest;
  });

  function settle() {
    document.querySelectorAll('[data-quick]').forEach(row => { row.hidden = false; });
    const target = location.hash.length > 1 && byId(decodeURIComponent(location.hash.slice(1)));
    if (target) {
      for (let box = target.closest('details'); box; box = box.parentElement.closest('details')) box.open = true;
      target.scrollIntoView();
    }
    document.querySelectorAll('[data-end]').forEach(box => { if (!target || !box.contains(target)) box.scrollTop = box.scrollHeight; });
  }
  settle();
  addEventListener('hashchange', settle);

  async function load(address) {
    const response = await fetch(address, {credentials: 'same-origin'});
    // The session ended: the browser must show the sign-in page itself.
    if (new URL(response.url).pathname !== new URL(address, location.href).pathname) { location.reload(); return null; }
    if (!response.ok) return null;
    return new DOMParser().parseFromString(await response.text(), 'text/html');
  }

  // Filters and cards open in place, so the list keeps its scroll position.
  document.addEventListener('click', async event => {
    const link = event.target.closest('a[data-keep]');
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    let page = null;
    try { page = await load(link.href); } catch { /* the ordinary way below shows the browser's own message */ }
    if (!page) { location.assign(link.href); return; }
    const top = scrollY;
    byId('content').replaceWith(document.adoptNode(page.getElementById('content')));
    document.title = page.title;
    history.pushState({kept: true}, '', link.href);
    scrollTo(0, top);
    dispatchEvent(new Event('panel:content'));
    const card = byId('card');
    if (link.hasAttribute('data-card') && card) {
      if (matchMedia('(max-width: 880px)').matches) card.scrollIntoView();
      card.querySelector('.close')?.focus({preventScroll: true});
    }
  });
  addEventListener('popstate', () => location.reload());

  // Once a minute the numbers are read again. The dial is redrawn in place, so its clockwork never restarts.
  const writing = () => document.activeElement?.matches('input, textarea, select, [data-scrub]');
  async function refresh() {
    if (document.hidden || writing()) return;
    const page = await load(location.href);
    if (!page || writing()) return;
    [...document.querySelectorAll('[data-live]')].forEach(old => {
      const fresh = page.getElementById(old.id);
      if (!fresh) return;
      const top = old.scrollTop, end = old.scrollHeight - old.clientHeight - top < 4;
      old.replaceWith(document.adoptNode(fresh));
      fresh.scrollTop = end && fresh.hasAttribute('data-end') ? fresh.scrollHeight : top;
    });
    ['fresh', 'clock'].forEach(id => { const fresh = page.getElementById(id); if (fresh && byId(id)) byId(id).replaceWith(document.adoptNode(fresh)); });
    const menu = document.querySelector('.side nav'), next = page.querySelector('.side nav');
    if (menu && next) menu.replaceWith(document.adoptNode(next));
  }
  if (document.querySelector('.shell')) setInterval(() => refresh().catch(() => {}), 60000);
})();
