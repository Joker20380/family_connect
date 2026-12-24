const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../static/console/panel.js'), 'utf8');
const HERE = 'http://127.0.0.1:8765/messages/telegram/1/';

// The page has one live list, the line about the age of the data and a reply that may be half written.
function fixture({draft = '', answer}) {
    const ticks = [], events = {}, reloads = [];
    const block = (id, live) => ({id, dataset: {live}, className: '', textContent: id, scrollTop: 40, scrollHeight: 400, clientHeight: 100,
        contains: () => false, querySelector: () => null, querySelectorAll: () => [], hasAttribute: () => false,
        replaceWith: fresh => { page[id] = fresh; }});
    const page = {threads: block('threads', ''), fresh: block('fresh'), clock: {...block('clock'), textContent: '23:52'}};
    const next = {threads: {...block('threads', ''), textContent: 'new'}, fresh: {...block('fresh'), textContent: 'Данные свежие'}, clock: block('clock')};
    const document = {
        hidden: false, activeElement: null, addEventListener: (name, handler) => { events[name] = handler; }, adoptNode: node => node,
        getElementById: id => page[id] || null, querySelector: selector => selector === '.shell' ? {} : null,
        querySelectorAll: selector => ({'[data-live]': [page.threads], textarea: [{value: draft}]})[selector] || [],
    };
    vm.runInNewContext(source, {
        document, URL, Date, location: {href: HERE, pathname: '/messages/telegram/1/', search: '', hash: '', reload: () => reloads.push(1)},
        addEventListener: () => {}, setInterval: handler => ticks.push(handler), fetch: answer,
        DOMParser: class { parseFromString() { return {getElementById: id => next[id] || null, querySelector: () => null}; } },
    });
    return {page, reloads, tick: ticks[0], document};
}

const signIn = async () => ({url: 'http://127.0.0.1:8765/admin/login/?next=/', ok: true, text: async () => ''});

test('a minute later the lists and the age of the data are new, the place in the list is kept', async () => {
    const view = fixture({answer: async () => ({url: HERE, ok: true, text: async () => ''})});
    await view.tick();
    assert.equal(view.page.threads.textContent, 'new');
    assert.equal(view.page.threads.scrollTop, 40);
    assert.equal(view.page.fresh.textContent, 'Данные свежие');
});

test('a silent panel does not pass old numbers off as fresh', async () => {
    for (const answer of [async () => { throw new TypeError('offline'); }, async () => ({url: HERE, ok: false})]) {
        const view = fixture({answer});
        await view.tick();
        await view.tick();
        assert.equal(view.page.fresh.textContent, 'Числа не обновляются с 23:52');
        assert.equal(view.page.threads.textContent, 'threads');
    }
});

test('an ended session leads to the sign-in page, but not at the price of an unsent reply', async () => {
    const free = fixture({answer: signIn});
    await free.tick();
    assert.equal(free.reloads.length, 1);
    const writing = fixture({answer: signIn, draft: 'Здравствуйте'});
    await writing.tick();
    assert.equal(writing.reloads.length, 0);
    assert.equal(writing.page.fresh.textContent, 'Числа не обновляются с 23:52');
});

test('a hidden tab asks for nothing', async () => {
    let asked = 0;
    const view = fixture({answer: async () => { asked += 1; throw new TypeError('offline'); }});
    view.document.hidden = true;
    await view.tick();
    assert.equal(asked, 0);
});
