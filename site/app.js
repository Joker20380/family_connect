// Tact VPN, main page. No libraries and no build step: this file is the source.
// Without it the page still reads, links and downloads; only the demonstrations stand still.
'use strict';

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const still = matchMedia('(prefers-reduced-motion: reduce)');

/* ---------- the dial ---------- */

{
  const dial = $('.dial');
  const looks = {
    off: { state: 'OFF', text: 'ПОДКЛЮЧИТЬ', label: 'Подключить VPN в демонстрации', shackle: -72 },
    busy: { state: '…', text: 'ПОДКЛЮЧАЕМ', label: 'Отменить подключение в демонстрации', shackle: -72 },
    on: { state: 'ON', text: 'ОТКЛЮЧИТЬ', label: 'Отключить VPN в демонстрации', shackle: -62 },
  };
  let timer;
  const show = (power) => {
    const look = looks[power];
    dial.dataset.power = power;
    dial.setAttribute('aria-label', look.label);
    $('.dial-state', dial).textContent = look.state;
    $('.dial-text', dial).textContent = look.text;
    $('.shackle', dial).setAttribute('d', `M-23-62V-78A23 24 0 0 1 23-78V${look.shackle}`);
  };
  dial.addEventListener('click', () => {
    clearTimeout(timer);
    if (dial.dataset.power !== 'off') return show('off');
    show('busy');
    timer = setTimeout(show, 2200, 'on');
  });
  // The movement makes three full swings of the balance and stops: once when the dial comes into sight,
  // then at each press. It stops at the end of a swing and goes on from there, so nothing jumps.
  let swings;
  const wind = () => { sight.disconnect(); swings = 0; dial.classList.add('going'); };
  const sight = new IntersectionObserver(([seen]) => { if (seen.intersectionRatio >= 0.5) wind(); }, { threshold: 0.5 });
  sight.observe(dial);
  dial.addEventListener('click', wind);
  $('.balance', dial).addEventListener('animationiteration', () => { if (++swings === 6) dial.classList.remove('going'); });
}

/* ---------- countries and the globe ---------- */

{
  // The countries are invented. area: longitude, latitude, size, raggedness of the border.
  // A country lies on a continent and takes its dots from the land, or is an isle and rises from the sea.
  // view: the longitude and tilt the globe stops at. left: the name plate is on the left of the pin.
  const places = {
    easterland: { area: [5, 46, 11, 0], view: [25, 30] },
    calvadorra: { area: [-58, -12, 12, 2.1], view: [-76, 2], left: true },
    lumoria: { area: [167, 8, 9.5, 4], isle: true, view: [-179, 16] },
  };
  const RAD = Math.PI / 180;
  const RADIUS = 265;
  const globe = $('.globe');
  const [grid, land, countries, sight, ring, pin] = ['grid', 'land', 'countries', 'sight', 'ring', 'pin'].map((name) => $('.globe-' + name, globe));

  const onSphere = (lon, lat) => [Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD), Math.cos(lat * RAD) * Math.cos(lon * RAD)];
  const inCountry = (lon, lat, atSea) => Object.values(places).some(({ area: [atLon, atLat, size, ragged], isle = false }) => {
    if (isle !== atSea) return false;
    const x = (lon - atLon) * Math.cos(atLat * RAD), y = lat - atLat, angle = Math.atan2(y, x);
    return Math.hypot(x, y) < size * (0.74 + 0.2 * Math.sin(2 * angle + ragged) + 0.13 * Math.sin(5 * angle + ragged * 2));
  });

  // Dots of the land and of the countries: rows 1.35 degrees apart. landMap() keeps one bit for each dot.
  const landDots = [], countryDots = [], gridLines = [];
  const bits = atob(landMap());
  for (let row = -66, i = 0; row <= 66; row++) {
    const lat = row * 1.35, count = Math.max(1, Math.round(360 * Math.cos(lat * RAD) / 1.35));
    for (let k = 0; k < count; k++, i++) {
      const lon = -180 + (k + Math.abs(row % 2) / 2) * 360 / count;
      const atSea = !(bits.charCodeAt(i >> 3) >> (i & 7) & 1);
      if (inCountry(lon, lat, atSea)) countryDots.push(onSphere(lon, lat));
      else if (!atSea) landDots.push(onSphere(lon, lat));
    }
  }
  for (let lon = -180; lon < 180; lon += 20) gridLines.push(Array.from({ length: 21 }, (_, k) => onSphere(lon, k * 8 - 80)));
  for (let lat = -60; lat <= 80; lat += 20) gridLines.push(Array.from({ length: 46 }, (_, k) => onSphere(k * 8 - 180, lat)));

  // Turns a point on the sphere into [x, y, depth] on the drawing.
  const projection = ([lon, tilt]) => {
    const cosLon = Math.cos(lon * RAD), sinLon = Math.sin(lon * RAD), cosTilt = Math.cos(tilt * RAD), sinTilt = Math.sin(tilt * RAD);
    const round = (value) => Math.round(value * RADIUS * 10) / 10;
    return ([x, y, z]) => {
      const front = z * cosLon + x * sinLon;
      return [round(x * cosLon - z * sinLon), round(sinTilt * front - cosTilt * y), sinTilt * y + cosTilt * front];
    };
  };

  let id = 'easterland', view = places[id].view, aim, frame;
  const spot = (place, from = place.view) => projection(from)(onSphere(place.area[0], place.area[1]));

  const draw = () => {
    const project = projection(view);
    const dots = (points) => {
      let d = '';
      for (const point of points) {
        const [x, y, depth] = project(point);
        if (depth > 0.09) d += `M${x} ${y}h0`;
      }
      return d;
    };
    let lines = '';
    for (const line of gridLines) {
      let drawing = false;
      for (const point of line) {
        const [x, y, depth] = project(point);
        if (depth >= 0) lines += `${drawing ? 'L' : 'M'}${x} ${y}`;
        drawing = depth >= 0;
      }
    }
    const [x, y, depth] = spot(places[id], view), [aimX, aimY] = aim ?? [x, y];
    grid.setAttribute('d', lines);
    land.setAttribute('d', dots(landDots));
    countries.setAttribute('d', dots(countryDots));
    ring.setAttribute('transform', `rotate(${-view[0]})`);
    sight.setAttribute('transform', `translate(${aimX} ${aimY})`);
    pin.setAttribute('transform', `translate(${x} ${y})`);
    pin.setAttribute('opacity', Math.max(0, Math.min(1, (depth - 0.3) * 4)));
  };

  // The globe and its ring turn together along the short arc, while the sight goes
  // straight to the point where the country will stop.
  const turnTo = (next) => {
    if (next === id) return;
    cancelAnimationFrame(frame);
    const from = view, to = places[next].view, arc = ((to[0] - from[0]) % 360 + 540) % 360 - 180;
    const aimFrom = aim ?? spot(places[id], from), aimTo = spot(places[next]);
    const time = still.matches ? 0 : 1100 + 6 * Math.abs(arc);
    const between = (a, b, part) => a + (b - a) * part;
    let start;
    const step = (now) => {
      start ??= now;
      const t = time ? Math.min(1, (now - start) / time) : 1, eased = t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2;
      view = t < 1 ? [from[0] + arc * eased, between(from[1], to[1], eased)] : to;
      aim = t < 1 ? [between(aimFrom[0], aimTo[0], eased), between(aimFrom[1], aimTo[1], eased)] : undefined;
      draw();
      if (t < 1) frame = requestAnimationFrame(step);
    };
    id = next;
    frame = requestAnimationFrame(step);

    const left = Boolean(places[id].left), side = left ? -1 : 1;
    const button = $(`[data-place=${id}]`), name = $('.pin-name', pin);
    for (const other of $$('[data-place]')) other.setAttribute('aria-pressed', other === button);
    name.textContent = $('b', button).textContent;
    const width = Math.round(name.getComputedTextLength()) + 44;
    name.setAttribute('x', width / 2 * side);
    $('.pin-lead', pin).setAttribute('d', `M${20 * side}-22 ${50 * side}-54H${70 * side}`);
    $('.pin-tag', pin).setAttribute('transform', `translate(${70 * side} -54)`);
    $('.pin-plate', pin).setAttribute('d', `M0-22H${width * side}V22H0Z`);
  };

  for (const button of $$('[data-place]')) button.addEventListener('click', () => turnTo(button.dataset.place));
  draw();
}

/* ---------- ways to connect ---------- */

{
  const notes = {
    auto: 'Если сеть не пропускает один способ, приложение переходит к следующему. Трогать этот переключатель обычно не нужно.',
    awg: 'Быстрый способ на основе WireGuard для обычных домашних и мобильных сетей.',
    tcp: 'Выручает там, где сеть не пропускает AWG.',
    mesh: 'Запасной путь для сетей с жёсткими ограничениями. Он медленнее остальных.',
  };
  const card = $('.modes'), keys = $$('button[data-mode]', card);
  for (const key of keys) {
    key.addEventListener('click', () => {
      card.dataset.mode = key.dataset.mode;
      for (const other of keys) other.setAttribute('aria-pressed', other === key);
      $('.modes-note', card).textContent = notes[key.dataset.mode];
    });
  }
}

/* ---------- chosen apps ---------- */

for (const button of $$('[role=switch]')) {
  button.addEventListener('click', () => {
    const on = button.getAttribute('aria-checked') !== 'true';
    button.setAttribute('aria-checked', on);
    $('.route', button).textContent = on ? 'через VPN' : 'напрямую';
  });
}

/* ---------- voice message ---------- */

{
  // The playhead is moved by CSS for the length of the record, so it also works without sound.
  const voice = $('.voice'), button = $('button', voice), sound = new Audio();
  sound.preload = 'none';
  sound.src = 'voice.mp3';
  const show = (state) => {
    voice.dataset.state = state;
    button.setAttribute('aria-label', (state === 'play' ? 'Приостановить' : 'Прослушать') + ' голосовое сообщение');
  };
  const finish = () => { if (voice.dataset.state === 'play') show('back'); };
  let waiting = false;
  button.addEventListener('click', async () => {
    const { state } = voice.dataset;
    if (waiting) return;
    if (state === 'play') { sound.pause(); return show('hold'); }
    if (state !== 'hold') sound.currentTime = 0;
    waiting = true;
    const heard = await sound.play().then(() => true, () => false);
    waiting = false;
    if (heard || !still.matches) show('play');
  });
  sound.addEventListener('ended', finish);
  $('.head', voice).addEventListener('animationend', (event) => { if (event.animationName === 'head') finish(); });
}

// The land of the globe, one bit for each dot, rows from the south to the north.
function landMap() {
  return '//////7/P/7//8f///8P/If//z/wP/L//x/w/9D///8f+H+A////fwD+fwD/////AwDxD+D/////AQAgIAD//////wAAADgA/v/v//8PAAAADA' +
    'Cg+d///w8AAABAAAAA+Of//wEAAAAAAQAAAB74/x8AAAAAAAEAAAAQAAAQAAAAAACAAAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAAAAAA' +
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA' +
    'EAAAAAAAAAAAAAAAAAAAAAAAAHAAAAAAAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAAADgAAAAAAAAAAAAAAAAAAAAAAAAAAHgAA' +
    'AAAAAAAAAAAAAAAAAAAAAAAAwAcAAAAAAAAAAAAAAAAAAAAAAAAAAAAfAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAcAAAAAAAAAAAAAAAAAADAAAA' +
    'AAAAAAfAAAAAAAAAAAAAAAAAAAAAQAAAAAAAAAfgAAAAAAAAAAAAAAAAAAAWAAAAAAAAAA4AMAAAAAAAAAAAAAAAAAwAAwAAAAAAAAAOAPAAAA' +
    'AAAAAAAAAAAAAAAAAAQAAAAAAAAA/gAAAAAAAAAAAAAAAAAAAACAAwAAAAAAAAD8BwAAAAAAAAAAAAAAAACADwA4AAAAAAAAAMD/AAAAAAAAAA' +
    'AAAAAAAADgBwAAAAAAAAAAAID/AAAAAAAAAAAAAAAAAADgPwAIAAAAAAAAAAD8HwAAAAAAPgAAAAAAAOAD+gcAAAAAAAAAAAAA/h8AAAAAAP4A' +
    'AAAAAADAH/wfAAAAAAAAAAAAAPj/AAAAAAD4BwAAAAAAAP7//wEAAAAAAAAAAAAA/z8AAAAAAP4HAAAAAAAA/v//AQAAAAAAAAAAAAD+/wAAAA' +
    'AA/B8AAAAAAAD8//8PAAAAAAAAAAAAAMD/HwAAAACA/wMAAAAAAAD///8DAAAAAAAAAAAAAPD/BwAAAADg/wEAAAAAAID///8BAAAAAAAAAAAA' +
    'AOD/HwAAAACA/x8cAAAAAAD+//8PAAAAAAAAAAAAAAD+/w8AAAAA+P+BAwAAAACA////AAAAAAAAAAAAAAAA//8PAAAAAPz/wQMAAAAAAP//fw' +
    'AEAAAAAAAAAAAAAP//HwAAAAD8/wEHAAAAAAD4//8AAAAAAAAAAAAAAAD4//8BAAAA4P8/eAAAAAAAAPz/BwAAAAAAAAAAAAAAgP//HwAAAAD+' +
    '/wcPAAAAAACA//8AAEABAAAAAAAAAADw//8fAAAAAP7/Hw8AAAAAAAD/4wCAAAAAAAAAAAAAAPj//x8AAAAA/P8/GAAAAAAAANjDAQABAAAAAA' +
    'AAAAAA4P///wAAAADg//+BAAAAAAAAADwEAAAAAAAAAAAAAAAA////DwAAAAD+/x8AAAAAAAAAAEUAAAAAAAAAAAAAAADg////BwAAAID//wcA' +
    'AAAAAAAAAAAACAAAAAAAAAAAAAD8////AwAAAOD//wEAAAAAAABAAIABAQAAAAAAAAAAAAD+////AwAAAOD//wAAAAAAAOAgAJ8AAQAAAAAAAA' +
    'AAAAD/////AwAAAOD//wAAAAAAAC4AAP4AAAAAAAAAAAAAAAD+////BwAAAMD//wMAAAAAAASgAPgYAAAAAAAAAAAAAAD8////AwAAAMD//wcA' +
    'AAAAAAxAAf8BAAAAAAAAAAAAAADg////AQAAAAD//z8AAAAAAHh8B+wBAAAAAAAAAAAAAADA////AQAAAAD+//8DAAAAAODwGTAAAAAAAAAAAA' +
    'AAAAAA/P//AQAAAADg//8/AAAAAACHHwAAAAAAAAAAAAAAAAAAwP//BwAAAACA////AwAAAAA8/oAAAAAAAAAAAAAAAAAAAP7/PwAAAAAA+P//' +
    'PwAAAADwwAcAAAAAAAAAAAAAAAAAAPD/fwAAAAAA8P///wAAAACwAQ4AAAAAAAAAAAAAAAAAAMD//wAAAAB/+P///wcAAAAgBnAAAAAAAAAAAA' +
    'AAAAAAAMD/HwAAAID//////w8AAAwAAiAYAAAAAAAAAAAAAAAAAKD/HwAAAID//////x8AAAgAAgAcAAAAAAAAAAAAAAAAACT/BwAAAOD/////' +
    '/x8AgAGAEAAKAAAAAAAAAAAAAAAAAAMfAgAAAPD/////Pw8AwAFAHKACAAAAAAAAAAAAAAAAYIAAAAAAgP//////BwAAHADIB0AAAAAAAAAAAA' +
    'AAAAAADwAAAAAA8P////+/AwDAA4B/AAEAAAAAAAAAAAAAAAA/AAAAAADA/////38+AIAHAP8AAQAAAAAAAAAAAAAAwA8AAAAAAAD/////f/wB' +
    'AB/A/gACAAAAAAAAAAAAAAD8DwAAAAAAwP////8f/wHAH+AfgAAAAAAAAAAAAAAAgI8DYAAAAADw//////N/APgH/hMAAAAAAAAAAAAAAAB+GH' +
    'AAAAAAgP/////P/wPgP/wPAAAAAAAAAEAAAAAA+IAgAAAAAAD/////3/8P+P/4vwEAAAAAAAAAAAAAAH4ABgAAAACA/////+P/A/7///8RAAAA' +
    'AAAAAAAAANAfAAQAAAAA8P///3//E/D///9/AQAAAAAAAAAAAKB/AAQAAAAAwP///3/+o///////AAAAAAAAAAAAAJB/AAYAAAAAgP///7//6P' +
    '////9/AAAAAAAAAAAAAPofYAAAAAAA8P/////n//////8HAAAAAAAAAAAA6P8NAQAAAACA/////8///////w8AAAAAAAAAAAD6/38AAAAAAOD/' +
    'P9//////////AAAAAAAAAAAA4P//DwAAAAAA/38I8P///////4MAAAAAAAAAAPD//x8AAAAAAP8PAPj//////3+gAQAAAAAAAAD///8HAAAAAM' +
    'D/AKH////////DPgAAAAAAAAD+//8PAAAAAED8AKj///////9jOAAAAAAAAID///8DAAAAAHzAmP///////x8HAwAAAAAAAP///x8AAAAAfBCY' +
    '////////pwEBAAAAAACA////BwAAAAAfZPf///////89EAAAAAAAAP7//38AAAAAfzQf4f//////HwgAAAAAAID///8fAAAAwA/zA////////8' +
    'cBAAAAAAD+//+/AAAAAP78wf///////yMAAAAAAMD///+/AAAAwP8//f//////PwAAAAAAgP///x8EAADw//////////8HAAAAAADg////cQAA' +
    'wP//////////HwAAAAAA/v//PwwAAMj//////////wUAAAAA4P///x8AAMD9/////////wUAAAAA/P9//gcAAN3/////////DwQAAAD8///8Bw' +
    'AACf////////8BAwACwP//4x8AABCC////////AAMACMD///AHAACG8v//////DzgAIMD/P/ADAACB8f//////AwIAF/7/AwcAAACP//////+/' +
    'BMD////AAQIA8Pz//////+MA////gwEGAPD+//////9/wP//vzA4AMD7//////9/8v//Pw8PDnD////////v//8fjg8F+P3/////f/z//zF+AO' +
    'DP3////4f/r9ThDwAfuv///wcPcXv4A8AA/v//AAB8PPwDAIj/XwMA4PDwDwAQ/A8AAAQAfwBA8AEAANjCHwAIHgQACPsPAAABAADYPwSAAABA' +
    '/VGAAADgfwAIAMAMAAAAAAAAAAAAAAAAAA==';
}
