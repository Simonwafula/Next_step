// Minimal sanitization helpers for rendering API/user-provided strings into HTML.
// Avoids XSS when we must use template strings/innerHTML in the vanilla frontend.
(function () {
    const escapeHtml = (value) => {
        const str = String(value ?? '');
        return str
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    };

    const safeUrl = (value) => {
        if (!value) return '#';
        try {
            // Resolve relative URLs against the current origin.
            const url = new URL(String(value), window.location.origin);
            if (url.protocol === 'http:' || url.protocol === 'https:') {
                return url.href;
            }
        } catch (_error) {
            // Fall through.
        }
        return '#';
    };

    // Only follow ?next= to a page on this site; anything else (other hosts,
    // protocol-relative or javascript: URLs) is rejected.
    const safeLocalDestination = (next) => {
        if (!next) return null;
        try {
            const target = new URL(String(next), window.location.href);
            if (target.origin !== window.location.origin) return null;
            return `${target.pathname}${target.search}${target.hash}`;
        } catch (_error) {
            return null;
        }
    };

    window.NEXTSTEP_SANITIZE = { escapeHtml, safeUrl, safeLocalDestination };
})();

