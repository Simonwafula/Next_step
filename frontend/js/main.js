const form = document.getElementById('searchForm');
const searchInput = document.getElementById('searchInput');
const locationFilter = document.getElementById('locationFilter');
const seniorityFilter = document.getElementById('seniorityFilter');
const guidedModeWrap = document.getElementById('guidedModeWrap');
const guidedModeButtons = document.querySelectorAll('[data-guided-mode]');
const resultsGrid = document.getElementById('resultsGrid');
const resultsMeta = document.getElementById('resultsMeta');
const resultsTitle = document.getElementById('resultsTitle');
const saveSearchAlertBtn = document.getElementById('saveSearchAlertBtn');
const guidedResults = document.getElementById('guidedResults');
const guidedResultsGrid = document.getElementById('guidedResultsGrid');
const guidedModeError = document.getElementById('guidedModeError');
const filterToggle = document.getElementById('filterToggle');
const filterCount = document.getElementById('filterCount');
const clearSearch = document.getElementById('clearSearch');
const resultsFilters = document.getElementById('resultsFilters');
const marketPulse = document.getElementById('marketPulse');
const marketPulseTitle = document.getElementById('marketPulseTitle');
const marketPulseWindow = document.getElementById('marketPulseWindow');
const marketPulseSummary = document.getElementById('marketPulseSummary');
const marketPulseChart = document.getElementById('marketPulseChart');
const marketPulseSkills = document.getElementById('marketPulseSkills');
const marketPulseCompanies = document.getElementById('marketPulseCompanies');
const roleFamilyClustersEl = document.getElementById('roleFamilyClusters');
const seniorityClustersEl = document.getElementById('seniorityClusters');
const countyClustersEl = document.getElementById('countyClusters');
const sectorClustersEl = document.getElementById('sectorClusters');
const qualityClustersEl = document.getElementById('qualityClusters');
const focusSearchBtn = document.getElementById('focusSearch');
const authModal = document.getElementById('authModal');
const authTabs = document.querySelectorAll('[data-auth-tab]');
const authViews = {
    signin: document.getElementById('authSignin'),
    signup: document.getElementById('authSignup'),
    reset: document.getElementById('authReset'),
};
const authOpenButtons = document.querySelectorAll('[data-auth-open]');
const authCloseButtons = document.querySelectorAll('[data-auth-close]');
const authActions = document.getElementById('authActions');
const userActions = document.getElementById('userActions');
const userGreeting = document.getElementById('userGreeting');
const userMenuBtn = document.getElementById('userMenuBtn');
const userDropdown = document.getElementById('userDropdown');
const logoutBtn = document.getElementById('logoutBtn');
const dashboardNav = document.getElementById('dashboardNav');
const dashboardMenuLink = document.getElementById('dashboardMenuLink');
const managementMenuLink = document.getElementById('managementMenuLink');
const adminMenuLink = document.getElementById('adminMenuLink');
const signinForm = document.getElementById('signinForm');
const signupForm = document.getElementById('signupForm');
const resetRequestForm = document.getElementById('resetRequestForm');
const resetConfirmForm = document.getElementById('resetConfirmForm');
const resetMessage = document.getElementById('resetMessage');
const signinError = document.getElementById('signinError');
const signupError = document.getElementById('signupError');
const googleButtons = document.querySelectorAll('[data-google-auth]');
const accountSection = document.getElementById('account');
const accountTabs = document.querySelectorAll('.account-tabs [data-account-tab]');
const dropdownTabs = document.querySelectorAll('#userDropdown [data-account-tab]');
const accountViews = {
    profile: document.getElementById('accountProfile'),
    saved: document.getElementById('accountSaved'),
    alerts: document.getElementById('accountAlerts'),
};
const profileName = document.getElementById('profileName');
const profileEmail = document.getElementById('profileEmail');
const profileLocation = document.getElementById('profileLocation');
const profileSkills = document.getElementById('profileSkills');
const savedJobsList = document.getElementById('savedJobsList');
const savedJobsEmpty = document.getElementById('savedJobsEmpty');
const jobAlertForm = document.getElementById('jobAlertForm');
const jobAlertName = document.getElementById('jobAlertName');
const jobAlertQuery = document.getElementById('jobAlertQuery');
const jobAlertFrequency = document.getElementById('jobAlertFrequency');
const jobAlertEmail = document.getElementById('jobAlertEmail');
const jobAlertStatus = document.getElementById('jobAlertStatus');
const jobAlertPreviewBtn = document.getElementById('jobAlertPreviewBtn');
const jobAlertPreview = document.getElementById('jobAlertPreview');
const jobAlertsList = document.getElementById('jobAlertsList');
const jobAlertsEmpty = document.getElementById('jobAlertsEmpty');

const {
    escapeHtml,
    safeUrl,
    safeLocalDestination = (next) => {
        if (!next) return null;
        try {
            const target = new URL(String(next), window.location.href);
            if (target.origin !== window.location.origin) return null;
            return `${target.pathname}${target.search}${target.hash}`;
        } catch (error) {
            return null;
        }
    },
} = window.NEXTSTEP_SANITIZE || {
    escapeHtml: (value) => String(value ?? ''),
    safeUrl: (value) => (value ? String(value) : '#'),
};

const getApiBaseUrl = () => {
    if (document.body && document.body.dataset.apiBase) {
        return document.body.dataset.apiBase;
    }
    const host = window.location.hostname;
    if (host === 'localhost' || host === '127.0.0.1') {
        return 'http://localhost:8000/api';
    }
    return `${window.location.origin}/api`;
};

const apiBase = getApiBaseUrl();

const authStorageKey = 'nextstep_auth';
const pendingProfileKey = 'nextstep_pending_profile';

let selectedTitleCluster = null;
let selectedCompany = null;
let selectedRoleFamily = null;
const searchPages = document.getElementById('searchPages');
const previousPage = document.getElementById('previousPage');
const nextPage = document.getElementById('nextPage');
const pageSize = 20;
let pageOffset = 0;
let searchVersion = 0;
let activeQuery = '';
let selectedCounty = null;
let selectedSector = null;
let highConfidenceOnly = false;
let currentGuidedMode = 'jobs';
let currentUserProfile = null;
let savedJobIds = new Set();
let trackedJobIds = new Set();
let currentJobAlerts = [];

const saveAuth = (payload) => {
    const { refresh_token: _drop, ...sessionData } = payload || {};
    localStorage.setItem(authStorageKey, JSON.stringify(sessionData));
};

const getAuth = () => session.getAuth();

const clearAuth = () => {
    localStorage.removeItem(authStorageKey);
};

const savePendingProfile = (payload) => {
    window.sessionStorage.setItem(pendingProfileKey, JSON.stringify(payload));
};

const clearPendingProfile = () => {
    window.sessionStorage.removeItem(pendingProfileKey);
};

const resetAuthState = () => {
    clearAuth();
    clearPendingProfile();
    setAuthState(null);
};

const setAuthState = (user) => {
    if (managementMenuLink) managementMenuLink.hidden = !user?.can_view_management;
    if (user) {
        authActions.hidden = true;
        userActions.hidden = false;
        userGreeting.textContent = user.full_name || user.email;
        accountSection.hidden = false;
        setAccountTab('profile');
        if (dashboardNav) dashboardNav.hidden = false;
        if (dashboardMenuLink) dashboardMenuLink.hidden = false;
        if (adminMenuLink) adminMenuLink.hidden = !user.is_admin;
        if (guidedModeWrap) {
            guidedModeWrap.hidden = false;
            // Keep the user's current mode — don't silently switch it on login
        }
        updateSearchAlertButtonVisibility();
    } else {
        authActions.hidden = false;
        userActions.hidden = true;
        userGreeting.textContent = '';
        accountSection.hidden = true;
        if (dashboardNav) dashboardNav.hidden = true;
        if (dashboardMenuLink) dashboardMenuLink.hidden = true;
        if (adminMenuLink) adminMenuLink.hidden = true;
        currentUserProfile = null;
        savedJobIds = new Set();
        trackedJobIds = new Set();
        currentJobAlerts = [];
        if (guidedModeWrap) {
            guidedModeWrap.hidden = true;
            setGuidedMode('jobs', { refresh: false });
        }
        renderGuidedResults({ guided_results: null, mode_error: null }, 'jobs');
        renderJobAlerts([]);
        updateSearchAlertButtonVisibility();
    }
};

const setGuidedMode = (mode, options = {}) => {
    const { refresh = true } = options;
    currentGuidedMode = mode;

    guidedModeButtons.forEach((button) => {
        const selected = button.dataset.guidedMode === mode;
        button.setAttribute('aria-pressed', selected ? 'true' : 'false');
    });

    if (refresh && searchInput.value.trim()) {
        fetchResults();
    }
};

const redirectAfterAuth = (user) => {
    const params = new URLSearchParams(window.location.search);
    const next = safeLocalDestination(params.get('next'));
    if (next) {
        window.location.href = next;
        return;
    }
    if (user && user.is_admin) {
        window.location.href = 'admin.html';
        return;
    }
    window.location.href = user?.can_view_management ? 'management.html' : 'dashboard.html';
};

const openAuthModal = (view) => {
    setAuthView(view);
    if (!authModal.open) authModal.showModal();
    authViews[view].querySelector('input')?.focus({ preventScroll: true });
};

const closeAuthModal = () => {
    authModal.close?.();
};

const setAuthView = (view) => {
    authTabs.forEach((tab) => {
        tab.classList.toggle('active', tab.dataset.authTab === view);
        tab.setAttribute('aria-pressed', String(tab.dataset.authTab === view));
    });
    Object.entries(authViews).forEach(([key, element]) => {
        element.classList.toggle('active', key === view);
    });
    setAuthError(signinError, '');
    setAuthError(signupError, '');
    setResetMessage('');
    if (authModal.open) {
        authModal.querySelector('.auth-card').scrollTop = 0;
        authViews[view].querySelector('input')?.focus({ preventScroll: true });
    }
};

const session = window.NEXTSTEP_SESSION.createSession({ apiBase });
const { requestJson } = session;

const parseSkills = (value) => {
    if (!value) return {};
    return value
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean)
        .reduce((acc, skill) => {
            acc[skill] = 0.7;
            return acc;
        }, {});
};

const authNextKey = 'nextstep_auth_next';

const startGoogleAuth = async (context) => {
    if (context) {
        savePendingProfile(context);
    } else {
        clearPendingProfile();
    }
    // Google only returns to the registered auth-callback page, so remember a
    // same-site destination from ?next= across the provider round trip.
    const params = new URLSearchParams(window.location.search);
    const next = safeLocalDestination(params.get('next'));
    if (next) {
        window.sessionStorage.setItem(authNextKey, next);
    } else {
        window.sessionStorage.removeItem(authNextKey);
    }
    // The backend uses the callback registered with Google
    // (GOOGLE_OAUTH_REDIRECT_URI) and sets the state cookie.
    const data = await requestJson(`${apiBase}/auth/google/url`);
    window.location.href = data.authorization_url;
};

const setAuthError = (element, message) => {
    if (!element) return;
    element.classList.remove('success');
    element.textContent = message || '';
};

const setResetMessage = (message, isError = false) => {
    resetMessage.textContent = message || '';
    resetMessage.classList.toggle('auth-error', Boolean(isError));
};

const setAccountTab = (tab) => {
    accountTabs.forEach((button) => {
        button.classList.toggle('active', button.dataset.accountTab === tab);
    });
    Object.entries(accountViews).forEach(([key, view]) => {
        view.classList.toggle('active', key === tab);
    });
};

const renderSkills = (skills) => {
    profileSkills.innerHTML = '';
    if (!skills || !Object.keys(skills).length) {
        profileSkills.innerHTML = '<span>None yet</span>';
        return;
    }
    Object.keys(skills).forEach((skill) => {
        const chip = document.createElement('span');
        chip.textContent = skill;
        profileSkills.appendChild(chip);
    });
};

const renderSavedJobs = (items) => {
    savedJobsList.innerHTML = '';
    if (!items || !items.length) {
        savedJobsEmpty.hidden = false;
        return;
    }
    savedJobsEmpty.hidden = true;
    items.forEach((item) => {
        const card = document.createElement('div');
        card.className = 'saved-item';
        const title = escapeHtml(item.title || 'Untitled role');
        const org = escapeHtml(item.organization || 'Unknown organization');
        const location = item.location || 'Location unspecified';
        const href = escapeHtml(safeUrl(item.url));
        card.innerHTML = `
            <div>
                <h4>${title}</h4>
                <div class="saved-meta">${org} · ${location}</div>
            </div>
            <a class="result-link" href="${href}" target="_blank" rel="noopener">Open</a>
        `;
        savedJobsList.appendChild(card);
    });
};

const setJobAlertStatus = (message, isError = false) => {
    if (!jobAlertStatus) return;
    jobAlertStatus.textContent = message || '';
    jobAlertStatus.classList.toggle('auth-error', Boolean(isError));
};

const currentSearchFilters = () => {
    const filters = {};
    if (locationFilter.value) filters.location = locationFilter.value;
    if (seniorityFilter.value) filters.seniority = seniorityFilter.value;
    if (selectedTitleCluster) filters.title = selectedTitleCluster;
    if (selectedCompany) filters.company = selectedCompany;
    if (selectedRoleFamily) filters.role_family = selectedRoleFamily;
    if (selectedCounty) filters.county = selectedCounty;
    if (selectedSector) filters.sector = selectedSector;
    if (highConfidenceOnly) filters.high_confidence_only = true;
    return filters;
};

const buildAlertNameFromSearch = () => {
    const query = searchInput.value.trim();
    const location = locationFilter.value.trim();
    const parts = [query || 'Saved search'];
    if (location) {
        parts.push(location);
    }
    return parts.join(' · ').slice(0, 120);
};

const collectJobAlertCriteria = () => ({
    query: jobAlertQuery?.value.trim() || searchInput.value.trim(),
    filters: currentSearchFilters(),
    frequency: jobAlertFrequency?.value || 'daily',
});

const renderJobAlertPreview = (payload) => {
    if (!jobAlertPreview) return;
    jobAlertPreview.innerHTML = '';
    if (!payload) {
        jobAlertPreview.hidden = true;
        return;
    }
    jobAlertPreview.hidden = false;

    const summary = document.createElement('p');
    summary.className = payload.results?.length ? 'panel-note' : 'alert-preview-empty';
    summary.textContent = payload.message || 'No matching jobs.';
    jobAlertPreview.appendChild(summary);

    const results = Array.isArray(payload.results) ? payload.results : [];
    if (!results.length) return;

    const list = document.createElement('div');
    list.className = 'alert-preview-list';
    results.forEach((item) => {
        const card = document.createElement('div');
        card.className = 'alert-preview-item';
        const title = escapeHtml(item.title || 'Untitled role');
        const href = escapeHtml(safeUrl(item.apply_url || item.url));
        const company = item.organization || item.company || 'Employer not listed';
        const location = item.location || 'Location unspecified';
        const date = item.posted_at || item.first_seen;
        const posted = date ? new Date(date) : null;
        const postedLabel = posted && !Number.isNaN(posted.getTime())
            ? posted.toLocaleDateString('en-KE', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
            : '';
        const dateLabel = postedLabel ? (item.posted_at ? 'Posted ' : 'First seen by NextStep ') + postedLabel : '';
        const meta = [company, location, dateLabel].filter(Boolean).join(' · ');
        const whyMatch = item.why_match
            ? `<div class="alert-submeta">${escapeHtml(item.why_match)}</div>`
            : '';
        card.innerHTML = `
            <h4><a href="${href}" target="_blank" rel="noopener">${title}</a></h4>
            <div class="alert-meta">${escapeHtml(meta)}</div>
            ${whyMatch}
        `;
        list.appendChild(card);
    });
    jobAlertPreview.appendChild(list);
};

const populateJobAlertDraft = () => {
    if (!jobAlertName || !jobAlertQuery || !jobAlertFrequency) return;
    jobAlertName.value = buildAlertNameFromSearch();
    jobAlertQuery.value = searchInput.value.trim();
    jobAlertFrequency.value = 'daily';
    if (jobAlertEmail) jobAlertEmail.checked = false;
    renderJobAlertPreview(null);
};

const renderJobAlerts = (alerts) => {
    currentJobAlerts = Array.isArray(alerts) ? alerts : [];
    if (!jobAlertsList || !jobAlertsEmpty) return;

    jobAlertsList.innerHTML = '';
    if (!currentJobAlerts.length) {
        jobAlertsEmpty.hidden = false;
        return;
    }

    jobAlertsEmpty.hidden = true;
    currentJobAlerts.forEach((alertItem) => {
        const card = document.createElement('div');
        card.className = 'alert-item';
        const filters = alertItem.filters || {};
        const filterSummary = [
            filters.location,
            filters.seniority,
            filters.role_family,
            filters.county,
            filters.sector,
            filters.high_confidence_only ? 'High confidence only' : '',
        ].filter(Boolean).join(' · ');
        const lastTriggered = alertItem.last_triggered
            ? new Date(alertItem.last_triggered).toLocaleDateString()
            : 'Not triggered yet';
        const isActive = alertItem.is_active !== false;
        const deliveryLabels = (Array.isArray(alertItem.delivery_methods) ? alertItem.delivery_methods : [])
            .map((method) => {
                if (method === 'email') return 'Email';
                if (method === 'whatsapp') return 'WhatsApp (not available)';
                return String(method || '').trim();
            })
            .filter(Boolean);
        const deliverySummary = deliveryLabels.length ? deliveryLabels.join(' · ') : 'In-app only';
        const optedIn = alertItem.delivery_methods?.includes('email') === true;
        const alertId = escapeHtml(String(alertItem.id ?? ''));
        const lastJobs = Number(alertItem.last_jobs_count || 0);

        card.innerHTML = `
            <div>
                <h4>${escapeHtml(alertItem.name || 'Job alert')}</h4>
                <div class="alert-meta">${escapeHtml(alertItem.query || '')}</div>
                <div class="alert-submeta">
                    ${escapeHtml(`${isActive ? 'Active' : 'Paused'} · ${alertItem.frequency || 'daily'} · ${alertItem.jobs_found_total || 0} jobs found · Last: ${lastTriggered}`)}
                </div>
                <div class="alert-submeta">
                    ${escapeHtml(`Delivery: ${deliverySummary}${lastJobs ? ` · Last match: ${lastJobs} job${lastJobs === 1 ? '' : 's'}` : ''}`)}
                </div>
                ${filterSummary ? `<div class="alert-submeta">${escapeHtml(filterSummary)}</div>` : ''}
            </div>
            <div class="alert-item-actions">
                <button type="button" class="ghost-btn btn-sm js-toggle-alert" data-alert-id="${alertId}" data-next-active="${isActive ? 'false' : 'true'}">${isActive ? 'Pause' : 'Resume'}</button>
                <button type="button" class="ghost-btn btn-sm js-alert-email" data-alert-id="${alertId}" data-enable="${!optedIn}">${optedIn ? 'Unsubscribe from email' : 'Email me matches'}</button>
                <button type="button" class="ghost-btn btn-sm js-delete-alert" data-alert-id="${alertId}">Delete</button>
            </div>
        `;
        jobAlertsList.appendChild(card);
    });
};

const loadJobAlerts = async (token) => {
    const payload = await requestJson(`${apiBase}/users/job-alerts`, {
        headers: { Authorization: `Bearer ${token}` },
    }).catch(() => ({ alerts: [] }));
    renderJobAlerts(payload.alerts || []);
};

const updateSearchAlertButtonVisibility = () => {
    if (!saveSearchAlertBtn) return;
    const auth = getAuth();
    const query = searchInput.value.trim();
    saveSearchAlertBtn.hidden = !(auth?.access_token && query);
};

const syncUserActionState = async (token, options = {}) => {
    const { renderSaved = false } = options;

    const [savedPayload, applicationsPayload] = await Promise.all([
        requestJson(`${apiBase}/users/saved-jobs?limit=100`, {
            headers: { Authorization: `Bearer ${token}` },
        }).catch(() => ({ saved_jobs: [] })),
        requestJson(`${apiBase}/users/applications?limit=100`, {
            headers: { Authorization: `Bearer ${token}` },
        }).catch(() => ({ applications: [] })),
    ]);

    if (options.version !== undefined && options.version !== searchVersion) return;
    const savedItems = Array.isArray(savedPayload.saved_jobs)
        ? savedPayload.saved_jobs
        : [];
    const trackedItems = Array.isArray(applicationsPayload.applications)
        ? applicationsPayload.applications
        : [];

    savedJobIds = new Set(
        savedItems
            .map((item) => item.job_id)
            .filter((value) => Number.isInteger(value))
    );
    trackedJobIds = new Set(
        trackedItems
            .map((item) => item.job_id)
            .filter((value) => Number.isInteger(value))
    );

    if (renderSaved) {
        renderSavedJobs(savedItems);
    }
};

const showHomepageActionAuthPrompt = () => {
    openAuthModal('signin');
    setAuthError(signinError, 'Sign in to save jobs and track applications.');
};

const setResultActionMessage = (container, message, isError = false) => {
    if (!container) return;
    container.textContent = message || '';
    container.classList.toggle('error', Boolean(isError));
};

const saveJobFromResults = async ({ token, jobId, button, statusEl }) => {
    if (!token) {
        showHomepageActionAuthPrompt();
        return;
    }

    if (!jobId || savedJobIds.has(jobId)) {
        if (button) {
            button.disabled = true;
            button.textContent = 'Saved';
            button.classList.add('btn-saved');
        }
        setResultActionMessage(statusEl, 'Already saved to your account.');
        return;
    }

    const originalLabel = button?.textContent || 'Save';
    if (button) {
        button.disabled = true;
        button.textContent = 'Saving...';
    }

    try {
        await requestJson(`${apiBase}/users/saved-jobs`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify({ job_id: jobId }),
        });
        savedJobIds.add(jobId);
        if (button) {
            button.textContent = 'Saved';
            button.classList.add('btn-saved');
        }
        setResultActionMessage(statusEl, 'Saved to your account.');
        await syncUserActionState(token, { renderSaved: true });
    } catch (error) {
        const alreadySaved = error.message?.toLowerCase().includes('already saved');
        if (alreadySaved) {
            savedJobIds.add(jobId);
            if (button) {
                button.textContent = 'Saved';
                button.classList.add('btn-saved');
                button.disabled = true;
            }
            setResultActionMessage(statusEl, 'Already saved to your account.');
            await syncUserActionState(token, { renderSaved: true });
            return;
        }

        if (button) {
            button.disabled = false;
            button.textContent = originalLabel;
        }
        setResultActionMessage(statusEl, error.message || 'Could not save this job.', true);
    }
};

const trackApplicationFromResults = async ({ token, jobId, button, statusEl }) => {
    if (!token) {
        showHomepageActionAuthPrompt();
        return;
    }

    if (!jobId || trackedJobIds.has(jobId)) {
        if (button) {
            button.disabled = true;
            button.textContent = 'Tracked';
            button.classList.add('btn-saved');
        }
        setResultActionMessage(statusEl, 'Already in your applications tracker.');
        return;
    }

    const originalLabel = button?.textContent || 'Track';
    if (button) {
        button.disabled = true;
        button.textContent = 'Tracking...';
    }

    try {
        await requestJson(`${apiBase}/users/applications`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify({
                job_id: jobId,
                application_source: 'homepage_search',
            }),
        });
        trackedJobIds.add(jobId);
        if (button) {
            button.textContent = 'Tracked';
            button.classList.add('btn-saved');
        }
        setResultActionMessage(statusEl, 'Added to your applications tracker.');
    } catch (error) {
        const alreadyTracked = error.message?.toLowerCase().includes('already applied');
        if (alreadyTracked) {
            trackedJobIds.add(jobId);
            if (button) {
                button.textContent = 'Tracked';
                button.classList.add('btn-saved');
                button.disabled = true;
            }
            setResultActionMessage(statusEl, 'Already in your applications tracker.');
            return;
        }

        if (button) {
            button.disabled = false;
            button.textContent = originalLabel;
        }
        setResultActionMessage(statusEl, error.message || 'Could not track this application.', true);
    }
};

const loadAccountData = async (token) => {
    try {
        const me = await requestJson(`${apiBase}/auth/me`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        profileName.textContent = me.full_name || '-';
        profileEmail.textContent = me.email || '-';
    } catch (error) {
        if (error.status === 401 || error.status === 403) {
            resetAuthState();
            return;
        }
    }

    try {
        const profile = await requestJson(`${apiBase}/auth/profile`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        currentUserProfile = profile;
        const location = (profile.preferred_locations || [])[0];
        profileLocation.textContent = location || 'Not set';
        renderSkills(profile.skills || {});
    } catch (error) {
        currentUserProfile = null;
        profileLocation.textContent = 'Not set';
        renderSkills({});
    }

    await syncUserActionState(token, { renderSaved: true }).catch(() => {
        savedJobIds = new Set();
        trackedJobIds = new Set();
        renderSavedJobs([]);
    });
    await loadJobAlerts(token).catch(() => {
        renderJobAlerts([]);
    });
};

const renderGuidedResults = (payload, mode) => {
    if (!guidedResults || !guidedResultsGrid || !guidedModeError) return;

    if (mode === 'jobs') {
        guidedResults.hidden = true;
        guidedResultsGrid.innerHTML = '';
        guidedModeError.hidden = true;
        guidedModeError.textContent = '';
        return;
    }

    guidedResults.hidden = false;
    guidedResultsGrid.innerHTML = '';

    const modeError = payload?.mode_error;
    if (modeError) {
        guidedModeError.hidden = false;
        guidedModeError.textContent = modeError;
        return;
    }

    guidedModeError.hidden = true;
    guidedModeError.textContent = '';

    const guidedItems = Array.isArray(payload?.guided_results)
        ? payload.guided_results
        : [];

    if (!guidedItems.length) {
        const empty = document.createElement('article');
        empty.className = 'result-card';
        empty.innerHTML = '<p class="result-meta">No guided insights available yet for this query.</p>';
        guidedResultsGrid.appendChild(empty);
        return;
    }

    guidedItems.forEach((item) => {
        const card = document.createElement('article');
        card.className = 'result-card';

        if (mode === 'explore') {
            const skillTags = (item.top_skills || [])
                .slice(0, 5)
                .map((row) => `<span>${escapeHtml(row.skill_name || '')}</span>`)
                .join(', ');
            const demandCount = item.demand?.count_ads ?? 0;
            const lowConfidence = item.low_confidence
                ? `<div class="result-meta">Limited data (${escapeHtml(item.demand?.count_total_jobs_used || 0)} jobs)</div>`
                : '';
            card.innerHTML = `
                <h3 class="result-title">${escapeHtml(item.role_family || 'Role')}</h3>
                <div class="result-meta">Demand: ${escapeHtml(demandCount)}</div>
                ${lowConfidence}
                <div class="result-meta">Top skills: ${skillTags || 'Not available'}</div>
            `;
        } else if (mode === 'match') {
            const score = Math.round((Number(item.match_score || 0) * 100));
            const missing = (item.missing_skills || []).slice(0, 5).join(', ');
            const starterJobs = (item.starter_jobs || [])
                .slice(0, 3)
                .map((job) => {
                    const href = escapeHtml(safeUrl(job.url));
                    return `<a class="result-link" href="${href}" target="_blank" rel="noopener">${escapeHtml(job.title || 'Starter role')}</a>`;
                })
                .join('<br>');
            card.innerHTML = `
                <h3 class="result-title">${escapeHtml(item.role_family || 'Role')}</h3>
                <div class="result-match">${escapeHtml(score)}% match</div>
                <div class="result-meta">Missing skills: ${escapeHtml(missing || 'None')}</div>
                <div class="result-meta">${starterJobs || 'No starter jobs available.'}</div>
            `;
        } else {
            const gap = (item.skill_gap || []).slice(0, 6).join(', ');
            const shared = (item.shared_skills || []).slice(0, 5).join(', ');
            const jobs = (item.target_jobs || [])
                .slice(0, 3)
                .map((job) => {
                    const href = escapeHtml(safeUrl(job.url));
                    return `<a class="result-link" href="${href}" target="_blank" rel="noopener">${escapeHtml(job.title || 'Target role')}</a>`;
                })
                .join('<br>');
            card.innerHTML = `
                <h3 class="result-title">${escapeHtml(item.target_role || 'Transition role')}</h3>
                <div class="result-match">Difficulty: ${escapeHtml(item.difficulty_proxy || 'Unknown')}</div>
                <div class="result-meta">Skill gap: ${escapeHtml(gap || 'None')}</div>
                <div class="result-meta">Shared skills: ${escapeHtml(shared || 'None')}</div>
                <div class="result-meta">${jobs || 'No target jobs available.'}</div>
            `;
        }

        guidedResultsGrid.appendChild(card);
    });
};

const renderMarketPulseList = (target, items = [], keyName, emptyMessage) => {
    if (!target) return;
    if (!items.length) {
        target.innerHTML = `<p class="panel-note">${escapeHtml(emptyMessage)}</p>`;
        return;
    }
    const maxCount = Math.max(...items.map((item) => Number(item.count || 0)), 1);
    target.innerHTML = items
        .slice(0, 5)
        .map((item) => {
            const count = Number(item.count || 0);
            const share = Number(item.share_pct || 0).toFixed(1);
            const width = Math.max((count / maxCount) * 100, 5).toFixed(1);
            return `
                <div class="market-pulse-row">
                    <div>
                        <strong>${escapeHtml(item[keyName] || 'Unknown')}</strong>
                        <span>${escapeHtml(count)} · ${escapeHtml(share)}%</span>
                    </div>
                    <div class="market-pulse-track" aria-hidden="true">
                        <span style="width: ${escapeHtml(width)}%"></span>
                    </div>
                </div>
            `;
        })
        .join('');
};

const renderMarketPulseChart = (series = []) => {
    if (!marketPulseChart) return;
    if (!series.length) {
        marketPulseChart.innerHTML = '<p class="panel-note">No trend data yet.</p>';
        return;
    }
    const maxCount = Math.max(...series.map((item) => Number(item.job_count || 0)), 1);
    marketPulseChart.innerHTML = series
        .map((item) => {
            const count = Number(item.job_count || 0);
            const height = Math.max((count / maxCount) * 100, 10).toFixed(1);
            return `
                <div class="market-pulse-column">
                    <div class="market-pulse-column-track" aria-hidden="true">
                        <span style="height: ${escapeHtml(height)}%"></span>
                    </div>
                    <strong>${escapeHtml(count)}</strong>
                    <small>${escapeHtml(item.bucket || '--')}</small>
                </div>
            `;
        })
        .join('');
};

const renderMarketPulse = (payload) => {
    if (!marketPulse) return;
    const sample = payload?.sample || {};
    const jobCount = Number(sample.job_count || 0);
    const queryLabel = payload?.query || 'all active jobs';
    if (marketPulseTitle) {
        marketPulseTitle.textContent = payload?.query
            ? `Hiring for ${payload.query}`
            : 'Jobs by month';
    }
    if (marketPulseWindow) {
        marketPulseWindow.textContent = payload
            ? `Last ${payload.window_days} days`
            : 'Unavailable';
    }
    if (marketPulseSummary) {
        marketPulseSummary.innerHTML = `
            <div class="market-pulse-kpi">
                <span>Matched jobs</span>
                <strong>${escapeHtml(jobCount)}</strong>
            </div>
            <div class="market-pulse-kpi">
                <span>Confidence</span>
                <strong>${escapeHtml(sample.confidence_note || 'none')}</strong>
            </div>
            <div class="market-pulse-kpi">
                <span>Scope</span>
                <strong>${escapeHtml(queryLabel)}</strong>
            </div>
        `;
    }
    renderMarketPulseChart(payload?.series || []);
    renderMarketPulseList(marketPulseSkills, payload?.top_skills || [], 'skill', 'No skill data yet.');
    renderMarketPulseList(marketPulseCompanies, payload?.top_companies || [], 'company', 'No company data yet.');
};

const fetchMarketPulse = async (query = '', version = searchVersion) => {
    if (!marketPulse) return;
    const params = new URLSearchParams({
        period: 'monthly',
        window_days: '180',
        limit: '5',
    });
    const cleanedQuery = query.trim();
    if (cleanedQuery) params.set('query', cleanedQuery);
    try {
        const payload = await requestJson(`${apiBase}/analytics/market-pulse?${params.toString()}`);
        if (version === searchVersion) renderMarketPulse(payload);
    } catch (error) {
        if (version !== searchVersion) return;
        renderMarketPulse(null);
        console.error('Failed to load market pulse:', error);
    }
};

const fetchJobMatches = async (token, items) => {
    const params = new URLSearchParams();
    for (const item of items) {
        const id = item.id || item.job_id;
        if (id) params.append('job_ids', id);
    }
    try {
        const data = await requestJson(`${apiBase}/users/job-matches?${params}`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        return new Map(data.matches.map((match) => [match.job_id, match]));
    } catch {
        return new Map();
    }
};

const renderResults = async (items, version, offset, hasMore) => {
    resultsGrid.innerHTML = '';

    if (!items.length) {
        resultsMeta.textContent = 'No matches yet. Try another skill or course.';
        resultsTitle.textContent = 'No results';
        return;
    }

    resultsMeta.textContent = offset || hasMore
        ? `Showing openings ${offset + 1}–${offset + items.length}`
        : `${items.length} opening${items.length === 1 ? '' : 's'} found.`;
    resultsTitle.textContent = activeQuery ? `Jobs for “${activeQuery}”` : 'Latest openings';

    const auth = getAuth();
    const token = auth?.access_token;
    let matchByJobId = new Map();
    if (token) {
        [matchByJobId] = await Promise.all([
            fetchJobMatches(token, items),
            syncUserActionState(token, { version }),
        ]);
        if (version !== searchVersion) return;
    }

    items.forEach((item) => {
        const card = document.createElement('article');
        card.className = 'result-card';
        const jobId = item.id || item.job_id;
        const matchData = jobId ? matchByJobId.get(jobId) : null;
        const company = item.organization || item.org || '';
        const hasName = company && !/^unknown/i.test(company);
        const org = escapeHtml(hasName ? company : 'Employer not listed');
        const initials = hasName
            ? escapeHtml(company.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase())
            : '<svg class="icon" aria-hidden="true" focusable="false"><use href="assets/icons.svg#bag"></use></svg>';
        const location = escapeHtml(
            item.location || item.location_raw || 'Location unspecified'
        );
        const salaryText = item.salary_range
            ? `${item.salary_estimated ? 'Estimated: ' : ''}${item.salary_range}`
            : 'Salary not provided';
        const actionLabel = item.action === 'apply' ? 'Apply' : 'View listing';
        const applyLink = escapeHtml(safeUrl(item.apply_url));
        const hasApplyLink = ['apply', 'listing'].includes(item.action) && applyLink !== '#';
        const matchLabel = matchData
            ? `${Math.round((matchData.fit_score ?? matchData.match_percentage / 100) * 100)} fit score`
            : '';
        const missingSkills = Array.isArray(matchData?.missing_skills)
            ? matchData.missing_skills.slice(0, 2).join(', ')
            : '';
        const missingLabel = missingSkills
            ? ` · Missing: ${missingSkills}`
            : '';

        const skillTags = (item.top_skills || [])
            .slice(0, 3)
            .map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`)
            .join(' ');
        const qualityTag = item.quality_tag
            ? `<span class="quality-tag ${item.high_confidence ? 'high' : 'medium'}">${escapeHtml(item.quality_tag)}</span>`
            : '';
        const dataQualityIssues = Array.isArray(item.data_quality_issues) ? item.data_quality_issues : [];
        const qualityNotes = [];
        if (item.source_quality_tier && item.source_quality_tier !== 'high') {
            qualityNotes.push(`Source: ${item.source_quality_tier}`);
        }
        if (item.location_confidence && item.location_confidence !== 'high') {
            qualityNotes.push(`Location: ${item.location_confidence} confidence`);
        }
        if (dataQualityIssues.includes('duplicate_candidate')) {
            qualityNotes.push('Possible duplicate');
        }
        if (dataQualityIssues.includes('listing_page')) {
            qualityNotes.push('Listing-style title');
        }
        const contractLabel = item.contract_type
            ? escapeHtml(item.contract_type)
            : '';
        const published = new Date(item.posted_at || '');
        const hasPublisherDate = !Number.isNaN(published.getTime());
        const date = hasPublisherDate ? published : new Date(item.first_seen || '');
        const postedLabel = Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString('en-KE', {
            day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
        });
        const canPersist = Boolean(token && Number.isInteger(jobId) && jobId > 0);
        const isSaved = canPersist && savedJobIds.has(jobId);
        const isTracked = canPersist && trackedJobIds.has(jobId);
        const actionsHtml = [
            hasApplyLink
                ? `<a class="solid-btn btn-sm" href="${applyLink}" target="_blank" rel="noopener">${actionLabel} <svg class="icon" aria-hidden="true" focusable="false"><use href="assets/icons.svg#external"></use></svg><span class="sr-only"> in a new tab</span></a>`
                : '',
            canPersist
                ? `<button type="button" class="ghost-btn btn-sm js-save-job ${isSaved ? 'btn-saved' : ''}" ${isSaved ? 'disabled' : ''}>${isSaved ? 'Saved' : 'Save'}</button>`
                : '',
            canPersist
                ? `<button type="button" class="ghost-btn btn-sm js-track-job ${isTracked ? 'btn-saved' : ''}" ${isTracked ? 'disabled' : ''}>${isTracked ? 'Tracked' : 'Track'}</button>`
                : '',
        ].filter(Boolean).join('');

        const matchReason = item.why_match && activeQuery
            ? `<p class="reason">${escapeHtml(item.why_match)}</p>` : '';
        const safeJobId = Number.isInteger(jobId) && jobId > 0 ? jobId : null;
        const detailHref = safeJobId ? `job-detail.html?id=${encodeURIComponent(safeJobId)}` : '';
        const titleText = escapeHtml(item.title || 'Untitled role');
        const titleHtml = detailHref
            ? `<a href="${detailHref}">${titleText}</a>`
            : titleText;
        card.innerHTML = `
            <div class="monogram" aria-hidden="true">${initials}</div>
            <div class="job-info">
                <h3 class="result-title">${titleHtml}</h3>
                <p class="employer">${org}</p>
                <div class="result-meta">
                    <span><svg class="icon" aria-hidden="true" focusable="false"><use href="assets/icons.svg#pin"></use></svg>${location}</span>
                    ${contractLabel ? `<span><svg class="icon" aria-hidden="true" focusable="false"><use href="assets/icons.svg#bag"></use></svg>${contractLabel}</span>` : ''}
                    ${postedLabel ? `<span><svg class="icon" aria-hidden="true" focusable="false"><use href="assets/icons.svg#clock"></use></svg>${hasPublisherDate ? 'Posted' : 'First seen by NextStep'} ${postedLabel}</span>` : ''}
                </div>
                ${item.salary_range ? `<p class="salary">${escapeHtml(salaryText)}</p>` : ''}
                ${matchLabel ? `<p class="result-match">${escapeHtml(matchLabel + missingLabel)}</p>` : ''}
                ${qualityTag || skillTags ? `<div class="result-skills">${qualityTag}${skillTags}</div>` : ''}
                ${matchReason}
                ${qualityNotes.length ? `<p class="quality-notes">${escapeHtml(qualityNotes.join(' · '))}</p>` : ''}
            </div>
            ${actionsHtml ? `<div class="result-actions">${actionsHtml}</div>` : ''}
            ${canPersist ? '<p class="result-action-status" role="status"></p>' : ''}
        `;

        if (canPersist) {
            const statusEl = card.querySelector('.result-action-status');
            const saveBtn = card.querySelector('.js-save-job');
            const trackBtn = card.querySelector('.js-track-job');

            saveBtn?.addEventListener('click', () => {
                saveJobFromResults({ token, jobId, button: saveBtn, statusEl }).catch((error) => {
                    setResultActionMessage(statusEl, error.message || 'Could not save this job.', true);
                });
            });
            trackBtn?.addEventListener('click', () => {
                trackApplicationFromResults({ token, jobId, button: trackBtn, statusEl }).catch((error) => {
                    setResultActionMessage(statusEl, error.message || 'Could not track this application.', true);
                });
            });
        }

        resultsGrid.appendChild(card);
    });
};

const renderAggregates = (payload) => {
    if (!payload || !resultsFilters) return;

    const roleFamilies = Array.isArray(payload.role_families) ? payload.role_families : [];
    const seniorityBuckets = Array.isArray(payload.seniority_buckets) ? payload.seniority_buckets : [];
    const counties = Array.isArray(payload.counties_hiring) ? payload.counties_hiring : [];
    const sectors = Array.isArray(payload.sectors_hiring) ? payload.sectors_hiring : [];

    const count = Object.keys(currentSearchFilters()).length;
    filterCount.textContent = count ? `Filters (${count})` : 'Filters';
    filterToggle.hidden = false;
    resultsFilters.hidden = filterToggle.getAttribute?.('aria-expanded') !== 'true';

    const makeChip = ({ label, pressed, onClick }) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'chip';
        btn.setAttribute('aria-pressed', pressed ? 'true' : 'false');
        btn.textContent = label;
        btn.addEventListener('click', onClick);
        return btn;
    };

    const renderFacet = (el, items, labelKey, selected, onSelect, onClear) => {
        if (!el) return;
        el.innerHTML = '';
        if (!items.length && !selected) { el.closest('.filter-block')?.classList.add('empty'); return; }
        el.closest('.filter-block')?.classList.remove('empty');
        el.appendChild(makeChip({ label: 'All', pressed: !selected, onClick: onClear }));
        if (selected && !items.some((row) => row[labelKey] === selected)) {
            el.appendChild(makeChip({ label: selected, pressed: true, onClick: onClear }));
        }
        items.slice(0, 20).forEach((row) => {
            const value = row[labelKey];
            el.appendChild(makeChip({
                label: `${value} (${row.count_ads})`,
                pressed: selected === value,
                onClick: () => onSelect(value),
            }));
        });
    };

    renderFacet(roleFamilyClustersEl, roleFamilies, 'role_family', selectedRoleFamily,
        (v) => { selectedRoleFamily = v; fetchResults(); },
        () => { selectedRoleFamily = null; fetchResults(); }
    );
    const setSeniority = (value) => {
        if (value && !Array.from(seniorityFilter.options).some((opt) => opt.value === value)) {
            seniorityFilter.add(new Option(value, value));
        }
        seniorityFilter.value = value;
        fetchResults();
    };
    renderFacet(seniorityClustersEl, seniorityBuckets, 'seniority', seniorityFilter.value,
        setSeniority, () => setSeniority('')
    );
    renderFacet(countyClustersEl, counties, 'county', selectedCounty,
        (v) => { selectedCounty = v; fetchResults(); },
        () => { selectedCounty = null; fetchResults(); }
    );
    renderFacet(sectorClustersEl, sectors, 'sector', selectedSector,
        (v) => { selectedSector = v; fetchResults(); },
        () => { selectedSector = null; fetchResults(); }
    );

    if (qualityClustersEl) {
        qualityClustersEl.innerHTML = '';
        qualityClustersEl.appendChild(makeChip({
            label: 'All quality',
            pressed: !highConfidenceOnly,
            onClick: () => { highConfidenceOnly = false; fetchResults(); },
        }));
        qualityClustersEl.appendChild(makeChip({
            label: 'High confidence only',
            pressed: highConfidenceOnly,
            onClick: () => { highConfidenceOnly = true; fetchResults(); },
        }));
    }
};

const fetchResults = async (offset = 0, initial = false) => {
    const query = searchInput.value.trim();

    const version = ++searchVersion;
    if (query !== activeQuery) {
        selectedRoleFamily = selectedCounty = selectedSector = null;
        highConfidenceOnly = false;
        activeQuery = query;
        offset = 0;
    }
    searchPages.hidden = true;
    resultsGrid.innerHTML = '';
    resultsMeta.textContent = 'Searching...';
    resultsTitle.textContent = 'Finding matches';
    updateSearchAlertButtonVisibility();
    clearSearch.hidden = !(query || Object.keys(currentSearchFilters()).length);
    resultsGrid.setAttribute('aria-busy', 'true');
    fetchMarketPulse(query, version);

    const params = new URLSearchParams({
        q: query, limit: pageSize, offset, ...currentSearchFilters(),
    });
    if (currentGuidedMode !== 'jobs' && query) {
        params.append('mode', currentGuidedMode);
        if (currentUserProfile?.skills && !params.get('skills')) {
            const profileSkills = Object.keys(currentUserProfile.skills);
            if (profileSkills.length) params.append('skills', profileSkills.join(','));
        }
        if (currentUserProfile?.education) {
            params.append('education', currentUserProfile.education);
        }
        if (currentUserProfile?.current_role) {
            params.append('current_role', currentUserProfile.current_role);
        }
    }

    try {
        const token = getAuth()?.access_token;
        const options = currentGuidedMode !== 'jobs' && token
            ? { headers: { Authorization: `Bearer ${token}` } }
            : {};
        const payload = await requestJson(`${apiBase}/search?${params}`, options);
        if (version !== searchVersion) return;
        const rawItems = Array.isArray(payload?.results)
            ? payload.results.filter((item) => item.id || item.job_id)
            : [];
        renderGuidedResults(payload, currentGuidedMode);
        renderAggregates(payload);
        await renderResults(rawItems, version, offset, payload.has_more);
        if (version !== searchVersion) return;
        pageOffset = offset;
        previousPage.disabled = offset === 0;
        nextPage.disabled = !payload.has_more;
        searchPages.hidden = !offset && !payload.has_more;
        updateSearchAlertButtonVisibility();
        if (!initial && resultsFilters.hidden) {
            resultsTitle.focus?.({ preventScroll: true });
            document.getElementById('results').scrollIntoView({ block: 'start' });
        }
    } catch (error) {
        if (version !== searchVersion) return;
        resultsMeta.textContent = 'We could not load jobs. Please retry your search.';
        resultsTitle.textContent = 'Search unavailable';
        resultsGrid.innerHTML = '';
        renderGuidedResults({ guided_results: null, mode_error: null }, 'jobs');
        if (resultsFilters) resultsFilters.hidden = true;
        updateSearchAlertButtonVisibility();
        filterToggle.hidden = true;
        const retry = document.createElement('button');
        retry.className = 'ghost-btn';
        retry.textContent = 'Try again';
        retry.addEventListener('click', () => fetchResults(offset));
        resultsGrid.appendChild(retry);
    } finally {
        if (version === searchVersion) resultsGrid.setAttribute('aria-busy', 'false');
    }
};

filterToggle.addEventListener('click', () => {
    resultsFilters.hidden = !resultsFilters.hidden;
    filterToggle.setAttribute('aria-expanded', String(!resultsFilters.hidden));
});
clearSearch.addEventListener('click', () => {
    searchInput.value = locationFilter.value = seniorityFilter.value = '';
    selectedRoleFamily = selectedCounty = selectedSector = null;
    highConfidenceOnly = false;
    setGuidedMode('jobs', { refresh: false });
    filterToggle.setAttribute('aria-expanded', 'false');
    fetchResults();
});

previousPage.addEventListener('click', () => fetchResults(Math.max(0, pageOffset - pageSize)));
nextPage.addEventListener('click', () => fetchResults(pageOffset + pageSize));
seniorityFilter.addEventListener('change', () => {
    fetchResults();
});
locationFilter.addEventListener('input', () => { searchPages.hidden = true; });

form.addEventListener('submit', (event) => {
    event.preventDefault();
    fetchResults();
});

focusSearchBtn.addEventListener('click', () => {
    searchInput.focus();
});

document.addEventListener('DOMContentLoaded', () => {
    const params = new URLSearchParams(window.location.search);
    searchInput.value = params.get('q') || searchInput.value;
    activeQuery = searchInput.value.trim();
    selectedCounty = params.get('county');
    selectedSector = params.get('sector');
    fetchResults(0, !(selectedCounty || selectedSector || activeQuery));
});

const chips = document.querySelectorAll('.chips .chip');
chips.forEach((chip) => {
    chip.addEventListener('click', () => {
        searchInput.value = chip.dataset.query || '';
        fetchResults();
    });
});

guidedModeButtons.forEach((button) => {
    button.addEventListener('click', () => {
        setGuidedMode(button.dataset.guidedMode || 'jobs');
    });
});

saveSearchAlertBtn?.addEventListener('click', () => {
    const auth = getAuth();
    if (!auth?.access_token) {
        openAuthModal('signin');
        setAuthError(signinError, 'Sign in to save job alerts.');
        return;
    }

    populateJobAlertDraft();
    setAccountTab('alerts');
    setJobAlertStatus('');
    accountSection.hidden = false;
    accountSection.scrollIntoView({ behavior: 'smooth' });
});

authOpenButtons.forEach((button) => {
    button.addEventListener('click', () => openAuthModal(button.dataset.authOpen));
});

authCloseButtons.forEach((button) => {
    button.addEventListener('click', closeAuthModal);
});

authTabs.forEach((tab) => {
    tab.addEventListener('click', () => setAuthView(tab.dataset.authTab));
});

signinForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const submit = signinForm.querySelector('button[type="submit"]');
    if (submit.disabled) return;
    submit.disabled = true;
    setAuthError(signinError, '');
    const email = document.getElementById('signinEmail').value.trim();
    const password = document.getElementById('signinPassword').value;

    const body = new URLSearchParams();
    body.set('username', email);
    body.set('password', password);

    try {
        const data = await requestJson(`${apiBase}/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body,
        });
        saveAuth(data);
        closeAuthModal();
        redirectAfterAuth(data.user);
    } catch (error) {
        setAuthError(signinError, error.message);
    } finally {
        submit.disabled = false;
    }
});

signupForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const submit = signupForm.querySelector('button[type="submit"]');
    if (submit.disabled) return;
    submit.disabled = true;
    setAuthError(signupError, '');
    const payload = {
        full_name: document.getElementById('signupName').value.trim(),
        email: document.getElementById('signupEmail').value.trim(),
        password: document.getElementById('signupPassword').value,
    };
    const location = document.getElementById('signupLocation').value.trim();
    payload.preferred_locations = location ? [location] : [];
    payload.skills = parseSkills(document.getElementById('signupSkills').value);

    try {
        const data = await requestJson(`${apiBase}/auth/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        saveAuth(data);
        closeAuthModal();
        redirectAfterAuth(data.user);
    } catch (error) {
        setAuthError(signupError, error.message);
    } finally {
        submit.disabled = false;
    }
});

resetRequestForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    setResetMessage('');
    const email = document.getElementById('resetEmail').value.trim();
    try {
        const data = await requestJson(`${apiBase}/auth/forgot-password`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email }),
        });
        setResetMessage(data.reset_token
            ? `Reset token (dev): ${data.reset_token}`
            : data.message || 'If your account exists, check your inbox for a reset link.');
    } catch (error) {
        setResetMessage(error.message, true);
    }
});

resetConfirmForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    setResetMessage('');
    const token = document.getElementById('resetToken').value.trim();
    const newPassword = document.getElementById('resetNewPassword').value;
    try {
        await requestJson(`${apiBase}/auth/reset-password`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token, new_password: newPassword }),
        });
        setAuthView('signin');
        signinError.classList.add('success');
        signinError.textContent = 'Password updated. You can sign in now.';
    } catch (error) {
        setResetMessage(error.message, true);
    }
});

googleButtons.forEach((button) => {
    button.addEventListener('click', async () => {
        const view = button.closest('.auth-view');
        const context = view && view.id === 'authSignup'
            ? {
                location: document.getElementById('signupLocation').value,
                skills: parseSkills(document.getElementById('signupSkills').value),
            }
            : null;
        try {
            await startGoogleAuth(context);
        } catch (error) {
            const targetError = view && view.id === 'authSignup' ? signupError : signinError;
            setAuthError(targetError, error.message);
        }
    });
});

logoutBtn.addEventListener('click', async () => {
    logoutBtn.disabled = true;
    const result = await session.signOut();
    logoutBtn.disabled = false;
    if (!result.ok) {
        window.alert(result.message);
        return;
    }
    ++searchVersion;
    resetAuthState();
    resultsGrid.innerHTML = '';
    searchPages.hidden = true;
    resultsMeta.textContent = 'Search again to see public results.';
    resultsTitle.textContent = 'Signed out';
    closeUserMenu();
});

const bootstrapAuth = async () => {
    const existingAuth = getAuth();
    if (!existingAuth || !existingAuth.access_token) {
        setAuthState(null);
        return;
    }

    try {
        const me = await requestJson(`${apiBase}/auth/me`, {
            headers: { Authorization: `Bearer ${existingAuth.access_token}` },
        });
        const current = getAuth();
        if (!current || (current.user?.id && current.user.id !== me.id)) return;
        saveAuth({ ...current, user: me });
        setAuthState(me);
        await loadAccountData(current.access_token);
    } catch (error) {
        if (error.status === 401 || error.status === 403) {
            resetAuthState();
            return;
        }
        if (existingAuth.user) {
            setAuthState(existingAuth.user);
        } else {
            setAuthState(null);
        }
    }
};

bootstrapAuth().then(() => {
    const params = new URLSearchParams(window.location.search);
    const next = safeLocalDestination(params.get('next'));
    const authView = params.get('auth');
    if ((authView === 'signin' || authView === 'signup' || next) && !getAuth()?.access_token) {
        openAuthModal(authView === 'signup' ? 'signup' : 'signin');
    }
    if (window.location.hash === '#alerts' && getAuth()?.access_token) {
        setAccountTab('alerts');
        accountSection.scrollIntoView();
    }
});

const closeUserMenu = () => {
    userMenuBtn.setAttribute('aria-expanded', 'false');
    userDropdown.classList.remove('active');
};
document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && userDropdown.classList.contains('active')) {
        closeUserMenu();
        userMenuBtn.focus();
    }
});
userMenuBtn.addEventListener('click', () => {
    userMenuBtn.setAttribute('aria-expanded', String(userDropdown.classList.toggle('active')));
});

const closeMenuOutside = (event) => {
    if (!userDropdown.contains(event.target) && !userMenuBtn.contains(event.target)) {
        closeUserMenu();
    }
};
document.addEventListener('click', closeMenuOutside);
document.addEventListener('focusin', closeMenuOutside);

accountTabs.forEach((button) => {
    button.addEventListener('click', () => {
        setAccountTab(button.dataset.accountTab);
        accountSection.scrollIntoView({ behavior: 'smooth' });
        closeUserMenu();
    });
});

dropdownTabs.forEach((button) => {
    button.addEventListener('click', () => {
        setAccountTab(button.dataset.accountTab);
        accountSection.scrollIntoView({ behavior: 'smooth' });
        closeUserMenu();
    });
});

jobAlertForm?.addEventListener('input', () => renderJobAlertPreview(null));

jobAlertPreviewBtn?.addEventListener('click', async () => {
    const auth = getAuth();
    if (!auth?.access_token) {
        openAuthModal('signin');
        setAuthError(signinError, 'Sign in to preview job alert matches.');
        return;
    }

    const { query, filters, frequency } = collectJobAlertCriteria();
    if (!query) {
        setJobAlertStatus('Enter a search query before previewing matches.', true);
        return;
    }

    setJobAlertStatus('');
    const originalLabel = jobAlertPreviewBtn.textContent || 'Preview matches';
    jobAlertPreviewBtn.disabled = true;
    jobAlertPreviewBtn.textContent = 'Checking...';
    renderJobAlertPreview(null);

    try {
        const payload = await requestJson(`${apiBase}/users/job-alerts/preview`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${auth.access_token}`,
            },
            body: JSON.stringify({ query, filters, frequency }),
        });
        const latest = collectJobAlertCriteria();
        const current = getAuth();
        if (latest.query === query && latest.frequency === frequency &&
            JSON.stringify(latest.filters) === JSON.stringify(filters) &&
            (auth.access_token === current?.access_token ||
             (auth.user?.id && auth.user.id === current?.user?.id))) renderJobAlertPreview(payload);
    } catch (error) {
        renderJobAlertPreview(null);
        setJobAlertStatus(error.message || 'Could not preview matches.', true);
    } finally {
        jobAlertPreviewBtn.disabled = false;
        jobAlertPreviewBtn.textContent = originalLabel;
    }
});

jobAlertForm?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const auth = getAuth();
    if (!auth?.access_token) {
        openAuthModal('signin');
        setAuthError(signinError, 'Sign in to create job alerts.');
        return;
    }

    const { query, filters, frequency } = collectJobAlertCriteria();
    const name = jobAlertName?.value.trim() || buildAlertNameFromSearch();
    if (!query) {
        setJobAlertStatus('Enter a search query before creating an alert.', true);
        return;
    }

    setJobAlertStatus('');
    const submitBtn = jobAlertForm.querySelector('button[type="submit"]');
    const originalLabel = submitBtn?.textContent || 'Create alert';
    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Saving...';
    }

    try {
        const emailEnabled = jobAlertEmail?.checked === true;
        await requestJson(`${apiBase}/users/job-alerts`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${auth.access_token}`,
            },
            body: JSON.stringify({
                name,
                query,
                filters,
                frequency,
                delivery_methods: emailEnabled ? ['email'] : [],
                email_opt_in: emailEnabled,
            }),
        });
        if (jobAlertEmail) jobAlertEmail.checked = false;
        setJobAlertStatus('Job alert created.');
        renderJobAlertPreview(null);
        await loadJobAlerts(auth.access_token);
    } catch (error) {
        setJobAlertStatus(error.message || 'Could not create alert.', true);
    } finally {
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = originalLabel;
        }
    }
});

jobAlertsList?.addEventListener('click', async (event) => {
    const emailButton = event.target.closest('.js-alert-email');
    if (emailButton) {
        const token = getAuth()?.access_token;
        if (!token) return openAuthModal('signin');
        emailButton.disabled = true;
        const enabled = emailButton.dataset.enable === 'true';
        try {
            await requestJson(`${apiBase}/users/job-alerts/${Number(emailButton.dataset.alertId)}/email`, {
                method: 'PUT',
                headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled }),
            });
            setJobAlertStatus(enabled ? 'Email requested for your verified address.' : 'Unsubscribed from email.');
            await loadJobAlerts(token);
        } catch (error) {
            setJobAlertStatus(error.message || 'Could not change email delivery.', true);
        } finally {
            emailButton.disabled = false;
        }
        return;
    }
    const toggleButton = event.target.closest('.js-toggle-alert');
    if (toggleButton) {
        const auth = getAuth();
        if (!auth?.access_token) {
            openAuthModal('signin');
            setAuthError(signinError, 'Sign in to manage job alerts.');
            return;
        }
        const alertId = Number(toggleButton.dataset.alertId);
        if (!alertId) return;
        const resume = toggleButton.dataset.nextActive === 'true';
        const originalLabel = toggleButton.textContent;
        toggleButton.disabled = true;
        toggleButton.textContent = resume ? 'Resuming...' : 'Pausing...';
        setJobAlertStatus('');

        const endpoint = resume
            ? `${apiBase}/users/job-alerts/${alertId}/resume`
            : `${apiBase}/users/job-alerts/${alertId}/pause`;
        try {
            await requestJson(endpoint, {
                method: 'POST',
                headers: { Authorization: `Bearer ${auth.access_token}` },
            });
            setJobAlertStatus(resume ? 'Job alert resumed.' : 'Job alert paused.');
            await loadJobAlerts(auth.access_token);
        } catch (error) {
            toggleButton.disabled = false;
            toggleButton.textContent = originalLabel;
            setJobAlertStatus(error.message || 'Could not update alert.', true);
        }
        return;
    }

    const button = event.target.closest('.js-delete-alert');
    if (!button) return;

    const auth = getAuth();
    if (!auth?.access_token) {
        openAuthModal('signin');
        setAuthError(signinError, 'Sign in to manage job alerts.');
        return;
    }

    const alertId = Number(button.dataset.alertId);
    if (!alertId) return;

    const originalLabel = button.textContent;
    button.disabled = true;
    button.textContent = 'Deleting...';
    setJobAlertStatus('');

    try {
        await requestJson(`${apiBase}/users/job-alerts/${alertId}`, {
            method: 'DELETE',
            headers: { Authorization: `Bearer ${auth.access_token}` },
        });
        setJobAlertStatus('Job alert deleted.');
        await loadJobAlerts(auth.access_token);
    } catch (error) {
        button.disabled = false;
        button.textContent = originalLabel;
        setJobAlertStatus(error.message || 'Could not delete alert.', true);
    }
});
