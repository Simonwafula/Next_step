// Shared session helper (renewal and sign-out). Access tokens last 30 minutes; when an
// authenticated (Bearer) request gets 401, renew the access token once with
// the stored refresh token (or the httponly refresh cookie) and retry.
(function (global) {
    const createSession = ({ apiBase, storageKey = 'nextstep_auth', fetchImpl, storage } = {}) => {
        const doFetch = fetchImpl || ((...args) => global.fetch(...args));
        const store = storage || global.localStorage;

        const getAuth = () => {
            try {
                const auth = JSON.parse(store.getItem(storageKey) || 'null');
                if (auth && typeof auth === 'object' && 'refresh_token' in auth) {
                    // Refresh tokens live only in the httponly cookie.
                    delete auth.refresh_token;
                    store.setItem(storageKey, JSON.stringify(auth));
                }
                return auth;
            } catch (error) {
                return null;
            }
        };

        const hasBearer = (options) => {
            const value = options && options.headers && options.headers.Authorization;
            return typeof value === 'string' && value.startsWith('Bearer ');
        };

        // Always send the newest stored token, so callers holding an old
        // token in a closure keep working after a refresh.
        const withCurrentToken = (options) => {
            if (!hasBearer(options)) {
                return options;
            }
            const auth = getAuth();
            if (!auth || !auth.access_token) {
                return options;
            }
            return {
                ...options,
                headers: { ...options.headers, Authorization: `Bearer ${auth.access_token}` },
            };
        };

        // One refresh at a time; concurrent 401s share the same attempt.
        let inFlight = null;
        let signingOut = false;
        const refresh = () => {
            if (signingOut) return Promise.resolve(null);
            if (!inFlight) {
                inFlight = (async () => {
                    const auth = getAuth();
                    const response = await doFetch(`${apiBase}/auth/refresh`, {
                        method: 'POST',
                        credentials: 'same-origin',
                    });
                    if (!response.ok) {
                        if (response.status !== 401 && response.status !== 403) {
                            throw new Error('Session renewal unavailable. Please retry.');
                        }
                        return null;
                    }
                    const payload = await response.json().catch(() => null);
                    if (!payload?.access_token) throw new Error('Invalid session response.');
                    if (signingOut || getAuth()?.access_token !== auth?.access_token) return null;
                    const merged = { ...(auth || {}), ...payload };
                    delete merged.refresh_token;
                    store.setItem(storageKey, JSON.stringify(merged));
                    return payload.access_token;
                })()
                    .finally(() => {
                        inFlight = null;
                    });
            }
            return inFlight;
        };

        const requestJson = async (url, options = {}) => {
            const started = getAuth();
            if (hasBearer(options) && (signingOut || !started?.access_token)) {
                throw Object.assign(new Error('Please sign in again.'), { status: 401 });
            }
            const sent = withCurrentToken(options);
            let response = await doFetch(url, sent);
            if (response.status === 401 && hasBearer(sent) && !signingOut) {
                const current = getAuth();
                if (!current || current.user?.id !== started?.user?.id) {
                    throw Object.assign(new Error('Account changed. Reload this page.'), { status: 401 });
                }
                const latest = current.access_token;
                const changed = latest && sent.headers.Authorization !== `Bearer ${latest}`;
                if (changed || await refresh()) {
                    response = await doFetch(url, withCurrentToken(options));
                }
            }
            const payload = await response.json().catch(() => ({}));
            if (!response.ok) {
                const detail = Array.isArray(payload.detail)
                    ? payload.detail.map(item => item.msg).filter(Boolean).join('. ')
                    : payload.detail;
                const error = new Error(detail || `Request failed (${response.status})`);
                error.status = response.status;
                throw error;
            }
            return payload;
        };

        // Ask the backend to clear the httponly session cookies, then drop
        // the stored tokens. If the server cannot be reached, keep the local
        // session so the page does not claim a sign-out that did not happen.
        const signOut = async () => {
            const auth = getAuth();
            const headers = {};
            if (auth && auth.access_token) {
                headers.Authorization = `Bearer ${auth.access_token}`;
            }
            let response;
            signingOut = true;
            try {
                if (inFlight) await inFlight.catch(() => null);
                response = await doFetch(`${apiBase}/auth/logout`, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers,
                });
            } catch (error) {
                signingOut = false;
                return {
                    ok: false,
                    message: 'Could not reach the server, so you are still signed in. Please try again.',
                };
            }
            signingOut = false;
            if (!response.ok) {
                return {
                    ok: false,
                    message: `Sign-out failed (${response.status}), so you are still signed in. Please try again.`,
                };
            }
            store.removeItem(storageKey);
            return { ok: true };
        };

        return { getAuth, refresh, requestJson, signOut };
    };

    global.NEXTSTEP_SESSION = { createSession };
})(typeof window !== 'undefined' ? window : globalThis);
