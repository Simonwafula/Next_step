'use strict';

window.createRoleDirectory = ({ directory, element, link, cell, count, historyChart, day }) => {
    const family = role => role.families > 1 ? count(role.families) + ' role families' :
        role.family || 'No family recorded';
    const share = role => role.entry_percent === null ? '—' : count(role.entry_percent) + '%';
    const profile = (role, query) => link(role.title, '#occupation/' + role.id + '?' + query);

    function row(role, query) {
        const card = element('article', undefined, 'company-row');
        const info = element('div');
        info.append(profile(role, query), element('p', family(role) + ' · ' + count(role.total) + ' all time'));
        card.append(info, cell('Active', count(role.active)), cell('Hiring firms', count(role.employers)),
            cell('Entry level', share(role)));
        return card;
    }

    function draw(node, role, query) {
        const stats = element('div', undefined, 'profile-stats');
        stats.append(cell('Active vacancies', count(role.active)), cell('Companies hiring', count(role.employers)),
            cell('Entry level', share(role)), cell('All vacancies', count(role.total)),
            cell('Last observed', day(role.last_seen)));
        const actions = element('div', undefined, 'tools');
        const search = options => '#vacancies?' + new URLSearchParams({ title: role.title, ...options });
        if (role.active) actions.append(link('View active vacancies', search({ state: 'active' })));
        actions.append(link('View all vacancies', search({ state: 'retained' })));
        node.append(element('p', family(role), 'eyebrow'), element('h1', role.title), actions, stats,
            element('p', count(role.entry) + ' of ' + count(role.active) +
                ' active vacancies are marked entry level or junior. Company counts include named employers only.', 'hint'),
            element('h2', 'New vacancies by month'),
            element('p', 'First observed in each month (UTC). The current month is partial.'),
            historyChart(role.history), element('h2', 'Companies hiring'),
            element('p', 'Up to ten companies ranked by active vacancies.'));
        const employers = element('div', undefined, 'breakdown employers');
        const block = element('article');
        for (const company of role.employer_list) {
            const line = element('div');
            line.append(link(company.name, '#company/' + company.id), element('strong', count(company.count)));
            block.append(line);
        }
        if (!role.employer_list.length) block.append(element('p', 'No named companies with active vacancies.'));
        employers.append(block);
        node.append(employers, element('h2', 'Vacancy breakdown'),
            element('p', 'Top five values by distinct vacancies across all dates, plus all advertised currencies. A vacancy can list multiple skills.'));
        const grid = element('div', undefined, 'breakdown');
        const labels = { advertised: 'Advertised titles', families: 'Role families', locations: 'Locations',
            skills: 'Skills', education: 'Education', seniority: 'Seniority', years: 'Experience in years',
            pay: 'Vacancies with pay' };
        for (const [key, label] of Object.entries(labels)) {
            const group = element('article');
            group.append(element('h3', label));
            const entries = role.breakdown[key];
            if (!entries.length) group.append(element('p', 'No data recorded'));
            for (const pair of entries) {
                const line = element('div');
                const value = key === 'pay' && pair.label !== 'Unspecified' ?
                    link(pair.label, search({ currency: pair.label })) : element('span', pair.label);
                if (key === 'skills' || key === 'education') {
                    const params = new URLSearchParams({ kind: key === 'skills' ? 'skill' : 'education', name: pair.label });
                    line.append(link(pair.label, '#requirement?' + params));
                } else line.append(value);
                line.append(element('strong', count(pair.count)));
                group.append(line);
            }
            grid.append(group);
        }
        node.append(grid);
        if (role.breakdown.pay.length) node.append(link('Inspect advertised amounts', search({ paid: true })),
            element('p', 'Pay periods can differ. Review each vacancy for details.', 'hint'));
        const related = element('div', undefined, 'tools');
        for (const other of role.related) related.append(profile(other, query));
        if (!role.related.length) related.append(element('p', 'No related roles recorded.'));
        node.append(element('h2', 'Related roles'), related);
    }

    return directory({ index: 'roles', profile: 'occupation', formId: 'roleFilters', listId: 'roleList',
        detailId: 'roleDetails', backId: 'backToRoles', title: 'roles', row, draw,
        detailPath: id => 'roles/' + id });
};
