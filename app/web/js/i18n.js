/**
 * i18n.js
 * Textes dynamiques de l'interface (toasts, erreurs…) en arabe, français et anglais.
 * La langue de la page est fixée par l'URL (/, /en/, /ar/) : <html lang="…">.
 * Les textes statiques sont déjà écrits dans le HTML par construire-site.py.
 */
(function () {
    const DICT = window.I18N_DICT || { fr: {} };

    const META = {
        ar: { dir: 'rtl', flag: 'dz', code: 'AR', locale: 'ar-DZ' },
        fr: { dir: 'ltr', flag: 'fr', code: 'FR', locale: 'fr-FR' },
        en: { dir: 'ltr', flag: 'us', code: 'EN', locale: 'en-US' }
    };

    function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
    function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* stockage indisponible */ } }

    const pageLang = (document.documentElement.lang || 'fr').slice(0, 2);
    const current = DICT[pageLang] ? pageLang : 'fr';

    function t(key, vars) {
        let s = (DICT[current] && DICT[current][key]) || DICT.fr[key] || key;
        if (vars) Object.keys(vars).forEach((k) => { s = s.replace(`{${k}}`, vars[k]); });
        return s;
    }

    // Utile en développement (frontend/ ouvert sans construction) : remplit les textes data-i18n.
    function apply(root = document) {
        root.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
        root.querySelectorAll('[data-i18n-ph]').forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
        root.querySelectorAll('[data-i18n-aria]').forEach((el) => { el.setAttribute('aria-label', t(el.dataset.i18nAria)); });
        root.querySelectorAll('[data-i18n-title]').forEach((el) => { el.title = t(el.dataset.i18nTitle); });
    }

    window.I18N = {
        t, apply,
        get lang() { return current; },
        get meta() { return META[current]; },
        META,
        storage: { get: safeGet, set: safeSet }
    };
})();
