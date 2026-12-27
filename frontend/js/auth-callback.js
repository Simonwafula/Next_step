// Google OAuth callback: exchange the code and state, then route to a safe destination.
(function () {
    const apiBase = document.body.dataset.apiBase || `${window.location.origin}/api`;
    const params = new URLSearchParams(window.location.search);
    const code = params.get('code');
    const state = params.get('state');
    const providerError = params.get('error');
    const statusEl = document.getElementById('status');
    const returnLink = document.getElementById('returnLink');
    const pendingKey = 'nextstep_pending_profile';
    const nextKey = 'nextstep_auth_next';
    const { safeLocalDestination } = window.NEXTSTEP_SANITIZE || {
        safeLocalDestination: () => null,
    };

    const storedNext = window.sessionStorage.getItem(nextKey);
    const safeNext = safeLocalDestination(params.get('next') || storedNext);
    window.sessionStorage.removeItem(nextKey);

    const goHome = (user) => {
        if (user && user.is_admin) {
            window.location.href = '/admin.html';
            return;
        }
        if (safeNext) {
            window.location.href = safeNext;
            return;
        }
        if (user && user.can_view_management) {
            window.location.href = '/management.html';
            return;
        }
        window.location.href = '/dashboard.html';
    };

    if (providerError) {
        statusEl.textContent = 'Google sign-in was cancelled or denied. You can close this page and try again.';
    } else if (!code || !state) {
        statusEl.textContent = 'Missing authorization code or state. Please start sign-in again.';
    } else {
        const query = new URLSearchParams({ code, state });
        fetch(`${apiBase}/auth/google/callback?${query}`, { credentials: 'same-origin' })
            .then((response) => response.json().then((data) => ({ ok: response.ok, data })))
            .then(({ ok, data }) => {
                if (!ok) {
                    throw new Error(data.detail || 'Google sign-in failed');
                }
                const { refresh_token: _drop, ...sessionData } = data;
                window.localStorage.setItem('nextstep_auth', JSON.stringify(sessionData));
                const user = data.user || {};
                const pendingRaw = window.sessionStorage.getItem(pendingKey);
                window.sessionStorage.removeItem(pendingKey);
                let pending = null;
                if (pendingRaw) {
                    try {
                        pending = JSON.parse(pendingRaw);
                    } catch (error) {
                        pending = null;
                    }
                }
                // A returning user may have clicked Google on the signup tab.
                // Never overwrite an existing profile with a signup draft.
                if (data.new_account && (pending?.location || Object.keys(pending?.skills || {}).length)) {
                    fetch(`${apiBase}/auth/profile`, {
                        method: 'PUT',
                        headers: {
                            'Content-Type': 'application/json',
                            Authorization: `Bearer ${data.access_token}`,
                        },
                        body: JSON.stringify({
                            preferred_locations: pending.location ? [pending.location] : undefined,
                            skills: pending.skills || undefined,
                        }),
                    }).then((response) => {
                        if (!response.ok) throw new Error('Profile setup failed');
                        goHome(user);
                    }).catch(() => {
                        statusEl.textContent = 'Signed in. Add your skills and location on your profile.';
                        if (returnLink) {
                            returnLink.href = safeNext || '/dashboard.html';
                            returnLink.textContent = safeNext ? 'Continue' : 'Open dashboard';
                        }
                    });
                } else {
                    statusEl.textContent = 'Signed in. Redirecting...';
                    setTimeout(() => goHome(user), 800);
                }
            })
            .catch((error) => {
                statusEl.textContent = error.message;
            });
    }
})();
