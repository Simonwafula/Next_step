'use strict';

window.createMarketReport = ({ byId, element, count, link, historyChart, request, refresh }) => {
    const form = byId('marketFilters');
    const output = byId('marketData');
    const month = value => new Date(value.slice(0, 7) + '-01T00:00:00Z').toLocaleDateString('en-KE',
        { month: 'short', year: 'numeric', timeZone: 'UTC' });
    const range = period => month(period.since) === month(period.until) ? month(period.since) :
        month(period.since) + ' – ' + month(period.until);
    const signed = n => (n > 0 ? '+' : '') + count(n);
    const share = (n, total) => total ? count(Math.round(1000 * n / total) / 10) + '%' : '—';
    let version = 0;
    let enabled = false;

    function draw({ recent, prior, history, rankings, through }, params) {
        form.elements.namedItem('through').value = through;
        const filters = new URLSearchParams();
        for (const key of ['location', 'sector', 'source']) {
            if (params.has(key)) filters.set(key, params.get(key));
        }
        function inventory(period, extra = {}) {
            const query = new URLSearchParams({ ...Object.fromEntries(filters), state: 'retained',
                since: period.since, until: period.until, ...extra });
            return '#vacancies?' + query;
        }
        const summary = element('div', undefined, 'metrics');
        for (const [key, label] of Object.entries({ postings: 'New adverts', companies: 'Named companies',
            roles: 'Standardized roles', salary: 'Advertised pay', entry: 'Entry level', titled: 'Role coverage' })) {
            const ratio = ['salary', 'entry', 'titled'].includes(key);
            const value = period => ratio ? share(period[key], period.postings) : count(period[key]);
            const card = element('article', undefined, 'metric');
            const delta = recent[key] - prior[key];
            const description = ratio ? count(recent[key]) + ' of ' + count(recent.postings) :
                signed(delta) + (prior[key] ? ' (' + signed(Math.round(1000 * delta / prior[key]) / 10) + '%)' : '');
            card.append(element('b', label), element('strong', value(recent)), element('span', description),
                element('p', 'Previous ' + value(prior), 'hint'));
            summary.append(card);
        }
        const actions = element('div', undefined, 'tools');
        actions.append(link('View recent adverts', inventory(recent)), link('View previous adverts', inventory(prior)));
        output.replaceChildren(element('h2', range(recent)), element('p', 'Compared with ' + range(prior)), summary, actions);
        if (!recent.postings || !prior.postings) {
            output.append(element('p', 'At least one period has no matching adverts. Check the filters and source coverage before interpreting the change.'));
        }
        output.append(element('p', count(recent.named) + ' recent adverts name a company. Entry level includes junior roles. Shares use all recent adverts.', 'hint'),
            element('h2', 'Monthly observations'), historyChart(history), element('h2', 'Demand by category'));
        const sorting = { volume: 'highest recent counts', rising: 'largest increases', falling: 'largest decreases' };
        output.append(element('p', 'Up to five labels with the ' + sorting[params.get('sort') || 'volume'] +
            '. Each advert counts once per label and may list several skills.'));
        const grid = element('div', undefined, 'breakdown market-grid');
        const headings = { title: 'Roles', skill: 'Skills', education: 'Qualifications', sector: 'Sectors',
            location: 'Locations', source: 'Sources' };
        for (const [key, rows] of Object.entries(rankings)) {
            const block = element('article');
            block.append(element('h3', headings[key]));
            if (!rows.length) {
                block.append(element('p', 'No matching entries'));
                grid.append(block);
                continue;
            }
            const table = element('table');
            table.setAttribute('aria-label', headings[key]);
            const head = table.createTHead().insertRow();
            for (const name of ['Name', 'Previous', 'Recent', 'Change']) head.append(element('th', name));
            const body = table.createTBody();
            for (const row of rows) {
                const tr = body.insertRow();
                tr.append(element('th', row.label));
                for (const [period, n] of [[prior, row.prior], [recent, row.recent]]) {
                    const cell = tr.insertCell();
                    if (n && ['title', 'skill', 'education'].includes(key)) {
                        const anchor = link(count(n), inventory(period, { [key]: row.label }));
                        anchor.setAttribute('aria-label', row.label + ' · ' + range(period) + ' · ' + count(n) + ' adverts');
                        cell.append(anchor);
                    } else cell.textContent = count(n);
                }
                tr.insertCell().textContent = signed(row.recent - row.prior);
            }
            block.append(table);
            grid.append(block);
        }
        output.append(grid);
    }

    async function load(ticket, params) {
        output.textContent = 'Comparing periods…';
        try {
            const result = await request('market?' + params);
            if (ticket === version) draw(result, params);
        } catch (error) {
            if (ticket !== version) return;
            if ([401, 403].includes(error.status)) return refresh();
            output.textContent = error.status === 422 ? 'Choose a completed month in YYYY-MM format and check the filters.' :
                'Could not load this report. Select Compare periods to retry.';
        }
    }

    function route(allowed) {
        enabled = allowed;
        const ticket = ++version;
        output.replaceChildren();
        form.reset();
        const [path, search] = location.hash.split('?');
        const show = allowed && path === '#market';
        byId('market').hidden = !show;
        if (!show) return false;
        const params = new URLSearchParams(search);
        const query = new URLSearchParams();
        for (const field of form.elements) {
            if (!field.name || !params.has(field.name)) continue;
            field.value = params.get(field.name);
            query.set(field.name, params.get(field.name));
        }
        load(ticket, query);
        byId('market').focus({ preventScroll: true });
        window.scrollTo(0, 0);
        return true;
    }

    function go(hash) {
        if (location.hash === hash) route(enabled);
        else location.hash = hash;
    }
    form.addEventListener('submit', event => {
        event.preventDefault();
        const query = new URLSearchParams();
        for (const [key, value] of new FormData(form)) if (value.trim()) query.set(key, value.trim());
        go('#market?' + query);
    });
    byId('resetMarket').addEventListener('click', () => go('#market'));
    return { route };
};
