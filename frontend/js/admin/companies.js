// Use hash navigation so back/forward retains the search and page.
window.createCompanyDirectory = ({ byId, element, count, request, refresh }) => {
    'use strict';
    const form = byId('companyFilters');
    const list = byId('companyList');
    const details = byId('companyDetails');
    const vacancies = byId('vacancyList');
    const state = byId('vacancyState');
    const day = iso => iso ? new Date(iso).toLocaleDateString('en-KE', {
        day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Africa/Nairobi',
    }) : 'No observations';
    let version = 0;
    let vacancyVersion = 0;
    let companyId;

    function button(label, click) {
        const control = element('button', label);
        control.type = 'button';
        control.addEventListener('click', click);
        return control;
    }

    function failure(node, error, retry) {
        if ([401, 403].includes(error.status)) {
            refresh();
            return;
        }
        node.replaceChildren(element('p', error.status === 404
            ? 'Company not found.' : 'Could not load these records.'), button('Retry', retry));
    }

    function pager(data, jump) {
        const { offset, total, limit, items } = data;
        const bar = element('div', undefined, 'pager');
        const range = items.length ? count(offset + 1) + '–' + count(offset + items.length) +
            ' of ' + count(total) : 'No results on this page';
        bar.append(element('span', range));
        if (offset) bar.append(button('Previous', () => jump(Math.max(0, offset - limit))));
        if (offset + limit < total) bar.append(button('Next', () => jump(offset + limit)));
        return bar;
    }

    function go(hash) {
        if (location.hash === hash) route(true);
        else location.hash = hash;
    }

    function search(offset) {
        const params = new URLSearchParams();
        for (const [key, value] of new FormData(form)) {
            if (value.trim()) params.set(key, value.trim());
        }
        if (offset) params.set('offset', offset);
        go('#companies?' + params);
    }

    form.addEventListener('submit', event => {
        event.preventDefault();
        search(0);
    });
    byId('clearCompanies').addEventListener('click', () => go('#companies'));
    state.addEventListener('change', () => loadVacancies(0));

    function cell(label, text) {
        const box = element('div', undefined, 'company-cell');
        box.append(element('span', label), element('strong', text));
        return box;
    }

    async function loadList(ticket, filters) {
        form.reset();
        const query = new URLSearchParams();
        for (const control of form.elements) {
            if (!control.name || !filters.has(control.name)) continue;
            control.value = filters.get(control.name);
            if (control.value) query.set(control.name, control.value);
        }
        if (/^\d{1,9}$/.test(filters.get('offset'))) query.set('offset', filters.get('offset'));
        query.set('limit', 15);
        list.textContent = 'Loading companies…';
        try {
            const data = await request('companies?' + query);
            if (ticket !== version) return;
            const jump = offset => {
                query.set('offset', offset);
                go('#companies?' + query);
            };
            list.replaceChildren(pager(data, jump));
            if (!data.items.length) {
                list.append(element('p', 'No companies found. Try clearing the filters.'));
                return;
            }
            for (const item of data.items) {
                const row = element('article', undefined, 'company-row');
                const name = element('div');
                const link = element('a', item.name || 'Unnamed organization');
                link.href = '#company/' + item.id + '?' + query;
                name.append(link, element('p', [item.sector || 'Sector unavailable',
                    item.registered ? 'Registered employer' : 'No account',
                    item.verified ? 'Verified' : 'Unverified'].join(' · ')));
                row.append(name, cell('Active', count(item.active)), cell('All time', count(item.total)),
                    cell('Last observed', day(item.last_seen)));
                list.append(row);
            }
            if (data.total > data.limit) list.append(pager(data, jump));
        } catch (error) {
            if (ticket === version) failure(list, error, () => route(true));
        }
    }

    function historyChart(entries) {
        const chart = element('div', undefined, 'history-chart');
        const peak = Math.max(1, ...entries.map(entry => entry.count));
        for (const entry of entries) {
            const column = element('div');
            const [year, month] = entry.month.split('-');
            const caption = new Date(Date.UTC(+year, +month - 1)).toLocaleDateString('en-KE',
                { month: 'short', timeZone: 'UTC' });
            const bar = element('div');
            bar.style.height = (entry.count * 100 / peak) + '%';
            const track = element('div', undefined, 'track');
            track.append(bar);
            column.append(element('strong', count(entry.count)), track,
                element('span', caption), element('small', year));
            chart.append(column);
        }
        return chart;
    }

    function drawProfile(item) {
        const stats = element('div', undefined, 'profile-stats');
        stats.append(cell('Active', count(item.active)), cell('Inactive', count(item.inactive)),
            cell('All time', count(item.total)), cell('First observed', day(item.first_seen)),
            cell('Last observed', day(item.last_seen)));
        const account = item.registered ?
            'Registered employer · Account ' + (item.account_verified ? 'verified' : 'unverified') :
            'No employer account';
        details.replaceChildren(element('h1', item.name || 'Unnamed organization'),
            element('p', [item.sector || 'Sector unavailable',
                item.verified ? 'Verified company' : 'Unverified company',
                account, item.plan ? 'Plan: ' + item.plan : ''].filter(Boolean).join(' · ')), stats);
        if (!item.total) {
            details.append(element('p', 'No retained vacancies for this company.'));
            return;
        }
        details.append(element('h2', 'Posting history'),
            element('p', 'New vacancies first seen each month (UTC). The current month is partial.'),
            historyChart(item.history), element('h2', 'Hiring profile'),
            element('p', 'Top five per category by distinct vacancies across all dates.'));
        const grid = element('div', undefined, 'breakdown');
        const labels = { roles: 'Roles', locations: 'Locations', skills: 'Skills',
            education: 'Education', sources: 'Sources' };
        for (const [key, title] of Object.entries(labels)) {
            const block = element('article');
            block.append(element('h3', title));
            const items = item.breakdown[key];
            if (!items.length) block.append(element('p', 'No data recorded'));
            for (const pair of items) {
                const line = element('div');
                line.append(element('span', pair.label), element('strong', count(pair.count)));
                block.append(line);
            }
            grid.append(block);
        }
        details.append(grid);
    }

    function salary(job) {
        const low = job.salary_min > 0 ? count(job.salary_min) : '';
        const high = job.salary_max > 0 ? count(job.salary_max) : '';
        if (!low && !high) return 'Salary unavailable';
        const value = low && high ? low + '–' + high : low ? 'From ' + low : 'Up to ' + high;
        return value + ' ' + (job.currency || '(currency unavailable)');
    }

    async function loadVacancies(offset) {
        const ticket = ++vacancyVersion;
        vacancies.textContent = 'Loading vacancies…';
        const filters = new URLSearchParams({ state: state.value, limit: 10, offset });
        try {
            const data = await request('companies/' + companyId + '/vacancies?' + filters);
            if (ticket !== vacancyVersion) return;
            vacancies.replaceChildren(pager(data, loadVacancies));
            for (const job of data.items) {
                const card = element('article', undefined, 'vacancy-row');
                const info = element('div');
                const title = element('strong', job.title);
                if (job.listing_url && /^https?:\/\//i.test(job.listing_url)) {
                    const link = element('a', job.title);
                    link.href = job.listing_url;
                    link.target = '_blank';
                    link.rel = 'noopener noreferrer';
                    title.replaceChildren(link);
                }
                info.append(title,
                    element('p', [job.city || job.region, job.seniority, job.source,
                        'First seen ' + day(job.first_seen)].filter(Boolean).join(' · ')));
                card.append(info, element('span', salary(job)),
                    element('b', job.is_active ? 'Active' : 'Inactive'));
                vacancies.append(card);
            }
        } catch (error) {
            if (ticket === vacancyVersion) failure(vacancies, error, () => loadVacancies(offset));
        }
    }

    async function loadProfile(ticket, filters) {
        byId('backToCompanies').href = '#companies?' + filters;
        details.textContent = 'Loading company…';
        try {
            const item = await request('companies/' + companyId);
            if (ticket !== version) return;
            drawProfile(item);
            if (item.total) {
                byId('companyJobs').hidden = false;
                state.value = 'all';
                loadVacancies(0);
            }
        } catch (error) {
            if (ticket === version) failure(details, error, () => route(true));
        }
    }

    function route(allowed) {
        const ticket = ++version;
        ++vacancyVersion;
        const [path, params] = location.hash.split('?');
        const showList = allowed && path === '#companies';
        const selected = allowed && /^#company\/(\d{1,10})$/.exec(path);
        byId('companies').hidden = !showList;
        byId('profile').hidden = !selected;
        byId('companyJobs').hidden = true;
        for (const node of [list, details, vacancies]) node.replaceChildren();
        form.reset();
        if (!showList && !selected) return false;
        const filters = new URLSearchParams(params);
        if (showList) loadList(ticket, filters);
        else {
            companyId = selected[1];
            loadProfile(ticket, filters);
        }
        const panel = byId(showList ? 'companies' : 'profile');
        panel.focus({ preventScroll: true });
        window.scrollTo(0, 0);
        return true;
    }

    return { route };
};
