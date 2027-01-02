// Public job detail page: metadata, structured data, actions and header auth state.
(function () {
    const apiBase = document.body.dataset.apiBase || '/api';
    const { escapeHtml, safeUrl } = window.NEXTSTEP_SANITIZE || {
        escapeHtml: (value) => String(value ?? ''),
        safeUrl: (value) => (value ? String(value) : '#'),
    };
    const session = window.NEXTSTEP_SESSION.createSession({ apiBase });
    const $ = (id) => document.getElementById(id);
    const params = new URLSearchParams(window.location.search);
    const jobId = params.get('id');

    function setMeta(name, value) {
        let el = document.querySelector('meta[name="' + name + '"]');
        if (!el) {
            el = document.createElement('meta');
            el.name = name;
            document.head.appendChild(el);
        }
        el.content = value;
    }

    function setOg(property, value) {
        let el = document.querySelector('meta[property="' + property + '"]');
        if (!el) {
            el = document.createElement('meta');
            el.property = property;
            document.head.appendChild(el);
        }
        el.content = value;
    }

    function validDate(value) {
        if (!value) return null;
        const date = new Date(value);
        return Number.isNaN(date.getTime()) ? null : date;
    }

    function formatDate(value) {
        const date = validDate(value);
        return date
            ? date.toLocaleDateString('en-KE', { year: 'numeric', month: 'short', day: 'numeric' })
            : '';
    }

    function buildLd(job) {
        const org = job.organization || {};
        const loc = job.location || {};
        const salaryMin = job.salary_min != null ? job.salary_min : null;
        const salaryMax = job.salary_max != null ? job.salary_max : null;
        const currency = job.currency || 'KES';

        const canonicalUrl = 'https://nextstep.co.ke/job-detail.html?id=' + job.id;
        const ldUrl = [job.source_url, job.url]
            .map((candidate) => safeUrl(candidate))
            .find((candidate) => candidate !== '#') || canonicalUrl;
        const ld = {
            '@context': 'https://schema.org',
            '@type': 'JobPosting',
            'title': job.title,
            'description': [job.description, job.requirements].filter(Boolean).join('\n'),
            'identifier': {
                '@type': 'PropertyValue',
                'propertyID': 'job_id',
                'value': String(job.id),
            },
            'datePosted': job.posted_at || undefined,
            'validThrough': job.closing_date || undefined,
            'employmentType': job.tenure ? [job.tenure] : [],
            'hiringOrganization': org.name ? {
                '@type': 'Organization',
                'name': org.name,
            } : undefined,
            'jobLocation': (loc.city || loc.country) ? {
                '@type': 'Place',
                'address': {
                    '@type': 'PostalAddress',
                    'addressLocality': loc.city || undefined,
                    'addressRegion': loc.region || undefined,
                    'addressCountry': loc.country || undefined,
                },
            } : undefined,
            'applicantLocationRequirements': loc.country ? {
                '@type': 'Country',
                'name': loc.country,
            } : undefined,
            'baseSalary': (salaryMin != null || salaryMax != null) ? {
                '@type': 'MonetaryAmount',
                'currency': currency,
                'value': {
                    '@type': 'QuantitativeValue',
                    'minValue': salaryMin,
                    'maxValue': salaryMax,
                    'unitText': 'YEAR',
                },
            } : undefined,
            'url': ldUrl,
        };
        Object.keys(ld).forEach((k) => ld[k] === undefined && delete ld[k]);
        return ld;
    }

    function actionFields(job) {
        const action = ['apply', 'listing'].includes(job.action)
            ? job.action
            : (job.application_url ? 'apply' : (job.source_url || job.url ? 'listing' : null));
        const raw = job.apply_url
            || (action === 'apply' ? job.application_url : (job.source_url || job.url));
        const href = safeUrl(raw);
        if (!action || href === '#') return null;
        return { action, href };
    }

    function sectionList(title, items) {
        if (!items?.length) return '';
        return '<h3>' + title + '</h3><ul>'
            + items.map((item) => '<li>' + escapeHtml(item) + '</li>').join('')
            + '</ul>';
    }

    function render(job) {
        const content = $('jobContent');
        const loading = $('jobLoading');

        loading.hidden = true;
        content.hidden = false;

        document.title = job.title + ' - NextStep Careers';
        setMeta('description', (job.description || job.title || '').slice(0, 160));
        setOg('og:title', job.title);
        setOg('og:description', (job.description || job.title || '').slice(0, 200));
        setOg('og:url', 'https://nextstep.co.ke/job-detail.html?id=' + job.id);
        const canon = document.querySelector('link[rel="canonical"]');
        if (canon) canon.href = 'https://nextstep.co.ke/job-detail.html?id=' + job.id;

        const ldEl = document.getElementById('nextstep-job-ld');
        const unavailable = job.publisher_expired || job.listing_redirected;
        if (ldEl) ldEl.textContent = unavailable ? '' : JSON.stringify(buildLd(job));

        $('jobHeadline').textContent = job.title;

        const org = job.organization || {};
        const loc = job.location || {};

        const metaParts = [];
        if (org.name) metaParts.push(org.name);
        if (loc.city || loc.country) metaParts.push([loc.city, loc.country].filter(Boolean).join(', '));
        if (job.seniority) metaParts.push(job.seniority);
        if (job.tenure) metaParts.push(job.tenure);
        if (Number.isInteger(job.experience_years) && job.experience_years > 0) {
            metaParts.push(job.experience_years + (job.experience_years === 1 ? ' year' : ' years') + ' of experience');
        }
        $('jobMeta').innerHTML = metaParts
            .map((part) => '<span>' + escapeHtml(part) + '</span>')
            .join(' <span style="opacity:.5">·</span> ');

        const orgName = $('jobOrgName');
        const orgSector = $('jobOrgSector');
        if (org.name) {
            orgName.textContent = org.name;
            orgSector.textContent = org.sector ? ' · ' + org.sector : '';
        } else {
            orgName.textContent = 'Employer not disclosed';
            orgSector.textContent = '';
        }

        const locText = $('jobLocationText');
        const locRow = $('jobLocation');
        if (loc.city || loc.country) {
            locText.textContent = [...new Set([loc.city, loc.region, loc.country].filter(Boolean))].join(', ');
            locRow.hidden = false;
        } else {
            locRow.hidden = true;
        }

        const salaryRow = $('jobSalary');
        const salaryText = $('jobSalaryText');
        if (job.salary_min != null || job.salary_max != null) {
            const fmt = (value) => new Intl.NumberFormat('en-KE', {
                style: 'currency',
                currency: job.currency || 'KES',
            }).format(value);
            let text = '';
            if (job.salary_min != null && job.salary_max != null) text = fmt(job.salary_min) + ' – ' + fmt(job.salary_max);
            else if (job.salary_min != null) text = 'from ' + fmt(job.salary_min);
            else text = 'up to ' + fmt(job.salary_max);
            salaryText.textContent = text;
            salaryRow.hidden = false;
        } else {
            salaryRow.hidden = true;
        }

        const desc = $('jobDescription');
        const sections = job.sections || {};
        if (sections.overview || sections.duties) {
            desc.innerHTML = (sections.overview || [])
                .map((line) => '<p>' + escapeHtml(line) + '</p>').join('')
                + sectionList('Responsibilities', sections.duties);
            desc.hidden = false;
        } else if (job.description) {
            desc.innerHTML = job.description
                .split(/\n\n+/)
                .map((p) => '<p>' + escapeHtml(p) + '</p>')
                .join('');
            desc.hidden = false;
        } else {
            desc.hidden = true;
        }

        const req = $('jobRequirements');
        const criteria = sectionList('Requirements', sections.required)
            + sectionList('Skills and competencies', sections.skills)
            + sectionList('Preferred', sections.preferred);
        if (criteria) {
            req.innerHTML = criteria;
            req.hidden = false;
        } else if (job.requirements) {
            req.innerHTML = '<strong>Requirements:</strong><br>'
                + job.requirements.split(/\n+/).map((line) => '• ' + escapeHtml(line)).join('<br>');
            req.hidden = false;
        } else {
            req.hidden = true;
        }

        const skillsRow = $('jobSkills');
        if (job.skills && job.skills.length) {
            skillsRow.innerHTML = '<strong>Key skills:</strong> '
                + job.skills.map((skill) => '<span class="skill-chip">' + escapeHtml(skill.name) + '</span>').join(' ');
            skillsRow.hidden = false;
        } else {
            skillsRow.hidden = true;
        }

        const notice = $('jobSafetyNotice');
        if (notice) {
            notice.textContent = job.safety_notice || '';
            notice.hidden = !job.safety_notice;
        }

        const actions = $('jobActions');
        actions.innerHTML = '';
        const destination = unavailable ? null : actionFields(job);
        if (destination) {
            const link = document.createElement('a');
            link.href = destination.href;
            link.className = 'solid-btn';
            link.target = '_blank';
            link.rel = 'noopener noreferrer';
            link.textContent = destination.action === 'apply' ? 'Apply' : 'View listing';
            actions.appendChild(link);
        }
        if (job.publisher_expired) {
            actions.textContent = 'This vacancy has expired. It remains available for reference.';
        } else if (job.listing_redirected) {
            actions.textContent = 'The publisher now redirects this listing to a jobs directory. This advert is available for reference.';
        }
        actions.hidden = !destination && !unavailable;

        const src = $('jobSource');
        const parts = [];
        if (job.source) parts.push('Source: ' + job.source);
        const posted = formatDate(job.posted_at);
        const firstSeen = formatDate(job.first_seen);
        if (posted) parts.push('Posted ' + posted);
        else if (firstSeen) parts.push('First seen by NextStep ' + firstSeen);
        const closing = formatDate(job.closing_date);
        if (closing) parts.push('Closing date ' + closing);
        if (parts.length) {
            src.textContent = parts.join(' · ');
            src.hidden = false;
        } else {
            src.hidden = true;
        }
    }

    function notFoundState() {
        $('jobLoading').hidden = true;
        $('jobNotFound').hidden = false;
        document.title = 'Job not found - NextStep Careers';
    }

    function loadJob() {
        if (!jobId) {
            notFoundState();
            return;
        }
        fetch(apiBase + '/jobs/' + encodeURIComponent(jobId))
            .then(async (response) => {
                if (response.status === 404) {
                    notFoundState();
                    return null;
                }
                if (!response.ok) throw new Error('HTTP ' + response.status);
                return response.json();
            })
            .then((job) => {
                if (job) render(job);
            })
            .catch((error) => {
                console.error(error);
                $('jobLoading').textContent = 'Unable to load job details. Please try again later.';
            });
    }

    // Header auth state. Sign-in links return to this job after authentication.
    const authActions = $('authActions');
    const userActions = $('userActions');
    const userMenuBtn = $('userMenuBtn');
    const userDropdown = $('userDropdown');
    const userGreeting = $('userGreeting');
    const logoutBtn = $('logoutBtn');
    const dashboardNav = $('dashboardNav');
    const dashboardMenuLink = $('dashboardMenuLink');
    const managementMenuLink = $('managementMenuLink');
    const adminMenuLink = $('adminMenuLink');

    const closeUserMenu = () => {
        if (userDropdown) userDropdown.classList.remove('active');
        userMenuBtn?.setAttribute('aria-expanded', 'false');
    };

    const setAuthState = (user) => {
        if (!authActions || !userActions) return;
        if (user) {
            authActions.hidden = true;
            userActions.hidden = false;
            if (userGreeting) userGreeting.textContent = user.full_name || user.email || '';
            if (dashboardNav) dashboardNav.hidden = false;
            if (dashboardMenuLink) dashboardMenuLink.hidden = false;
            if (managementMenuLink) managementMenuLink.hidden = !user.can_view_management;
            if (adminMenuLink) adminMenuLink.hidden = !user.is_admin;
        } else {
            authActions.hidden = false;
            userActions.hidden = true;
            if (userGreeting) userGreeting.textContent = '';
            if (dashboardNav) dashboardNav.hidden = true;
            if (dashboardMenuLink) dashboardMenuLink.hidden = true;
            if (managementMenuLink) managementMenuLink.hidden = true;
            if (adminMenuLink) adminMenuLink.hidden = true;
            closeUserMenu();
        }
    };

    const currentNext = () => encodeURIComponent(window.location.pathname + window.location.search);

    document.querySelectorAll('[data-auth-open]').forEach((button) => {
        button.addEventListener('click', () => {
            const view = button.dataset.authOpen === 'signup' ? 'signup' : 'signin';
            window.location.href = 'index.html?next=' + currentNext() + '&auth=' + view;
        });
    });

    userMenuBtn?.addEventListener('click', () => {
        const open = userDropdown.classList.toggle('active');
        userMenuBtn.setAttribute('aria-expanded', String(open));
    });

    document.addEventListener('click', (event) => {
        if (!userDropdown || !userMenuBtn) return;
        if (!userDropdown.contains(event.target) && !userMenuBtn.contains(event.target)) {
            closeUserMenu();
        }
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            closeUserMenu();
        }
    });

    logoutBtn?.addEventListener('click', async () => {
        logoutBtn.disabled = true;
        const result = await session.signOut();
        logoutBtn.disabled = false;
        if (!result.ok) {
            window.alert(result.message);
            return;
        }
        setAuthState(null);
        closeUserMenu();
    });

    async function bootstrapAuth() {
        const auth = session.getAuth();
        if (!auth?.access_token) {
            setAuthState(null);
            return;
        }
        try {
            const me = await session.requestJson(apiBase + '/auth/me', {
                headers: { Authorization: 'Bearer ' + auth.access_token },
            });
            localStorage.setItem('nextstep_auth', JSON.stringify({ ...auth, user: me }));
            setAuthState(me);
        } catch (error) {
            if (error.status === 401 || error.status === 403) {
                localStorage.removeItem('nextstep_auth');
            }
            setAuthState(null);
        }
    }

    loadJob();
    bootstrapAuth();
})();
