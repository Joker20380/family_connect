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
  let read_at = 0, said = null;
  const hush = () => { if (said) said.textContent = said.dataset.rest; said = null; };
  function point(event) {
    // A finger keeps its first target while it slides, so the cell is looked up by its place.
    const under = event.pointerType === 'touch' && document.elementFromPoint(event.clientX, event.clientY) || event.target;
    const chart = event.target.closest('[data-scrub]'), cell = under.closest('[data-say]');
    if (chart || cell) read_at = Date.now();
    if (chart) show(chart, nearest(chart, event));
    if (!cell) return;
    said = byId(cell.dataset.output);
    if (!said.dataset.rest) said.dataset.rest = said.textContent;
    said.textContent = cell.dataset.say;
  }
  document.addEventListener('pointermove', point);
  // A finger leaves the screen at once, so its reading stays until the next touch elsewhere.
  document.addEventListener('pointerdown', event => {
    document.querySelectorAll('[data-scrub][data-at]').forEach(chart => { if (!chart.contains(event.target)) rest(chart); });
    hush();
    point(event);
  });
  document.addEventListener('pointerout', event => {
    if (event.pointerType === 'touch') return;
    const chart = event.target.closest('[data-scrub]');
    if (chart && !chart.contains(event.relatedTarget)) rest(chart);
    if (event.target.closest('[data-say]') && !event.relatedTarget?.closest?.('[data-say]')) hush();
  });
  document.addEventListener('keydown', event => {
    const chart = event.target.closest?.('[data-scrub]');
    if (!chart || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    read_at = Date.now();
    const last = read(chart.dataset.scrub).length - 1, step = event.key === 'ArrowLeft' ? -1 : 1;
    show(chart, chart.dataset.at === undefined ? last : Number(chart.dataset.at) + step);
  });
  document.addEventListener('focusout', event => { if (event.target.matches?.('[data-scrub]')) rest(event.target); });

  const dial = document.querySelector('.dial');
  if (dial) {
    // Pointing at AWG, TCP or MESH dims the other two on the dial.
    document.addEventListener('pointerover', event => {
      const kind = event.target.closest('[data-kind]')?.dataset.kind;
      dial.classList.toggle('dim', Boolean(kind));
      dial.querySelectorAll('.part').forEach(part => part.classList.toggle('lit', part.dataset.kind === kind));
    });

    // The clockwork makes three full swings of the balance and stops: once when the dial comes into sight,
    // then at each press. It stops at the end of a swing and goes on from there, so nothing jumps.
    let swings;
    const wind = () => { sight.disconnect(); swings = 0; dial.classList.add('going'); };
    const sight = new IntersectionObserver(([seen]) => { if (seen.intersectionRatio >= .5) wind(); }, {threshold: .5});
    sight.observe(dial);
    dial.addEventListener('click', wind);
    dial.querySelector('.g7').addEventListener('animationiteration', () => { if (++swings === 6) dial.classList.remove('going'); });
  }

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
    // The session ended: the browser must show the sign-in page itself, but never at the price of an unsent reply.
    if (new URL(response.url).pathname !== new URL(address, location.href).pathname) {
      if (![...document.querySelectorAll('textarea')].some(text => text.value.trim())) location.reload();
      return null;
    }
    if (!response.ok) return null;
    return new DOMParser().parseFromString(await response.text(), 'text/html');
  }

  // Filters and cards open in place, so the list keeps its scroll position.
  const place = () => location.pathname + location.search;
  let shown = place();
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
    shown = place();
    scrollTo(0, top);
    dispatchEvent(new Event('panel:content'));
    const card = byId('card');
    if (link.hasAttribute('data-card') && card) {
      if (matchMedia('(max-width: 880px)').matches) card.scrollIntoView();
      card.querySelector('.close')?.focus({preventScroll: true});
    }
  });
  addEventListener('popstate', () => { if (place() !== shown) location.reload(); });

  // Once a minute the numbers are read again. The dial is redrawn in place, so its clockwork never restarts.
  // A block in which somebody types, reads a chart or opened a detail waits for the next minute.
  const busy = box => box.querySelector('details[open]') || (box.querySelector('[data-at]') && Date.now() - read_at < 30000)
    || (box.contains(document.activeElement) && document.activeElement.matches('input, textarea, select'));
  let refreshed = Date.now();
  async function refresh() {
    if (document.hidden) return;
    refreshed = Date.now();
    let page = null;
    try { page = await load(location.href); } catch { /* the panel did not answer, the line below says so */ }
    const state = byId('fresh');
    if (!page) {
      if (state && !state.dataset.lost) { state.className = 'tag t-warn s'; state.textContent = 'Числа не обновляются с ' + byId('clock').textContent; state.dataset.lost = 1; }
      return;
    }
    document.querySelectorAll('[data-live]').forEach(old => {
      const fresh = page.getElementById(old.id);
      if (!fresh || fresh.dataset.live !== old.dataset.live || busy(old)) return;
      const top = old.scrollTop, end = old.scrollHeight - old.clientHeight - top < 4, focus = old.contains(document.activeElement) && document.activeElement;
      old.replaceWith(document.adoptNode(fresh));
      fresh.scrollTop = end && fresh.hasAttribute('data-end') ? fresh.scrollHeight : top;
      const same = focus && [...fresh.querySelectorAll('a, [data-scrub]')].find(item => focus.dataset.scrub ? item.dataset.scrub === focus.dataset.scrub : item.href === focus.href);
      if (same) same.focus({preventScroll: true});
    });
    ['fresh', 'clock'].forEach(id => { const fresh = page.getElementById(id); if (fresh && byId(id)) byId(id).replaceWith(document.adoptNode(fresh)); });
    const menu = document.querySelector('.side nav'), next = page.querySelector('.side nav');
    if (menu && next && !menu.contains(document.activeElement)) menu.replaceWith(document.adoptNode(next));
  }
  if (document.querySelector('.shell')) {
    setInterval(refresh, 60000);
    document.addEventListener('visibilitychange', () => { if (Date.now() - refreshed > 60000) refresh(); });
  }
})();
