(() => {
    'use strict';

    const byId = id => document.getElementById(id);
    const session = window.NEXTSTEP_SESSION.createSession({ apiBase: '/api' });
    const count = n => n.toLocaleString('en-KE');
    const date = iso => new Date(iso).toLocaleString('en-KE', {
        dateStyle: 'medium', timeStyle: 'short', timeZone: 'Africa/Nairobi',
    });
    const roles = {
        admin: 'Administrator', manager: 'Manager', analyst: 'Data analyst',
        data_quality: 'Data quality officer', finance: 'Finance officer', viewer: 'Viewer',
    };
    let generation = 0;

    function element(tag, text, className) {
        const node = document.createElement(tag);
        if (text !== undefined) node.textContent = text;
        if (className) node.className = className;
        return node;
    }

    async function request(path) {
        const auth = session.getAuth();
        const headers = auth?.access_token ? { Authorization: 'Bearer ' + auth.access_token } : {};
        return session.requestJson('/api/management/' + path, { headers, cache: 'no-store' });
    }

    const catalogue = window.createCatalogue({ byId, element, count, request, refresh });
    const directory = window.createCompanyDirectory({ byId, element, count, request, refresh, catalogue });
    const postings = window.createVacancyInventory(catalogue);
    const occupations = window.createRoleDirectory(catalogue);
    const requirements = window.createRequirementDirectory(catalogue);
    const market = window.createMarketReport({ ...catalogue, byId, request, refresh });
    const directories = { companies: directory, vacancies: postings, roles: occupations, requirements, market };
    let canInspect = false;
    let canBrowse = false;

    function activeSection() {
        const id = location.hash || '#overview';
        let selected = id;
        let browsing = false;
        for (const [key, view] of Object.entries(directories)) {
            if (view.route(key === 'companies' ? canBrowse : canInspect)) {
                selected = '#' + key;
                browsing = true;
            }
        }
        byId('overview').hidden = byId('definitions').hidden = browsing;
        byId('audit').hidden = browsing || byId('auditLink').hidden;
        document.querySelectorAll('nav a').forEach(link => {
            if (link.hash === selected || (link.hash === '#definitions' && id.startsWith('#metric-'))) {
                link.setAttribute('aria-current', 'location');
            } else {
                link.removeAttribute('aria-current');
            }
        });
    }

    function reset() {
        canBrowse = false;
        canInspect = false;
        for (const view of Object.values(directories)) view.route(false);
        byId('workspace').hidden = byId('admin').hidden = byId('recovery').hidden = true;
        for (const id of ['inventory', 'duplicates', 'dictionary', 'coverage', 'role',
            'freshness', 'reconciliation', 'basis']) byId(id).replaceChildren();
    }

    function render(data) {
        const { metrics, coverage } = data;
        canBrowse = Boolean(data.can_view_companies);
        canInspect = Boolean(data.can_view_catalogue);
        byId('marketLink').hidden = byId('requirementsLink').hidden = !canInspect;
        byId('rolesLink').hidden = byId('vacanciesLink').hidden = !canInspect;
        byId('companiesLink').hidden = !canBrowse;
        byId('admin').hidden = data.role !== 'admin';
        byId('role').textContent = roles[data.role] + ' · Read only';
        byId('freshness').textContent = 'Updated ' + date(data.generated_at) + ' EAT · ' +
            (data.last_seen ? 'Latest listing observation ' + date(data.last_seen) + ' EAT' : 'No listings observed');
        for (const [key, item] of Object.entries({ ...metrics, ...coverage })) {
            const definition = element('details');
            definition.id = 'metric-' + key;
            definition.append(element('summary', item.label), element('p', item.definition));
            byId('dictionary').append(definition);
            if (item.count === undefined) continue;
            const card = element('article', undefined, 'metric');
            const label = element('a', item.label);
            label.href = '#' + definition.id;
            label.addEventListener('click', () => { definition.open = true; });
            card.append(label, element('strong', count(item.count)));
            const group = { companies: 'all', hiring: 'hiring', employers: 'registered' }[key];
            const state = ['active', 'inactive', 'indexed', 'merged', 'pending'].includes(key);
            if ((canBrowse && group) || (canInspect && (state || key === 'roles'))) {
                const browse = element('a', 'Browse →', 'browse');
                browse.href = group ? '#companies?group=' + group :
                    key === 'roles' ? '#roles' : '#vacancies?state=' + key;
                browse.setAttribute('aria-label', 'Browse ' + item.label.toLowerCase());
                card.append(browse);
            }
            const audit = ['indexed', 'merged', 'pending'].includes(key);
            byId(audit ? 'duplicates' : 'inventory').append(card);
        }
        byId('auditLink').hidden = byId('audit').hidden = !coverage;
        if (coverage) {
            const active = metrics.active.count;
            byId('reconciliation').textContent = 'Postings indexed: ' + count(metrics.indexed.count) +
                ' · Confirmed merges: ' + count(metrics.merged.count) +
                ' · Remaining vacancies: ' + count(active + metrics.inactive.count) +
                '. Possible duplicates are counted until reviewed.';
            if (data.unlinked) {
                byId('reconciliation').textContent += ' Vacancies without a company record: ' +
                    count(data.unlinked.total) + ' (' + count(data.unlinked.active) +
                    ' active). ';
                if (canInspect) byId('reconciliation').append(catalogue.link('Inspect unlinked vacancies', '#vacancies?missing=unlinked'));
            }
            byId('basis').textContent = active ? 'Based on ' + count(active) + ' active vacancies.' :
                'There are no active vacancies to measure yet.';
            for (const [key, field] of Object.entries(coverage)) {
                const row = element('div', undefined, 'coverage-row');
                const bar = element('progress');
                bar.max = 100;
                bar.value = field.percent ?? 0;
                bar.setAttribute('aria-label', field.label);
                if (field.percent === null) bar.hidden = true;
                row.append(element('b', field.label), bar,
                    element('strong', field.percent === null ? '—' : count(field.percent) + '%'),
                    canInspect ? catalogue.link(count(field.missing) + ' missing', '#vacancies?state=active&missing=' + key) :
                        element('span', count(field.missing) + ' missing'));
                byId('coverage').append(row);
            }
        }
        byId('workspace').hidden = false;
        activeSection();
    }

    async function refresh() {
        const ticket = ++generation;
        reset();
        const auth = session.getAuth();
        byId('logout').hidden = !auth?.access_token;
        byId('notice').hidden = false;
        byId('notice').textContent = 'Checking your access…';
        try {
            const data = await request('overview');
            if (ticket !== generation) return;
            render(data);
            byId('notice').hidden = true;
            byId('logout').hidden = false;
        } catch (error) {
            if (ticket !== generation) return;
            reset();
            byId('notice').textContent = error.status === 401 ? 'Sign in to view management data.' :
                error.status === 403 ? 'This account does not have management access.' :
                'The catalogue could not be loaded. Please try again.';
            byId('recovery').hidden = false;
        }
    }

    byId('refresh').addEventListener('click', refresh);
    byId('retry').addEventListener('click', refresh);
    byId('logout').addEventListener('click', async () => {
        ++generation;
        reset();
        const result = await session.signOut();
        if (result.ok) location.replace('index.html');
        else {
            byId('notice').hidden = false;
            byId('notice').textContent = result.message;
            byId('recovery').hidden = false;
        }
    });
    window.addEventListener('hashchange', activeSection);
    window.addEventListener('storage', event => {
        if (event.key === null || event.key === 'nextstep_auth') refresh();
    });
    window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
    window.addEventListener('pagehide', () => { ++generation; reset(); });
    refresh();
})();
