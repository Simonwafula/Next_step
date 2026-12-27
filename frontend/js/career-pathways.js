const apiBase = document.body.dataset.apiBase || '/api';

const form = document.getElementById('pathwayForm');
const roleSlug = document.getElementById('roleSlug');
const pathwayMessage = document.getElementById('pathwayMessage');
const pathwayResults = document.getElementById('pathwayResults');

const pathwayTitle = document.getElementById('pathwayTitle');
const pathwaySkills = document.getElementById('pathwaySkills');
const pathwayCerts = document.getElementById('pathwayCerts');
const pathwayLadder = document.getElementById('pathwayLadder');
const pathwayEmployers = document.getElementById('pathwayEmployers');
const pathwayResources = document.getElementById('pathwayResources');
const pathwayProjects = document.getElementById('pathwayProjects');
const pathwayProvenance = document.getElementById('pathwayProvenance');

const { escapeHtml } = window.NEXTSTEP_SANITIZE || {
    escapeHtml: (value) => String(value ?? ''),
};

const session = window.NEXTSTEP_SESSION.createSession({ apiBase });
const { requestJson } = session;

const getAuth = () => session.getAuth();

const startUpgradeCheckout = async (authToken, planCode = 'professional_monthly', provider = 'pesapal') => {
    const checkout = await requestJson(`${apiBase}/users/subscription/checkout`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${authToken}`,
        },
        body: JSON.stringify({ plan_code: planCode, provider }),
    });
    window.location.href = checkout.checkout_url;
};

const showUpgradePrompt = (authToken) => {
    pathwayMessage.classList.add('auth-error');
    pathwayMessage.innerHTML = 'Career pathways are a Professional feature. <button id="pathwayUpgradeBtn" type="button" class="solid-btn">Upgrade to Professional</button><span id="pathwayPlanDetail" class="panel-note"></span><span id="pathwayUpgradeError" class="panel-note" role="alert"></span>';
    const button = document.getElementById('pathwayUpgradeBtn');
    if (!button) {
        return;
    }
    button.addEventListener('click', async () => {
        button.disabled = true;
        try {
            await startUpgradeCheckout(authToken);
        } catch (error) {
            const errorEl = document.getElementById('pathwayUpgradeError');
            if (errorEl) {
                errorEl.textContent = ` ${error.message}`;
            } else {
                pathwayMessage.textContent = error.message;
            }
            pathwayMessage.classList.add('auth-error');
            button.disabled = false;
        }
    });
    requestJson(`${apiBase}/users/subscription/plans`, {
        headers: { Authorization: `Bearer ${authToken}` },
    }).then((data) => {
        const plan = (data.plans || []).find((item) => item.code === 'professional_monthly');
        const detail = document.getElementById('pathwayPlanDetail');
        if (plan && detail) {
            detail.textContent = ` ${plan.name}: ${plan.currency} ${Number(plan.amount).toLocaleString()} for ${plan.duration_days} days — ${(plan.features || []).join(', ')}.`;
        }
    }).catch(() => {});
};

const renderProvenance = (payload) => {
    if (!pathwayProvenance) return;
    const provenance = payload.intelligence_provenance || {};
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
    if (!payload.market_data) {
        notes.push('editorial guidance until enough market data is available');
    }
    pathwayProvenance.textContent = notes.length ? `Data notes: ${notes.join(' · ')}` : '';
};

const renderChipList = (container, items) => {
    container.innerHTML = '';
    if (!items?.length) {
        container.innerHTML = '<span>Not available</span>';
        return;
    }

    items.forEach((item) => {
        const chip = document.createElement('span');
        chip.textContent = item;
        container.appendChild(chip);
    });
};

const renderRows = (container, items) => {
    container.innerHTML = '';
    if (!items?.length) {
        container.innerHTML = '<p class="panel-note">No data available.</p>';
        return;
    }

    container.innerHTML = items
        .map((item) => `<div class="data-row"><strong>${escapeHtml(item)}</strong></div>`)
        .join('');
};

(() => {
    const requested = new URLSearchParams(window.location.search).get('role');
    if (!requested) return;
    if (Array.from(roleSlug.options).some((option) => option.value === requested)) {
        roleSlug.value = requested;
    }
})();

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    pathwayMessage.textContent = '';
    const auth = getAuth();

    if (!auth?.access_token) {
        pathwayResults.hidden = true;
        pathwayMessage.classList.add('auth-error');
        pathwayMessage.textContent = 'Please sign in to access career pathways.';
        return;
    }

    try {
        const payload = await requestJson(`${apiBase}/career-pathways/${roleSlug.value}`, {
            headers: {
                Authorization: `Bearer ${auth.access_token}`,
            },
        });

        pathwayTitle.textContent = payload.title || '--';
        renderProvenance(payload);
        renderChipList(pathwaySkills, payload.required_skills || []);
        renderRows(pathwayCerts, payload.certifications || []);
        renderRows(
            pathwayLadder,
            (payload.experience_ladder || []).map((row) => {
                const samples = Number(row.salary_sample_size || 0);
                const note = row.salary_low_confidence
                    ? ` (limited salary data${samples ? `, ${samples} ${samples === 1 ? 'row' : 'rows'}` : ''})`
                    : samples
                        ? ` (${samples} salary ${samples === 1 ? 'row' : 'rows'})`
                        : '';
                return `${row.level}: ${row.salary_range}${note}`;
            })
        );
        renderRows(pathwayEmployers, payload.employers_hiring || []);
        renderRows(pathwayResources, payload.learning_resources || []);
        renderRows(pathwayProjects, payload.project_ideas || []);

        pathwayResults.hidden = false;
        pathwayMessage.classList.remove('auth-error');
        pathwayMessage.textContent = 'Roadmap loaded.';
    } catch (error) {
        pathwayResults.hidden = true;
        if (error.status === 403) {
            showUpgradePrompt(auth.access_token);
            return;
        }
        pathwayMessage.classList.add('auth-error');
        pathwayMessage.textContent = error.message;
    }
});
