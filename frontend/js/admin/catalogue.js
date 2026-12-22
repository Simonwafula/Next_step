'use strict';

window.createCatalogue = ({ byId, element, count, request, refresh }) => {
    const day = iso => iso ? new Date(iso).toLocaleDateString('en-KE', {
        day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Africa/Nairobi',
    }) : 'No observations';

    function button(label, click) {
        const control = element('button', label);
        control.type = 'button';
        control.addEventListener('click', click);
        return control;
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

    function cell(label, text) {
        const box = element('div', undefined, 'company-cell');
        box.append(element('span', label), element('strong', text));
        return box;
    }

    function salary(job) {
        const low = job.salary_min > 0 ? count(job.salary_min) : '';
        const high = job.salary_max > 0 ? count(job.salary_max) : '';
        if (!low && !high) return 'Salary unavailable';
        const value = low && high ? low + '–' + high : low ? 'From ' + low : 'Up to ' + high;
        return value + ' ' + (job.currency || '(currency unavailable)');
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

    function link(text, href) {
        const node = element('a', text);
        node.href = href;
        return node;
    }

    // Each directory owns its pending request and restores the last search from the hash.
    function directory({ index, profile, formId, listId, detailId, backId, title, row, draw, detailPath, named = false }) {
        const form = byId(formId);
        const list = byId(listId);
        const details = byId(detailId);
        let version = 0;
        let enabled = false;

        function go(query) {
            const hash = '#' + index + (query.size ? '?' + query : '');
            if (location.hash === hash) route(enabled);
            else location.hash = hash;
        }

        form.addEventListener('submit', event => {
            event.preventDefault();
            const params = new URLSearchParams();
            for (const [key, value] of new FormData(form)) {
                if (value.trim()) params.set(key, value.trim());
            }
            go(params);
        });
        form.querySelector('[data-clear]').addEventListener('click', () => go(new URLSearchParams()));

        async function load(ticket, id, query) {
            const target = id ? details : list;
            const path = id ? detailPath(id, query) : index + '?' + query;
            target.textContent = 'Loading…';
            try {
                const data = await request(path);
                if (ticket !== version) return;
                target.replaceChildren();
                if (id) {
                    draw(target, data, query);
                    return;
                }
                const jump = offset => go(new URLSearchParams({ ...Object.fromEntries(query), offset }));
                target.append(pager(data, jump));
                if (!data.items.length) target.append(element('p', 'No matching ' + title + '. Try clearing the filters.'));
                for (const item of data.items) target.append(row(item, query));
                if (data.total > data.limit) target.append(pager(data, jump));
            } catch (error) {
                if (ticket !== version) return;
                if (error.status === 401 || error.status === 403) {
                    refresh();
                    return;
                }
                const message = error.status === 404 ? 'Record unavailable.' :
                    error.status === 422 ? 'Check your filters and date range.' : 'Could not load these records.';
                target.replaceChildren(element('p', message), button('Retry', () => route(enabled)));
            }
        }

        function route(allowed) {
            enabled = allowed;
            const ticket = ++version;
            const [path, params] = location.hash.slice(1).split('?');
            const show = allowed && path === index;
            const filters = new URLSearchParams(params);
            const id = named ? (path === profile && filters.get('name')) :
                (path.startsWith(profile + '/') && path.slice(profile.length + 1));
            const selected = allowed && id && (named || /^\d{1,10}$/.test(id));
            byId(index).hidden = !show;
            byId(profile).hidden = !selected;
            details.replaceChildren();
            list.replaceChildren();
            form.reset();
            const extra = form.querySelector('details');
            if (extra) extra.open = false;
            if (!show && !selected) return false;
            const query = new URLSearchParams();
            for (const control of form.elements) {
                if (!control.name || !filters.has(control.name)) continue;
                control.value = filters.get(control.name);
                if (control.value) {
                    query.set(control.name, control.value);
                    if (extra?.contains(control)) extra.open = true;
                }
            }
            if (/^\d{1,9}$/.test(filters.get('offset'))) query.set('offset', filters.get('offset'));
            query.set('limit', 15);
            byId(backId).href = '#' + index + '?' + query;
            load(ticket, selected ? id : null, query);
            byId(show ? index : profile).focus({ preventScroll: true });
            window.scrollTo(0, 0);
            return true;
        }

        return { route };
    }

    return { element, link, historyChart, day, salary, cell, pager, count, directory };
};
