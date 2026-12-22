'use strict';

window.createVacancyInventory = ({ directory, element, link, cell, salary, day, count }) => {
    const labels = { company: 'company', role: 'standardized role', place: 'city or region', salary: 'salary' };
    const status = job => job.duplicate === 'merged' ? 'Merged' : job.is_active ? 'Active' : 'Inactive';
    const place = job => [job.city, job.region].filter(Boolean).join(', ') || job.location_raw || 'Location unavailable';
    const gaps = job => job.missing.length ? 'Missing ' + job.missing.map(key => labels[key]).join(', ') : '';
    const title = job => job.title || 'Untitled posting #' + job.id;

    function row(job, query) {
        const card = element('article', undefined, 'vacancy-row');
        const info = element('div');
        info.append(link(title(job), '#posting/' + job.id + '?' + query),
            element('p', [job.company || 'Unlinked company', place(job), job.source,
                'First seen ' + day(job.first_seen)].join(' · ')));
        const flags = [job.duplicate === 'pending' && 'Possible duplicate', gaps(job)].filter(Boolean);
        if (flags.length) info.append(element('p', flags.join(' · ')));
        card.append(info, element('span', salary(job)), element('b', status(job)));
        return card;
    }

    function draw(node, job, query) {
        const company = job.company_id ? link(job.company, '#company/' + job.company_id) :
            element('span', 'Unlinked company');
        node.append(element('p', 'Posting #' + job.id + ' · ' + status(job), 'eyebrow'),
            element('h1', title(job)), company, ' · ' + place(job));
        if (job.title_id && !job.missing.includes('role') && job.duplicate !== 'merged') {
            const occupation = element('p');
            occupation.append(link('Explore ' + job.canonical_title + ' demand', '#occupation/' + job.title_id));
            node.append(occupation);
        }
        if (job.canonical_job_id && ['pending', 'merged'].includes(job.duplicate)) {
            const note = element('p', job.duplicate === 'pending' ? 'Possible duplicate of ' : 'Merged into ');
            note.append(link('posting #' + job.canonical_job_id, '#posting/' + job.canonical_job_id + '?' + query));
            node.append(note);
        }
        if (job.missing.length) node.append(element('p', gaps(job)));
        const facts = element('div', undefined, 'profile-stats');
        const fields = {
            'Standardized role': job.canonical_title, 'Role family': job.family,
            Sector: job.sector, Seniority: job.seniority, 'Experience (years)': job.experience_years,
            Education: job.education, Tenure: job.tenure, 'Advertised pay': salary(job),
            Source: job.source, 'First seen': day(job.first_seen), 'Last seen': day(job.last_seen),
            Reposts: count(job.repost_count),
        };
        for (const [label, value] of Object.entries(fields)) facts.append(cell(label, value ?? 'Unavailable'));
        node.append(facts, element('h3', 'Extracted skills'), element('p', job.skills.join(' · ') || 'No linked skills'));
        const links = element('div', undefined, 'tools');
        for (const [label, url] of [['Source listing', job.listing_url], ['Application destination', job.application_url]]) {
            if (!url || !/^https?:\/\//i.test(url)) continue;
            const anchor = link(label + ' ↗', url);
            anchor.target = '_blank';
            anchor.rel = 'noopener noreferrer';
            links.append(anchor);
        }
        node.append(links, element('p', 'Links open external sites. Availability and pay periods are unverified.', 'hint'),
            element('h2', 'Advert text'));
        for (const [label, value] of [['Requirements', job.requirements_raw], ['Cleaned description', job.description_clean],
            ['Original description', job.description_raw]]) {
            const section = element('details');
            section.open = Boolean(value) && label !== 'Original description';
            section.append(element('summary', label), element('p', value || 'No text captured', 'record-text'));
            node.append(section);
        }
    }

    return directory({ index: 'vacancies', profile: 'posting', formId: 'postingFilters', listId: 'postingList',
        detailId: 'postingDetails', backId: 'backToPostings', title: 'postings', row, draw,
        detailPath: id => 'vacancies/' + id });
};
