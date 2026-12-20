// Run with node backend/tests/seeker_flows.cjs. No network or real accounts.
const fs = require('node:fs');
const path = require('node:path');
const read = file => fs.readFileSync(path.join(__dirname, '../../frontend/js', file), 'utf8');

function check(condition, message) {
    if (!condition) throw new Error(message);
}

class Element {
    constructor() {
        this.value = '';
        this.dataset = {};
        this.children = [];
        this.options = [];
        this.classList = { add() {}, remove() {}, toggle() {}, contains() { return false; } };
    }
    add(option) { this.options.push(option); }
    addEventListener(key, callback) { this[key] = callback; }
    setAttribute(key, value) { this[key] = value; }
    appendChild(child) { this.children.push(child); }
    closest() { return this; }
    querySelector() { return null; }
    querySelectorAll() { return []; }
    scrollIntoView() {}
    set innerHTML(value) { this.children = []; this.html = value; }
    get innerHTML() { return this.html; }
}

function setup(script, api, exposed) {
    const nodes = {};
    const items = {};
    const get = (id) => nodes[id] ??= new Element();
    const document = {
        body: {dataset: {apiBase: '/api'}},
        getElementById: get,
        createElement: () => new Element(),
        addEventListener() {},
        querySelectorAll: () => [],
    };
    const storage = {
        getItem: key => items[key] ?? null,
        setItem: (key, value) => { items[key] = value; },
        removeItem: key => { delete items[key]; },
    };
    const window = {location: {search: '', origin: 'https://example.org'}, localStorage: storage, fetch: api};
    function Option(label, value) { this.value = value; }
    const run = new Function('window', 'document', 'localStorage', 'fetch', 'Option', 'URLSearchParams',
        read('sanitize.js') + '\n' + read('session.js') + '\n' + read(script) + '\nreturn {' + exposed + '};');
    const page = run(window, document, storage, api, Option, URLSearchParams);
    return {get, storage, window, page};
}

const response = (body, status = 200) => ({ok: status < 400, status, json: async () => body});
const settle = async () => { for (let i = 0; i < 50; ++i) await Promise.resolve(); };

async function search() {
    let unblock;
    const delayed = new Promise(resolve => { unblock = resolve; });
    const calls = [];
    const api = async url => {
        calls.push(url);
        if (url.startsWith('/api/users/job-matches?')) {
            if (url.includes('job_ids=1&')) await delayed;
            return response({matches: []});
        }
        if (!url.startsWith('/api/search?')) return response({});
        const q = new URLSearchParams(url.split('?')[1]).get('q');
        if (q === 'empty') return response({results: []});
        return response({
            results: q === 'old'
                ? Array.from({length: 20}, (_, i) => ({id: i+1, title: 'Old'}))
                : [{id: 100, title: 'New'}],
            seniority_buckets: [{seniority: 'junior', count_ads: 1}],
            has_more: true,
        });
    };
    const {page, get, storage} = setup('main.js', api, 'fetchResults, currentSearchFilters');
    get('searchInput').value = 'empty';
    await page.fetchResults();
    check(get('resultsTitle').textContent === 'No results', 'empty state');
    check(!get('resultsGrid').children.length, 'no synthetic job card');
    storage.setItem('nextstep_auth', JSON.stringify({access_token:'test'}));
    get('searchInput').value = 'old';
    calls.length = 0;
    const old = page.fetchResults();
    await settle();
    check(calls.length === 5, 'one batch per page plus search, pulse, saves and applications');
    get('searchInput').value = 'new';
    await page.fetchResults();
    unblock();
    await old;
    const cards = get('resultsGrid').children;
    check(cards.length === 1 && cards[0].innerHTML.includes('New'), 'late results discarded');
    get('seniorityClusters').children[1].click();
    await settle();
    check(page.currentSearchFilters().seniority === 'junior', 'saved alert seniority');
    await get('nextPage').click();
    check(calls.some(url => url.includes('offset=20') && url.includes('seniority=junior')), 'next page retains facets');
    get('seniorityClusters').children[0].click();
    await settle();
    check(!page.currentSearchFilters().seniority, 'clear seniority');
}


search().catch(error => { console.error(error); process.exitCode = 1; });
