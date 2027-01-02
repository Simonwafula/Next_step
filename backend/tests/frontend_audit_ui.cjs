// Node checks for the public job detail page and Google auth callback routing.
// Run with: node backend/tests/frontend_audit_ui.cjs
const fs = require('node:fs');
const path = require('node:path');

const FRONTEND = path.join(__dirname, '../../frontend');
const read = (file) => fs.readFileSync(path.join(FRONTEND, file), 'utf8');

function check(condition, message) {
    if (!condition) throw new Error(message);
}

function makeElement(id) {
    return {
        id,
        hidden: false,
        textContent: '',
        innerHTML: '',
        className: '',
        href: '',
        target: '',
        rel: '',
        disabled: false,
        dataset: {},
        children: [],
        classList: {
            add() {},
            remove() {},
            toggle() { return false; },
            contains() { return false; },
        },
        appendChild(child) {
            child.parentNode = this;
            this.children.push(child);
            return child;
        },
        addEventListener(type, fn) {
            this.listeners = this.listeners || {};
            this.listeners[type] = fn;
        },
        setAttribute(key, value) {
            this[key] = value;
        },
        contains(node) {
            return node === this || this.children.includes(node);
        },
    };
}

function flush() {
    return new Promise((resolve) => setImmediate(resolve));
}

async function jobDetailScenario(jobPayload, options = {}) {
    const nodes = {};
    const get = (id) => nodes[id] || (nodes[id] = makeElement(id));
    const metas = {};
    const metaWrites = [];
    const authButtons = [
        Object.assign(makeElement('signinBtn'), { dataset: { authOpen: 'signin' } }),
        Object.assign(makeElement('signupBtn'), { dataset: { authOpen: 'signup' } }),
    ];
    const canonical = { href: '' };
    const ld = get('nextstep-job-ld');
    const storageItems = {};
    const storage = {
        getItem(key) { return key in storageItems ? storageItems[key] : null; },
        setItem(key, value) { storageItems[key] = String(value); },
        removeItem(key) { delete storageItems[key]; },
    };
    if (options.auth) storage.setItem('nextstep_auth', JSON.stringify(options.auth));
    const calls = [];
    const fetch = async (url, opts = {}) => {
        calls.push({ url, method: opts.method || 'GET', headers: opts.headers || {} });
        if (url === '/api/jobs/42') return { ok: true, status: 200, json: async () => jobPayload };
        if (url === '/api/auth/me') {
            return { ok: true, status: 200, json: async () => options.me || { id: 9, email: 'user@example.org' } };
        }
        if (url === '/api/auth/logout') return { ok: true, status: 200, json: async () => ({}) };
        return { ok: false, status: 404, json: async () => ({ detail: 'not found' }) };
    };
    const document = {
        body: { dataset: { apiBase: '/api' } },
        head: { appendChild(el) { metaWrites.push(el); } },
        getElementById: get,
        createElement: (tag) => makeElement(tag),
        querySelector(selector) {
            if (selector === 'link[rel="canonical"]') return canonical;
            const match = /^meta\[name="([^"]+)"\]$/.exec(selector);
            if (match) return metas[match[1]] || null;
            return null;
        },
        querySelectorAll(selector) {
            return selector === '[data-auth-open]' ? authButtons : [];
        },
        addEventListener() {},
    };
    for (const [name] of Object.entries({ description: true, 'og:title': true })) {
        metas[name] = { name, content: '' };
    }
    const window = {
        location: { origin: 'https://nextstep.test', pathname: '/job-detail.html', search: '?id=42', href: '' },
        localStorage: storage,
        sessionStorage: storage,
        fetch,
    };
    const console = { error: (...args) => { throw new Error(args.map(String).join(' ')); }, log() {}, warn() {} };
    const run = new Function(
        'window', 'document', 'localStorage', 'sessionStorage', 'fetch', 'URLSearchParams', 'Intl', 'console',
        [
            read('js/sanitize.js'),
            read('js/session.js'),
            read('js/job-detail.js'),
        ].join('\n'),
    );
    run(window, document, storage, storage, fetch, URLSearchParams, Intl, console);
    await flush();
    await flush();
    return { get, nodes, window, storage, storageItems, calls, authButtons, ld, canonical, metas, metaWrites };
}

async function authCallbackScenario({ search, user, storedNext, providerError }) {
    const nodes = {
        status: makeElement('status'),
        returnLink: makeElement('returnLink'),
    };
    const storageItems = {};
    const storage = {
        getItem(key) { return key in storageItems ? storageItems[key] : null; },
        setItem(key, value) { storageItems[key] = String(value); },
        removeItem(key) { delete storageItems[key]; },
    };
    const sessionStorage = {
        items: {},
        getItem(key) { return key in this.items ? this.items[key] : null; },
        setItem(key, value) { this.items[key] = String(value); },
        removeItem(key) { delete this.items[key]; },
    };
    if (storedNext) sessionStorage.setItem('nextstep_auth_next', storedNext);
    const calls = [];
    const fetch = async (url, opts = {}) => {
        calls.push({ url, method: opts.method || 'GET', body: opts.body || null });
        if (url.startsWith('/api/auth/google/callback')) {
            return {
                ok: true,
                status: 200,
                json: async () => ({
                    access_token: 'token-1',
                    refresh_token: 'refresh-1',
                    new_account: false,
                    user: user || { id: 3, email: 'person@example.org' },
                }),
            };
        }
        return { ok: true, status: 200, json: async () => ({}) };
    };
    const document = {
        body: { dataset: { apiBase: '/api' } },
        getElementById: (id) => nodes[id] || (nodes[id] = makeElement(id)),
    };
    const window = {
        location: {
            origin: 'https://nextstep.test',
            href: `https://nextstep.test/auth-callback.html${search || ''}`,
            search: search || '',
        },
        localStorage: storage,
        sessionStorage,
        fetch,
    };
    const run = new Function(
        'window', 'document', 'localStorage', 'sessionStorage', 'fetch', 'URLSearchParams',
        'setTimeout', 'console',
        [
            read('js/sanitize.js'),
            read('js/auth-callback.js'),
        ].join('\n'),
    );
    run(
        window,
        document,
        storage,
        sessionStorage,
        fetch,
        URLSearchParams,
        (fn) => fn(),
        { error: (...args) => { throw new Error(args.map(String).join(' ')); }, log() {} },
    );
    await flush();
    await flush();
    return { window, storageItems, sessionStorage, nodes, calls };
}

async function main() {
    // Public job detail: publisher date, escaped sector, apply redirect label, metadata.
    const applyJob = {
        id: 42,
        title: 'Data & Analytics Lead',
        source: 'fixture',
        url: 'https://example.org/job/42',
        source_url: 'https://example.org/job/42',
        application_url: 'https://example.org/apply/42',
        apply_url: '/r/apply/42',
        action: 'apply',
        posted_at: '2026-01-15',
        first_seen: '2026-02-01T10:00:00',
        organization: { name: 'R&D <Lab>', sector: 'Research & Development' },
        location: { city: 'Nairobi', region: 'Nairobi', country: 'Kenya' },
        description: 'Paragraph <script>alert(1)</script>\n\nSecond paragraph',
        requirements: 'Excel\nSQL',
        skills: [{ name: 'Excel & SQL', confidence: 0.9 }],
        salary_min: 100000,
        salary_max: 200000,
        currency: 'KES',
        seniority: 'mid',
        tenure: 'full-time',
    };
    const applied = await jobDetailScenario(applyJob);
    check(applied.get('jobHeadline').textContent === applyJob.title, 'headline rendered');
    check(
        applied.get('jobOrgName').textContent === 'R&D <Lab>',
        'organization name is rendered as text',
    );
    check(
        applied.get('jobOrgSector').textContent === ' · Research & Development',
        'sector is not double-escaped',
    );
    check(
        applied.get('jobDescription').innerHTML.includes('&lt;script&gt;'),
        'job description escapes markup',
    );
    check(
        applied.get('jobDescription').innerHTML.includes('<p>Second paragraph</p>'),
        'job description splits paragraphs',
    );
    check(
        !applied.get('jobDescription').innerHTML.includes('<script>alert(1)</script>'),
        'raw script tag never reaches innerHTML',
    );
    check(
        applied.get('jobSource').textContent.startsWith('Source: fixture · Posted '),
        'publisher date is labelled Posted',
    );
    check(
        !applied.get('jobSource').textContent.includes('First seen by NextStep'),
        'publisher date does not fall back to discovery date',
    );
    const actions = applied.get('jobActions');
    check(!actions.hidden && actions.children.length === 1, 'one primary action rendered');
    check(actions.children[0].textContent === 'Apply', 'application destination says Apply');
    check(
        actions.children[0].href === 'https://nextstep.test/r/apply/42',
        'apply action points at the NextStep redirect',
    );
    check(actions.children[0].target === '_blank' && actions.children[0].rel.includes('noopener'), 'apply opens safely');
    const ld = JSON.parse(applied.ld.textContent);
    check(ld.datePosted === '2026-01-15', 'JSON-LD uses publisher datePosted');
    check(ld.hiringOrganization.name === 'R&D <Lab>', 'JSON-LD keeps publisher title text');
    check(applied.canonical.href === 'https://nextstep.co.ke/job-detail.html?id=42', 'canonical updated');
    check(applied.metas.description.content.includes('Paragraph'), 'meta description updated');
    // Sign in/Create account links return to this job and open the right auth tab.
    applied.authButtons[1].listeners.click();
    check(
        applied.window.location.href === 'index.html?next=%2Fjob-detail.html%3Fid%3D42&auth=signup',
        'signup link returns to job detail with signup view',
    );

    const structured = await jobDetailScenario({
        ...applyJob,
        sections: {
            duties: ['Prepare <reports>', 'Review orders'],
            required: ['Two years in administration'],
            skills: ['Reception'],
            preferred: ['Training & certification'],
        },
        experience_years: 2,
        closing_date: '2026-03-03',
        safety_notice: 'Never pay a fee.',
    });
    check(structured.get('jobDescription').innerHTML.includes('<li>Prepare &lt;reports&gt;</li>'), 'escaped duty list');
    check(!structured.get('jobDescription').innerHTML.includes('Two years'), 'criteria excluded from duties');
    const criteria = structured.get('jobRequirements').innerHTML;
    check(criteria.includes('<li>Two years in administration</li>'), 'required criteria list');
    check(criteria.includes('<h3>Preferred</h3><ul><li>Training &amp; certification</li>'), 'separate preferences');
    check(structured.get('jobMeta').innerHTML.includes('2 years of experience'), 'experience visible');
    check(structured.get('jobSafetyNotice').textContent === 'Never pay a fee.', 'safety notice retained');
    check(JSON.parse(structured.ld.textContent).validThrough === '2026-03-03', 'closing date included');

    // Listing fallback: discovery date label and View listing action.
    const listing = await jobDetailScenario({
        ...applyJob,
        application_url: null,
        apply_url: '/r/apply/42',
        action: 'listing',
        posted_at: null,
    });
    check(
        listing.get('jobSource').textContent.startsWith('Source: fixture · First seen by NextStep '),
        'missing publisher date is labelled First seen by NextStep',
    );
    const listingAction = listing.get('jobActions').children[0];
    check(listingAction.textContent === 'View listing', 'listing fallback says View listing');
    check(listingAction.href === 'https://nextstep.test/r/apply/42', 'listing uses the redirect link');

    const archived = await jobDetailScenario({ ...applyJob, publisher_expired: true });
    check(archived.get('jobActions').children.length === 0, 'expired adverts have no apply link');
    check(archived.get('jobActions').textContent.includes('expired'), 'closed vacancies stay readable');

    const directory = await jobDetailScenario({ ...applyJob, listing_redirected: true });
    const directoryActions = directory.get('jobActions');
    check(!directoryActions.hidden && !directoryActions.children.length, 'no link to a directory');
    check(directoryActions.textContent.includes('directory') && !directoryActions.textContent.includes('expired'), 'directory notice differs from expiry');

    // No usable destination: no action at all.
    const noDestination = await jobDetailScenario({
        ...applyJob,
        url: null,
        source_url: null,
        application_url: null,
        apply_url: null,
        action: null,
    });
    check(noDestination.get('jobActions').hidden, 'no destination hides the action row');
    check(noDestination.get('jobActions').children.length === 0, 'no destination renders no link');

    // Signed-in header state and logout.
    const signedIn = await jobDetailScenario(applyJob, {
        auth: { access_token: 'a1', refresh_token: 'r1', user: { id: 9 } },
        me: { id: 9, email: 'admin@example.org', full_name: 'Admin User', is_admin: true, can_view_management: true },
    });
    check(signedIn.get('authActions').hidden === true, 'auth buttons hidden when signed in');
    check(signedIn.get('userActions').hidden === false, 'user menu visible when signed in');
    check(signedIn.get('userGreeting').textContent === 'Admin User', 'user greeting populated');
    check(signedIn.get('adminMenuLink').hidden === false, 'admin link visible for admin');
    check(signedIn.get('managementMenuLink').hidden === false, 'management link visible');
    check(signedIn.get('dashboardNav').hidden === false, 'dashboard nav visible');
    await signedIn.get('logoutBtn').listeners.click();
    check(
        signedIn.storageItems.nextstep_auth === undefined,
        'logout clears stored session after server call',
    );
    check(
        signedIn.calls.some((call) => call.url === '/api/auth/logout' && call.method === 'POST'),
        'logout calls backend',
    );

    // Auth callback honors same-site next, keeps admin routing, and rejects external targets.
    const nextTrip = await authCallbackScenario({
        search: '?code=abc&state=xyz',
        storedNext: '/job-detail.html?id=42',
        user: { id: 4, is_admin: false, can_view_management: false },
    });
    check(nextTrip.window.location.href === '/job-detail.html?id=42', 'callback follows stored local next');
    check(nextTrip.sessionStorage.getItem('nextstep_auth_next') === null, 'used next destination cleared');
    check(nextTrip.storageItems.nextstep_auth.includes('token-1'), 'callback stores session');
    check(
        nextTrip.calls.some((call) => call.url === '/api/auth/google/callback?code=abc&state=xyz'),
        'callback forwards code and state',
    );

    const adminTrip = await authCallbackScenario({
        search: '?code=abc&state=xyz',
        storedNext: '/job-detail.html?id=42',
        user: { id: 5, is_admin: true, can_view_management: true },
    });
    check(adminTrip.window.location.href === '/admin.html', 'admin callback goes to admin console');

    const managementTrip = await authCallbackScenario({
        search: '?code=abc&state=xyz',
        user: { id: 6, is_admin: false, can_view_management: true },
    });
    check(managementTrip.window.location.href === '/management.html', 'management user goes to management');

    const externalTrip = await authCallbackScenario({
        search: '?code=abc&state=xyz&next=https://evil.example/steal',
        user: { id: 7, is_admin: false, can_view_management: false },
    });
    check(externalTrip.window.location.href === '/dashboard.html', 'external next is rejected');

    const scriptTrip = await authCallbackScenario({
        search: '?code=abc&state=xyz',
        storedNext: 'javascript:alert(1)',
        user: { id: 8, is_admin: false, can_view_management: false },
    });
    check(scriptTrip.window.location.href === '/dashboard.html', 'javascript next is rejected');

    const cancelledTrip = await authCallbackScenario({
        search: '?error=access_denied',
        user: { id: 9 },
    });
    check(
        cancelledTrip.window.location.href.includes('/auth-callback.html?error=access_denied'),
        'provider error does not redirect',
    );
    check(cancelledTrip.nodes.status.textContent.includes('cancelled'), 'provider error shown');

    console.log('frontend audit UI checks passed');
}

main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
