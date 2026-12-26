// Tact VPN, main page. No libraries and no build step: this file is the source.
// Without it the page still reads, links and downloads; only the demonstrations stand still.
'use strict';

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const still = matchMedia('(prefers-reduced-motion: reduce)');

/* ---------- the wheel ---------- */

const wheelLoad = (percent) => {
  // The load of the server lies on the ring: so many of its 64 sections are lit.
  const lit = Math.max(1, Math.round(percent * 0.64)), turn = lit * Math.PI / 32, load = $('.wheel .load');
  load.setAttribute('d', `M0-100A100 100 0 ${+(lit > 32)} 1 ${100 * Math.sin(turn)} ${-100 * Math.cos(turn)}`);
  load.setAttribute('pathLength', lit);
  $('.demo-load b').textContent = percent + '%';
};

{
  const demo = $('.demo'), wheel = $('.wheel');
  const looks = {
    off: { state: 'OFF', text: 'ПОДКЛЮЧИТЬ', label: 'Подключить VPN в демонстрации', shackle: -34.75, title: 'VPN выключен', note: 'Нажмите на круг, чтобы подключить' },
    busy: { state: '…', text: 'ПОДКЛЮЧАЕМ', label: 'Отменить подключение в демонстрации', shackle: -34.75, title: 'Подключение', note: 'Чтобы отменить, нажмите ещё раз' },
    on: { state: 'ON', text: 'ОТКЛЮЧИТЬ', label: 'Отключить VPN в демонстрации', shackle: -28.48, title: 'VPN включён', note: 'Всё работает. Можно открывать другие приложения' },
  };
  let timer;
  const show = (power) => {
    const look = looks[power];
    demo.dataset.power = power;
    wheel.setAttribute('aria-label', look.label);
    $('.wheel-state', wheel).textContent = look.state;
    $('.wheel-text', wheel).textContent = look.text;
    $('.shackle', wheel).setAttribute('d', `M-11.97 ${look.shackle}V-39.02A11.97 12.83 0 0 1 11.97-39.02V-28.48`);
    $('.demo-state b').textContent = look.title;
    $('.demo-state span').textContent = look.note;
  };
  // Nothing moves until the first press. Connecting takes three rounds of the marks, disconnecting lets
  // the round that goes on come to its end; then the wheel stands still until the next press.
  let rounds = 0;
  wheel.addEventListener('click', () => {
    clearTimeout(timer);
    if (demo.dataset.power !== 'off') {
      rounds = Math.min(rounds, 1);
      return show('off');
    }
    rounds = 3;
    wheel.classList.add('going');
    show('busy');
    timer = setTimeout(show, 2200, 'on');
  });
  $('.orbit', wheel).addEventListener('animationiteration', () => { if (--rounds <= 0) wheel.classList.remove('going'); });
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
    wheelLoad(parseInt($('i', button).textContent, 10));
    const width = Math.round(name.getComputedTextLength()) + 36;
    name.setAttribute('x', width / 2 * side);
    $('.pin-lead', pin).setAttribute('d', `M${18 * side}-20 ${46 * side}-54H${70 * side}`);
    $('.pin-tag', pin).setAttribute('transform', `translate(${70 * side} -54)`);
    $('.pin-plate', pin).setAttribute('d', `M0-24H${width * side}V24H0Z`);
  };

  for (const button of $$('[data-place]')) button.addEventListener('click', () => turnTo(button.dataset.place));
  draw();
}

/* ---------- ways to connect ---------- */

{
  const card = $('.modes'), keys = $$('button[data-mode]', card), map = $('.map svg', card);

  // The land of the flat map: one bit for each dot, every second row is moved by half a dot.
  const COLUMNS = 152, ROW = Math.sqrt(3) / 2, bits = atob(flatMap());
  let land = '';
  for (let i = 0; i < bits.length * 8; i++) {
    const row = Math.floor(i / COLUMNS);
    if (bits.charCodeAt(i >> 3) >> (i & 7) & 1) land += `M${i % COLUMNS + (row % 2) / 2} ${(row * ROW).toFixed(2)}h0`;
  }
  $('.map-land', map).setAttribute('d', land);

  // A way is a row of dots from the phone to the server, one path for each stretch between two nodes.
  // The dots light up one after another; the last one hides under the server.
  for (const way of $$('.way', map)) {
    let turn = 0;
    for (const path of $$('path:not(.node)', way)) {
      const length = path.getTotalLength(), count = Math.round(length / 4.2);
      for (let i = 1; i <= count; i++) {
        const { x, y } = path.getPointAtLength(length * i / count), dot = $('.server', map).cloneNode();
        dot.removeAttribute('class');
        dot.setAttribute('cx', x);
        dot.setAttribute('cy', y);
        dot.setAttribute('r', 0.62);
        dot.style.setProperty('--turn', ++turn);
        way.append(dot);
      }
    }
  }
  for (const key of keys) {
    key.addEventListener('click', () => {
      // First all dots go out at once, so that a second press on the same key shows its way again.
      card.classList.add('reset');
      card.dataset.mode = '';
      map.getBoundingClientRect();
      card.classList.remove('reset');
      card.dataset.mode = key.dataset.mode;
      for (const other of keys) other.setAttribute('aria-pressed', other === key);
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

// The land of the flat map, one bit for each dot, rows from the north to the south.
function flatMap() {
  return 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA8AD/AwAAAAAAAAAAAAAAAAAAsPf+/z8AAACYADAAAAAAAAAAAGGO//8PAB8AAACAAAAAAAAAAATQj///Hw' +
    'AIAAACgAMAAAAAAAAQ8APw/w8AAAAQAP8HQAAAAAAAq5YH4P8HAAAACIT//wcBAAAPAPTYf+D/AQDgAQD/////fwDB//+PKOPA/wEA8J/A/f/////+' +
    'S//////h4x8AAPyb//v//////wD///9/04EPOAC+9////////3/A////H4iAAwCA5///////////gK///x9wAAIAgE/+//////8/FgAO/P8feAMAAI' +
    'Tm//////9/gAAAAuD/f/ADAAAE5f//////f8ABAADg///5BwAAC/v//////z/AAAAAwP//+x8AANv/////////AQAAAMD///8AAADg////////fwEA' +
    'AAAA////MAAA+P///////38AAAAAAP///wcAAPD/9f3///8/AAAAAAD//38AAADw+uH8////PwMAAAAA//8/AAAAH/bE+P///4cAAAAAAP//HwAAAA' +
    '4h//n//38DAAAAAAD//w8AAAAPIv/5//8/ggAAAAAA/v8fAAAA8AHw////f8QAAAAAAPz/BwAAAP4A+P///38QAAAAAAD4/wMAAAD/Z/j/////CAAA' +
    'AAAA+C8CAAAA/////v//fwAAAAAAANAHBAAAgP//9/n//38AAAAAAADABwAAAMD///fr//8/AAAAAAAAgAcAAADA///vH/7/vwAAAAAAAABHCAAA4P' +
    '//7x/6+QUAAAAAAAAAT0AAAMD//88f+PAFAAAAAAAAAH4AAADg///PB3jwgQAAAAAAAADgAQAA5P//nwMwwIMAAAAAAAAAgAEAAOD//38AMIADAAAA' +
    'AAAAAAChAADA//9/AjBAAwIAAAAAAAAA9AMAwP///wEQAAEAAAAAAAAAAPAPAAD///8BQAAAAgAAAAAAAAD4PwAAw///AADQIAAAAAAAAAAA8H8AAA' +
    'D+/wAAwDAAAAAAAAAAAPx/AAAA/z8AAEC8AQAAAAAAAAD8/wEAAP8/AACAORAAAAAAAAAA/P8HAAD/HwAAgNn2AAAAAAAAAPz/PwAA/B8AAAABgBMA' +
    'AAAAAAD8/x8AAP4fAAAADoADAAAAAAAA+P8/AAD8HwAAAAAACAAAAAAAAPj/DwAA/B8AAAAACAAAAAAAAADw/w8AAPw/AgAAADgBAAAAAAAA8P8PAA' +
    'D+HwEAAAA+AQQAAAAAAMD/DwAA/o8BAAAAfwOAAAAAAADA/wcAAP6HAQAAgP8DAAAAAAAAgP8HAAD8hwEAAOD/DwQAAAAAAMD/AQAA/McAAADw/w8A' +
    'AAAAAACA/wAAAPgDAAAA4P8fAAAAAAAAwH8AAAD4AwAAAPD/HwAAAAAAAMB/AAAA8AMAAADg/x8AAAAAAADAPwAAAPAAAAAA4PMPAAAAAAAAwD8AAA' +
    'BwAAAAAGCBDwAAAAAAAOAPAAAAAAAAAAAAgAcgAAAAAADgDwAAAAAAAAAAAAAHwAAAAAAA4AMAAAAAAAAAAAAABEAAAAAAAOADAAAAAAAAAAAAAAQg' +
    'AAAAAADgAAAAAAAAAAAAAAAACAAAAAAA4AAAAAAAAAAAAAAAAAgAAAAAAOAAAAAAAAAAAAAAAAAAAAAAAABgAAAAAAAAAAAAAAAAAAAAAAAAYAAAAA' +
    'AAAAAAAAAAAAAAAAAAAMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=';
}
