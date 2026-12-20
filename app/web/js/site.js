/**
 * site.js
 * Éléments communs à toutes les pages : menu des langues, bandeau cookies, en-tête au défilement.
 */
(function () {
    'use strict';
    const $ = (s, r = document) => r.querySelector(s);
    const store = {
        get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
        set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* ignore */ } }
    };
    const lang = (document.documentElement.lang || 'fr').slice(0, 2);

    // Retour automatique vers la langue choisie précédemment (seulement sur l'accueil).
    const saved = store.get('tp_lang');
    if (location.pathname === '/' && saved && saved !== lang) {
        const alt = document.querySelector(`link[rel="alternate"][hreflang="${saved}"]`);
        const fromSite = document.referrer && document.referrer.indexOf(location.origin) === 0;
        if (alt && !fromSite) { window.TP_REDIRECTION = true; location.replace(new URL(alt.href).pathname); return; }
    }

    function init() {
        if (window.Icons) window.Icons.hydrate();
        // ---- Menu des langues
        const btn = $('#lang-btn');
        const menu = $('#lang-menu');
        if (btn && menu) {
            const close = () => { menu.classList.remove('open'); btn.setAttribute('aria-expanded', 'false'); };
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const open = !menu.classList.contains('open');
                menu.classList.toggle('open', open);
                btn.setAttribute('aria-expanded', open);
                if (open) { const first = menu.querySelector('a'); if (first) first.focus({ preventScroll: true }); }
            });
            menu.addEventListener('click', (e) => e.stopPropagation());
            document.addEventListener('click', close);
            document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
            menu.querySelectorAll('a[data-lang]').forEach((a) => a.addEventListener('click', () => {
                store.set('tp_lang', a.dataset.lang);
                if (window.track) window.track('language_change', { language: a.dataset.lang });
            }));
        }
        store.set('tp_lang', lang);

        // ---- En-tête compact au défilement
        const bar = $('#topbar');
        if (bar) {
            const onScroll = () => bar.classList.toggle('scrolled', window.scrollY > 12);
            window.addEventListener('scroll', onScroll, { passive: true });
            onScroll();
        }

        // ---- Page Soutenir : copie, onglets de reseau, QR code en fenetre
        async function copyText(text) {
            try { await navigator.clipboard.writeText(text); return true; } catch (e) {
                const ta = document.createElement('textarea');
                ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;opacity:0';
                document.body.appendChild(ta); ta.select();
                let ok = false;
                try { ok = document.execCommand('copy'); } catch (e2) { ok = false; }
                ta.remove();
                return ok;
            }
        }
        document.addEventListener('click', async (e) => {
            const b = e.target.closest('[data-copy]');
            if (!b || !b.dataset.copy) return;
            if (!(await copyText(b.dataset.copy))) return;
            const span = b.querySelector('span');
            if (span && !b.dataset.label) b.dataset.label = span.textContent;
            if (span) span.textContent = b.dataset.copied || 'OK';
            b.classList.add('done');
            clearTimeout(b._t);
            b._t = setTimeout(() => { if (span) span.textContent = b.dataset.label; b.classList.remove('done'); }, 1800);
            if (window.track) window.track('donate_copy', {});
        });
        document.querySelectorAll('.don-coin .don-tab').forEach((tab) => tab.addEventListener('click', () => {
            const card = tab.closest('.don-coin');
            card.querySelectorAll('.don-tab').forEach((x) => {
                const on = x === tab;
                x.classList.toggle('on', on);
                x.setAttribute('aria-selected', on ? 'true' : 'false');
            });
            card.querySelectorAll('.don-pane').forEach((p) => { p.hidden = p.dataset.pane !== tab.dataset.pane; });
        }));
        const dlg = $('#don-dialog');
        if (dlg) {
            document.querySelectorAll('.don-qrbtn').forEach((b) => b.addEventListener('click', () => {
                const tpl = document.getElementById('qr-' + b.dataset.qr);
                $('.don-dialog-qr', dlg).innerHTML = tpl ? tpl.innerHTML : '';
                $('.don-dialog-icon', dlg).src = b.dataset.img;
                $('#don-dialog-title').textContent = b.dataset.coin;
                $('.don-dialog-net', dlg).textContent = b.dataset.net;
                $('.don-dialog-addr', dlg).textContent = b.dataset.addr;
                $('.don-dialog-copy', dlg).dataset.copy = b.dataset.addr;
                if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
            }));
            dlg.addEventListener('click', (e) => {
                if (e.target === dlg || e.target.closest('[data-close]')) dlg.close();
            });
        }

        // ---- Application de bureau : le bouton principal vise le systeme du visiteur
        const dl = document.querySelector('[data-desktop-download]');
        if (dl) {
            const ua = navigator.userAgent || '';
            const plat = ((navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '').toLowerCase();
            const os = /android|iphone|ipad|ipod/i.test(ua) ? '' : plat.includes('mac') ? 'mac'
                : plat.includes('linux') || /linux/i.test(ua) ? 'linux' : plat.includes('win') ? 'windows' : '';
            const target = os && dl.querySelector(`.desktop-app-other a[data-os="${os}"]`);
            const btn = dl.querySelector('.desktop-app-btn');
            if (!os && btn && /android|iphone|ipad|ipod/i.test(ua)) {
                // Téléphone : l'application ne s'y installe pas. Bouton secondaire qui envoie le lien vers l'ordinateur
                btn.classList.add('is-mobile');
                btn.removeAttribute('data-os');
                btn.href = dl.dataset.page;
                const label = btn.querySelector('.desktop-app-btn-text');
                label.textContent = dl.dataset.mobile;
                btn.querySelector('[data-icon]').dataset.icon = 'external';
                if (window.Icons && Icons.hydrate) Icons.hydrate(btn);
                btn.addEventListener('click', async (e) => {
                    e.preventDefault();
                    const url = dl.dataset.page;
                    try {
                        if (navigator.share) { await navigator.share({ url }); return; }
                        await navigator.clipboard.writeText(url);
                        label.textContent = dl.dataset.copied;
                    } catch (err) { /* partage annulé : rien à faire */ }
                    if (window.track) window.track('desktop_send_link', {});
                });
            }
            if (target && btn) {
                btn.href = target.href;
                btn.dataset.os = os;
                btn.querySelector('.desktop-app-btn-text').textContent = `${dl.dataset.label} ${dl.dataset.for} ${target.textContent}`;
                target.setAttribute('aria-current', 'true');
            }
            dl.addEventListener('click', (e) => {
                const a = e.target.closest('a[data-os]');
                if (a && window.track) window.track('desktop_download', { os: a.dataset.os });
            });
        }

        // ---- Bandeau cookies (seulement si Google Analytics est configuré)
        const banner = $('#consent');
        const A = window.TPAnalytics;
        if (banner && A && A.needed) {
            const show = () => { banner.hidden = false; requestAnimationFrame(() => banner.classList.add('show')); };
            const hide = () => { banner.classList.remove('show'); setTimeout(() => { banner.hidden = true; }, 400); };
            if (!A.consent()) setTimeout(show, 900);
            $('#consent-accept').addEventListener('click', () => { A.setConsent('granted'); hide(); });
            $('#consent-refuse').addEventListener('click', () => { A.setConsent('denied'); hide(); });
            document.querySelectorAll('[data-consent-open]').forEach((el) => el.addEventListener('click', (e) => { e.preventDefault(); show(); }));
        } else {
            document.querySelectorAll('[data-consent-open]').forEach((el) => { el.hidden = true; });
        }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
