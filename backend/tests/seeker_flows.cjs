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
        this.style = {};
        this.children = [];
        this.options = [];
        this.classList = { add() {}, remove() {}, toggle() {}, contains() { return false; } };
    }
    add(option) { this.options.push(option); }
    addEventListener(key, callback) { this[key] = callback; }
    setAttribute(key, value) { this[key] = value; }
    appendChild(child) { this.children.push(child); }
    replaceChildren() { this.children = []; }
    closest() { return this; }
    querySelector(selector) {
        if (selector === 'button[type="submit"]') return this.button ??= new Element();
        return null;
    }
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
    const window = {location: {search: '', origin: 'https://example.org'}, localStorage: storage, sessionStorage: storage, fetch: api};
    function Option(label, value) { this.value = value; }
    const logger = {error: (...args) => { throw args.at(-1); }, log() {}, warn() {}};
    const run = new Function('console', 'window', 'document', 'localStorage', 'fetch', 'Option', 'URLSearchParams',
        read('sanitize.js') + '\n' + read('session.js') + '\n' + read(script) + '\nreturn {' + exposed + '};');
    const page = run(logger, window, document, storage, api, Option, URLSearchParams);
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
        if (q === 'dates') return response({results: [
            {id: 21, title: 'Publisher', posted_at: '2026-01-15', first_seen: '2026-02-01'},
            {id: 22, title: 'Discovery', posted_at: 'invalid', first_seen: '2026-02-01'},
            {id: 23, title: 'Undated'},
        ]});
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
    get('searchInput').value = 'dates';
    await page.fetchResults();
    const [published, seen, undated] = get('resultsGrid').children.map(card => card.innerHTML);
    check(published.includes('Posted ') && !published.includes('First seen'), 'prefer publication');
    check(seen.includes('First seen by NextStep'), 'unknown publication uses discovery');
    check(!undated.includes('Posted ') && !undated.includes('First seen'), 'omit unknown dates');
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
    check(cards[0].innerHTML.includes('href="job-detail.html?id=100"'), 'title links to public job detail');
    get('seniorityClusters').children[1].click();
    await settle();
    check(page.currentSearchFilters().seniority === 'junior', 'saved alert seniority');
    await get('nextPage').click();
    check(calls.some(url => url.includes('offset=20') && url.includes('seniority=junior')), 'next page retains facets');
    get('seniorityClusters').children[0].click();
    await settle();
    check(!page.currentSearchFilters().seniority, 'clear seniority');
}

async function accounts() {
    const event = {preventDefault() {}};
    const user = {id: 5, email: 'example@example.org', full_name: 'Example User'};
    const auth = {access_token: 'fresh', refresh_token: 'renew', user};
    let profile = {
        skills: {Excel: 0.95}, preferred_locations: ['Nakuru', 'Kisumu'],
        career_goals: 'Lead', experience_level: 'mid', profile_completeness: 80,
    };
    let registration, edits;
    let renewals = 0;
    let registrations = 0;
    const api = async (url, options = {}) => {
        if (url === '/api/auth/register') {
            registrations++;
            registration = JSON.parse(options.body);
            return response(auth);
        }
        if (url === '/api/auth/login') {
            return options.body.get('username') === user.email && options.body.get('password') === 'example-password'
                ? response(auth) : response({detail: 'Incorrect email or password'}, 401);
        }
        if (url === '/api/auth/refresh') {
            renewals++;
            return response(auth);
        }
        if (options.headers?.Authorization === 'Bearer expired') return response({}, 401);
        if (url === '/api/auth/me') return response(user);
        if (url === '/api/auth/profile') {
            if (options.method === 'PUT') {
                edits = JSON.parse(options.body);
                profile = {...profile, ...edits};
            }
            return response({...profile});
        }
        if (url === '/api/beta/me') return response(null);
        if (url.includes('/applications/by-stage')) return response({analytics: {}, stages: {}});
        if (url.includes('/users/market-fit')) return response({match_distribution: {}});
        return response({});
    };
    const home = setup('main.js', api, 'bootstrapAuth, requestJson');
    const {get, storage, window} = home;
    get('signupName').value = user.full_name;
    get('signupEmail').value = user.email;
    get('signupPassword').value = 'example-password';
    get('signupLocation').value = ' Nakuru ';
    get('signupSkills').value = 'Excel, SQL';
    await Promise.all([get('signupForm').submit(event), get('signupForm').submit(event)]);
    check(registrations === 1 && registration.skills.SQL === 0.7, 'one registration with skills');
    check(registration.preferred_locations[0] === 'Nakuru' && !edits, 'location saved during registration');
    check(window.location.href === 'dashboard.html', 'signup redirect');
    await get('logoutBtn').click();
    check(!storage.getItem('nextstep_auth'), 'logout clears stored session');
    get('signinEmail').value = user.email;
    get('signinPassword').value = 'incorrect';
    await get('signinForm').submit(event);
    check(get('signinError').textContent === 'Incorrect email or password' && !renewals, 'failed login');
    get('signinPassword').value = 'example-password';
    await get('signinForm').submit(event);
    check(JSON.parse(storage.getItem('nextstep_auth')).access_token === 'fresh', 'login persists');
    const expired = JSON.stringify({...auth, access_token: 'expired'});
    storage.setItem('nextstep_auth', expired);
    await home.page.bootstrapAuth();
    check(renewals === 1 && JSON.parse(storage.getItem('nextstep_auth')).access_token === 'fresh',
        'bootstrap preserves renewed token');
    const dashboard = setup('dashboard-ui.js', api, 'boot');
    dashboard.storage.setItem('nextstep_auth', expired);
    dashboard.get('dashboardApp').hidden = true;
    await dashboard.page.boot();
    check(renewals === 2 && !dashboard.get('dashboardApp').hidden, 'dashboard renews');
    const field = dashboard.get;
    check(field('profileCompletionPctPlan').textContent === '80% complete', 'server completeness');
    field('profileFullName').value = 'Updated Name';
    field('profileCareerGoals').value = '';
    await field('profileEditForm').submit(event);
    check(edits.full_name === 'Updated Name' && edits.career_goals === '', 'name and clear changes');
    check(!('skills' in edits || 'preferred_locations' in edits), 'unrelated fields untouched');
    field('profileSkillsInput').value = 'Excel, SQL';
    field('profileLocations').value = 'Nairobi, Nakuru';
    await field('profileEditForm').submit(event);
    check(edits.skills.Excel === 0.95 && edits.skills.SQL === 0.7, 'skill ratings');
    check(edits.preferred_locations.join() === 'Nairobi,Nakuru', 'all preferred locations saved');
    field('profileCertifications').value = 'Google Data Analytics, CPA Part 1';
    field('profileSalaryMin').value = '90000';
    field('profileSalaryMax').value = '120000';
    field('profilePhone').value = '0712 345 678';
    await field('profileEditForm').submit(event);
    check(edits.certifications.join() === 'Google Data Analytics,CPA Part 1', 'certifications saved as a list');
    check(edits.salary_expectations.min === '90000' && edits.salary_expectations.max === '120000', 'salary saved');
    check(edits.phone === '0712 345 678', 'phone sent for server normalisation');
}

async function alertPreview() {
    let previewBody;
    let mode = 'results';
    const api = async (url, options = {}) => {
        if (url === '/api/users/job-alerts/preview') {
            previewBody = JSON.parse(options.body);
            if (mode === 'empty') {
                return response({
                    count: 0, results: [], reason: 'outside_window',
                    message: '1 matching job found, but none were first seen in the last 24 hours. Choose a wider frequency.',
                });
            }
            return response({
                count: 1,
                message: '1 matching job first seen in the last 24 hours.',
                results: [{
                    id: 31,
                    title: '<img src=x onerror=alert(1)> Analyst',
                    organization: 'Acme & Partners',
                    location: 'Nairobi',
                    apply_url: '/r/apply/31',
                    why_match: 'Lists <b>Excel</b>',
                }],
            });
        }
        return response({});
    };
    const home = setup('main.js', api, 'bootstrapAuth');
    const {get, storage} = home;
    storage.setItem('nextstep_auth', JSON.stringify({access_token: 'preview-token'}));
    get('jobAlertQuery').value = 'data analyst';
    get('jobAlertFrequency').value = 'daily';
    get('locationFilter').value = 'Nairobi';
    await get('jobAlertPreviewBtn').click();
    check(previewBody.query === 'data analyst' && previewBody.frequency === 'daily'
        && previewBody.filters.location === 'Nairobi', 'preview sends current criteria');
    check(!('name' in previewBody), 'preview does not require alert name');
    const preview = get('jobAlertPreview');
    check(preview.hidden === false, 'preview shown');
    check(preview.children[0].textContent.includes('1 matching job'), 'preview count summary');
    const cardHtml = preview.children[1].children[0].html;
    check(cardHtml.includes('&lt;img src=x onerror=alert(1)&gt;'), 'preview title escaped');
    check(cardHtml.includes('https://example.org/r/apply/31'), 'preview link resolved');
    check(cardHtml.includes('Lists &lt;b&gt;Excel&lt;/b&gt;'), 'preview reason escaped');
    mode = 'empty';
    await get('jobAlertPreviewBtn').click();
    check(preview.children.length === 1, 'empty preview has no cards');
    check(preview.children[0].textContent.includes('wider frequency'), 'empty preview explains why');
}

function fitScores() {
    const dashboard = read('../dashboard.html');
    check(dashboard.includes('Weighted fit') && dashboard.includes('65% fit or higher')
        && dashboard.includes('35% to under 65% fit') && dashboard.includes('Under 35% fit'),
        'dashboard describes the weighted fit bands');
    const scan = read('../skills-gap-scan.html');
    check(scan.includes('Skill coverage'), 'scan measures role skill coverage');
    for (const page of [dashboard, scan]) {
        check(page.includes('does not predict your chance of being hired'), 'scores explain limits');
    }

    const {get, page} = setup('skills-gap-scan.js', null, 'renderCoverage');
    const value = get('scanMatchPercentage');
    const note = get('scanCoverageNote');
    const noOverlap = {matching_skills: [], missing_skills: ['SQL'], match_percentage: 0};
    page.renderCoverage({...noOverlap, missing_skills: []});
    check(value.textContent === '—' && note.textContent.includes('role data'), 'no baseline');
    page.renderCoverage({...noOverlap, has_profile_skills: false});
    check(value.textContent === '—' && note.textContent.includes('Add skills'), 'empty profile');
    page.renderCoverage(noOverlap);
    check(value.textContent === '0%' && note.textContent.includes('0 of 1'), 'real zero');
    page.renderCoverage({...noOverlap, match_percentage: null});
    check(value.textContent === '—', 'missing percentage');
    const {recommendationFit} = setup('dashboard-ui.js', null, 'recommendationFit').page;
    check(recommendationFit(null) === 'Fit unavailable', 'missing recommendation score');
    check(recommendationFit(0.65) === '65% recency-adjusted fit', 'recommendation label');
}

search().then(fitScores).then(accounts).then(alertPreview).catch(error => { console.error(error); process.exitCode = 1; });
