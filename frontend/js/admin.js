const adminStatus = document.getElementById('adminStatus');
const adminApp = document.getElementById('adminApp');
const adminGate = document.getElementById('adminGate');
const adminUserChip = document.getElementById('adminUserChip');
const kpiGrid = document.getElementById('kpiGrid');
const pipelineStats = document.getElementById('pipelineStats');
const adminUsers = document.getElementById('adminUsers');
const adminJobs = document.getElementById('adminJobs');
const adminSources = document.getElementById('adminSources');
const adminActivity = document.getElementById('adminActivity');
const salaryCoverage = document.getElementById('salaryCoverage');
const salaryCoverageBar = document.getElementById('salaryCoverageBar');
const skillsCoverage = document.getElementById('skillsCoverage');
const skillsCoverageBar = document.getElementById('skillsCoverageBar');
const coverageUpdated = document.getElementById('coverageUpdated');
const adminGateMessage = document.getElementById('adminGateMessage');
const adminSignOut = document.getElementById('adminSignOut');
const adminActionProgress = document.getElementById('adminActionProgress');
const adminActionLabel = document.getElementById('adminActionLabel');
const adminSkillTrends = document.getElementById('adminSkillTrends');
const adminRoleEvolution = document.getElementById('adminRoleEvolution');
const adminSkillTrendsNote = document.getElementById('adminSkillTrendsNote');
const adminDriftSummary = document.getElementById('adminDriftSummary');
const adminLmiQuality = document.getElementById('adminLmiQuality');
const operationsIntelligenceForm = document.getElementById('operationsIntelligenceForm');
const operationsQueryInput = document.getElementById('operationsQueryInput');
const operationsPeriodSelect = document.getElementById('operationsPeriodSelect');
const operationsWindowSelect = document.getElementById('operationsWindowSelect');
const operationsIntelligenceNote = document.getElementById('operationsIntelligenceNote');
const operationsIntelligenceSummary = document.getElementById('operationsIntelligenceSummary');
const operationsSeriesChart = document.getElementById('operationsSeriesChart');
const operationsSkillsChart = document.getElementById('operationsSkillsChart');
const operationsCompaniesChart = document.getElementById('operationsCompaniesChart');
const summaryDimension = document.getElementById('summaryDimension');
const summaryTableBody = document.getElementById('summaryTableBody');
const summaryModal = document.getElementById('summaryModal');
const summaryModalTitle = document.getElementById('summaryModalTitle');
const summaryModalBody = document.getElementById('summaryModalBody');
const educationMappingForm = document.getElementById('educationMappingForm');
const educationMappingList = document.getElementById('educationMappingList');
const educationRaw = document.getElementById('educationRaw');
const educationNormalized = document.getElementById('educationNormalized');
const educationNotes = document.getElementById('educationNotes');
const lmiAlertSettingsForm = document.getElementById('lmiAlertSettingsForm');
const lmiAlertThreshold = document.getElementById('lmiAlertThreshold');
const lmiAlertCooldown = document.getElementById('lmiAlertCooldown');
const lmiAlertInAppEnabled = document.getElementById('lmiAlertInAppEnabled');
const lmiAlertEmailEnabled = document.getElementById('lmiAlertEmailEnabled');
const lmiAlertWhatsappEnabled = document.getElementById('lmiAlertWhatsappEnabled');
const lmiAlertSettingsSource = document.getElementById('lmiAlertSettingsSource');
const lmiAlertSettingsHistory = document.getElementById('lmiAlertSettingsHistory');

/* New section element refs */
const dedupCandidatesList = document.getElementById('dedupCandidatesList');
const dedupMergeBtn = document.getElementById('dedupMergeBtn');
const dedupDismissBtn = document.getElementById('dedupDismissBtn');
const dedupTotal = document.getElementById('dedupTotal');
const dedupMerged = document.getElementById('dedupMerged');
const dedupDismissed = document.getElementById('dedupDismissed');
const dedupPending = document.getElementById('dedupPending');
const moderationFilter = document.getElementById('moderationFilter');
const moderationQueue = document.getElementById('moderationQueue');
const modPending = document.getElementById('modPending');
const modApproved = document.getElementById('modApproved');
const modRejected = document.getElementById('modRejected');
const modAvgTime = document.getElementById('modAvgTime');
const govQualityCheckBtn = document.getElementById('govQualityCheckBtn');
const govProcessBtn = document.getElementById('govProcessBtn');
const govQuarantineBtn = document.getElementById('govQuarantineBtn');
const govActionStatus = document.getElementById('govActionStatus');
const auditActionFilter = document.getElementById('auditActionFilter');
const auditLogTableBody = document.getElementById('auditLogTableBody');
const systemEventsList = document.getElementById('systemEventsList');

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

const { escapeHtml, safeUrl } = window.NEXTSTEP_SANITIZE || {
    escapeHtml: (value) => String(value ?? ''),
    safeUrl: (value) => (value ? String(value) : '#'),
};

const getAuth = () => {
    const raw = localStorage.getItem(authStorageKey);
    if (!raw) return null;
    try {
        return JSON.parse(raw);
    } catch (error) {
        return null;
    }
};

const clearAuth = () => {
    localStorage.removeItem(authStorageKey);
};

const setStatus = (message, isError = false) => {
    adminStatus.textContent = message || '';
    adminStatus.classList.toggle('auth-error', isError);
};

const setActionLoading = (isLoading, message) => {
    if (!adminActionProgress) {
        return;
    }
    adminActionProgress.hidden = !isLoading;
    if (adminActionLabel) {
        adminActionLabel.textContent = message || '';
    }
};

const setActionButtonsDisabled = (isDisabled) => {
    document.querySelectorAll('[data-admin-action]').forEach((button) => {
        button.disabled = isDisabled;
    });
};

// Renews the 30-minute access token automatically (js/session.js).
const session = window.NEXTSTEP_SESSION.createSession({ apiBase, storageKey: authStorageKey });
const requestJson = session.requestJson;

const showGate = (message) => {
    adminGate.hidden = false;
    adminApp.hidden = true;
    if (adminGateMessage) {
        adminGateMessage.textContent = message || '';
    }
};

const showAdminApp = () => {
    adminGate.hidden = true;
    adminApp.hidden = false;
    if (adminGateMessage) {
        adminGateMessage.textContent = '';
    }
};

const renderKpis = (overview) => {
    const { kpis, sources } = overview;
    const kpiValues = {
        users_total: kpis.users_total,
        users_active_7d: kpis.users_active_7d,
        jobs_total: kpis.jobs_total,
        sources_total: sources.total,
    };
    const kpiNotes = {
        users_new_7d: kpis.users_new_7d,
        jobs_new_7d: kpis.jobs_new_7d,
        sources_active: sources.active,
    };

    kpiGrid.querySelectorAll('[data-kpi]').forEach((card) => {
        const key = card.dataset.kpi;
        const valueEl = card.querySelector('.kpi-value');
        if (valueEl && key in kpiValues) {
            valueEl.textContent = kpiValues[key];
        }
    });

    kpiGrid.querySelectorAll('[data-kpi-note]').forEach((el) => {
        const key = el.dataset.kpiNote;
        if (key in kpiNotes) {
            el.textContent = kpiNotes[key];
        }
    });
};

const renderCoverage = (overview) => {
    const salaryPct = overview.coverage.salary.percentage || 0;
    const skillsPct = overview.coverage.skills.percentage || 0;
    salaryCoverage.textContent = `${salaryPct}%`;
    skillsCoverage.textContent = `${skillsPct}%`;
    salaryCoverageBar.style.width = `${salaryPct}%`;
    skillsCoverageBar.style.width = `${skillsPct}%`;
    coverageUpdated.textContent = overview.recent.latest_job_seen
        ? `Last job: ${new Date(overview.recent.latest_job_seen).toLocaleDateString()}`
        : 'No jobs yet';
};

const renderPipelineStats = (overview) => {
    const stats = [
        { label: 'Organizations', value: overview.kpis.organizations_total },
        { label: 'Locations', value: overview.kpis.locations_total },
        { label: 'Saved jobs', value: overview.kpis.saved_jobs_total },
        { label: 'Applications', value: overview.kpis.applications_total },
        { label: 'Searches', value: overview.kpis.searches_total },
        { label: 'Alerts', value: overview.kpis.alerts_total },
        { label: 'Notifications', value: overview.kpis.notifications_total },
    ];
    pipelineStats.innerHTML = stats
        .map(
            (item) => `
                <div class="metric-row">
                    <span>${escapeHtml(item.label)}</span>
                    <strong>${escapeHtml(item.value)}</strong>
                </div>
            `
        )
        .join('');
};

const renderUserList = (users) => {
    if (!users.length) {
        adminUsers.innerHTML = '<p class="panel-note">No users yet.</p>';
        return;
    }
    adminUsers.innerHTML = users
        .map(
            (user) => {
                const name = escapeHtml(user.full_name || user.email);
                const email = escapeHtml(user.email);
                const tier = escapeHtml(user.subscription_tier);
                return `
                <div class="data-row">
                    <div>
                        <strong>${name}</strong>
                        <span>${email}</span>
                    </div>
                    <span class="badge">${tier}</span>
                </div>
            `;
            }
        )
        .join('');
};

const renderJobList = (jobs) => {
    if (!jobs.length) {
        adminJobs.innerHTML = '<p class="panel-note">No jobs yet.</p>';
        return;
    }
    adminJobs.innerHTML = jobs
        .map(
            (job) => {
                const title = escapeHtml(job.title);
                const org = escapeHtml(job.organization || 'Unknown');
                const location = escapeHtml(job.location || 'Unspecified');
                const href = escapeHtml(safeUrl(job.url));
                return `
                <div class="data-row">
                    <div>
                        <strong>${title}</strong>
                        <span>${org} · ${location}</span>
                    </div>
                    <a class="result-link" href="${href}" target="_blank" rel="noopener">Open</a>
                </div>
            `;
            }
        )
        .join('');
};

const renderSourceList = (sources) => {
    if (!sources.length) {
        adminSources.innerHTML = '<p class="panel-note">No sources loaded.</p>';
        return;
    }
    adminSources.innerHTML = sources
        .slice(0, 10)
        .map(
            (source) => {
                const name = escapeHtml(source.name || source.org);
                const meta = escapeHtml(`${source.source_type} · ${source.status || 'active'}`);
                const href = source.url ? escapeHtml(safeUrl(source.url)) : '';
                return `
                <div class="data-row">
                    <div>
                        <strong>${name}</strong>
                        <span>${meta}</span>
                    </div>
                    ${source.url ? `<a class="result-link" href="${href}" target="_blank" rel="noopener">View</a>` : ''}
                </div>
            `;
            }
        )
        .join('');
};

const renderAnalyticsList = (target, items, emptyMessage) => {
    if (!target) {
        return;
    }
    if (!items.length) {
        target.innerHTML = `<p class="panel-note">${emptyMessage}</p>`;
        return;
    }
    target.innerHTML = items
        .map(
            (item) => `
                <div class="data-row">
                    <div>
                        <strong>${escapeHtml(item.title)}</strong>
                        <span>${escapeHtml(item.subtitle)}</span>
                    </div>
                    ${item.meta ? `<span class="badge">${escapeHtml(item.meta)}</span>` : ''}
                </div>
            `
        )
        .join('');
};

const renderSkillTrends = (payload) => {
    const items = (payload?.items || []).map((row) => ({
        title: row.skill,
        subtitle: `${row.role_family || 'all roles'} · ${row.count} mentions`,
        meta: row.month || '',
    }));
    renderAnalyticsList(adminSkillTrends, items, 'No skill trends yet.');
};

const renderRoleEvolution = (payload) => {
    const items = (payload?.items || []).map((row) => {
        const topSkills = row.top_skills ? Object.keys(row.top_skills).slice(0, 3) : [];
        return {
            title: row.role_family || 'role family',
            subtitle: topSkills.length ? `Top skills: ${topSkills.join(', ')}` : 'No skills captured',
            meta: row.month || '',
        };
    });
    renderAnalyticsList(adminRoleEvolution, items, 'No role evolution data yet.');
};

const renderOpsBarList = (target, items = [], keyName, emptyMessage) => {
    if (!target) {
        return;
    }
    if (!items.length) {
        target.innerHTML = `<p class="panel-note">${escapeHtml(emptyMessage)}</p>`;
        return;
    }
    const maxCount = Math.max(...items.map((item) => Number(item.count || 0)), 1);
    target.innerHTML = items
        .slice(0, 8)
        .map((item) => {
            const label = escapeHtml(item[keyName] || 'Unknown');
            const count = Number(item.count || 0);
            const share = Number(item.share_pct || 0).toFixed(1);
            const width = Math.max((count / maxCount) * 100, 4).toFixed(1);
            return `
                <div class="ops-bar-row">
                    <div class="ops-bar-label">
                        <strong>${label}</strong>
                        <span>${escapeHtml(count)} · ${escapeHtml(share)}%</span>
                    </div>
                    <div class="ops-bar-track" aria-hidden="true">
                        <span class="ops-bar-fill" style="width: ${escapeHtml(width)}%"></span>
                    </div>
                </div>
            `;
        })
        .join('');
};

const renderOperationsSeries = (items = []) => {
    if (!operationsSeriesChart) {
        return;
    }
    if (!items.length) {
        operationsSeriesChart.innerHTML = '<p class="panel-note">No matching postings yet.</p>';
        return;
    }
    const maxCount = Math.max(...items.map((item) => Number(item.job_count || 0)), 1);
    operationsSeriesChart.innerHTML = items
        .slice(-12)
        .map((item) => {
            const count = Number(item.job_count || 0);
            const height = Math.max((count / maxCount) * 100, 8).toFixed(1);
            return `
                <div class="ops-column">
                    <div class="ops-column-track" aria-hidden="true">
                        <span class="ops-column-fill" style="height: ${escapeHtml(height)}%"></span>
                    </div>
                    <strong>${escapeHtml(count)}</strong>
                    <span>${escapeHtml(item.bucket || '--')}</span>
                </div>
            `;
        })
        .join('');
};

const renderOperationsIntelligence = (payload) => {
    if (!operationsIntelligenceSummary) {
        return;
    }
    if (!payload || payload.error) {
        operationsIntelligenceSummary.innerHTML = '<p class="panel-note">No operations intelligence data available.</p>';
        renderOperationsSeries([]);
        renderOpsBarList(operationsSkillsChart, [], 'skill', 'No skill data yet.');
        renderOpsBarList(operationsCompaniesChart, [], 'company', 'No company data yet.');
        return;
    }

    const sample = payload.sample || {};
    const dateRange = sample.date_range || {};
    const salary = payload.salary || {};
    const minSalary = salary.min_salary || {};
    const maxSalary = salary.max_salary || {};
    const queryLabel = payload.query || payload.role_family || 'all active jobs';
    const rangeLabel = dateRange.from && dateRange.to
        ? `${dateRange.from} to ${dateRange.to}`
        : 'No date range';
    const salaryLabel = minSalary.median || maxSalary.median
        ? `${minSalary.median || '--'} - ${maxSalary.median || '--'}`
        : 'n/a';

    if (operationsIntelligenceNote) {
        operationsIntelligenceNote.textContent = `${payload.period} · ${payload.window_days} days`;
    }

    operationsIntelligenceSummary.innerHTML = `
        <div class="ops-kpi-grid">
            <div class="kpi-mini">
                <p class="kpi-mini-label">Matched jobs</p>
                <p class="kpi-mini-value">${escapeHtml(sample.job_count ?? 0)}</p>
                <p class="panel-note">${escapeHtml(queryLabel)}</p>
            </div>
            <div class="kpi-mini">
                <p class="kpi-mini-label">Buckets</p>
                <p class="kpi-mini-value">${escapeHtml(sample.bucket_count ?? 0)}</p>
                <p class="panel-note">${escapeHtml(rangeLabel)}</p>
            </div>
            <div class="kpi-mini">
                <p class="kpi-mini-label">Salary band</p>
                <p class="kpi-mini-value">${escapeHtml(salaryLabel)}</p>
                <p class="panel-note">median min-max</p>
            </div>
            <div class="kpi-mini">
                <p class="kpi-mini-label">Confidence</p>
                <p class="kpi-mini-value">${escapeHtml(sample.confidence_note || 'none')}</p>
                <p class="panel-note">${escapeHtml((payload.source_mix || [])[0]?.source || 'no dominant source')}</p>
            </div>
        </div>
    `;

    renderOperationsSeries(payload.series || []);
    renderOpsBarList(operationsSkillsChart, payload.top_skills || [], 'skill', 'No skill data yet.');
    renderOpsBarList(operationsCompaniesChart, payload.top_companies || [], 'company', 'No company data yet.');
};

const renderDriftSummary = (payload) => {
    if (!adminDriftSummary) {
        return;
    }
    if (!payload || payload.status !== 'success') {
        adminDriftSummary.innerHTML = '<p class="panel-note">No drift data available.</p>';
        return;
    }
    adminDriftSummary.innerHTML = `
        <div class="metric-row">
            <span>Skill overlap</span>
            <strong>${Math.round((payload.skills.overlap_ratio || 0) * 100)}%</strong>
        </div>
        <div class="metric-row">
            <span>Title overlap</span>
            <strong>${Math.round((payload.titles.overlap_ratio || 0) * 100)}%</strong>
        </div>
        <div class="metric-row">
            <span>Salary delta</span>
            <strong>${payload.salary.delta_ratio === null ? 'n/a' : `${Math.round(payload.salary.delta_ratio * 100)}%`}</strong>
        </div>
    `;
};

const renderLmiQuality = (payload) => {
    if (!adminLmiQuality) {
        return;
    }
    if (!payload || payload.error) {
        adminLmiQuality.innerHTML = '<p class="panel-note">No LMI quality data available.</p>';
        return;
    }

    const scraping = payload.scraping_health || {};
    const skills = payload.skills_extraction || {};
    const engagement = payload.engagement || {};
    const revenue = payload.revenue || {};
    const representativeness = payload.representativeness || {};
    const conversionAlert = revenue.conversion_alert || {};
    const trend = Array.isArray(revenue.conversion_trend_14d)
        ? revenue.conversion_trend_14d
        : [];
    const coverage = representativeness.coverage || {};
    const sectorCoverage = coverage.sector || {};
    const geographyCoverage = coverage.geography || {};
    const sourceMix = Array.isArray(representativeness.source_mix)
        ? representativeness.source_mix
        : [];
    const sectorMix = Array.isArray(representativeness.sector_mix)
        ? representativeness.sector_mix
        : [];
    const geographyMix = Array.isArray(representativeness.geography_mix)
        ? representativeness.geography_mix
        : [];
    const representativenessTrend = Array.isArray(representativeness.trend_6m)
        ? representativeness.trend_6m
        : [];
    const coverageGaps = Array.isArray(representativeness.coverage_gaps)
        ? representativeness.coverage_gaps
        : [];
    const upgrades14d = trend.reduce(
        (total, row) => total + Number(row.upgrades || 0),
        0,
    );
    const avgConversion14d = trend.length
        ? (
            trend.reduce(
                (total, row) => total + Number(row.conversion_rate || 0),
                0,
            ) / trend.length
        ).toFixed(1)
        : '0.0';
    const renderMixRows = (items, emptyMessage) => {
        if (!items.length) {
            return `<p class="panel-note">${escapeHtml(emptyMessage)}</p>`;
        }
        return items.slice(0, 4).map((item) => `
            <div class="metric-row">
                <span>${escapeHtml(item.label || 'unknown')}</span>
                <strong>${escapeHtml(item.share_pct ?? 0)}%</strong>
            </div>
        `).join('');
    };
    const gapsMarkup = coverageGaps.length
        ? `
            <div class="admin-quality-section">
                <p class="panel-label">Coverage gaps</p>
                <div class="admin-quality-gaps">
                    ${coverageGaps.map((gap) => `
                        <span class="badge ${gap.severity === 'warning' ? 'badge-warning' : 'badge-info'}">
                            ${escapeHtml(gap.dimension)}: ${escapeHtml(gap.share_pct ?? 0)}%
                        </span>
                    `).join('')}
                </div>
            </div>
        `
        : '';
    const trendMarkup = representativenessTrend.length
        ? `
            <div class="admin-quality-section">
                <p class="panel-label">6 month representativeness trend</p>
                <div class="admin-quality-trend-grid">
                    ${representativenessTrend.map((row) => `
                        <div class="kpi-mini">
                            <p class="kpi-mini-label">${escapeHtml(row.month || '--')}</p>
                            <p class="kpi-mini-value">${escapeHtml(row.sample_size ?? 0)}</p>
                            <p class="kpi-mini-label">jobs</p>
                            <p class="panel-note">
                                S ${escapeHtml(row.sector_coverage_pct ?? 0)}%
                                · G ${escapeHtml(row.geography_coverage_pct ?? 0)}%
                                · Top ${escapeHtml(row.top_source_share_pct ?? 0)}%
                            </p>
                        </div>
                    `).join('')}
                </div>
            </div>
        `
        : '';

    adminLmiQuality.innerHTML = `
        <div class="admin-quality-section">
            <p class="panel-label">Pipeline and engagement</p>
            <div class="metric-row">
                <span>Scraper success rate (7d)</span>
                <strong>${escapeHtml(scraping.success_rate_7d ?? 0)}%</strong>
            </div>
            <div class="metric-row">
                <span>Extraction quality score</span>
                <strong>${escapeHtml(skills.quality_score ?? 0)}%</strong>
            </div>
            <div class="metric-row">
                <span>LMI engagement (30d)</span>
                <strong>${escapeHtml(engagement.lmi_engagement_rate_30d ?? 0)}%</strong>
            </div>
        </div>
        <div class="admin-quality-section">
            <p class="panel-label">Representativeness</p>
            <div class="metric-row">
                <span>Active sample window</span>
                <strong>${escapeHtml(representativeness.window_days ?? 0)} days</strong>
            </div>
            <div class="metric-row">
                <span>Sample size</span>
                <strong>${escapeHtml(representativeness.sample_size ?? 0)} jobs</strong>
            </div>
            <div class="metric-row">
                <span>Sector coverage</span>
                <strong>${escapeHtml(sectorCoverage.coverage_pct ?? 0)}%</strong>
            </div>
            <div class="metric-row">
                <span>Geography coverage</span>
                <strong>${escapeHtml(geographyCoverage.coverage_pct ?? 0)}%</strong>
            </div>
        </div>
        ${gapsMarkup}
        <div class="admin-quality-section">
            <p class="panel-label">Top source mix</p>
            ${renderMixRows(sourceMix, 'No source mix yet.')}
        </div>
        <div class="admin-quality-section">
            <p class="panel-label">Top sector mix</p>
            ${renderMixRows(sectorMix, 'No sector coverage yet.')}
        </div>
        <div class="admin-quality-section">
            <p class="panel-label">Top geography mix</p>
            ${renderMixRows(geographyMix, 'No geography coverage yet.')}
        </div>
        ${trendMarkup}
        <div class="admin-quality-section">
            <p class="panel-label">Revenue and conversion</p>
            <div class="metric-row">
                <span>Estimated MRR</span>
                <strong>KES ${escapeHtml(revenue.estimated_mrr_kes ?? 0)}</strong>
            </div>
            <div class="metric-row">
                <span>Free → paid conversion (30d)</span>
                <strong>${escapeHtml(revenue.conversion_rate_30d ?? 0)}%</strong>
            </div>
            <div class="metric-row">
                <span>New paid users (30d)</span>
                <strong>${escapeHtml(revenue.upgraded_users_30d ?? 0)}</strong>
            </div>
            <div class="metric-row">
                <span>Upgrades (14d trend)</span>
                <strong>${escapeHtml(upgrades14d)}</strong>
            </div>
            <div class="metric-row">
                <span>Avg conversion (14d)</span>
                <strong>${escapeHtml(avgConversion14d)}%</strong>
            </div>
            <div class="metric-row">
                <span>Conversion alert</span>
                <strong>${escapeHtml(conversionAlert.status || 'unknown')}</strong>
            </div>
            <div class="metric-row">
                <span>Avg conversion (7d)</span>
                <strong>${escapeHtml(conversionAlert.avg_conversion_7d ?? 0)}%</strong>
            </div>
            <div class="metric-row">
                <span>Estimated ARPU</span>
                <strong>KES ${escapeHtml(revenue.estimated_arpu_kes ?? 0)}</strong>
            </div>
            <div class="metric-row">
                <span>Estimated churn</span>
                <strong>${escapeHtml(revenue.estimated_churn_rate ?? 0)}%</strong>
            </div>
        </div>
    `;
};

const fetchOperationsIntelligence = async (token) => {
    if (!operationsIntelligenceSummary) {
        return null;
    }
    const params = new URLSearchParams({
        period: operationsPeriodSelect ? operationsPeriodSelect.value : 'monthly',
        window_days: operationsWindowSelect ? operationsWindowSelect.value : '365',
        limit: '10',
    });
    const query = operationsQueryInput ? operationsQueryInput.value.trim() : '';
    if (query) {
        params.set('query', query);
    }
    const payload = await requestJson(`${apiBase}/admin/analytics/operations?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` },
    });
    renderOperationsIntelligence(payload);
    return payload;
};

const wireOperationsIntelligenceForm = (token) => {
    if (!operationsIntelligenceForm) {
        return;
    }
    operationsIntelligenceForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        try {
            await fetchOperationsIntelligence(token);
        } catch (error) {
            renderOperationsIntelligence({ error });
        }
    });
};

const fetchAnalyticsSnapshot = async (token) => {
    const [skillPayload, evolutionPayload, driftPayload] = await Promise.all([
        requestJson(`${apiBase}/admin/analytics/skill-trends?months=3&limit=6`, {
            headers: { Authorization: `Bearer ${token}` },
        }).catch(() => ({ items: [] })),
        requestJson(`${apiBase}/admin/analytics/role-evolution?months=3&limit=6`, {
            headers: { Authorization: `Bearer ${token}` },
        }).catch(() => ({ items: [] })),
        requestJson(`${apiBase}/admin/monitoring/drift?recent_days=30&baseline_days=180`, {
            headers: { Authorization: `Bearer ${token}` },
        }).catch(() => null),
    ]);
    renderSkillTrends(skillPayload);
    renderRoleEvolution(evolutionPayload);
    renderDriftSummary(driftPayload);
};

const formatRunTimestamp = (value) => {
    if (!value) {
        return 'Not run yet';
    }
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
        return value;
    }
    return date.toLocaleString();
};

const summarizeOperation = (operation) => {
    if (!operation) {
        return 'No recent run';
    }
    const details = operation.details || {};
    if (operation.process_type === 'ingest_all' || operation.process_type === 'ingest_government') {
        const count = details.sources_ingested ?? 0;
        return `${count} sources`;
    }
    if (operation.process_type === 'test_scrapers') {
        const summary = details.summary || {};
        const total = summary.total_scrapers ?? 0;
        const ok = summary.successful_scrapers ?? 0;
        return `${ok}/${total} scrapers ok`;
    }
    if (operation.process_type === 'generate_insights' || operation.process_type === 'daily_insights') {
        return operation.status === 'error' ? 'Failed' : 'Completed';
    }
    if (operation.process_type === 'daily_workflow') {
        return operation.status === 'error' ? 'Failed' : 'Completed';
    }
    return operation.message || operation.status || 'Updated';
};

const renderAutomationActivity = (payload) => {
    if (!adminActivity) {
        return;
    }
    const latest = payload?.latest_by_type || {};
    const items = [
        { key: 'ingest_all', label: 'Ingest all sources' },
        { key: 'ingest_government', label: 'Government ingest' },
        { key: 'test_scrapers', label: 'Scraper tests' },
        { key: 'generate_insights', label: 'Insights generation' },
        { key: 'daily_workflow', label: 'Automated workflow' },
        { key: 'daily_insights', label: 'Daily insights job' },
    ];

    adminActivity.innerHTML = items
        .map((item) => {
            const entry = latest[item.key];
            const status = entry?.status || 'unknown';
            const summary = summarizeOperation(entry);
            const lastRun = formatRunTimestamp(entry?.processed_at);
            const summarySafe = escapeHtml(summary);
            const lastRunSafe = escapeHtml(lastRun);
            const statusSafe = escapeHtml(status);
            return `
                <div class="data-row">
                    <div>
                        <strong>${item.label}</strong>
                        <span>${summarySafe} · ${lastRunSafe}</span>
                    </div>
                    <span class="badge">${statusSafe}</span>
                </div>
            `;
        })
        .join('');
};

const refreshAutomationActivity = async (token) => {
    const payload = await requestJson(`${apiBase}/admin/operations?limit=20`, {
        headers: { Authorization: `Bearer ${token}` },
    });
    renderAutomationActivity(payload);
    return payload;
};

const pollAutomationStatus = (processType, token, limitMs = 90000) => {
    const start = Date.now();
    const interval = setInterval(async () => {
        try {
            const payload = await refreshAutomationActivity(token);
            const entry = payload?.latest_by_type?.[processType];
            if (entry && entry.status && entry.status !== 'started') {
                clearInterval(interval);
            }
        } catch (error) {
            clearInterval(interval);
        }
        if (Date.now() - start > limitMs) {
            clearInterval(interval);
        }
    }, 5000);
};

const renderSummaryTable = (items = []) => {
    if (!summaryTableBody) {
        return;
    }
    if (!items.length) {
        summaryTableBody.innerHTML = `
            <tr>
                <td colspan="4" class="panel-note">No data available.</td>
            </tr>
        `;
        return;
    }
    summaryTableBody.innerHTML = items
        .map(
            (item) => {
                const rawValue = item.specific_value ?? item.value;
                const rawValueSafe = escapeHtml(rawValue);
                const normalizedSafe = escapeHtml(
                    item.normalized_value ?? item.specific_value ?? item.value
                );
                const countSafe = escapeHtml(item.count);
                return `
                <tr>
                    <td class="summary-value">${rawValueSafe}</td>
                    <td>${normalizedSafe}</td>
                    <td>${countSafe}</td>
                    <td>
                        <button class="summary-action" type="button" data-summary-value="${rawValueSafe}">View</button>
                    </td>
                </tr>
            `;
            }
        )
        .join('');
};

const openSummaryModal = (title, jobs = []) => {
    if (!summaryModal || !summaryModalBody || !summaryModalTitle) {
        return;
    }
    summaryModalTitle.textContent = title;
    if (!jobs.length) {
        summaryModalBody.innerHTML = '<p class="panel-note">No jobs found.</p>';
    } else {
        summaryModalBody.innerHTML = jobs
            .map(
                (job) => {
                    const title = escapeHtml(job.title);
                    const org = escapeHtml(job.organization || 'Unknown');
                    const location = escapeHtml(job.location || 'Unspecified');
                    const href = escapeHtml(safeUrl(job.url));
                    return `
                    <div class="data-row">
                        <div>
                            <strong>${title}</strong>
                            <span>${org} · ${location}</span>
                        </div>
                        <a class="result-link" href="${href}" target="_blank" rel="noopener">Open</a>
                    </div>
                `;
                }
            )
            .join('');
    }
    summaryModal.classList.add('active');
};

const closeSummaryModal = () => {
    if (!summaryModal) {
        return;
    }
    summaryModal.classList.remove('active');
};

const fetchSummaries = async (dimension, token) => {
    if (!summaryTableBody) {
        return;
    }
    summaryTableBody.innerHTML = `
        <tr>
            <td colspan="4" class="panel-note">Loading...</td>
        </tr>
    `;
    const payload = await requestJson(`${apiBase}/admin/summaries?dimension=${dimension}&limit=12`, {
        headers: { Authorization: `Bearer ${token}` },
    });
    renderSummaryTable(payload.items || []);
};

const wireSummaryActions = (token) => {
    if (summaryDimension) {
        summaryDimension.addEventListener('change', (event) => {
            fetchSummaries(event.target.value, token).catch(() => {
                renderSummaryTable([]);
            });
        });
    }

    if (summaryTableBody) {
        summaryTableBody.addEventListener('click', async (event) => {
            const button = event.target.closest('[data-summary-value]');
            if (!button) {
                return;
            }
            const value = button.dataset.summaryValue;
            const dimension = summaryDimension ? summaryDimension.value : 'title';
            const payload = await requestJson(
                `${apiBase}/admin/summaries/${dimension}/jobs?value=${encodeURIComponent(value)}&limit=20`,
                { headers: { Authorization: `Bearer ${token}` } }
            );
            const titleMap = {
                title: 'Job title',
                skill: 'Skill',
                education: 'Education / degree',
            };
            openSummaryModal(`${titleMap[dimension]}: ${value}`, payload.jobs || []);
        });
    }

    if (summaryModal) {
        summaryModal.addEventListener('click', (event) => {
            if (event.target.matches('[data-modal-close]')) {
                closeSummaryModal();
            }
        });
    }
};

const renderEducationMappings = (mappings = []) => {
    if (!educationMappingList) {
        return;
    }
    if (!mappings.length) {
        educationMappingList.innerHTML = '<p class="panel-note">No mappings yet.</p>';
        return;
    }
    educationMappingList.innerHTML = mappings
        .map(
            (mapping) => {
                const rawSafe = escapeHtml(mapping.raw_value);
                const normalizedSafe = escapeHtml(mapping.normalized_value);
                const notesSafe = escapeHtml(mapping.notes || '');
                const notesFragment = mapping.notes ? ` · ${notesSafe}` : '';
                return `
                <div class="data-row">
                    <div>
                        <strong>${rawSafe}</strong>
                        <span>${normalizedSafe}${notesFragment}</span>
                    </div>
                    <button class="summary-action" type="button" data-edu-edit="${rawSafe}" data-edu-normalized="${normalizedSafe}" data-edu-notes="${notesSafe}">Edit</button>
                </div>
            `;
            }
        )
        .join('');
};

const fetchEducationMappings = async (token) => {
    const payload = await requestJson(`${apiBase}/admin/education-mappings?limit=100`, {
        headers: { Authorization: `Bearer ${token}` },
    });
    renderEducationMappings(payload.mappings || []);
    return payload;
};

const wireEducationMappingForm = (token) => {
    if (!educationMappingForm) {
        return;
    }
    educationMappingForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        const rawValue = educationRaw ? educationRaw.value.trim() : '';
        const normalizedValue = educationNormalized ? educationNormalized.value.trim() : '';
        if (!rawValue || !normalizedValue) {
            setStatus('Education mapping needs both values.', true);
            return;
        }
        await requestJson(`${apiBase}/admin/education-mappings`, {
            method: 'POST',
            headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
            body: JSON.stringify({
                raw_value: rawValue,
                normalized_value: normalizedValue,
                notes: educationNotes ? educationNotes.value.trim() : '',
            }),
        });
        if (educationRaw) educationRaw.value = '';
        if (educationNormalized) educationNormalized.value = '';
        if (educationNotes) educationNotes.value = '';
        await fetchEducationMappings(token);
    });

    if (educationMappingList) {
        educationMappingList.addEventListener('click', (event) => {
            const button = event.target.closest('[data-edu-edit]');
            if (!button) {
                return;
            }
            if (educationRaw) educationRaw.value = button.dataset.eduEdit || '';
            if (educationNormalized) educationNormalized.value = button.dataset.eduNormalized || '';
            if (educationNotes) educationNotes.value = button.dataset.eduNotes || '';
        });
    }
};

const fillLmiAlertSettingsForm = (settingsPayload = {}, source = '') => {
    if (!lmiAlertSettingsForm) {
        return;
    }
    if (lmiAlertThreshold) {
        lmiAlertThreshold.value = String(settingsPayload.threshold ?? 5);
    }
    if (lmiAlertCooldown) {
        lmiAlertCooldown.value = String(settingsPayload.cooldown_hours ?? 6);
    }
    if (lmiAlertInAppEnabled) {
        lmiAlertInAppEnabled.checked = Boolean(settingsPayload.in_app_enabled);
    }
    if (lmiAlertEmailEnabled) {
        lmiAlertEmailEnabled.checked = Boolean(settingsPayload.email_enabled);
    }
    if (lmiAlertWhatsappEnabled) {
        lmiAlertWhatsappEnabled.checked = Boolean(settingsPayload.whatsapp_enabled);
    }
    if (lmiAlertSettingsSource) {
        lmiAlertSettingsSource.textContent = source
            ? `Source: ${source}`
            : 'Source: unknown';
    }
};

const fetchLmiAlertSettings = async (token) => {
    if (!lmiAlertSettingsForm) {
        return null;
    }
    const payload = await requestJson(`${apiBase}/admin/lmi-alert-settings`, {
        headers: { Authorization: `Bearer ${token}` },
    });
    fillLmiAlertSettingsForm(payload.settings || {}, payload.source || '');
    return payload;
};

const renderLmiAlertSettingsHistory = (items = []) => {
    if (!lmiAlertSettingsHistory) {
        return;
    }
    if (!items.length) {
        lmiAlertSettingsHistory.innerHTML = '<p class="panel-note">No settings updates yet.</p>';
        return;
    }

    lmiAlertSettingsHistory.innerHTML = items
        .map((item) => {
            const when = item.processed_at
                ? new Date(item.processed_at).toLocaleString()
                : 'Unknown time';
            const updatedBy = escapeHtml(item.updated_by || 'unknown');
            const settingsPayload = item.settings || {};
            const threshold = escapeHtml(settingsPayload.threshold ?? '--');
            const cooldown = escapeHtml(settingsPayload.cooldown_hours ?? '--');
            const inApp = settingsPayload.in_app_enabled ? 'on' : 'off';
            const email = settingsPayload.email_enabled ? 'on' : 'off';
            const whatsapp = settingsPayload.whatsapp_enabled ? 'on' : 'off';

            return `
                <div class="data-row">
                    <div>
                        <strong>${escapeHtml(when)}</strong>
                        <span>by ${updatedBy}</span>
                    </div>
                    <span class="badge">${escapeHtml(`T:${threshold}% C:${cooldown}h I:${inApp} E:${email} W:${whatsapp}`)}</span>
                </div>
            `;
        })
        .join('');
};

const fetchLmiAlertSettingsHistory = async (token) => {
    if (!lmiAlertSettingsHistory) {
        return null;
    }
    const payload = await requestJson(`${apiBase}/admin/lmi-alert-settings/history?limit=8`, {
        headers: { Authorization: `Bearer ${token}` },
    });
    renderLmiAlertSettingsHistory(payload.history || []);
    return payload;
};

const wireLmiAlertSettingsForm = (token) => {
    if (!lmiAlertSettingsForm) {
        return;
    }
    lmiAlertSettingsForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        const threshold = Number(lmiAlertThreshold ? lmiAlertThreshold.value : 5);
        const cooldown = Number(lmiAlertCooldown ? lmiAlertCooldown.value : 6);

        await requestJson(`${apiBase}/admin/lmi-alert-settings`, {
            method: 'PUT',
            headers: {
                Authorization: `Bearer ${token}`,
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                threshold,
                cooldown_hours: cooldown,
                in_app_enabled: Boolean(lmiAlertInAppEnabled?.checked),
                email_enabled: Boolean(lmiAlertEmailEnabled?.checked),
                whatsapp_enabled: Boolean(lmiAlertWhatsappEnabled?.checked),
            }),
        });

        await fetchLmiAlertSettings(token);
        await fetchLmiAlertSettingsHistory(token);
        const lmiQualityPayload = await requestJson(`${apiBase}/admin/lmi-quality`, {
            headers: { Authorization: `Bearer ${token}` },
        }).catch(() => null);
        if (lmiQualityPayload && !lmiQualityPayload.error) {
            renderLmiQuality(lmiQualityPayload);
        }
        setStatus('LMI alert controls saved.');
    });
};

const wireActions = (token) => {
    document.querySelectorAll('[data-admin-action]').forEach((button) => {
        button.addEventListener('click', async () => {
            const action = button.dataset.adminAction;
            setStatus('');
            setActionButtonsDisabled(true);
            try {
                let response;
                if (action === 'ingest') {
                    setActionLoading(true, 'Queueing ingestion sources…');
                    response = await requestJson(`${apiBase}/admin/ingest`, {
                        method: 'POST',
                        headers: { Authorization: `Bearer ${token}` },
                    });
                    setStatus(`Ingest started. ${response.ingested || 0} sources queued.`);
                } else if (action === 'ingest-government') {
                    setActionLoading(true, 'Queueing government ingestion…');
                    response = await requestJson(`${apiBase}/admin/ingest/government`, {
                        method: 'POST',
                        headers: { Authorization: `Bearer ${token}` },
                    });
                    setStatus(`Gov ingest started. ${response.ingested || 0} sources queued.`);
                } else if (action === 'test-scrapers') {
                    setActionLoading(true, 'Running scraper diagnostics…');
                    response = await requestJson(`${apiBase}/workflow/test-scrapers`, {
                        method: 'POST',
                        headers: { Authorization: `Bearer ${token}` },
                    });
                    const summary = response.summary || {};
                    setStatus(
                        `Scraper test complete. ${summary.successful_scrapers || 0}/${summary.total_scrapers || 0} ok.`
                    );
                } else if (action === 'generate-insights') {
                    setActionLoading(true, 'Generating insights…');
                    await requestJson(`${apiBase}/workflow/generate-insights`, {
                        method: 'POST',
                        headers: { Authorization: `Bearer ${token}` },
                    });
                    setStatus('Insights generation started.');
                    pollAutomationStatus('generate_insights', token);
                }
                await refreshAutomationActivity(token);
            } catch (error) {
                setStatus(error.message, true);
            } finally {
                setActionLoading(false, '');
                setActionButtonsDisabled(false);
            }
        });
    });
};

/* ── Government Source Controls ── */
const wireGovControls = (token) => {
    const runGovAction = async (endpoint, label, method = 'POST') => {
        if (govActionStatus) govActionStatus.textContent = `Running ${label}…`;
        try {
            const res = await requestJson(`${apiBase}/admin/government/${endpoint}`, {
                method,
                headers: { Authorization: `Bearer ${token}` },
            });
            const msg = res.message || res.status || `${label} complete`;
            if (govActionStatus) govActionStatus.textContent = escapeHtml(msg);
        } catch (err) {
            if (govActionStatus) govActionStatus.textContent = `Error: ${escapeHtml(err.message)}`;
        }
    };
    if (govQualityCheckBtn) {
        govQualityCheckBtn.addEventListener('click', () => runGovAction('quality', 'Quality check', 'GET'));
    }
    if (govProcessBtn) {
        govProcessBtn.addEventListener('click', () => runGovAction('process', 'Source processing'));
    }
    if (govQuarantineBtn) {
        govQuarantineBtn.addEventListener('click', () => runGovAction('quarantine', 'Quarantine review'));
    }
};

/* ── Moderation Queue (placeholder rendering) ── */
const renderModerationQueue = (items) => {
    if (!moderationQueue) return;
    if (!items || items.length === 0) {
        moderationQueue.innerHTML = '<p class="panel-placeholder">No flagged listings.</p>';
        return;
    }
    moderationQueue.innerHTML = items
        .map((item) => {
            const titleSafe = escapeHtml(item.title || 'Untitled');
            const reasonSafe = escapeHtml(item.reason || 'Flagged');
            const statusSafe = escapeHtml(item.status || 'pending');
            return `<div class="data-row">
                <div><strong>${titleSafe}</strong><span>${reasonSafe}</span></div>
                <span class="badge">${statusSafe}</span>
            </div>`;
        })
        .join('');
};

const updateModerationStats = (stats) => {
    if (modPending) modPending.textContent = stats.pending ?? '--';
    if (modApproved) modApproved.textContent = stats.approved ?? '--';
    if (modRejected) modRejected.textContent = stats.rejected ?? '--';
    if (modAvgTime) modAvgTime.textContent = stats.avg_time ?? '--';
};

/* ── Dedup Review (placeholder rendering) ── */
const renderDedupCandidates = (candidates) => {
    if (!dedupCandidatesList) return;
    if (!candidates || candidates.length === 0) {
        dedupCandidatesList.innerHTML = '<p class="panel-placeholder">No duplicate candidates found.</p>';
        return;
    }
    dedupCandidatesList.innerHTML = candidates
        .map((c) => {
            const aSafe = escapeHtml(c.title_a || 'Job A');
            const bSafe = escapeHtml(c.title_b || 'Job B');
            const scoreSafe = escapeHtml(
                typeof c.similarity === 'number' ? `${(c.similarity * 100).toFixed(0)}%` : '--'
            );
            return `<div class="data-row" data-dedup-id="${escapeHtml(c.id || '')}">
                <div><strong>${aSafe}</strong> ↔ <strong>${bSafe}</strong></div>
                <span class="badge">${scoreSafe} match</span>
            </div>`;
        })
        .join('');
};

const updateDedupStats = (stats) => {
    if (dedupTotal) dedupTotal.textContent = stats.total ?? '--';
    if (dedupMerged) dedupMerged.textContent = stats.merged ?? '--';
    if (dedupDismissed) dedupDismissed.textContent = stats.dismissed ?? '--';
    if (dedupPending) dedupPending.textContent = stats.pending ?? '--';
};

/* ── Audit Log (placeholder rendering) ── */
const renderAuditLog = (entries) => {
    if (!auditLogTableBody) return;
    if (!entries || entries.length === 0) {
        auditLogTableBody.innerHTML =
            '<tr><td colspan="5" class="panel-placeholder">No audit entries yet.</td></tr>';
        return;
    }
    auditLogTableBody.innerHTML = entries
        .map((e) => {
            const ts = escapeHtml(e.timestamp ? new Date(e.timestamp).toLocaleString() : '--');
            return `<tr>
                <td>${ts}</td>
                <td>${escapeHtml(e.admin || '--')}</td>
                <td>${escapeHtml(e.action || '--')}</td>
                <td>${escapeHtml(e.target || '--')}</td>
                <td>${escapeHtml(e.details || '--')}</td>
            </tr>`;
        })
        .join('');
};

const renderSystemEvents = (events) => {
    if (!systemEventsList) return;
    if (!events || events.length === 0) {
        systemEventsList.innerHTML = '<p class="panel-placeholder">No recent system events.</p>';
        return;
    }
    systemEventsList.innerHTML = events
        .map((ev) => {
            const ts = escapeHtml(ev.timestamp ? new Date(ev.timestamp).toLocaleString() : '--');
            return `<div class="data-row">
                <div><strong>${escapeHtml(ev.event || 'Event')}</strong><span>${ts}</span></div>
                <span class="badge">${escapeHtml(ev.level || 'info')}</span>
            </div>`;
        })
        .join('');
};

/* ── Live data loaders for new admin sections ── */

const loadAdminSections = async (token) => {
    const headers = { Authorization: `Bearer ${token}` };

    const [dedupData, dedupStatsData, modQueue, modStatsData, auditData, eventsData] =
        await Promise.all([
            requestJson(`${apiBase}/admin/dedup/candidates?limit=50`, { headers }).catch(() => null),
            requestJson(`${apiBase}/admin/dedup/stats`, { headers }).catch(() => null),
            requestJson(`${apiBase}/admin/moderation/queue?limit=50`, { headers }).catch(() => null),
            requestJson(`${apiBase}/admin/moderation/stats`, { headers }).catch(() => null),
            requestJson(`${apiBase}/admin/audit-log?limit=50`, { headers }).catch(() => null),
            requestJson(`${apiBase}/admin/system-events?limit=30`, { headers }).catch(() => null),
        ]);

    renderDedupCandidates(dedupData?.candidates || []);
    updateDedupStats(dedupStatsData || { total: 0, merged: 0, dismissed: 0, pending: 0 });

    renderModerationQueue(modQueue?.items || []);
    updateModerationStats(modStatsData || { pending: 0, approved: 0, rejected: 0, avg_time: '—' });

    renderAuditLog(auditData?.entries || []);
    renderSystemEvents(eventsData?.events || []);

    /* Wire dedup action buttons */
    if (dedupMergeBtn) {
        dedupMergeBtn.addEventListener('click', async () => {
            const selected = document.querySelector('[data-dedup-id].selected');
            if (!selected) { setStatus('Select a duplicate pair first.', true); return; }
            const jobId = selected.dataset.dedupId;
            try {
                await requestJson(`${apiBase}/admin/dedup/merge?job_id=${jobId}`, {
                    method: 'POST', headers,
                });
                setStatus('Pair merged successfully.');
                await loadAdminSections(token);
            } catch (err) { setStatus(err.message || 'Merge failed', true); }
        });
    }
    if (dedupDismissBtn) {
        dedupDismissBtn.addEventListener('click', async () => {
            const selected = document.querySelector('[data-dedup-id].selected');
            if (!selected) { setStatus('Select a duplicate pair first.', true); return; }
            const jobId = selected.dataset.dedupId;
            try {
                await requestJson(`${apiBase}/admin/dedup/dismiss?job_id=${jobId}`, {
                    method: 'POST', headers,
                });
                setStatus('Pair dismissed.');
                await loadAdminSections(token);
            } catch (err) { setStatus(err.message || 'Dismiss failed', true); }
        });
    }

    /* Make dedup rows selectable */
    if (dedupCandidatesList) {
        dedupCandidatesList.addEventListener('click', (e) => {
            const row = e.target.closest('[data-dedup-id]');
            if (!row) return;
            dedupCandidatesList.querySelectorAll('.selected').forEach((el) => el.classList.remove('selected'));
            row.classList.add('selected');
        });
    }
};

const boot = async () => {
    const auth = getAuth();
    if (!auth || !auth.access_token) {
        if (window.location.hostname === '::') {
            showGate('You are on [::]. Use http://127.0.0.1:5173 so your admin session persists.');
        } else {
            showGate('No saved session found. Sign in with an admin account.');
        }
        return;
    }

    try {
        const me = await requestJson(`${apiBase}/auth/me`, {
            headers: { Authorization: `Bearer ${auth.access_token}` },
        });
        if (!me.is_admin) {
            showGate('Signed in, but this account is not an admin.');
            return;
        }

        const displayName = me.full_name || me.email || 'Admin';
        adminUserChip.textContent = `Signed in as ${displayName}`;
        adminUserChip.title = displayName;
        showAdminApp();
        wireActions(auth.access_token);

        const [
            overview,
            usersPayload,
            jobsPayload,
            sourcesPayload,
            operationsPayload,
            lmiQualityPayload,
        ] = await Promise.all([
            requestJson(`${apiBase}/admin/overview`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch((error) => ({ error })),
            requestJson(`${apiBase}/admin/users?limit=8`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch((error) => ({ error })),
            requestJson(`${apiBase}/admin/jobs?limit=8`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch((error) => ({ error })),
            requestJson(`${apiBase}/admin/sources?source_type=government`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch((error) => ({ error })),
            requestJson(`${apiBase}/admin/operations?limit=20`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch((error) => ({ error })),
            requestJson(`${apiBase}/admin/lmi-quality`, {
                headers: { Authorization: `Bearer ${auth.access_token}` },
            }).catch((error) => ({ error })),
        ]);

        if (overview && overview.error) {
            if (overview.error.status === 401 || overview.error.status === 403) {
                showGate('Session expired. Sign in again with an admin account.');
                return;
            }
            setStatus('Backend not reachable. Make sure the API is running.', true);
        } else if (overview) {
            renderKpis(overview);
            renderCoverage(overview);
            renderPipelineStats(overview);
        }

        if (usersPayload && !usersPayload.error) {
            renderUserList(usersPayload.users || []);
        }
        if (jobsPayload && !jobsPayload.error) {
            renderJobList(jobsPayload.jobs || []);
        }
        if (sourcesPayload && !sourcesPayload.error) {
            renderSourceList(sourcesPayload.sources || []);
        }
        if (operationsPayload && !operationsPayload.error) {
            renderAutomationActivity(operationsPayload);
        }
        if (lmiQualityPayload && !lmiQualityPayload.error) {
            renderLmiQuality(lmiQualityPayload);
        } else {
            renderLmiQuality(null);
        }

        if (adminSkillTrends || adminRoleEvolution || adminDriftSummary) {
            await fetchAnalyticsSnapshot(auth.access_token);
        }
        if (operationsIntelligenceSummary) {
            await fetchOperationsIntelligence(auth.access_token).catch((error) => {
                renderOperationsIntelligence({ error });
            });
            wireOperationsIntelligenceForm(auth.access_token);
        }

        if (summaryDimension) {
            await fetchSummaries(summaryDimension.value, auth.access_token);
            wireSummaryActions(auth.access_token);
        }
        if (educationMappingForm) {
            await fetchEducationMappings(auth.access_token);
            wireEducationMappingForm(auth.access_token);
        }
        if (lmiAlertSettingsForm) {
            await fetchLmiAlertSettings(auth.access_token);
            await fetchLmiAlertSettingsHistory(auth.access_token);
            wireLmiAlertSettingsForm(auth.access_token);
        }

        if (adminSignOut) {
            adminSignOut.addEventListener('click', async () => {
                adminSignOut.disabled = true;
                const result = await window.NEXTSTEP_SESSION.createSession({
                    apiBase,
                    storageKey: authStorageKey,
                }).signOut();
                adminSignOut.disabled = false;
                if (!result.ok) {
                    window.alert(result.message);
                    return;
                }
                window.location.href = 'index.html';
            });
        }

        /* Wire new admin sections */
        wireGovControls(auth.access_token);

        /* Load live data for dedup, moderation, audit, system events */
        await loadAdminSections(auth.access_token);
    } catch (error) {
        if (error.status === 401 || error.status === 403) {
            showGate('Session expired. Sign in again with an admin account.');
        } else {
            showGate('Backend not reachable. Make sure the API is running.');
        }
        setStatus(error.message, true);
    }
};

boot();

/* ── Section nav active-state scroll-spy ── */
(() => {
    const navLinks = document.querySelectorAll('.admin-section-nav a[href^="#"]');
    if (!navLinks.length) return;

    const setActive = (hash) => {
        navLinks.forEach((link) => {
            link.classList.toggle('active', link.getAttribute('href') === hash);
        });
    };

    const sectionIds = [...navLinks].map((l) => l.getAttribute('href').slice(1));

    const observer = new IntersectionObserver(
        (entries) => {
            for (const entry of entries) {
                if (entry.isIntersecting) {
                    setActive('#' + entry.target.id);
                    break;
                }
            }
        },
        { rootMargin: '-20% 0px -60% 0px', threshold: 0 }
    );

    sectionIds.forEach((id) => {
        const el = document.getElementById(id);
        if (el) observer.observe(el);
    });

    navLinks.forEach((link) => {
        link.addEventListener('click', () => setActive(link.getAttribute('href')));
    });
})();
