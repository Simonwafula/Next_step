// Shared session helper. Access tokens last 30 minutes; when an
// authenticated (Bearer) request gets 401, renew the access token once with
// the stored refresh token (or the httponly refresh cookie) and retry.
(function (global) {
    const createSession = ({ apiBase, storageKey = 'nextstep_auth', fetchImpl, storage } = {}) => {
        const doFetch = fetchImpl || ((...args) => global.fetch(...args));
        const store = storage || global.localStorage;

        const getAuth = () => {
            try {
                return JSON.parse(store.getItem(storageKey) || 'null');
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
        const refresh = () => {
            if (!inFlight) {
                inFlight = (async () => {
                    const auth = getAuth();
                    const body = new URLSearchParams();
                    if (auth && auth.refresh_token) {
                        body.set('refresh_token', auth.refresh_token);
                    }
                    const response = await doFetch(`${apiBase}/auth/refresh`, {
                        method: 'POST',
                        credentials: 'same-origin',
                        body,
                    });
                    if (!response.ok) {
                        return null;
                    }
                    const payload = await response.json().catch(() => null);
                    if (!payload || !payload.access_token) {
                        return null;
                    }
                    store.setItem(storageKey, JSON.stringify({ ...(auth || {}), ...payload }));
                    return payload.access_token;
                })()
                    .catch(() => null)
                    .finally(() => {
                        inFlight = null;
                    });
            }
            return inFlight;
        };

        const requestJson = async (url, options = {}) => {
            let response = await doFetch(url, withCurrentToken(options));
            if (response.status === 401 && hasBearer(options)) {
                const token = await refresh();
                if (token) {
                    response = await doFetch(url, withCurrentToken(options));
                }
            }
            const payload = await response.json().catch(() => ({}));
            if (!response.ok) {
                const error = new Error(payload.detail || `Request failed (${response.status})`);
                error.status = response.status;
                throw error;
            }
            return payload;
        };

        return { getAuth, refresh, requestJson };
    };

    global.NEXTSTEP_SESSION = { createSession };
})(typeof window !== 'undefined' ? window : globalThis);
