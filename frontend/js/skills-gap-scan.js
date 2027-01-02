const apiBase = document.body.dataset.apiBase || '/api';

const form = document.getElementById('skillsGapForm');
const targetRoleInput = document.getElementById('targetRole');
const scanMessage = document.getElementById('scanMessage');
const scanResults = document.getElementById('scanResults');

const scanTargetRole = document.getElementById('scanTargetRole');
const scanMatchPercentage = document.getElementById('scanMatchPercentage');
const scanExpectedPay = document.getElementById('scanExpectedPay');
const scanMissingSkills = document.getElementById('scanMissingSkills');
const scanMatchingSkills = document.getElementById('scanMatchingSkills');
const scanProjects = document.getElementById('scanProjects');
const scanActionPlan = document.getElementById('scanActionPlan');
const scanProvenance = document.getElementById('scanProvenance');

const { escapeHtml } = window.NEXTSTEP_SANITIZE || {
    escapeHtml: (value) => String(value ?? ''),
};

const session = window.NEXTSTEP_SESSION.createSession({ apiBase });
const { requestJson } = session;
const getAuth = () => session.getAuth();

const startUpgradeCheckout = async (authToken, planCode = 'professional_monthly') => {
    const checkout = await requestJson(`${apiBase}/users/subscription/checkout`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${authToken}`,
        },
        body: JSON.stringify({ plan_code: planCode, provider: 'paystack' }),
    });
    window.location.href = checkout.checkout_url;
};

const showUpgradePrompt = (authToken) => {
    scanMessage.classList.add('auth-error');
    scanMessage.innerHTML = 'This feature requires a Professional subscription. <button id="upgradeNowBtn" type="button" class="solid-btn">Upgrade to Professional</button><span id="upgradePlanDetail" class="panel-note"></span><span id="upgradeError" class="panel-note" role="alert"></span>';
    const button = document.getElementById('upgradeNowBtn');
    if (!button) {
        return;
    }
    button.addEventListener('click', async () => {
        button.disabled = true;
        try {
            await startUpgradeCheckout(authToken);
        } catch (error) {
            const errorEl = document.getElementById('upgradeError');
            if (errorEl) {
                errorEl.textContent = ` ${error.message}`;
            } else {
                scanMessage.textContent = error.message;
            }
            scanMessage.classList.add('auth-error');
            button.disabled = false;
        }
    });
    requestJson(`${apiBase}/users/subscription/plans`, {
        headers: { Authorization: `Bearer ${authToken}` },
    }).then((data) => {
        const plan = (data.plans || []).find((item) => item.code === 'professional_monthly');
        const detail = document.getElementById('upgradePlanDetail');
        if (plan && detail) {
            detail.textContent = ` ${plan.name}: ${plan.currency} ${Number(plan.amount).toLocaleString()} for ${plan.duration_days} days — ${(plan.features || []).join(', ')}.`;
        }
    }).catch(() => {});
};

const renderProvenance = (result) => {
    if (!scanProvenance) return;
    const provenance = result.intelligence_provenance || {};
    const notes = [];
    if (provenance.confidence_note) notes.push(provenance.confidence_note);
    if (Number(provenance.sample_size) > 0) {
        notes.push(`${provenance.sample_size} job posts in baseline`);
    }
    if (provenance.baseline_updated_at) {
        const updated = new Date(provenance.baseline_updated_at);
        if (!Number.isNaN(updated.getTime())) {
            notes.push(`baseline updated ${updated.toLocaleDateString('en-KE')}`);
        }
    }
    const salarySamples = Number(result.salary_sample_size || 0);
    if (salarySamples > 0) {
        notes.push(`salary range from ${salarySamples} stored salary ${salarySamples === 1 ? 'row' : 'rows'}`);
    } else if (Object.prototype.hasOwnProperty.call(result, 'salary_sample_size')) {
        notes.push('salary range is a fallback estimate (no stored salary rows)');
    }
    scanProvenance.textContent = notes.length ? `Data notes: ${notes.join(' · ')}` : '';
};

const renderCoverage = (result) => {
    const note = document.getElementById('scanCoverageNote');
    const matched = result.matching_skills?.length;
    const total = matched + result.missing_skills?.length;
    scanMatchPercentage.textContent = '—';
    if (!total) {
        note.textContent = 'Too little role data to compare skills.';
    } else if (result.has_profile_skills === false) {
        note.textContent = 'Add skills to your profile to see coverage.';
    } else if (!Number.isFinite(result.match_percentage)) {
        note.textContent = 'Coverage unavailable.';
    } else {
        scanMatchPercentage.textContent = `${result.match_percentage}%`;
        note.textContent = `${matched} of ${total} role skills listed in your profile.`;
    }
};

const renderSkillChips = (container, skills) => {
    container.innerHTML = '';
    if (!Array.isArray(skills) || !skills.length) {
        container.innerHTML = '<span>None</span>';
        return;
    }

    skills.forEach((skill) => {
        const chip = document.createElement('span');
        chip.textContent = skill;
        container.appendChild(chip);
    });
};

const renderRows = (container, rows) => {
    container.innerHTML = '';
    if (!rows.length) {
        container.innerHTML = '<p class="panel-note">No items yet.</p>';
        return;
    }

    container.innerHTML = rows
        .map((row) => `<div class="data-row"><strong>${escapeHtml(row)}</strong></div>`)
        .join('');
};

const renderActionPlan = (plan) => {
    const rows = [
        `30 days: ${plan?.['30_days'] || 'Not available'}`,
        `60 days: ${plan?.['60_days'] || 'Not available'}`,
        `90 days: ${plan?.['90_days'] || 'Not available'}`,
    ];
    renderRows(scanActionPlan, rows);
};

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    scanMessage.textContent = '';

    const auth = getAuth();
    if (!auth?.access_token) {
        scanMessage.textContent = 'Please sign in first to run your skills gap scan.';
        scanMessage.classList.add('auth-error');
        return;
    }

    try {
        const result = await requestJson(`${apiBase}/users/skills-gap-scan`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${auth.access_token}`,
            },
            body: JSON.stringify({ target_role: targetRoleInput.value.trim() }),
        });

        scanTargetRole.textContent = result.target_role || '--';
        renderCoverage(result);
        scanExpectedPay.textContent = result.expected_pay_range || '--';
        renderProvenance(result);

        renderSkillChips(scanMissingSkills, result.missing_skills || []);
        renderSkillChips(scanMatchingSkills, result.matching_skills || []);
        renderRows(scanProjects, result.recommended_projects || []);
        renderActionPlan(result.action_plan_30_60_90 || {});

        scanResults.hidden = false;
        scanMessage.textContent = 'Scan complete.';
        scanMessage.classList.remove('auth-error');
    } catch (error) {
        scanResults.hidden = true;
        if (error.status === 403 && auth?.access_token) {
            showUpgradePrompt(auth.access_token);
            return;
        }
        scanMessage.classList.add('auth-error');
        scanMessage.textContent = error.message;
    }
});
