'use strict';

window.createRequirementDirectory = ({ directory, element, link, cell, count, historyChart }) => {
    function row(item, query) {
        const card = element('article', undefined, 'company-row');
        const info = element('div');
        const params = new URLSearchParams(query);
        params.set('name', item.name);
        info.append(link(item.name, '#requirement?' + params), element('p', count(item.total) + ' vacancies all time'));
        card.append(info, cell('Active', count(item.active)), cell('Companies', count(item.employers)),
            cell('Roles', count(item.roles)));
        return card;
    }

    function draw(node, item) {
        const skill = item.kind === 'skill';
        const matching = options => '#vacancies?' + new URLSearchParams({ [item.kind]: item.name, ...options });
        const actions = element('div', undefined, 'tools');
        if (item.active) actions.append(link('View active vacancies', matching({ state: 'active' })));
        actions.append(link('View all vacancies', matching({ state: 'retained' })));
        const stats = element('div', undefined, 'profile-stats');
        stats.append(cell('Active vacancies', count(item.active)), cell('Hiring companies', count(item.employers)),
            cell('Active roles', count(item.roles)), cell('All vacancies', count(item.total)));
        node.append(element('p', skill ? 'Skill' : 'Qualification', 'eyebrow'), element('h1', item.name), actions, stats,
            element('h2', 'New vacancies by month'),
            element('p', 'First observations across all retained adverts (UTC). The current month is partial.'),
            historyChart(item.history));
        if (!item.active) {
            node.append(element('p', 'No active vacancies currently list this requirement.'));
            return;
        }
        node.append(element('h2', 'Active demand'),
            element('p', 'Top five per category. Select a role or requirement to see matching vacancies.'));
        const labels = { roles: 'Roles', employers: 'Companies hiring', locations: 'Locations',
            skills: skill ? 'Skills listed together' : 'Skills', education: 'Qualifications', seniority: 'Seniority' };
        const grid = element('div', undefined, 'breakdown');
        for (const [key, items] of Object.entries(item.breakdown)) {
            const group = element('article');
            group.append(element('h3', labels[key]));
            if (!items.length) group.append(element('p', 'No data recorded'));
            for (const pair of items) {
                const line = element('div');
                let value = element('span', pair.label);
                if (key === 'employers') value = link(pair.label, '#company/' + pair.id);
                if (key === 'skills' && skill) {
                    value = link(pair.label, matching({ state: 'active', also_skill: pair.label }));
                } else if (['roles', 'education', 'skills'].includes(key)) {
                    const field = { roles: 'title', education: 'education', skills: 'skill' }[key];
                    value = link(pair.label, matching({ state: 'active', [field]: pair.label }));
                }
                line.append(value, element('strong', count(pair.count)));
                group.append(line);
            }
            grid.append(group);
        }
        node.append(grid);
    }

    return directory({ index: 'requirements', profile: 'requirement', formId: 'requirementFilters',
        listId: 'requirementList', detailId: 'requirementDetails', backId: 'backToRequirements',
        title: 'requirements', row, draw, named: true,
        detailPath: (name, query) => 'requirements/profile?' + new URLSearchParams({ kind: query.get('kind') || 'skill', name }) });
};
