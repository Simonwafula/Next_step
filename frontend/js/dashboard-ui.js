const dashboardApp = document.getElementById('dashboardApp');
const dashboardGate = document.getElementById('dashboardGate');
const dashboardGreeting = document.getElementById('dashboardGreeting');
const dashboardPlan = document.getElementById('dashboardPlan');
const dashboardUserChip = document.getElementById('dashboardUserChip');

// Dashboard tab navigation
const dashboardTabs = document.querySelectorAll('.dashboard-tab');
const dashboardTabContents = document.querySelectorAll('.dashboard-tab-content');

const profileCompleteness = document.getElementById('profileCompleteness');
const profileLocationHint = document.getElementById('profileLocationHint');

const recommendationsList = document.getElementById('recommendationsList');
const savedJobsList = document.getElementById('savedJobsList');
const applicationsList = document.getElementById('applicationsList');
const notificationsList = document.getElementById('notificationsList');
const markAllNotificationsRead = document.getElementById('markAllNotificationsRead');
const notificationStatus = document.getElementById('notificationStatus');
const marketPulseList = document.getElementById('marketPulseList');
const roleEvolutionList = document.getElementById('roleEvolutionList');

const adviceForm = document.getElementById('adviceForm');
const adviceQuery = document.getElementById('adviceQuery');
const adviceResponse = document.getElementById('adviceResponse');
const upgradeBtn = document.getElementById('upgradeBtn');
const dashboardGateMessage = document.getElementById('dashboardGateMessage');
const dashboardSignOut = document.getElementById('dashboardSignOut');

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

const { escapeHtml, safeUrl } = window.NEXTSTEP_SANITIZE || {
    escapeHtml: (value) => String(value ?? ''),
    safeUrl: (value) => (value ? String(value) : '#'),
};

const session = window.NEXTSTEP_SESSION.createSession({ apiBase });
const { requestJson } = session;

const getAuth = () => session.getAuth();

const setPaidVisibility = (isPaid) => {
    document.querySelectorAll('[data-paid-only]').forEach((el) => {
        el.hidden = !isPaid;
    });
    document.querySelectorAll('[data-free-only]').forEach((el) => {
        el.hidden = isPaid;
    });
};

const showGate = (message) => {
    dashboardGate.hidden = false;
    if (dashboardGateMessage) {
        dashboardGateMessage.textContent = message || '';
    }
};

function editProfile() {
    switchDashboardTab('profile');
    const form = document.getElementById('profileEditPanel');
    if (form) {
        form.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
}

function setupAlerts() {
    window.location.href = 'index.html#alerts';
}

function viewActivity() {
    const section = document.getElementById('activityFeedList');
    if (section) {
        section.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
    }
    window.location.href = 'dashboard.html';
}

window.editProfile = editProfile;
window.setupAlerts = setupAlerts;
window.viewActivity = viewActivity;

const renderList = (target, items, emptyMessage) => {
    if (!items.length) {
        target.innerHTML = `<p class="panel-note">${escapeHtml(emptyMessage)}</p>`;
        return;
    }
    target.innerHTML = items
        .map(
            (item) => {
                const title = escapeHtml(item.title);
                const subtitle = escapeHtml(item.subtitle);
                const href = item.link ? escapeHtml(safeUrl(item.link)) : '';
                return `
                <div class="data-row">
                    <div>
                        <strong>${title}</strong>
                        <span>${subtitle}</span>
                    </div>
                    ${item.link ? `<a class="result-link" href="${href}" target="_blank" rel="noopener">Open</a>` : ''}
                </div>
            `;
            }
        )
        .join('');
};

const setNotificationStatus = (message, isError = false) => {
    if (!notificationStatus) return;
    notificationStatus.textContent = message || '';
    notificationStatus.classList.toggle('auth-error', Boolean(isError));
};

const deliveryStatusText = (status, deliveredVia) => {
    const labels = [];
    const statusMap = status && typeof status === 'object' ? status : {};
    const via = Array.isArray(deliveredVia) ? deliveredVia : [];
    if (statusMap.in_app === 'sent' || via.includes('in_app')) labels.push('In-app');
    if (statusMap.email === 'sent') labels.push('Email sent');
    else if (statusMap.email === 'not_configured') labels.push('Email not configured');
    else if (statusMap.email === 'failed') labels.push('Email failed');
    else if (statusMap.email === 'no_recipient') labels.push('Email skipped');
    if (statusMap.whatsapp === 'sent') labels.push('WhatsApp sent');
    else if (statusMap.whatsapp === 'not_configured') labels.push('WhatsApp not configured');
    else if (statusMap.whatsapp === 'failed') labels.push('WhatsApp failed');
    else if (statusMap.whatsapp === 'no_recipient') labels.push('WhatsApp skipped');
    return labels.join(' · ');
};

const formatNotificationDate = (value) => {
    if (!value) return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    return date.toLocaleString();
};

const renderNotifications = (items) => {
    if (!notificationsList) return;
    const notes = Array.isArray(items) ? items : [];
    const unreadCount = notes.filter((item) => !item.is_read).length;
    if (markAllNotificationsRead) {
        markAllNotificationsRead.hidden = unreadCount === 0;
        markAllNotificationsRead.disabled = false;
        markAllNotificationsRead.textContent = unreadCount
            ? `Mark all read (${unreadCount})`
            : 'Mark all read';
    }
    if (!notes.length) {
        notificationsList.innerHTML = `<p class="panel-note">${escapeHtml('No notifications yet.')}</p>`;
        return;
    }
    notificationsList.innerHTML = notes
        .map((item) => {
            const id = escapeHtml(String(item.id ?? ''));
            const unread = !item.is_read;
            const title = escapeHtml(item.title || 'Update');
            const message = escapeHtml(item.message || '');
            const created = escapeHtml(formatNotificationDate(item.created_at));
            const delivery = escapeHtml(deliveryStatusText(item.delivery_status, item.delivered_via));
            const meta = [created, delivery].filter(Boolean).join(' · ');
            return `
                <div class="data-row notification-row${unread ? ' is-unread' : ''}" data-notification-id="${id}">
                    <div>
                        <strong>${unread ? '<span class="notification-unread">Unread</span> ' : ''}${title}</strong>
                        <span class="notification-message">${message}</span>
                        ${meta ? `<span class="notification-meta">${meta}</span>` : ''}
                    </div>
                    ${unread ? `<button type="button" class="ghost-btn btn-sm js-notification-read" data-notification-id="${id}">Mark read</button>` : ''}
                </div>
            `;
        })
        .join('');
};

const refreshNotifications = async (token) => {
    const payload = await requestJson(`${apiBase}/users/notifications?limit=20`, {
        headers: { Authorization: `Bearer ${token}` },
    }).catch(() => ({ notifications: [] }));
    renderNotifications(payload.notifications || []);
};

notificationsList?.addEventListener('click', async (event) => {
    const button = event.target?.closest?.('.js-notification-read');
    if (!button) return;
    const auth = getAuth();
    if (!auth?.access_token) {
        setNotificationStatus('Sign in again to update notifications.', true);
        return;
    }
    const notificationId = Number(button.dataset.notificationId);
    if (!notificationId) return;
    button.disabled = true;
    setNotificationStatus('');
    try {
        await requestJson(`${apiBase}/users/notifications/${notificationId}/read`, {
            method: 'PUT',
            headers: { Authorization: `Bearer ${auth.access_token}` },
        });
        await refreshNotifications(auth.access_token);
        setNotificationStatus('Notification marked as read.');
    } catch (error) {
        button.disabled = false;
        setNotificationStatus(error.message || 'Could not mark notification as read.', true);
    }
});

markAllNotificationsRead?.addEventListener('click', async () => {
    const auth = getAuth();
    if (!auth?.access_token) {
        setNotificationStatus('Sign in again to update notifications.', true);
        return;
    }
    const button = markAllNotificationsRead;
    button.disabled = true;
    setNotificationStatus('');
    try {
        await requestJson(`${apiBase}/users/notifications/mark-all-read`, {
            method: 'PUT',
            headers: { Authorization: `Bearer ${auth.access_token}` },
        });
        await refreshNotifications(auth.access_token);
        setNotificationStatus('All notifications marked as read.');
    } catch (error) {
        button.disabled = false;
        setNotificationStatus(error.message || 'Could not mark notifications as read.', true);
    }
});

const loadBetaProgress = async (token, email) => {
    const betaPanel = document.getElementById('betaProgressPanel');
    if (!betaPanel) return;

    try {
        // Only the signed-in participant's own progress is available (AUD-02).
        const betaUser = await requestJson(`${apiBase}/beta/me`);

        if (!betaUser) {
            betaPanel.style.display = 'none';
            return;
        }

        betaPanel.style.display = 'block';

        const signupDate = new Date(betaUser.signed_up_at);
        const endDate = new Date(signupDate);
        endDate.setDate(endDate.getDate() + 30);
        const today = new Date();
        const daysRemaining = Math.max(0, Math.ceil((endDate - today) / (1000 * 60 * 60 * 24)));

        let engagementScore = 0;
        if (betaUser.profile_completed) engagementScore += 25;
        if (betaUser.jobs_viewed > 0) engagementScore += 20;
        if (betaUser.jobs_saved > 0) engagementScore += 25;
        if (betaUser.jobs_applied > 0) engagementScore += 30;

        document.getElementById('betaDaysRemaining').textContent = daysRemaining;
        document.getElementById('betaEngagementScore').textContent = `${engagementScore}%`;
        document.getElementById('betaProfileStatus').textContent = betaUser.profile_completed ? '✅ Complete' : '⏳ Pending';
        document.getElementById('betaJobsViewed').textContent = betaUser.jobs_viewed || 0;
        document.getElementById('betaApplications').textContent = betaUser.jobs_applied || 0;

    } catch (error) {
        console.log('Not a beta user:', error);
        betaPanel.style.display = 'none';
    }
};

const renderProfileChecklist = (profile, me) => {
    const checklistContainer = document.getElementById('profileChecklistList');
    if (!checklistContainer) return;

    const checklist = [
        { label: 'Basic Info', completed: me?.full_name && me?.email },
        { label: 'Current or target role', completed: profile?.current_role },
        { label: 'Career goals', completed: profile?.career_goals },
        { label: 'Location', completed: profile?.preferred_locations?.length > 0 },
        { label: 'Skills', completed: Object.keys(profile?.skills || {}).length > 0 },
        { label: 'Education', completed: profile?.education?.length > 0 },
        { label: 'Work Experience', completed: profile?.experience_level },
    ];

    const percentage = Math.round(profile?.profile_completeness || 0);
    const pctEl = document.getElementById('profileCompletionPctPlan');
    if (pctEl) pctEl.textContent = `${percentage}% complete`;

    const html = checklist.map(item => `
        <button type="button" class="checklist-row" data-edit-profile>
            <strong>${escapeHtml(item.label)}</strong>
            <span>${item.completed ? 'Completed' : 'Add details'}</span>
        </button>
    `).join('');

    checklistContainer.innerHTML = html;
};

const loadActivityFeed = async (token) => {
    const activityContainer = document.getElementById('activityFeedList');
    if (!activityContainer) return;

    try {
        const data = await requestJson(`${apiBase}/users/activity?limit=10`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        const activities = data.activities || [];

        if (activities.length === 0) {
            activityContainer.innerHTML = '<p class="panel-placeholder">No recent activity. Start searching for jobs!</p>';
            return;
        }

        const html = activities.map(item => {
            const timeAgo = item.time ? _relativeTime(item.time) : '';
            return `
                <div class="data-row">
                    <div style="display: flex; align-items: center; gap: 12px;">
                        <div style="font-size: 20px;">${item.icon || '📌'}</div>
                        <div>
                            <strong>${escapeHtml(item.text)}</strong>
                            <span style="font-size: 12px; color: #718096;">${escapeHtml(timeAgo)}</span>
                        </div>
                    </div>
                </div>
            `;
        }).join('');

        activityContainer.innerHTML = html;
    } catch {
        activityContainer.innerHTML = '<p class="panel-placeholder">Could not load activity.</p>';
    }
};

const _relativeTime = (isoString) => {
    const diff = Date.now() - new Date(isoString).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return 'Just now';
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    return `${days}d ago`;
};

const renderMomentumChart = async (token) => {
    const chartContainer = document.getElementById('momentumChart');
    if (!chartContainer) return;

    let data = [0, 0, 0, 0, 0, 0, 0];
    try {
        const resp = await requestJson(`${apiBase}/users/momentum`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        data = (resp.days || []).map(d => d.count);
    } catch { /* fall through to zero bars */ }

    const maxValue = Math.max(...data, 1);

    const bars = data.map((value) => {
        const height = (value / maxValue) * 100;
        const color = height > 70 ? '#48bb78' : height > 40 ? '#ed8936' : '#cbd5e0';

        return `
            <div style="flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end;">
                <div style="
                    width: 100%;
                    height: ${height}%;
                    background: ${color};
                    border-radius: 4px 4px 0 0;
                    transition: all 0.3s;
                    min-height: 8px;
                " title="${value} activities"></div>
            </div>
        `;
    }).join('');

    chartContainer.innerHTML = bars;
};

// Dashboard Tab Switching
const switchDashboardTab = (tabName) => {
    // Update tab buttons
    dashboardTabs.forEach(tab => {
        tab.setAttribute('aria-pressed', String(tab.dataset.tab === tabName));
        if (tab.dataset.tab === tabName) {
            tab.classList.add('active');
        } else {
            tab.classList.remove('active');
        }
    });

    // Update tab content
    dashboardTabContents.forEach(content => {
        if (content.dataset.tabContent === tabName) {
            content.hidden = false;
        } else {
            content.hidden = true;
        }
    });

    // Save current tab to localStorage
    localStorage.setItem('dashboard_active_tab', tabName);
};

// Initialize tab listeners
dashboardTabs.forEach(tab => {
    tab.addEventListener('click', () => {
        switchDashboardTab(tab.dataset.tab);
        history.replaceState(null, '', '#' + tab.dataset.tab);
    });
});

// Restore last active tab on page load
const restoreActiveTab = () => {
    const lastTab = localStorage.getItem('dashboard_active_tab') || 'market-fit';
    const requested = window.location.hash?.slice(1);
    const valid = name => Array.from(dashboardTabs).some(tab => tab.dataset.tab === name);
    switchDashboardTab(valid(requested) ? requested : valid(lastTab) ? lastTab : 'market-fit');
};

// Render enhanced job recommendations with badges
const renderEnhancedRecommendations = (container, recommendations) => {
    if (!recommendations || recommendations.length === 0) {
        container.innerHTML = '<p class="panel-placeholder">No recommendations yet. Complete your profile to get personalized matches.</p>';
        return;
    }

    container.innerHTML = recommendations.map((rec) => {
        const title = escapeHtml(rec.title || 'Job opportunity');
        const company = escapeHtml(rec.company || rec.organization || 'Employer not listed');
        const scores = [[rec.match_score, 'match'], [rec.quality_score, 'quality']]
            .filter(([score]) => Number.isFinite(score))
            .map(([score, label]) => `<span class="score-chip">${Math.round(score * 100)}% ${label}</span>`)
            .join('');
        const badges = rec.badges || [];
        const url = escapeHtml(safeUrl(rec.url));

        const badgeHtml = badges.map(badge => {
            let badgeClass = 'badge-default';
            if (badge === 'High match') badgeClass = 'badge-success';
            else if (badge === 'Good match') badgeClass = 'badge-info';
            else if (badge === 'Verified employer') badgeClass = 'badge-verified';
            else if (badge === 'Closing soon') badgeClass = 'badge-warning';
            else if (badge === 'New') badgeClass = 'badge-new';
            else if (badge === 'Remote') badgeClass = 'badge-remote';
            else if (badge === 'Skill stretch') badgeClass = 'badge-stretch';

            return `<span class="job-badge ${badgeClass}">${escapeHtml(badge)}</span>`;
        }).join('');

        return `
            <div class="job-card">
                <div class="job-card-header">
                    <div>
                        <strong class="job-title">${title}</strong>
                        <span class="job-company">${company}</span>
                    </div>
                    <div class="job-scores">
                        ${scores}
                    </div>
                </div>
                ${badges.length > 0 ? `<div class="job-badges">${badgeHtml}</div>` : ''}
                <div class="job-card-actions">
                    <a href="${url}" target="_blank" rel="noopener" class="solid-btn btn-sm">View job</a>
                    <button class="ghost-btn btn-sm" type="button" data-save-job="${escapeHtml(rec.job_id)}">Save</button>
                </div>
            </div>
        `;
    }).join('');
};

// Save a job via API and show inline feedback
window.saveJob = async (jobId, btn) => {
    const auth = getAuth();
    if (!auth) {
        window.location.href = 'index.html';
        return;
    }
    const originalText = btn ? btn.textContent : null;
    if (btn) { btn.disabled = true; btn.textContent = 'Saving…'; }
    try {
        await requestJson(`${apiBase}/users/saved-jobs`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${auth.access_token}`,
            },
            body: JSON.stringify({ job_id: jobId }),
        });
        if (btn) { btn.textContent = 'Saved ✓'; btn.classList.add('btn-saved'); }
    } catch (error) {
        if (btn) { btn.disabled = false; btn.textContent = originalText || 'Save'; }
        if (error.message && error.message.toLowerCase().includes('already saved')) {
            if (btn) { btn.textContent = 'Already saved'; btn.classList.add('btn-saved'); btn.disabled = true; }
        } else {
            if (btn) { btn.textContent = 'Error – retry'; }
        }
    }
};

// Load and refresh Smart Feed recommendations
window.refreshRecommendations = async () => {
    const auth = getAuth();
    if (!auth) return;

    try {
        const data = await requestJson(`${apiBase}/users/recommendations?limit=20`, {
            headers: { Authorization: `Bearer ${auth.access_token}` },
        });

        const recommendationsList = document.getElementById('recommendationsList');
        if (data.recommendations && data.recommendations.length > 0) {
            renderEnhancedRecommendations(recommendationsList, data.recommendations);

            // Update counts in Smart Feed tab
            const recCountFeed = document.getElementById('recCountFeed');
            if (recCountFeed) recCountFeed.textContent = data.recommendations.length;
        }
    } catch (error) {
        const container = document.getElementById('recommendationsList');
        if (container) {
            container.innerHTML = `<p class="panel-placeholder">${escapeHtml(error.message || 'Could not load recommendations. Please retry.')}</p>`;
        }
    }
};

// Load and render Market Fit data
const loadMarketFit = async (token) => {
    try {
        const data = await requestJson(`${apiBase}/users/market-fit`, {
            headers: { Authorization: `Bearer ${token}` },
        });

        // Update match distribution
        document.getElementById('strongMatchCount').textContent = data.match_distribution.strong || 0;
        document.getElementById('closeMatchCount').textContent = data.match_distribution.close || 0;
        document.getElementById('pivotMatchCount').textContent = data.match_distribution.pivot || 0;

        // Render missing skills
        const missingSkillsList = document.getElementById('missingSkillsList');
        if (data.missing_skills && data.missing_skills.length > 0) {
            renderList(
                missingSkillsList,
                data.missing_skills.map((skill) => ({
                    title: skill.name,
                    subtitle: `${skill.demand_count} jobs mention this (${skill.percentage}% of market)`,
                    link: `index.html?q=${encodeURIComponent(skill.name)}`,
                })),
                'No missing skills identified. You\'re well-prepared!'
            );
        } else {
            missingSkillsList.innerHTML = '<p class="panel-placeholder">Complete your profile to see skill recommendations</p>';
        }

        // Render top counties
        const topCountiesList = document.getElementById('topCountiesList');
        if (data.top_counties && data.top_counties.length > 0) {
            renderList(
                topCountiesList,
                data.top_counties.map((county) => ({
                    title: county.name,
                    subtitle: `${county.count} jobs`,
                    link: `index.html?q=&county=${encodeURIComponent(county.name)}`,
                })),
                'No location data available'
            );
        } else {
            topCountiesList.innerHTML = '<p class="panel-placeholder">No location data available</p>';
        }

        // Render top industries
        const topIndustriesList = document.getElementById('topIndustriesList');
        if (data.top_industries && data.top_industries.length > 0) {
            renderList(
                topIndustriesList,
                data.top_industries.map((industry) => ({
                    title: industry.name,
                    subtitle: `${industry.count} jobs`,
                    link: `index.html?q=&sector=${encodeURIComponent(industry.name)}`,
                })),
                'No industry data available'
            );
        } else {
            topIndustriesList.innerHTML = '<p class="panel-placeholder">No industry data available</p>';
        }

        // Update target roles selector (placeholder for now)
        const targetRolesSelector = document.getElementById('targetRolesSelector');
        if (data.target_roles && data.target_roles.length > 0) {
            targetRolesSelector.innerHTML = `
                <p><strong>Current role:</strong> ${escapeHtml(data.target_roles[0])}</p>
                <p class="panel-note">${data.total_jobs_analyzed || 0} jobs analyzed in the last 60 days</p>
            `;
        } else {
            targetRolesSelector.innerHTML = '<p class="panel-placeholder">Set your target role in your profile</p>';
        }
    } catch (error) {
        const message = error.message || 'Could not load market fit data. Please reload and try again.';
        const targetRolesSelector = document.getElementById('targetRolesSelector');
        if (targetRolesSelector) {
            targetRolesSelector.innerHTML = `<p class="panel-placeholder">${escapeHtml(message)}</p>`;
        }
        ['missingSkillsList', 'topCountiesList', 'topIndustriesList'].forEach((id) => {
            const el = document.getElementById(id);
            if (el) el.innerHTML = `<p class="panel-placeholder">${escapeHtml(message)}</p>`;
        });
    }
};

const initProfileEditForm = (profile, me, token) => {
    const form = document.getElementById('profileEditForm');
    if (!form) return;
    if (!profile) {
        document.getElementById('profileSaveBtn').disabled = true;
        document.getElementById('profileSaveStatus').textContent =
            'Could not load your profile. Reload the dashboard before editing.';
        return;
    }

    const nameEl = document.getElementById('profileFullName');
    const roleEl = document.getElementById('profileCurrentRole');
    const expEl = document.getElementById('profileExperience');
    const eduEl = document.getElementById('profileEducation');
    const skillsEl = document.getElementById('profileSkillsInput');
    const locationEl = document.getElementById('profileLocation');
    const goalsEl = document.getElementById('profileCareerGoals');
    const linkedinEl = document.getElementById('profileLinkedin');
    const statusEl = document.getElementById('profileSaveStatus');

    const fields = {
        full_name: nameEl, current_role: roleEl, experience_level: expEl,
        education: eduEl, career_goals: goalsEl, linkedin_url: linkedinEl,
        skills: skillsEl,
        preferred_locations: locationEl,
    };
    const readFields = () => Object.fromEntries(
        Object.entries(fields).map(([key, field]) => [key, field ? field.value.trim() : ''])
    );
    let saved = readFields();

    const fillFromProfile = (sourceProfile, sourceMe) => {
        if (!sourceProfile) return;
        if (nameEl) nameEl.value = sourceMe?.full_name || sourceProfile.full_name || '';
        roleEl.value = sourceProfile.current_role || '';
        expEl.value = sourceProfile.experience_level || '';
        eduEl.value = sourceProfile.education || '';
        skillsEl.value = Object.keys(sourceProfile.skills || {}).join(', ');
        locationEl.value = sourceProfile.preferred_locations?.[0] || '';
        goalsEl.value = sourceProfile.career_goals || '';
        linkedinEl.value = sourceProfile.linkedin_url || '';
        saved = readFields();
    };

    fillFromProfile(profile, me);
    form.addEventListener('profile-updated', (event) => {
        const detail = event.detail || {};
        fillFromProfile(detail.profile || profile, detail.me || me);
    });

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const btn = document.getElementById('profileSaveBtn');
        if (btn) { btn.disabled = true; btn.textContent = 'Saving…'; }
        if (statusEl) { statusEl.textContent = ''; statusEl.className = 'panel-note'; }

        const current = readFields();
        const payload = {};
        for (const [key, value] of Object.entries(current)) {
            if (value !== saved[key]) payload[key] = value;
        }
        if ('skills' in payload) {
            const names = current.skills.split(',').map(name => name.trim()).filter(Boolean);
            payload.skills = Object.fromEntries(names.map(name => [
                name, Object.hasOwn(profile.skills || {}, name) ? profile.skills[name] : 0.7,
            ]));
        }
        if ('preferred_locations' in payload) {
            const otherLocations = (profile.preferred_locations || []).slice(1);
            payload.preferred_locations = [...new Set([current.preferred_locations, ...otherLocations].filter(Boolean))];
        }

        try {
            if (!current.full_name) throw new Error('Please enter your full name.');
            if (!Object.keys(payload).length) {
                statusEl.textContent = 'No changes to save.';
                return;
            }
            const result = await requestJson(`${apiBase}/auth/profile`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify(payload),
            });
            saved = current;
            Object.assign(profile, payload, { profile_completeness: result.profile_completeness });
            if (payload.full_name) {
                me.full_name = payload.full_name;
                dashboardGreeting.textContent = `Welcome back, ${me.full_name}.`;
                dashboardUserChip.textContent = me.full_name;
                dashboardUserChip.title = me.full_name;
            }
            profileCompleteness.textContent = `${Math.round(result.profile_completeness || 0)}%`;
            const primary = profile.preferred_locations?.[0] || '';
            if (locationEl.value.trim() === current.preferred_locations) {
                locationEl.value = primary;
                saved.preferred_locations = primary;
            }
            profileLocationHint.textContent = `Location: ${primary || 'Not set'}`;
            renderProfileChecklist(profile, me);
            if (statusEl) { statusEl.textContent = 'Saved'; statusEl.className = 'panel-note text-success'; }
        } catch (err) {
            if (statusEl) { statusEl.textContent = err.message || 'Save failed'; statusEl.className = 'panel-note auth-error'; }
        } finally {
            if (btn) { btn.disabled = false; btn.textContent = 'Save profile'; }
        }
    });
};

let currentCvPreview = null;

const setCvStatus = (message, isError = false) => {
    const statusEl = document.getElementById('cvImportStatus');
    if (!statusEl) return;
    statusEl.textContent = message || '';
    statusEl.className = isError ? 'panel-note auth-error' : 'panel-note';
};

const renderCvEvidence = (evidence) => {
    const list = document.getElementById('cvEvidenceList');
    const note = document.getElementById('cvEvidenceNote');
    if (!list) return;
    list.replaceChildren();
    if (note) {
        note.textContent = evidence.length
            ? 'Tick the items you want to add to your profile evidence.'
            : 'No work, project, or certification items were detected.';
    }
    if (!evidence.length) {
        const empty = document.createElement('p');
        empty.className = 'panel-note';
        empty.textContent = 'No evidence suggestions.';
        list.appendChild(empty);
        return;
    }
    evidence.forEach((item, index) => {
        const row = document.createElement('label');
        row.className = 'data-row';
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.checked = true;
        checkbox.dataset.evidenceIndex = String(index);
        const text = document.createElement('span');
        const typeLabel = String(item.evidence_type || 'evidence').replace(/_/g, ' ');
        const title = item.title || 'Untitled';
        const description = item.description ? ` — ${item.description}` : '';
        const dates = [item.start_date, item.end_date].filter(Boolean).join(' to ');
        text.textContent = `${typeLabel}: ${title}${dates ? ` (${dates})` : ''}${description}`;
        row.appendChild(checkbox);
        row.appendChild(text);
        list.appendChild(row);
    });
};

const renderCvPreview = (preview) => {
    currentCvPreview = preview;
    const profileData = preview.profile || {};
    const panel = document.getElementById('cvPreviewPanel');
    if (!panel) return;
    const setValue = (id, value) => {
        const el = document.getElementById(id);
        if (el) el.value = value ?? '';
    };
    setValue('cvFullName', profileData.full_name || '');
    setValue('cvCurrentRole', profileData.current_role || '');
    const expEl = document.getElementById('cvExperience');
    if (expEl) {
        const level = profileData.experience_level || '';
        expEl.value = level;
        if (expEl.value !== level) expEl.value = '';
    }
    setValue('cvEducation', profileData.education || '');
    setValue('cvSkills', Object.keys(profileData.skills || {}).join(', '));
    setValue('cvLocation', (profileData.preferred_locations || []).join(', '));
    setValue('cvCareerGoals', profileData.career_goals || '');
    setValue('cvLinkedin', profileData.linkedin_url || '');
    setValue('cvPortfolio', profileData.portfolio_url || '');
    const summary = document.getElementById('cvPreviewSummary');
    if (summary) {
        const warnings = preview.warnings || [];
        summary.textContent = warnings.length
            ? warnings.join(' ')
            : 'Check the details below and edit anything that looks wrong before applying.';
    }
    renderCvEvidence(preview.evidence || []);
    panel.hidden = false;
    setCvStatus(`Parsed ${preview.filename || 'your CV'}. Review the suggestions below.`);
};

const applyCvPreview = async ({ profile, me }) => {
    if (!currentCvPreview) throw new Error('Upload a CV first.');
    const valueOf = (id) => (document.getElementById(id)?.value || '').trim();
    const fullName = valueOf('cvFullName');
    if (!fullName) throw new Error('Please enter your full name.');

    const previewSkills = currentCvPreview.profile?.skills || {};
    const skills = {};
    valueOf('cvSkills').split(',').map(name => name.trim()).filter(Boolean).forEach((name) => {
        const matchKey = Object.keys(previewSkills).find(key => key.toLowerCase() === name.toLowerCase());
        skills[name] = matchKey ? previewSkills[matchKey] : 0.7;
    });
    const locations = valueOf('cvLocation').split(',').map(loc => loc.trim()).filter(Boolean);
    const evidence = [];
    document.querySelectorAll('#cvEvidenceList input[type="checkbox"]:checked').forEach((checkbox) => {
        const item = (currentCvPreview.evidence || [])[Number(checkbox.dataset.evidenceIndex)];
        if (!item) return;
        evidence.push({
            evidence_type: item.evidence_type,
            title: item.title,
            description: item.description,
            url: item.url,
            skills_demonstrated: item.skills_demonstrated || [],
            start_date: item.start_date,
            end_date: item.end_date,
            confidence: item.confidence,
        });
    });

    const applyBtn = document.getElementById('cvApplyBtn');
    if (applyBtn) { applyBtn.disabled = true; applyBtn.textContent = 'Importing…'; }
    try {
        const activeAuth = getAuth();
        if (!activeAuth?.access_token) throw new Error('Please sign in again.');
        const result = await requestJson(`${apiBase}/users/cv/apply`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${activeAuth.access_token}`,
            },
            body: JSON.stringify({
                full_name: fullName,
                current_role: valueOf('cvCurrentRole'),
                experience_level: valueOf('cvExperience') || null,
                education: valueOf('cvEducation'),
                skills,
                preferred_locations: locations,
                career_goals: valueOf('cvCareerGoals'),
                linkedin_url: valueOf('cvLinkedin'),
                portfolio_url: valueOf('cvPortfolio'),
                evidence,
            }),
        });
        const updatedProfile = await requestJson(`${apiBase}/auth/profile`, {
            headers: { Authorization: `Bearer ${getAuth()?.access_token || ''}` },
        }).catch(() => result.profile || null);
        if (profile && updatedProfile) Object.assign(profile, updatedProfile);
        if (me && result.full_name) me.full_name = result.full_name;
        if (me && me.full_name) {
            dashboardGreeting.textContent = `Welcome back, ${me.full_name}.`;
            dashboardUserChip.textContent = me.full_name;
            dashboardUserChip.title = me.full_name;
        }
        if (updatedProfile) {
            profileCompleteness.textContent = `${Math.round(updatedProfile.profile_completeness || 0)}%`;
            const location = (updatedProfile.preferred_locations || [])[0];
            profileLocationHint.textContent = `Location: ${location || 'Not set'}`;
            renderProfileChecklist(updatedProfile, me);
            const profileForm = document.getElementById('profileEditForm');
            if (profileForm) {
                profileForm.dispatchEvent(new CustomEvent('profile-updated', {
                    detail: { profile: updatedProfile, me },
                }));
            }
        }
        const previewPanel = document.getElementById('cvPreviewPanel');
        if (previewPanel) previewPanel.hidden = true;
        currentCvPreview = null;
        const fileInput = document.getElementById('cvFileInput');
        if (fileInput) fileInput.value = '';
        const importedParts = [];
        if (Array.isArray(result.updated_fields) && result.updated_fields.length) {
            importedParts.push(`updated ${result.updated_fields.length} profile field(s)`);
        }
        if (result.evidence_created) importedParts.push(`added ${result.evidence_created} evidence item(s)`);
        if (result.evidence_skipped) importedParts.push(`skipped ${result.evidence_skipped} duplicate(s)`);
        setCvStatus(importedParts.length ? `CV imported: ${importedParts.join(', ')}.` : 'CV details checked; nothing changed.');
        if (!profile) window.location.reload();
    } catch (err) {
        setCvStatus(err.message || 'Could not import the CV.', true);
    } finally {
        if (applyBtn) { applyBtn.disabled = false; applyBtn.textContent = 'Apply to profile'; }
    }
};

const initCvImport = (profile, me) => {
    const uploadForm = document.getElementById('cvUploadForm');
    if (!uploadForm) return;
    const fileInput = document.getElementById('cvFileInput');
    const uploadBtn = document.getElementById('cvUploadBtn');
    const applyBtn = document.getElementById('cvApplyBtn');
    const cancelBtn = document.getElementById('cvCancelBtn');
    const previewPanel = document.getElementById('cvPreviewPanel');

    uploadForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        const file = fileInput?.files?.[0];
        if (!file) { setCvStatus('Choose a PDF, DOCX, or TXT file first.', true); return; }
        if (file.size > 2 * 1024 * 1024) {
            setCvStatus('CV file is too large (maximum 2 MB).', true);
            return;
        }
        if (uploadBtn) { uploadBtn.disabled = true; uploadBtn.textContent = 'Reading CV…'; }
        setCvStatus('Reading your CV…');
        try {
            const activeAuth = getAuth();
            if (!activeAuth?.access_token) throw new Error('Please sign in again.');
            const body = new FormData();
            body.append('file', file);
            const preview = await requestJson(`${apiBase}/users/cv/preview`, {
                method: 'POST',
                headers: { Authorization: `Bearer ${activeAuth.access_token}` },
                body,
            });
            renderCvPreview(preview);
        } catch (err) {
            if (previewPanel) previewPanel.hidden = true;
            currentCvPreview = null;
            setCvStatus(err.message || 'Could not read that CV.', true);
        } finally {
            if (uploadBtn) { uploadBtn.disabled = false; uploadBtn.textContent = 'Review CV suggestions'; }
        }
    });

    if (applyBtn) {
        applyBtn.addEventListener('click', () => {
            applyCvPreview({ profile, me }).catch((err) => setCvStatus(err.message || 'Could not import the CV.', true));
        });
    }
    if (cancelBtn) {
        cancelBtn.addEventListener('click', () => {
            currentCvPreview = null;
            if (previewPanel) previewPanel.hidden = true;
            if (fileInput) fileInput.value = '';
            setCvStatus('CV preview discarded.');
        });
    }
};

// Delegated handlers keep inline JS off the dashboard markup.
document.addEventListener('click', (event) => {
    const target = event.target;
    if (!target || typeof target.closest !== 'function') return;
    const edit = target.closest('[data-edit-profile]');
    if (edit) {
        editProfile();
        return;
    }
    const jobButton = target.closest('[data-save-job]');
    if (jobButton) {
        window.saveJob(Number(jobButton.dataset.saveJob), jobButton);
        return;
    }
    const link = target.closest('[data-dashboard-href]');
    if (link) {
        window.location.href = link.dataset.dashboardHref;
        return;
    }
    const action = target.closest('[data-dashboard-action]');
    if (!action) return;
    if (action.dataset.dashboardAction === 'refresh-recommendations') {
        window.refreshRecommendations();
    } else if (action.dataset.dashboardAction === 'setup-alerts') {
        setupAlerts();
    } else if (action.dataset.dashboardAction === 'view-activity') {
        viewActivity();
    }
});

const boot = async () => {
    let auth = getAuth();
    if (!auth || !auth.access_token) {
        if (window.location.hostname === '::') {
            showGate('You are on [::]. Use http://127.0.0.1:5173 so your login persists.');
        } else {
            showGate('No saved session found. Sign in again to load your dashboard.');
        }
        return;
    }

    try {
        const me = await requestJson(`${apiBase}/auth/me`, {
            headers: { Authorization: `Bearer ${auth.access_token}` },
        });

        auth = getAuth();
        if (!auth || (auth.user?.id && auth.user.id !== me.id)) {
            showGate('Your session changed. Reload the dashboard.');
            return;
        }
        const displayName = me.full_name || me.email || 'Account';
        dashboardGreeting.textContent = `Welcome back, ${me.full_name || 'there'}.`;
        dashboardPlan.textContent = `${(me.subscription_tier || 'basic').replace(/^./, c => c.toUpperCase())} plan`;
        dashboardUserChip.textContent = displayName;
        dashboardUserChip.title = displayName;

        const isPaid = me.subscription_tier && me.subscription_tier !== 'basic';
        setPaidVisibility(isPaid);

        const profile = await requestJson(`${apiBase}/auth/profile`, {
            headers: { Authorization: `Bearer ${auth.access_token}` },
        }).catch(() => null);
        renderProfileChecklist(profile, me);
        initProfileEditForm(profile, me, auth.access_token);
        initCvImport(profile, me);
        if (profile) {
            profileCompleteness.textContent = `${Math.round(profile.profile_completeness || 0)}%`;
            const location = (profile.preferred_locations || [])[0];
            profileLocationHint.textContent = `Location: ${location || 'Not set'}`;
        } else {
            profileCompleteness.textContent = '0%';
            profileLocationHint.textContent = 'Location: Not set';
        }

        if (dashboardSignOut) {
            dashboardSignOut.addEventListener('click', async () => {
                dashboardSignOut.disabled = true;
                const result = await session.signOut();
                dashboardSignOut.disabled = false;
                if (!result.ok) {
                    window.alert(result.message);
                    return;
                }
                window.location.href = 'index.html';
            });
        }

        restoreActiveTab();
        dashboardApp.hidden = false;

        const [recommendations, savedJobs, applications, notifications] = await Promise.all([
            requestJson(`${apiBase}/users/recommendations?limit=5`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch(() => ({ recommendations: [] })),
            requestJson(`${apiBase}/users/saved-jobs?limit=5`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch(() => ({ saved_jobs: [] })),
            requestJson(`${apiBase}/users/applications?limit=5`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch(() => ({ applications: [] })),
            requestJson(`${apiBase}/users/notifications?limit=20`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch(() => ({ notifications: [] })),
        ]);

        const recs = recommendations.recommendations || [];
        const saved = savedJobs.saved_jobs || [];
        const apps = applications.applications || [];
        const notes = notifications.notifications || [];

        // Update Smart Feed tab counts
        const recCountFeed = document.getElementById('recCountFeed');
        const savedCountFeed = document.getElementById('savedCountFeed');
        const applicationCountApp = document.getElementById('applicationCountApp');

        if (recCountFeed) recCountFeed.textContent = recs.length;
        if (savedCountFeed) savedCountFeed.textContent = saved.length;
        if (applicationCountApp) applicationCountApp.textContent = apps.length;

        renderList(
            recommendationsList,
            recs.map((item) => ({
                title: item.title || 'Role match',
                subtitle: `${item.company || 'Organization'} · score ${(item.match_score || 0).toFixed(2)}`,
                link: item.url,
            })),
            'No recommendations yet.'
        );
        renderList(
            savedJobsList,
            saved.map((item) => ({
                title: item.title || 'Saved role',
                subtitle: `${item.organization || 'Organization'} · ${item.location || 'Location'}`,
                link: item.url,
            })),
            'No saved roles yet.'
        );
        renderList(
            applicationsList,
            apps.map((item) => ({
                title: `Application ${item.job_id || ''}`.trim(),
                subtitle: `Status: ${item.status || 'applied'}`,
                link: null,
            })),
            'No applications tracked yet.'
        );
        renderNotifications(notes);

        if (marketPulseList || roleEvolutionList) {
            const [skillTrends, roleEvolution] = await Promise.all([
                requestJson(`${apiBase}/analytics/skill-trends?months=3&limit=5`).catch(() => ({ items: [] })),
                requestJson(`${apiBase}/analytics/role-evolution?months=3&limit=5`).catch(() => ({ items: [] })),
            ]);

            if (marketPulseList) {
                renderList(
                    marketPulseList,
                    (skillTrends.items || []).map((item) => ({
                        title: item.skill,
                        subtitle: `${item.role_family || 'all roles'} · ${item.count} mentions`,
                        link: null,
                    })),
                    'No market trends yet.'
                );
            }

            if (roleEvolutionList) {
                renderList(
                    roleEvolutionList,
                    (roleEvolution.items || []).map((item) => {
                        const skills = item.top_skills ? Object.keys(item.top_skills).slice(0, 3) : [];
                        return {
                            title: item.role_family || 'role family',
                            subtitle: skills.length ? `Top skills: ${skills.join(', ')}` : 'No skills captured',
                            link: null,
                        };
                    }),
                    'No role evolution data yet.'
                );
            }
        }

        if (adviceForm && isPaid) {
            adviceForm.addEventListener('submit', async (event) => {
                event.preventDefault();
                adviceResponse.textContent = '';
                adviceResponse.classList.remove('auth-error');
                try {
                    const data = await requestJson(`${apiBase}/users/career-advice`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            Authorization: `Bearer ${auth.access_token}`,
                        },
                        body: JSON.stringify({ query: adviceQuery.value.trim() }),
                    });
                    adviceResponse.textContent = data.advice || 'Advice generated.';
                } catch (error) {
                    adviceResponse.textContent = error.message;
                    adviceResponse.classList.add('auth-error');
                }
            });
        }

        if (upgradeBtn) {
            upgradeBtn.addEventListener('click', async () => {
                const current = getAuth();
                if (!current?.access_token) {
                    window.location.href = 'index.html?next=dashboard.html';
                    return;
                }
                const messageEl = document.getElementById('upgradeMessage');
                upgradeBtn.disabled = true;
                if (messageEl) {
                    messageEl.textContent = 'Opening secure checkout...';
                    messageEl.classList.remove('auth-error');
                }
                try {
                    const checkout = await requestJson(`${apiBase}/users/subscription/checkout`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            Authorization: `Bearer ${current.access_token}`,
                        },
                        body: JSON.stringify({ plan_code: 'professional_monthly', provider: 'paystack' }),
                    });
                    if (!checkout?.checkout_url) {
                        throw new Error('Checkout link was not returned. Please try again.');
                    }
                    window.location.href = checkout.checkout_url;
                } catch (error) {
                    if (messageEl) {
                        messageEl.textContent = error.message || 'Could not start checkout. Please try again.';
                        messageEl.classList.add('auth-error');
                    }
                    upgradeBtn.disabled = false;
                }
            });
        }

        await loadBetaProgress(auth.access_token, me.email);

        await loadActivityFeed(auth.access_token);

        await renderMomentumChart(auth.access_token);

        // Load market fit data
        await loadMarketFit(auth.access_token);

        // Load enhanced recommendations
        await window.refreshRecommendations();

        // Load applications Kanban
        await loadApplicationsKanban(auth.access_token);

        // Initialize Kanban drag-drop
        initKanbanDragDrop();

    } catch (error) {
        if (!dashboardApp.hidden) {
            const message = error.message || 'Some dashboard data could not be loaded. Reload to retry.';
            const banner = document.getElementById('dashboardDataNotice');
            if (banner) {
                banner.textContent = message;
                banner.hidden = false;
            }
            return;
        }
        if (error.status === 401 || error.status === 403) {
            showGate('Session expired. Sign in again to continue.');
        } else {
            showGate('Could not load your account. Please reload and try again.');
        }
    }
};

boot();

// ========== Applications Kanban Board ==========

let applicationsData = null;

// Load and render applications Kanban
const loadApplicationsKanban = async (token) => {
    try {
        const data = await requestJson(`${apiBase}/users/applications/by-stage`, {
            headers: { Authorization: `Bearer ${token}` },
        });

        applicationsData = data;

        // Update analytics
        const applicationCountApp = document.getElementById('applicationCountApp');
        const interviewRate = document.getElementById('interviewRate');

        if (applicationCountApp) {
            applicationCountApp.textContent = data.analytics.total_applications || 0;
        }

        if (interviewRate) {
            interviewRate.textContent = `${data.analytics.interview_rate || 0}%`;
            // TODO: Add market average comparison when data available
        }

        // Render each stage
        const stages = ['saved', 'applied', 'interview', 'offer', 'rejected'];
        stages.forEach(stage => {
            renderKanbanStage(stage, data.stages[stage] || []);
        });

    } catch (error) {
        const target = document.getElementById('applicationsList');
        if (target) {
            target.innerHTML = `<p class="panel-placeholder">${escapeHtml(error.message || 'Could not load applications. Please retry.')}</p>`;
        }
    }
};

// Render Kanban stage with cards
const renderKanbanStage = (stage, applications) => {
    const stageContainer = document.getElementById(`${stage}Stage`);
    const countBadge = document.getElementById(`${stage}StageCount`);

    if (!stageContainer) return;

    // Update count badge
    if (countBadge) countBadge.textContent = applications.length;

    // Clear existing cards
    stageContainer.innerHTML = '';

    if (applications.length === 0) {
        stageContainer.innerHTML = '<p class="kanban-empty">No applications</p>';
        return;
    }

    // Render cards
    applications.forEach(app => {
        const card = createKanbanCard(app);
        stageContainer.appendChild(card);
    });
};

// Create Kanban card element
const createKanbanCard = (app) => {
    const card = document.createElement('div');
    card.className = 'kanban-card';
    card.draggable = true;
    card.dataset.appId = app.id;
    card.dataset.stage = app.stage;

    // Deadline indicator
    let deadlineHtml = '';
    if (app.deadline) {
        const deadline = new Date(app.deadline);
        const today = new Date();
        const daysUntil = Math.ceil((deadline - today) / (1000 * 60 * 60 * 24));

        if (daysUntil < 0) {
            deadlineHtml = '<span class="deadline-indicator overdue">Overdue</span>';
        } else if (daysUntil <= 3) {
            deadlineHtml = `<span class="deadline-indicator urgent">Due in ${daysUntil}d</span>`;
        } else {
            deadlineHtml = `<span class="deadline-indicator">Due in ${daysUntil}d</span>`;
        }
    }

    card.innerHTML = `
        <div class="kanban-card-header">
            <strong class="kanban-card-title">${escapeHtml(app.job_title)}</strong>
            ${deadlineHtml}
        </div>
        <p class="kanban-card-company">${escapeHtml(app.company)}</p>
        <p class="kanban-card-meta">${app.days_since_applied} days ago</p>
        ${app.notes ? `<p class="kanban-card-notes">${escapeHtml(app.notes)}</p>` : ''}
    `;

    // Drag events
    card.addEventListener('dragstart', handleDragStart);
    card.addEventListener('dragend', handleDragEnd);

    const select = document.createElement('select');
    select.setAttribute('aria-label', `Stage for ${app.job_title}`);
    for (const stage of ['saved', 'applied', 'interview', 'offer', 'rejected']) {
        select.add(new Option(stage[0].toUpperCase() + stage.slice(1), stage));
    }
    select.value = app.stage;
    select.addEventListener('change', async () => {
        select.disabled = true;
        if (!await changeStage(app.id, select.value)) select.value = app.stage;
        select.disabled = false;
    });
    card.appendChild(select);
    if (app.job_url && safeUrl(app.job_url) !== '#') {
        const link = document.createElement('a');
        link.href = safeUrl(app.job_url);
        link.target = '_blank';
        link.rel = 'noopener';
        link.className = 'link-btn';
        link.textContent = 'View job';
        card.appendChild(link);
    }

    return card;
};

// Drag and Drop handlers
let draggedElement = null;

const handleDragStart = (e) => {
    draggedElement = e.currentTarget;
    e.currentTarget.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/html', e.currentTarget.innerHTML);
};

const handleDragEnd = (e) => {
    e.currentTarget.classList.remove('dragging');
};

const handleDragOver = (e) => {
    if (e.preventDefault) {
        e.preventDefault();
    }
    e.dataTransfer.dropEffect = 'move';
    return false;
};

const handleDrop = async (e) => {
    if (e.stopPropagation) {
        e.stopPropagation();
    }
    e.preventDefault();

    if (!draggedElement) return;

    const dropZone = e.currentTarget;
    const newStage = dropZone.dataset.stage;
    const appId = draggedElement.dataset.appId;
    const oldStage = draggedElement.dataset.stage;

    if (newStage === oldStage) return;

    await changeStage(appId, newStage);
};

const changeStage = async (appId, newStage) => {
    const status = document.getElementById('stageStatus');
    const auth = getAuth();
    if (!auth) {
        status.textContent = 'Sign in again to update the stage.';
        return false;
    }
    status.textContent = 'Updating application…';

    try {
        await requestJson(`${apiBase}/users/applications/${appId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${auth.access_token}`,
            },
            body: JSON.stringify({ stage: newStage }),
        });

        await loadApplicationsKanban(auth.access_token);
        status.textContent = 'Application updated.';
        return true;
    } catch {
        status.textContent = 'Could not update the stage. Please try again.';
        return false;
    }
};

// Initialize drag-drop zones
const initKanbanDragDrop = () => {
    const dropZones = document.querySelectorAll('.kanban-cards');
    dropZones.forEach(zone => {
        zone.addEventListener('dragover', handleDragOver);
        zone.addEventListener('drop', handleDrop);
    });
};

