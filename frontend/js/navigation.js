// Shared navigation on the public job and career pages.
(() => {
    const menu = document.querySelector('.menu-toggle');
    const nav = document.getElementById('siteNav');
    const close = () => {
        menu.setAttribute('aria-expanded', 'false');
        nav.classList.remove('open');
    };
    menu.addEventListener('click', () => {
        const open = nav.classList.toggle('open');
        menu.setAttribute('aria-expanded', String(open));
    });
    document.addEventListener('click', event => {
        if (!menu.contains(event.target)) close();
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && nav.classList.contains('open')) {
            close();
            menu.focus();
        }
    });
    document.addEventListener('focusin', event => {
        if (!nav.contains(event.target) && !menu.contains(event.target)) close();
    });
    const token = window.NEXTSTEP_SESSION?.createSession
        ? window.NEXTSTEP_SESSION.createSession({ apiBase: '/api' }).getAuth()?.access_token || null
        : null;
    const signIn = document.querySelector('.tool-signin');
    if (signIn) {
        signIn.hidden = Boolean(token);
    }
    document.querySelectorAll('[data-auth-guest]').forEach((el) => {
        el.hidden = Boolean(token);
    });
    document.querySelectorAll('[data-auth-user]').forEach((el) => {
        el.hidden = !token;
    });
})();
