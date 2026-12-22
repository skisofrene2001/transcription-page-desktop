/**
 * app.js
 * Contrôleur de transcription.page :
 * détection de plateforme, appel API, progression, rendu de la « page »,
 * mise en forme avec sauts de ligne, recherche, copie, exports, historique, langues.
 */
(function () {
    'use strict';

    const $ = (s, r = document) => r.querySelector(s);
    const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
    const t = (k, v) => window.I18N.t(k, v);
    const fx = (name, arg) => { if (window.SoundFX) window.SoundFX[name](arg); };
    const track = (name, params) => { if (window.track) window.track(name, params); };
    const wave = (fn, arg) => { if (window.WaveBG) window.WaveBG[fn](arg); };
    const hasGsap = () => !!window.gsap;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const PLATFORM_NAMES = { youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok', facebook: 'Facebook' };
    const DEMO_URLS = {
        youtube: 'https://www.youtube.com/shorts/bio_demo',
        instagram: 'https://www.instagram.com/reel/reel_mindset_2026/',
        tiktok: 'https://www.tiktok.com/@tech_futur_ai/video/7123984920182',
        facebook: 'https://www.facebook.com/reel/1029384756102938'
    };

    const API = ((window.TP_CONFIG && window.TP_CONFIG.apiBase) || '').replace(/\/$/, '');

    class ApiError extends Error {
        constructor(code, message, status) { super(message); this.code = code; this.status = status; }
    }

    async function apiError(res) {
        const body = await res.json().catch(() => ({}));
        const d = body.detail || {};
        return new ApiError(d.code || `http_${res.status}`, d.message || `HTTP ${res.status}`, res.status);
    }

    // Vidéo partagée depuis une autre application (rangée par analytics.js) : le champ est rempli, mais rien ne
    // part sans un geste du visiteur (sinon un simple lien vers le site pourrait dépenser le quota).
    function receiveShared() {
        if (window.TP_REDIRECTION) return;      // la page de sa langue s'en chargera
        let link = null;
        try { link = sessionStorage.getItem('tp_partage'); sessionStorage.removeItem('tp_partage'); } catch (e) { /* ignore */ }
        if (!link) return;
        const input = $('#url-input');
        input.value = link;
        input.dispatchEvent(new Event('input', { bubbles: true }));
        track('share_received', { platform: parsePlatform(link) });
    }

    // Android : installer le site permet de lui partager une vidéo. Le bouton n'apparaît que si Chrome le propose.
    let installEvent = null;
    function syncInstall() {
        const b = $('#btn-install');
        if (b) b.hidden = !installEvent;
    }
    window.addEventListener('beforeinstallprompt', (e) => {
        if (!/Android/i.test(navigator.userAgent)) return;
        e.preventDefault();
        installEvent = e;
        syncInstall();
    });
    window.addEventListener('appinstalled', () => { installEvent = null; syncInstall(); track('app_installed'); });
    function bindInstall() {
        const b = $('#btn-install');
        if (!b) return;
        b.addEventListener('click', async () => {
            const ev = installEvent;
            if (!ev) return;
            installEvent = null;                // Chrome n'accepte qu'un seul appel par événement
            syncInstall();
            try { await ev.prompt(); } catch (e) { /* refusé */ }
        });
        syncInstall();
    }

    // Partage de l'outil, sous le résultat. Rien de ce que le visiteur a transcrit n'est envoyé.
    function bindShare() {
        const row = $('#share-row');
        if (!row) return;
        const lang = document.documentElement.lang;
        const link = (via) => `https://transcription.page/${lang === 'fr' ? '' : lang + '/'}?via=${via}`;
        const msg = t('share.msg');
        const btn = (k) => row.querySelector(`[data-share="${k}"]`);
        btn('wa').href = `https://wa.me/?text=${encodeURIComponent(`${msg} ${link('wa')}`)}`;
        btn('tg').href = `https://t.me/share/url?url=${encodeURIComponent(link('tg'))}&text=${encodeURIComponent(msg)}`;
        btn('partage').hidden = !navigator.share;
        row.addEventListener('click', async (e) => {
            const b = e.target.closest('[data-share]');
            if (!b) return;
            const k = b.dataset.share;
            track('share_tool', { via: k });
            try {
                if (k === 'partage') await navigator.share({ text: msg, url: link(k) });
                else if (k === 'copie') { await navigator.clipboard.writeText(link(k)); toast(t('share.copied')); }
            } catch (err) { if (k === 'copie') toast(t('toast.copyFail')); }
        });
    }

    function errorMessage(e) {
        if (e instanceof TypeError) return t('toast.network');
        if (e instanceof ApiError) {
            const key = `err.${e.code}`;
            const cfg = window.TP_CONFIG || {};
            const lim = e.code === 'too_long_whisper' ? (cfg.maxWhisperMinutes || 30) : (cfg.maxMinutes || 90);
            const txt = t(key, { n: fmtDuration(lim * 60) });
            // Site seulement : l'application, elle, n'a pas ce bouton et accepte déjà 6 h
            if (e.code === 'too_long' && $('#btn-app')) return `${txt} ${t('err.too_long_app')}`;
            if (e.code === 'blocked' && $('#btn-app')) return `${txt} ${t('err.blocked_app')}`;
            if (e.code === 'author_limit' && $('#btn-app')) return `${txt} ${t('err.author_limit_app')}`;
            if (txt !== key) return txt;
            if (e.status >= 500) return t('toast.network');
        }
        return t('err.failed');
    }

    const state = {
        data: null,
        sourceUrl: '',
        localFile: null,      // application de bureau : fichier d'où vient la transcription, pour le réécouter
        platform: 'none',
        busy: false,
        layout: 'para',
        tab: 'text',
        subs: 'srt',
        paragraphs: [],
        history: [],
        original: null,       // transcription d'origine (state.data peut être une traduction)
        translations: {},     // code langue -> champs traduits
        view: 'orig',
        translating: false,
        bilingual: false,
        langFor: null         // vidéo YouTube dont les langues sont affichées
    };

    // =====================================================================
    // Mise en forme du texte : phrases → lignes → paragraphes
    // =====================================================================
    const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();

    function splitSentences(text) {
        return clean(text)
            .split(/(?<=[.!?…؟。！？])\s+/u)
            .map((s) => s.trim())
            .filter(Boolean);
    }

    function buildParagraphs(data) {
        const segs = (data.segments || []).filter((s) => clean(s.text));
        const full = clean(data.transcript) || clean(segs.map((s) => s.text).join(' '));
        if (!full) return [];

        const sentences = splitSentences(full);
        const words = full.split(' ').length;
        const punctuated = sentences.length > 1 && words / sentences.length < 40;
        const breaks = new Set();
        let lines;

        if (punctuated) {
            lines = sentences;
        } else if (segs.length > 1) {
            // Sous-titres automatiques sans ponctuation : un segment = une ligne,
            // et un silence de plus de 1,2 s ouvre un nouveau paragraphe.
            lines = [];
            segs.forEach((s, i) => {
                lines.push(clean(s.text));
                const next = segs[i + 1];
                const end = s.end != null ? s.end : (s.start || 0) + (s.duration || 0);
                if (next && next.start - end > 1.2) breaks.add(lines.length - 1);
            });
        } else {
            const w = full.split(' ');
            lines = [];
            for (let i = 0; i < w.length; i += 14) lines.push(w.slice(i, i + 14).join(' '));
        }

        const maxLines = punctuated ? 3 : 5;
        const paras = [];
        let cur = [];
        let wc = 0;
        lines.forEach((l, i) => {
            cur.push(l);
            wc += l.split(' ').length;
            if (breaks.has(i) || cur.length >= maxLines || wc >= 75) {
                paras.push(cur);
                cur = [];
                wc = 0;
            }
        });
        if (cur.length) paras.push(cur);
        return paras;
    }

    function formatText(mode, nl = '\n') {
        const paras = state.paragraphs;
        if (mode === 'lines') return paras.map((p) => p.join(nl)).join(nl + nl);
        return paras.map((p) => p.join(' ')).join(nl + nl);
    }

    function formatTimestamped(nl = '\n') {
        const segs = (state.data && state.data.segments) || [];
        if (!segs.length) return formatText('lines', nl);
        return segs.map((s) => `[${s.start_formatted || fmtTime(s.start)}] ${clean(s.text)}`).join(nl);
    }

    function fmtTime(sec = 0) {
        const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = Math.floor(sec % 60);
        const pad = (n) => String(n).padStart(2, '0');
        return h ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
    }

    function subTime(sec = 0, sep) {
        const all = Math.round(sec * 1000), ms = all % 1000, whole = Math.floor(all / 1000);
        const h = Math.floor(whole / 3600), m = Math.floor((whole % 3600) / 60), s = whole % 60;
        const pad = (n, l = 2) => String(n).padStart(l, '0');
        return `${pad(h)}:${pad(m)}:${pad(s)}${sep}${pad(ms, 3)}`;
    }

    function buildSubs(kind) {
        const ex = state.data && state.data.exports;
        if (ex && ex[kind]) return ex[kind];
        const segs = (state.data && state.data.segments) || [];
        if (!segs.length) return '';
        const sep = kind === 'srt' ? ',' : '.';
        const out = kind === 'vtt' ? ['WEBVTT', ''] : [];
        segs.forEach((s, i) => {
            const end = s.end != null ? s.end : (s.start || 0) + (s.duration || 2);
            if (kind === 'srt') out.push(String(i + 1));
            out.push(`${subTime(s.start, sep)} --> ${subTime(end, sep)}`, clean(s.text), '');
        });
        return out.join('\n');
    }

    // =====================================================================
    // Utilitaires
    // =====================================================================
    function escapeHtml(str) {
        return String(str == null ? '' : str)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function parsePlatform(url) {
        const u = (url || '').trim().toLowerCase();
        if (!u) return 'none';
        if (/(youtube\.com|youtu\.be)/.test(u)) return 'youtube';
        if (/instagram\.com|instagr\.am/.test(u)) return 'instagram';
        if (/tiktok\.com/.test(u)) return 'tiktok';
        if (/facebook\.com|fb\.watch/.test(u)) return 'facebook';
        // Pas une adresse (mots, phrase...) : on le dit tout de suite, sans lancer de transcription
        if (/\s/.test(u) || !/^(https?:\/\/)?[\w-]+(\.[\w-]+)+(:\d+)?(\/\S*)?$/.test(u)) return 'invalid';
        return 'unknown';
    }

    // Les applications partagent souvent une phrase avec le lien : on ne garde que le lien
    function extractLink(text) {
        const s = (text || '').trim();
        const m = s.match(/https?:\/\/[^\s<>"]+/i) || (/\s/.test(s) && s.match(/(?:[\w-]+\.)+(?:com|be|watch)\/[^\s<>"]+/i));
        return m ? m[0].replace(/[.,;:!)\]}»”’']+$/, '') : s;
    }

    function youtubeId(url) {
        const m = (url || '').match(/(?:v=|youtu\.be\/|shorts\/|embed\/|live\/)([\w-]{11})(?![\w-])/);
        return m ? m[1] : null;
    }

    function isDemoUrl(url) {
        return Object.values(DEMO_URLS).includes(url);
    }

    function slug(s) {
        return (s || '').normalize('NFKC').replace(/[^\p{L}\p{N}]+/gu, '_').replace(/^_+|_+$/g, '').slice(0, 60) || 'transcription';
    }

    async function copyText(text) {
        try {
            if (navigator.clipboard && window.isSecureContext) {
                await navigator.clipboard.writeText(text);
                return true;
            }
        } catch (e) { /* repli ci-dessous */ }
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.cssText = 'position:fixed;top:-1000px;opacity:0';
        document.body.appendChild(ta);
        ta.select();
        let ok = false;
        try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
        document.body.removeChild(ta);
        return ok;
    }

    // =====================================================================
    // Toast
    // =====================================================================
    let toastTimer;
    function toast(msg, type = 'ok', duration = 2800) {
        const el = $('#toast');
        $('#toast-text').textContent = msg;
        const ic = $('#toast-icon');
        ic.className = 'toast-icon ' + type;
        ic.innerHTML = Icons.icon(type === 'error' ? 'alert' : type === 'info' ? 'spark' : 'check');
        el.classList.add('show');
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => el.classList.remove('show'), duration);
    }

    // =====================================================================
    // Langue
    // =====================================================================
    // =====================================================================
    // Titre animé (une seule séquence d'entrée orchestrée)
    // =====================================================================
    function splitTitle() {
        const h = $('#hero-title');
        if (!h.dataset.text) h.dataset.text = h.textContent.replace(/\s+/g, ' ').trim();
        const text = h.dataset.text;
        h.setAttribute('aria-label', text);
        h.innerHTML = text.split(' ').map((w) =>
            `<span class="w" aria-hidden="true"><span class="wi">${escapeHtml(w)}</span></span>`
        ).join(' ');
    }

    function intro() {
        splitTitle();
        // Téléphone : la page est utilisable tout de suite, sans séquence d'entrée
        if (!hasGsap() || reduceMotion || window.matchMedia('(max-width: 720px)').matches) {
            document.body.classList.add('ready');
            return;
        }
        document.body.classList.add('ready');
        const tl = gsap.timeline({ defaults: { ease: 'expo.out' } });
        tl.from('.topbar', { y: -24, opacity: 0, duration: 0.9 })
          .from('.brand-mark i', { scaleY: 0, transformOrigin: '50% 100%', stagger: 0.06, duration: 0.7 }, '<0.1')
          .from('#hero-title .wi', { yPercent: 110, rotate: 4, duration: 1.1, stagger: 0.05 }, '<0.05')
          .from('.omnibar', { y: 30, opacity: 0, scale: 0.97, duration: 1.1 }, '<0.45')
          .from('.platform-row-label, .demo-chip', { y: 14, opacity: 0, stagger: 0.07, duration: 0.8 }, '<0.3');
    }

    // =====================================================================
    // Détection de plateforme
    // =====================================================================
    function updateDetectLabel() {
        const p = state.platform;
        $('#detect-label').textContent = t(p === 'none' ? 'detect.none' : `detect.${p}`);
    }

    // Erreur affichée sous le champ (lue par les lecteurs d'écran), au lieu d'une notification éphémère
    function showOmniError(msg) {
        const el = $('#omni-error');
        el.textContent = msg;
        el.hidden = false;
        $('#omnibar').classList.add('has-error');
        $('#url-input').setAttribute('aria-invalid', 'true');
    }

    function clearOmniError() {
        const el = $('#omni-error');
        if (el.hidden) return;
        el.hidden = true;
        el.textContent = '';
        $('#omnibar').classList.remove('has-error');
        $('#url-input').removeAttribute('aria-invalid');
    }

    function setPlatform(p, { silent = false } = {}) {
        if (p === state.platform) return;
        state.platform = p;
        const omni = $('#omnibar');
        omni.dataset.platform = p;
        const slot = $('#platform-slot');
        slot.innerHTML = PLATFORM_NAMES[p] ? Icons.logo(p) : Icons.icon('link');
        if (hasGsap() && !reduceMotion) {
            gsap.fromTo(slot, { scale: 0.3, rotate: -25, opacity: 0 }, { scale: 1, rotate: 0, opacity: 1, duration: 0.7, ease: 'back.out(2.4)' });
        }
        $$('.demo-chip').forEach((c) => c.classList.toggle('lit', c.dataset.platform === p));
        updateDetectLabel();
        wave('setPlatform', p);
        if (!silent && PLATFORM_NAMES[p]) fx('detect', p);
    }

    // =====================================================================
    // Saisie
    // =====================================================================
    function bindInput() {
        const input = $('#url-input');
        const clear = $('#btn-clear');

        // Téléphone : texte d'exemple court (l'adresse complète serait coupée)
        if (window.matchMedia('(max-width: 480px)').matches) {
            input.dataset.i18nPh = 'input.phShort';
            input.placeholder = t('input.phShort');
        }
        // Ordinateur : le champ est prêt à recevoir le lien dès l'arrivée
        // (après l'animation d'entrée, sinon le champ encore masqué refuse le focus)
        if (window.matchMedia('(pointer: fine) and (min-width: 1024px)').matches && !location.hash) {
            setTimeout(() => {
                if (document.activeElement === document.body && scrollY < 200) input.focus({ preventScroll: true });
            }, 1200);
        }
        // Ctrl/Cmd+V n'importe où sur la page : le lien va dans le champ
        document.addEventListener('paste', (e) => {
            const el = document.activeElement;
            if (el && (/input|textarea|select/i.test(el.tagName) || el.isContentEditable)) return;
            if (state.busy) return;
            const text = ((e.clipboardData && e.clipboardData.getData('text')) || '').trim();
            if (!text) return;
            e.preventDefault();
            input.value = text;
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.focus({ preventScroll: true });
            input.scrollIntoView({ block: 'center', behavior: reduceMotion ? 'auto' : 'smooth' });
        });

        input.addEventListener('input', () => {
            clearOmniError();
            clear.hidden = !input.value;
            setPlatform(parsePlatform(input.value));
            scheduleLanguages();
        });
        input.addEventListener('keydown', (e) => { if (e.key === 'Enter') transcribe(); });
        input.addEventListener('focus', () => { $('#omnibar').classList.add('focus'); if (!state.busy) wave('setMode', 'focus'); });
        input.addEventListener('blur', () => { $('#omnibar').classList.remove('focus'); if (!state.busy) wave('setMode', 'idle'); });

        clear.addEventListener('click', () => {
            clearOmniError();
            input.value = '';
            clear.hidden = true;
            setPlatform('none', { silent: true });
            scheduleLanguages();
            input.focus();
            fx('click');
        });

        $('#btn-paste').addEventListener('click', async () => {
            fx('click');
            try {
                const text = (await navigator.clipboard.readText()).trim();
                if (!text) return;
                clearOmniError();
                input.value = text;
                clear.hidden = false;
                setPlatform(parsePlatform(text));
                scheduleLanguages(0);
                toast(t('toast.pasted'));
                if (hasGsap() && !reduceMotion) gsap.fromTo(input, { x: -8, opacity: 0.4 }, { x: 0, opacity: 1, duration: 0.5, ease: 'power3.out' });
            } catch (e) {
                toast(t('toast.clipboard'), 'info', 4000);
                input.focus();
            }
        });

        // Réglages
        const btnSet = $('#btn-settings');
        const panel = $('#settings');
        btnSet.addEventListener('click', () => {
            const open = !panel.classList.contains('open');
            panel.classList.toggle('open', open);
            // Fermé : hors de la navigation au clavier et des lecteurs d'écran
            panel.inert = !open;
            btnSet.setAttribute('aria-expanded', open);
            fx('click');
            if (hasGsap() && !reduceMotion) {
                if (open) {
                    gsap.fromTo(panel, { height: 0, opacity: 0 }, { height: 'auto', opacity: 1, duration: 0.55, ease: 'expo.out' });
                    gsap.from(panel.querySelectorAll('.field, .toggle'), { y: 10, opacity: 0, stagger: 0.05, duration: 0.5, ease: 'power3.out' });
                } else {
                    gsap.to(panel, { height: 0, opacity: 0, duration: 0.35, ease: 'power3.inOut' });
                }
            } else {
                panel.style.height = open ? 'auto' : '0px';
                panel.style.opacity = open ? '1' : '0';
            }
        });

        // Démos
        $$('.demo-chip').forEach((b) => b.addEventListener('click', () => loadSample(b.dataset.sample)));

        // Bouton principal : effet magnétique + halo qui suit le curseur
        const btn = $('#btn-transcribe');
        btn.addEventListener('click', transcribe);
        if (!reduceMotion) {
            btn.addEventListener('pointermove', (e) => {
                const r = btn.getBoundingClientRect();
                const x = e.clientX - r.left, y = e.clientY - r.top;
                btn.style.setProperty('--mx', `${x}px`);
                btn.style.setProperty('--my', `${y}px`);
                if (hasGsap()) gsap.to(btn, { x: (x - r.width / 2) * 0.12, y: (y - r.height / 2) * 0.2, duration: 0.4, ease: 'power3.out' });
            });
            btn.addEventListener('pointerleave', () => { if (hasGsap()) gsap.to(btn, { x: 0, y: 0, duration: 0.6, ease: 'elastic.out(1, 0.4)' }); });
        }
    }

    // =====================================================================
    // Langue de la transcription : langue d'origine par défaut,
    // + les sous-titres disponibles de la vidéo YouTube
    // =====================================================================
    const langNames = (() => {
        try { return new Intl.DisplayNames([I18N.meta.locale], { type: 'language' }); } catch (e) { return null; }
    })();

    function langName(code, fallback) {
        if (!code) return fallback || '';
        if (code === 'ar-darija') return t('lang.darija');
        try { return (langNames && langNames.of(code)) || fallback || code; } catch (e) { return fallback || code; }
    }

    const langCache = {};
    let langTimer = null;

    function resetLanguages() {
        state.langFor = null;
        const sel = $('#select-language');
        const group = $('#lang-subs');
        group.innerHTML = '';
        group.hidden = true;
        sel.options[0].textContent = t('lang.auto');
        if (!sel.querySelector(`option[value="${CSS.escape(sel.value)}"]`)) sel.value = 'auto';
        $('#lang-pick').classList.remove('loading');
    }

    function fillLanguages(info) {
        const sel = $('#select-language');
        const group = $('#lang-subs');
        const keep = sel.value;
        const orig = info.original;
        sel.options[0].textContent = orig ? t('lang.autoOf', { l: langName(orig) }) : t('lang.auto');
        const tracks = (info.tracks || []).filter((tr) => tr.code !== orig);
        group.innerHTML = tracks.map((tr) =>
            `<option value="${escapeHtml(tr.code)}">${escapeHtml(langName(tr.code, tr.name))}${tr.generated ? ` (${escapeHtml(t('lang.generated'))})` : ''}</option>`
        ).join('');
        group.hidden = !tracks.length;
        sel.value = sel.querySelector(`option[value="${CSS.escape(keep)}"]`) ? keep : 'auto';
    }

    async function loadLanguages() {
        const url = $('#url-input').value.trim();
        const id = parsePlatform(url) === 'youtube' ? youtubeId(url) : null;
        if (!id || isDemoUrl(url)) { resetLanguages(); return; }
        if (state.langFor === id) return;
        state.langFor = id;
        if (langCache[id]) { fillLanguages(langCache[id]); return; }
        const pick = $('#lang-pick');
        pick.classList.add('loading');
        $('#select-language').options[0].textContent = t('lang.loading');
        try {
            const r = await fetch(`${API}/api/languages?url=${encodeURIComponent(url)}`, { cache: 'no-store' });
            const info = r.ok ? await r.json() : { original: null, tracks: [] };
            if (r.ok) langCache[id] = info;
            if (state.langFor === id) fillLanguages(info);
        } catch (e) {
            if (state.langFor === id) fillLanguages({ original: null, tracks: [] });
        } finally {
            if (state.langFor === id) pick.classList.remove('loading');
        }
    }

    function scheduleLanguages(delay = 450) {
        clearTimeout(langTimer);
        langTimer = setTimeout(loadLanguages, delay);
    }

    // =====================================================================
    // Progression
    // =====================================================================
    function refreshBusyLabel() {
        const label = $('#btn-transcribe [data-i18n]');
        label.textContent = t(state.busy ? 'btn.working' : 'btn.transcribe');
    }

    function setBusy(b) {
        state.busy = b;
        const btn = $('#btn-transcribe');
        btn.disabled = b;
        btn.classList.toggle('busy', b);
        $$('.demo-chip').forEach((c) => (c.disabled = b));
        refreshBusyLabel();
    }

    // live : le serveur enverra l'avancement réel, l'animation du début ne prend donc pas d'avance
    function startProgress(live = true) {
        const box = $('#progress');
        const fill = $('#progress-fill');
        const pct = $('#progress-pct');
        const steps = $$('.step', box);
        $('#progress-title').textContent = t('progress.title');
        box.hidden = false;
        box.classList.remove('done');
        steps.forEach((s, i) => { s.classList.toggle('active', i === 0); s.classList.remove('done'); });
        if (hasGsap() && !reduceMotion) {
            gsap.fromTo(box, { height: 0, opacity: 0, marginTop: 0 }, { height: 'auto', opacity: 1, marginTop: 28, duration: 0.6, ease: 'expo.out' });
        }
        wave('setMode', 'busy');

        let p = 4;
        let step = 0;
        const thresholds = [22, 52, 80];
        const set = (v) => { fill.style.transform = `scaleX(${v / 100})`; pct.textContent = `${Math.round(v)}%`; };
        set(p);
        const timer = setInterval(() => {
            // Avance rapide au début, puis de plus en plus lente
            const top = live ? 18 : 94;
            p = Math.min(top, p + Math.max(live ? 0.1 : 0.25, (top - p) * 0.045 * (0.6 + Math.random())));
            set(p);
            if (step < 3 && p > thresholds[step]) {
                steps[step].classList.remove('active');
                steps[step].classList.add('done');
                step++;
                steps[step].classList.add('active');
                fx('tick');
            }
        }, 160);

        // Avancement réel envoyé par le serveur (vidéos longues)
        const STAGES = { queued: 0, analyse: 0, download: 1, transcribe: 2, format: 3 };
        let real = false;
        let roof = 0;            // jusqu'où avancer en attendant la prochaine nouvelle du serveur
        let creep = 0;
        const goStep = (n) => {
            steps.forEach((s, i) => {
                s.classList.toggle('done', i < n);
                s.classList.toggle('active', i === n);
            });
            if (n !== step) { step = n; fx('tick'); }
        };
        function update(info) {
            if (!info) return;
            if (!real) {                                         // le serveur donne l'avancement réel
                real = true;
                clearInterval(timer);
                creep = setInterval(() => { if (p < roof) { p += (roof - p) * 0.012; set(p); } }, 200);
            }
            const title = $('#progress-title');
            if (info.status === 'queued') {
                title.textContent = t('progress.queued', { n: info.position || 1 });
                return;
            }
            const st = STAGES[info.stage];
            if (st === undefined) return;
            const target = info.stage === 'transcribe' && typeof info.progress === 'number'
                ? 20 + info.progress * 74
                : ({ analyse: 6, download: 12, transcribe: 20, format: 96 })[info.stage];
            roof = info.stage === 'transcribe' ? Math.min(93, target + 34) : ({ analyse: 11, download: 19, format: 98 })[info.stage];
            p = Math.max(p, target);
            roof = Math.max(roof, Math.min(93, p + 4));
            set(p);
            const long = (info.duration || 0) > 600;
            title.textContent = long ? t('progress.long', { d: fmtDuration(info.duration) }) : t('progress.title');
            if (st > step) goStep(st);
        }

        const finish = function finish(ok = true) {
            clearInterval(timer);
            clearInterval(creep);
            return new Promise((resolve) => {
                if (!ok) {
                    box.hidden = true;
                    wave('setMode', 'idle');
                    resolve();
                    return;
                }
                set(100);
                steps.forEach((s) => { s.classList.remove('active'); s.classList.add('done'); });
                box.classList.add('done');
                $('#progress-title').textContent = t('progress.done');
                wave('pulse');
                wave('setMode', 'calm');
                setTimeout(() => {
                    if (hasGsap() && !reduceMotion) {
                        gsap.to(box, { height: 0, opacity: 0, marginTop: 0, duration: 0.45, ease: 'power3.inOut', onComplete: () => { box.hidden = true; } });
                    } else box.hidden = true;
                    resolve();
                }, 450);
            });
        };
        finish.update = update;
        return finish;
    }

    function fmtDuration(sec) {
        sec = Math.round(sec || 0);
        const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
        if (I18N.lang === 'ar') {
            if (!h) return `${m} دقيقة`;
            return m ? `${h === 1 ? 'ساعة' : h + ' ساعات'} و${m} دقيقة` : (h === 1 ? 'ساعة' : `${h} ساعات`);
        }
        if (h && !m) return `${h} h`;
        if (I18N.lang === 'en') return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${m} min`;
        return h ? `${h} h ${String(m).padStart(2, '0')}` : `${m} min`;
    }

    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

    // Lance la transcription en tâche de fond et suit son avancement
    // (une requête courte toutes les 2 s : pas de coupure, même pour 1 h 30 de vidéo).
    async function runJob(payload, onUpdate, endpoint = '/api/transcribe', onStart = null) {
        const isFile = payload instanceof Blob;        // application de bureau : fichier de l'ordinateur
        const res = await fetch(`${API}${endpoint}`, {
            method: 'POST',
            headers: { 'Content-Type': isFile ? 'application/octet-stream' : 'application/json' },
            body: isFile ? payload : JSON.stringify({ ...payload, background: true })
        });
        if (!res.ok) throw await apiError(res);
        const first = await res.json();
        if (!first.job_id) return first;               // serveur ancien : résultat direct
        if (onStart) onStart(first.job_id);
        return followJob(first.job_id, onUpdate, endpoint);
    }

    async function followJob(id, onUpdate, endpoint = '/api/transcribe') {
        let fails = 0;
        const started = Date.now();
        // L'IA répond souvent en 2 à 5 s : on demande plus souvent au début
        const quick = endpoint === '/api/ai' ? 600 : 1200;
        for (;;) {
            await sleep(Date.now() - started < 12000 ? quick : 2000);
            let r;
            try {
                r = await fetch(`${API}/api/job/${encodeURIComponent(id)}`, { cache: 'no-store' });
            } catch (e) {
                if (++fails > 15) throw e;              // ~30 s sans réseau : on abandonne
                continue;
            }
            if (!r.ok) {
                const err = await apiError(r);
                // Erreur du tunnel / de Cloudflare (pas de réponse de notre serveur) : passagère, on réessaie
                if (err.code === `http_${r.status}` && r.status >= 502 && ++fails <= 15) continue;
                throw err;
            }
            fails = 0;
            const info = await r.json();
            if (info.status === 'done') {
                if (endpoint === '/api/transcribe') state.fbToken = info.feedback_token || '';
                return info.result;
            }
            onUpdate(info);
        }
    }

    // Tâche en cours, retrouvée si la page est rechargée (un téléphone ferme souvent un onglet laissé derrière).
    // Le serveur garde le résultat 15 min.
    const JOB_KEY = 'tp_tache';
    const jobMemo = {
        set(v) { try { if (v) sessionStorage.setItem(JOB_KEY, JSON.stringify(v)); else sessionStorage.removeItem(JOB_KEY); } catch (e) { /* ignore */ } },
        get() {
            try {
                const v = JSON.parse(sessionStorage.getItem(JOB_KEY) || 'null');
                return v && v.id && v.url && Date.now() - v.at < 40 * 60 * 1000 ? v : null;
            } catch (e) { return null; }
        }
    };

    // =====================================================================
    // Transcription
    // =====================================================================
    async function transcribe() {
        if (state.busy) return;
        const input = $('#url-input');
        const url = extractLink(input.value);
        if (url !== input.value) input.value = url;
        const notLink = url && parsePlatform(url) === 'invalid';
        if (!url || notLink) {
            showOmniError(t(notLink ? 'err.not_link' : 'toast.needUrl'));
            input.focus();
            if (hasGsap() && !reduceMotion) gsap.fromTo('#omnibar', { x: -10 }, { x: 0, duration: 0.6, ease: 'elastic.out(1, 0.3)' });
            fx('error');
            return;
        }
        fx('click');
        clearOmniError();
        track('transcribe_start', { platform: parsePlatform(url) });
        const ask = {
            url,
            language: $('#select-language').value,
            translate: false,
            engine: $('#select-engine').value,
            model: $('#select-model').value
        };
        const launch = (update) => runJob(ask, update, '/api/transcribe', (id) => jobMemo.set({ id, url, at: Date.now() }));
        await showWhenReady(url, async (update) => {
            try { return await launch(update); }
            catch (e) {
                // Serveur redémarré pendant le travail : la tâche n'existe plus, on la relance une fois
                if (e.code !== 'job_not_found') throw e;
                return launch(update);
            }
        });
    }

    async function showWhenReady(url, work, { resumed = false } = {}) {
        setBusy(true);
        const finish = startProgress();
        try {
            const data = await work(finish.update);
            jobMemo.set(null);
            await finish(true);
            showResult(data, url);
            saveHistory(data, url);
            applyUsage();
            fx('success');
            if (data.partial) toast(t('toast.partial', { n: fmtDuration(data.partial.limit) }), 'info', 9000);
            else toast(t('toast.done'));
            track('transcribe_success', {
                platform: data.platform || parsePlatform(url),
                words: (data.stats && data.stats.word_count) || 0,
            });
        } catch (e) {
            if (!(e instanceof TypeError)) jobMemo.set(null);       // réseau coupé : recharger la page reprendra la tâche
            await finish(false);
            if (resumed && e.code === 'job_not_found') return;      // expirée : rien à signaler, le lien est dans le champ
            fx('error');
            const msg = errorMessage(e);
            track('transcribe_error', { platform: parsePlatform(url), reason: e.code || (e instanceof TypeError ? 'network' : 'unknown') });
            showOmniError(msg);
        } finally {
            setBusy(false);
        }
    }

    function resumeJob() {
        const job = jobMemo.get();
        if (!job || window.TP_REDIRECTION || state.busy) return;
        $('#url-input').value = job.url;
        $('#btn-clear').hidden = false;
        setPlatform(parsePlatform(job.url), { silent: true });
        toast(t('toast.resumed'), 'info');
        showWhenReady(job.url, (update) => followJob(job.id, update), { resumed: true });
    }

    // Application de bureau : fichier audio ou vidéo de l'ordinateur (traité par le serveur local).
    // Renvoie null si une transcription est déjà en cours, sinon true ou false (échec).
    async function transcribeFile(file) {
        if (!file || state.busy) return null;
        fx('click');
        clearOmniError();
        $('#url-input').value = '';
        $('#btn-clear').hidden = true;
        setPlatform('none', { silent: true });
        setBusy(true);
        const finish = startProgress();
        try {
            const q = new URLSearchParams({ name: file.name, language: $('#select-language').value, model: $('#select-model').value });
            const data = await runJob(file, finish.update, `/api/desktop/file?${q}`);
            await finish(true);
            const url = `file:${file.name}`;
            showResult(data, url, file);
            saveHistory(data, url);
            fx('success');
            toast(t('toast.done'));
            return true;
        } catch (e) {
            await finish(false);
            fx('error');
            showOmniError(errorMessage(e));
            return false;
        } finally {
            setBusy(false);
        }
    }
    if (window.TP_CONFIG && window.TP_CONFIG.env === 'desktop') window.TPDesktop = { transcribeFile };

    async function loadSample(platform) {
        if (state.busy) return;
        fx('click');
        clearOmniError();
        const url = DEMO_URLS[platform];
        const input = $('#url-input');
        input.value = url;
        $('#btn-clear').hidden = false;
        setPlatform(platform);
        setBusy(true);
        const finish = startProgress(false);
        try {
            const [res] = await Promise.all([
                fetch(`${API}/api/sample/${platform}?lang=${encodeURIComponent((document.documentElement.lang || 'fr').slice(0, 2))}`),
                new Promise((r) => setTimeout(r, 1500))
            ]);
            if (!res.ok) throw await apiError(res);
            const data = await res.json();
            await finish(true);
            showResult(data, url);
            applyUsage();
            fx('success');
            toast(t('toast.sample'));
            track('sample_load', { platform });
        } catch (e) {
            await finish(false);
            fx('error');
            toast(errorMessage(e), 'error', 6000);
        } finally {
            setBusy(false);
        }
    }

    // =====================================================================
    // Rendu du résultat
    // =====================================================================
    function showResult(data, url, localFile = null) {
        closePlayer();
        state.playerFailed = false;
        state.localFile = localFile;
        state.data = data;
        state.original = data;
        state.translations = data.translations || {};
        state.view = 'orig';
        state.bilingual = false;
        const isFile = /^file:/.test(url || '');
        state.sourceUrl = isFile ? '' : (url || '');
        updateTranslateUi();
        resetAi();
        state.paragraphs = buildParagraphs(data);
        const meta = data.metadata || {};
        const platform = data.platform || meta.platform || parsePlatform(url);

        // Avertissement éventuel du serveur
        const notice = $('#notice');
        // Reconnaissance vocale saturée : le visiteur sait d'où vient son texte, et quand réessayer
        const spare = { captions: 'notice.captions', local: 'notice.local', 'captions-part': 'notice.part', 'local-part': 'notice.part' }[data.fallback];
        const warning = data.warning || (spare ? t(spare) : '');
        notice.hidden = !warning;
        if (warning) $('#notice-text').textContent = warning;

        // Média
        const img = $('#media-img');
        const thumbBox = $('.media-thumb');
        thumbBox.classList.remove('no-thumb');
        img.onerror = () => thumbBox.classList.add('no-thumb');
        if (meta.thumbnail) img.src = meta.thumbnail; else { img.removeAttribute('src'); thumbBox.classList.add('no-thumb'); }
        thumbBox.dataset.platform = platform;
        $('#media-logo').innerHTML = Icons.logo(platform);
        $('#media-platform').textContent = platform === 'file' ? t('media.file') : PLATFORM_NAMES[platform] || (platform || '').toUpperCase();
        $('#media-duration').textContent = meta.duration_formatted || '--:--';
        $('#media-title').textContent = meta.title || t('txt.untitled');
        $('#media-author').textContent = meta.author || '';
        const mediaLang = $('#media-lang');
        mediaLang.hidden = !data.language;
        if (data.language) {
            const v = data.variety && data.language.split('-')[0] === 'ar' ? t(`var.${data.variety}`) : '';
            mediaLang.textContent = v && v !== `var.${data.variety}`
                ? t('media.langVar', { l: langName(data.language), v })
                : t('media.lang', { l: langName(data.language) });
        }

        // Exemple : étiquette visible tant qu'il est affiché
        $('#media-sample').hidden = !isDemoUrl(url);

        const link = $('#media-link');
        const href = meta.webpage_url || (!isDemoUrl(url) && !isFile ? url : '');
        link.hidden = !href;
        if (href) link.href = href;

        $('#media-play').hidden = !videoSource();
        const tall = !!meta.vertical || platform === 'tiktok' || /\/shorts\//.test(url || '');
        $('#result-grid').classList.toggle('tall', tall);

        // Statistiques
        const st = data.stats || {};
        countUp('#stat-words', st.word_count || 0, 0);
        countUp('#stat-read', st.reading_time_minutes || 0, 1);
        countUp('#stat-wpm', st.wpm || 0, 0);
        countUp('#stat-time', st.processing_time_seconds || 0, 1);

        renderReading();
        renderSegments();
        renderSubs();
        showDonSaved(st.word_count || 0);
        showFeedback();

        $('#search-input').value = '';
        updateSearch();

        const section = $('#result');
        const firstShow = section.hidden;
        section.hidden = false;
        selectTab('text', { silent: true });

        if (hasGsap() && !reduceMotion) {
            if (firstShow) {
                gsap.fromTo('.media > *', { y: 24, opacity: 0 }, { y: 0, opacity: 1, stagger: 0.06, duration: 0.8, ease: 'expo.out' });
                gsap.fromTo('.sheet-wrap', { y: 50, opacity: 0, rotateX: 6 }, { y: 0, opacity: 1, rotateX: 0, duration: 1.1, ease: 'expo.out' });
            }
            revealLines(0.25);
        }
        requestAnimationFrame(() => {
            moveTabInk();
            section.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
        });

        // Pas de demande de don juste après un exemple : seulement après une vraie transcription
        const don = $('#don-banner');
        if (don) don.hidden = isDemoUrl(url);
    }

    // Avis : proposé une fois après une vraie transcription (jeton signé par le serveur), pas pour l'historique
    let fbToken = '';
    function showFeedback() {
        const f = $('#fb');
        if (!f) return;
        fbToken = state.fbToken || '';
        state.fbToken = '';
        f.reset();
        f.hidden = !fbToken;
        f.classList.remove('sent');
        $('#fb-more').hidden = true;
        $('#fb-status').textContent = '';
        $('#fb-count').textContent = '0 / 1000';
        $('#fb-send').disabled = false;
        paintStars(0);
    }
    function paintStars(n) {
        $$('#fb-stars label').forEach((l, i) => l.classList.toggle('on', i < n));
    }
    const fbForm = $('#fb');
    if (fbForm) {
        $('#fb-stars').addEventListener('change', (e) => {
            paintStars(Number(e.target.value));
            $('#fb-more').hidden = false;
        });
        $('#fb-msg').addEventListener('input', (e) => { $('#fb-count').textContent = `${e.target.value.length} / 1000`; });
        fbForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const picked = $('#fb-stars input:checked');
            if (!picked || !fbToken) return;
            const token = fbToken;
            const status = $('#fb-status');
            $('#fb-send').disabled = true;
            status.textContent = '';
            try {
                const r = await fetch(`${API}/api/feedback`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ token, rating: Number(picked.value), message: $('#fb-msg').value,
                        lang: (document.documentElement.lang || 'fr').slice(0, 2), website: $('#fb-hp').value })
                });
                if (!r.ok) throw await apiError(r);
                if (token !== fbToken) return;          // une autre transcription est affichée entre-temps
                fbToken = '';
                fbForm.classList.add('sent');
                status.textContent = t('fb.thanks');
                track('feedback_sent', { rating: Number(picked.value) });
            } catch (err) {
                if (token !== fbToken) return;
                const code = err instanceof ApiError ? err.code : '';
                const done = code === 'already_sent' || code === 'expired' || code === 'bad_token';
                status.textContent = t(code === 'already_sent' ? 'fb.already' : code === 'rate_limited' ? 'fb.wait' : done ? 'fb.expired' : 'fb.error');
                $('#fb-send').disabled = done;
            }
        });
    }

    // Banniere de don : temps de saisie economise (environ 40 mots par minute au clavier)
    function showDonSaved(words) {
        const el = $('#don-saved');
        if (!el) return;
        const min = Math.round(words / 40);
        el.hidden = min < 2;
        if (min < 2) return;
        const dur = min >= 60 ? t('don.hm', { h: Math.floor(min / 60), m: String(min % 60).padStart(2, '0') }) : t('don.min', { n: min });
        el.textContent = t('don.saved', { w: words.toLocaleString(I18N.meta.locale), m: dur });
    }
    const donBanner = $('#don-banner');
    if (donBanner) donBanner.addEventListener('click', () => track('donate_banner_click', {}));

    function countUp(sel, value, decimals) {
        const el = $(sel);
        const fmt = (v) => Number(v).toLocaleString(I18N.meta.locale, { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
        if (!hasGsap() || reduceMotion) { el.textContent = fmt(value); return; }
        const o = { v: 0 };
        gsap.to(o, { v: value, duration: 1.4, ease: 'power3.out', delay: 0.2, onUpdate: () => { el.textContent = fmt(o.v); } });
    }

    function revealLines(delay = 0) {
        if (!hasGsap() || reduceMotion) return;
        const lines = $$('#reading .line');
        const stagger = Math.min(0.05, 1.4 / Math.max(lines.length, 1));
        gsap.fromTo(lines,
            { opacity: 0, y: 14, filter: 'blur(6px)' },
            { opacity: 1, y: 0, filter: 'blur(0px)', duration: 0.7, stagger, delay, ease: 'power3.out', clearProps: 'filter,transform' });
    }

    function renderReading() {
        const box = $('#reading');
        box.classList.toggle('lines', state.layout === 'lines');
        if (!state.paragraphs.length) {
            box.innerHTML = `<p class="empty">${escapeHtml(t('sum.empty'))}</p>`;
            return;
        }
        const times = lineTimes();
        let i = 0;
        box.innerHTML = state.paragraphs.map((p) =>
            `<p class="para">${p.map((l) => `<span class="line" data-s="${times[i++]}" data-raw="${escapeHtml(l)}">${escapeHtml(l)}</span>`).join(' ')}</p>`
        ).join('');
        syncIndex();
    }

    // Début de chaque ligne affichée, d'après la place de ses caractères dans les segments horodatés
    function lineTimes() {
        const lines = state.paragraphs.flat();
        const size = (x) => x.replace(/\s+/g, '').length;
        const segs = (state.data.segments || []).map((s) => ({ ...s, n: size(clean(s.text)) })).filter((s) => s.n);
        if (!segs.length) return lines.map(() => '');
        const inSegs = segs.reduce((a, s) => a + s.n, 0);
        const inLines = lines.reduce((a, l) => a + size(l), 0) || 1;
        let k = 0, before = 0, seen = 0;
        return lines.map((l) => {
            const at = seen * inSegs / inLines;
            seen += size(l);
            while (k < segs.length - 1 && before + segs[k].n <= at + 0.5) before += segs[k++].n;
            const s = segs[k], start = Number(s.start) || 0;
            const end = s.end != null ? Number(s.end) : start + (s.duration || 0);
            return (start + Math.max(0, end - start) * Math.min(1, Math.max(0, at - before) / s.n)).toFixed(2);
        });
    }

    function renderSegments() {
        const list = $('#segments');
        const segs = (state.data.segments || []).filter((s) => clean(s.text));
        if (!segs.length) {
            list.innerHTML = `<li class="empty">${escapeHtml(t('seg.empty'))}</li>`;
            return;
        }
        const bi = state.bilingual && state.view !== 'orig' && state.original
            ? (state.original.segments || []).filter((s) => clean(s.text)) : null;
        list.innerHTML = segs.map((s, i) => {
            const stamp = timeTag('stamp', s.start || 0, s.start_formatted || fmtTime(s.start));
            const orig = bi && bi[i] ? `<span class="seg-orig" dir="auto">${escapeHtml(clean(bi[i].text))}</span>` : '';
            return `<li class="seg" data-i="${i}" data-s="${Number(s.start) || 0}">${stamp}<span class="seg-body"><span class="seg-text" dir="auto" data-raw="${escapeHtml(clean(s.text))}">${escapeHtml(clean(s.text))}</span>${orig}</span><button class="seg-copy" data-i18n-aria="btn.copy" aria-label="${escapeHtml(t('btn.copy'))}">${Icons.icon('copy')}</button></li>`;
        }).join('');
        syncIndex();
    }

    // =====================================================================
    // Lecteur : la vidéo se lit dans la page et le texte suit la voix (player.js)
    // =====================================================================
    const player = { follow: true, own: false, lists: { text: null, segments: null }, active: { text: -1, segments: -1 } };

    // Ce que l'on peut lire ici : YouTube et TikTok (lecteurs officiels), ou le fichier de l'ordinateur.
    // Instagram et Facebook ne donnent pas la position de lecture : le lien « Ouvrir la vidéo » reste.
    function videoSource() {
        if (state.localFile) return state.playerFailed ? null : { kind: 'file', file: state.localFile };
        const d = state.original;
        if (!d || state.playerFailed || !state.sourceUrl || isDemoUrl(state.sourceUrl)) return null;
        const meta = d.metadata || {};
        if (d.platform === 'youtube') {
            const id = youtubeId(state.sourceUrl) || (/^[\w-]{11}$/.test(meta.video_id || '') ? meta.video_id : null);
            return id ? { kind: 'youtube', id } : null;
        }
        if (d.platform === 'tiktok') {
            const m = `${meta.video_id || ''} ${meta.webpage_url || ''} ${state.sourceUrl}`.match(/(?:^|\/(?:video|v)\/)(\d{15,21})(?!\d)/);
            return m ? { kind: 'tiktok', id: m[1] } : null;
        }
        return null;
    }

    // Horodatage : lit la vidéo ici si possible ; sinon lien YouTube, sinon simple texte
    function timeTag(cls, sec, label) {
        const src = videoSource();
        const yt = state.original && state.original.platform === 'youtube' && !isDemoUrl(state.sourceUrl) ? youtubeId(state.sourceUrl) : null;
        const at = `data-at="${Math.max(0, Number(sec) || 0)}"`;
        const title = escapeHtml(t(src ? 'seg.play' : 'seg.jump', { t: label }));
        if (yt) return `<a class="${cls}" ${at} href="https://www.youtube.com/watch?v=${yt}&t=${Math.floor(sec)}s" target="_blank" rel="noopener" title="${title}">${label}</a>`;
        if (src) return `<button type="button" class="${cls}" ${at} title="${title}">${label}</button>`;
        return `<span class="${cls}">${label}</span>`;
    }

    function playAt(start = 0, until = null) {
        const src = videoSource();
        if (!src) return false;
        setFollow(true);
        if (VideoPlayer.isOpen()) { VideoPlayer.seek(start, until); return true; }
        const meta = (state.data && state.data.metadata) || {};
        $('#result-grid').classList.add('playing');
        $('#player-bar').hidden = false;
        VideoPlayer.open($('#player'), src, {
            start, until, title: t('player.title', { t: meta.title || t('txt.untitled') }),
            onTime: syncText,
            onError: () => {
                state.playerFailed = true;
                closePlayer();
                $('#media-play').hidden = true;
                renderSegments();
                updateSearch();
                toast(t(src.kind === 'file' ? 'player.fileError' : 'player.error'), 'info', 7000);
                track('player_error', { platform: src.kind });
            }
        });
        track('player_open', { platform: src.kind });
        // Téléphone : le lecteur vient se coller sous la barre du haut, le texte défile dessous
        const stage = $('#media-stage');
        if (stage.getBoundingClientRect().top < 0) syncText(start);
        return true;
    }

    function closePlayer() {
        if (window.VideoPlayer) VideoPlayer.close();
        $('#result-grid').classList.remove('playing');
        $('#player-bar').hidden = true;
        $$('#reading .now, #segments .now').forEach((el) => el.classList.remove('now'));
        player.active = { text: -1, segments: -1 };
    }

    function setFollow(on) {
        player.follow = on;
        $('#player-follow').setAttribute('aria-pressed', String(on));
    }

    // Repères de temps des lignes affichées (refaits après chaque rendu)
    function syncIndex() {
        const read = (sel) => {
            const els = $$(sel).filter((el) => el.dataset.s !== '');
            return { els, at: els.map((el) => Number(el.dataset.s)) };
        };
        player.lists = { text: read('#reading .line'), segments: read('#segments .seg') };
        player.active = { text: -1, segments: -1 };
    }

    function syncText(time) {
        Object.keys(player.lists).forEach((name) => {
            const list = player.lists[name];
            if (!list || !list.at.length) return;
            let lo = 0, hi = list.at.length - 1, i = -1;
            while (lo <= hi) {
                const mid = (lo + hi) >> 1;
                if (list.at[mid] <= time + 0.1) { i = mid; lo = mid + 1; } else hi = mid - 1;
            }
            if (i === player.active[name]) return;
            const old = list.els[player.active[name]];
            if (old) old.classList.remove('now');
            player.active[name] = i;
            if (list.els[i]) {
                list.els[i].classList.add('now');
                if (name === state.tab && player.follow) keepInView(list.els[i]);
            }
        });
    }

    // Zone lisible : sous la barre du haut (et sous le lecteur collé, sur téléphone), au-dessus de la barre du bas
    function readingZone() {
        const stage = $('#media-stage').getBoundingClientRect();
        const bar = $('#topbar').getBoundingClientRect().bottom;
        const over = window.matchMedia('(max-width: 1020px)').matches && VideoPlayer.isOpen();
        return { top: over ? Math.max(bar, stage.bottom) : bar, bottom: window.innerHeight - 84 };
    }

    function keepInView(el) {
        const r = el.getBoundingClientRect(), z = readingZone(), h = z.bottom - z.top;
        if (r.top >= z.top + 8 && r.bottom <= z.top + h * 0.72) return;
        player.own = true;                        // ce défilement est le nôtre, pas celui du visiteur
        clearTimeout(player.ownTimer);
        player.ownTimer = setTimeout(() => { player.own = false; }, 900);
        window.scrollBy({ top: r.top - (z.top + h * 0.22), behavior: reduceMotion ? 'auto' : 'smooth' });
    }

    function bindPlayer() {
        $('#media-play').addEventListener('click', () => { fx('click'); playAt(0); });
        $('#player-close').addEventListener('click', () => { fx('click'); closePlayer(); $('#media-play').focus({ preventScroll: true }); });
        $('#player-follow').addEventListener('click', () => {
            fx('click');
            setFollow(!player.follow);
            const list = player.lists[state.tab], el = list && list.els[player.active[state.tab]];
            if (player.follow && el) keepInView(el);
        });
        // Horodatages (transcription, chapitres, réponses de l'IA). Ctrl, Maj ou clic du milieu : nouvel onglet
        $('#sheet').addEventListener('click', (e) => {
            const tag = e.target.closest('[data-at]');
            if (tag && !e.ctrlKey && !e.metaKey && !e.shiftKey && playAt(Number(tag.dataset.at))) { e.preventDefault(); return; }
            // Vidéo ouverte : toucher une phrase y amène la vidéo (sauf si l'on sélectionne du texte)
            const line = e.target.closest('#reading .line, #segments .seg-text');
            const holder = line && line.closest('[data-s]');
            if (holder && holder.dataset.s !== '' && VideoPlayer.isOpen() && getSelection().isCollapsed) playAt(Number(holder.dataset.s));
        });
        // Le visiteur part lire plus loin : le texte ne le ramène plus de force
        const left = () => {
            if (!VideoPlayer.isOpen() || !player.follow || player.own) return;
            const list = player.lists[state.tab], el = list && list.els[player.active[state.tab]];
            if (!el) return;
            const r = el.getBoundingClientRect(), z = readingZone();
            if (r.bottom < z.top || r.top > z.bottom) setFollow(false);
        };
        ['wheel', 'touchmove'].forEach((n) => window.addEventListener(n, () => { player.own = false; setTimeout(left, 250); }, { passive: true }));
    }

    function renderSubs() {
        $('#subs-code').textContent = buildSubs(state.subs) || t('subs.empty');
        $$('#subs-toggle button').forEach((b) => b.classList.toggle('active', b.dataset.subs === state.subs));
    }

    // =====================================================================
    // Traduction de la transcription (horodatages conservés)
    // =====================================================================
    const TR_NAMES = {};

    function trName(code) {
        if (!TR_NAMES[code]) {
            const b = $(`#translate-menu [data-tr="${code}"] .menu-label`);
            TR_NAMES[code] = b ? b.textContent : code.toUpperCase();
        }
        return TR_NAMES[code];
    }

    // Barre sous le texte : traduire d'un geste dans la langue du site, ou choisir la langue si le texte y est déjà
    function quickTranslateMode() {
        if (state.view !== 'orig') return 'orig';
        const from = String((state.original && state.original.language) || '').toLowerCase().split('-')[0];
        return from && from !== I18N.lang ? 'mine' : 'menu';
    }

    function updateTranslateUi(progress) {
        const btn = $('#btn-translate');
        const label = $('#translate-label');
        btn.classList.toggle('working', state.translating);
        if (state.translating) {
            label.textContent = t('tr.working', { p: typeof progress === 'number' ? `${Math.round(progress * 100)} %` : '' }).trim();
        } else {
            label.textContent = state.view === 'orig' ? t('btn.translate') : trName(state.view);
        }
        $$('#translate-menu [data-tr]').forEach((b) => b.classList.toggle('current', b.dataset.tr === state.view));
        const quick = { orig: 'quick.orig', mine: 'quick.mine', menu: 'btn.translate' }[quickTranslateMode()];
        $('#quick-tr-label').textContent = state.translating ? label.textContent : t(quick);
        $('#quick [data-quick="translate"]').disabled = state.translating;
        const bi = $('#btn-bilingual');
        bi.hidden = state.view === 'orig';
        bi.setAttribute('aria-pressed', String(state.bilingual && state.view !== 'orig'));
    }

    function applyView(code) {
        const base = state.original;
        if (!base) return;
        const tr = code === 'orig' ? null : state.translations[code];
        state.view = tr ? code : 'orig';
        state.data = tr ? {
            ...base, ...tr,
            translated_from: base.language || null,
            translations: undefined,
            stats: { ...(base.stats || {}), ...(tr.stats || {}) }
        } : base;
        state.paragraphs = buildParagraphs(state.data);
        const st = state.data.stats || {};
        countUp('#stat-words', st.word_count || 0, 0);
        countUp('#stat-read', st.reading_time_minutes || 0, 1);
        renderReading();
        renderSegments();
        renderSubs();
        updateSearch();
        updateTranslateUi();
        revealLines();
    }

    async function translateTo(code) {
        if (!state.original || state.translating) return;
        fx('click');
        if (code === 'orig' || state.translations[code]) { applyView(code); return; }
        state.translating = true;
        updateTranslateUi(0);
        const base = state.original;
        track('translate_start', { language: code });
        try {
            const segments = (base.segments || []).map((s) => ({ start: s.start || 0, end: s.end, duration: s.duration, text: s.text || '' }));
            if (!segments.length && base.transcript) segments.push({ start: 0, text: base.transcript });
            const result = await runJob({ segments, target: code }, (info) => {
                if (info && typeof info.progress === 'number') updateTranslateUi(info.progress);
            }, '/api/translate');
            const { language, transcript, segments: trSegs, summary, key_takeaways, topics, stats, exports } = result;
            const fields = { language, transcript, segments: trSegs, summary, key_takeaways, topics, stats, exports };
            state.translations[code] = fields;
            // La traduction est gardée avec la transcription dans l'historique
            base.translations = { ...(base.translations || {}), [code]: fields };
            if (state.history.some((h) => h.data === base)) persistHistory();
            state.translating = false;
            if (state.original === base) applyView(code);
            fx('success');
            toast(t('tr.done', { l: trName(code) }));
            track('translate_success', { language: code });
        } catch (e) {
            fx('error');
            toast(errorMessage(e), 'error', 6000);
            track('translate_error', { language: code, reason: e.code || 'unknown' });
        } finally {
            state.translating = false;
            updateTranslateUi();
        }
    }

    // =====================================================================
    // Exploiter : outils IA sur la transcription
    // =====================================================================
    const AI_ICONS = { clean: 'text', clips: 'scissors', summary: 'spark', study: 'graduation', quiz: 'help', cards: 'cards', explain: 'bulb', outline: 'outline',
        chapters: 'clock', steps: 'steps', quotes: 'quote', article: 'pen', social: 'share', ask: 'chat' };
    const EXT_AI = {
        chatgpt: { name: 'ChatGPT', url: 'https://chatgpt.com/', q: 'https://chatgpt.com/?q=' },
        claude: { name: 'Claude', url: 'https://claude.ai/new', q: 'https://claude.ai/new?q=' },
        gemini: { name: 'Gemini', url: 'https://gemini.google.com/app' },
        copilot: { name: 'Copilot', url: 'https://copilot.microsoft.com/', q: 'https://copilot.microsoft.com/?q=' }
    };
    // Pages « cas d'usage » : l'outil à mettre en avant une fois la transcription prête
    const USAGE = {
        study: { card: 'study' }, summary: { card: 'summary' }, ai: { ext: true },
        creators: { card: 'chapters' }, translate: { translate: true }, darija: { translate: true }
    };
    const usage = USAGE[document.body.dataset.usage] || null;

    // Le texte au propre reste dans la langue de la vidéo : un seul exemplaire, quelle que soit la langue choisie
    const aiKey = (action, lang) => `${action}|${action === 'clean' ? 'orig' : lang}|`;
    let aiCurrent = null;          // { action, lang, key }
    let aiRunning = null;          // clé de l'outil en cours

    const aiLabel = (action) => t(`ai.${action}.t`);

    function aiSegments() {
        // Toujours le texte d'origine : l'IA comprend toutes les langues, la langue du résultat est choisie à part
        const d = state.original || {};
        const segs = (d.segments || []).map((s) => ({ start: s.start || 0, end: s.end, duration: s.duration, text: s.text || '' }));
        if (!segs.length && d.transcript) segs.push({ start: 0, text: d.transcript });
        return segs;
    }

    function aiStore() {
        // Résultats gardés avec la transcription (donc dans l'historique)
        const base = state.original;
        if (!base) return {};
        base.ai = base.ai || {};
        return base.ai;
    }

    // Conversation sur la vidéo : [{ q, a, next }], gardée avec la transcription
    function chatLog() {
        const base = state.original;
        if (!base) return [];
        base.chat = Array.isArray(base.chat) ? base.chat : [];
        return base.chat;
    }

    function aiResultOf(cur) {
        if (!cur) return null;
        if (cur.action === 'ask') return chatLog().length ? { format: 'chat', content: chatLog() } : null;
        return aiStore()[cur.key] || null;
    }

    // Une longue vidéo n'est lue qu'une fois : les notes prises par le premier outil servent aux suivants
    async function askAi(action, lang, extra, onUpdate) {
        const base = state.original;
        const meta = base.metadata || {};
        const notes = (base.notes || {})[lang] || '';
        const { notes: fresh, ...res } = await runJob({ segments: aiSegments(), action, lang, title: meta.title || '', notes, ...extra },
            onUpdate, '/api/ai');
        if (fresh) base.notes = { ...(base.notes || {}), [lang]: fresh };
        return res;
    }

    function defaultAiLang() {
        const ui = I18N.lang;
        return ['fr', 'en', 'ar'].includes(ui) ? ui : 'en';
    }

    function resetAi() {
        aiCurrent = null;
        $('#ai-home').hidden = false;
        $('#ai-result').hidden = true;
        $('#ai-question').value = '';
        $('#chat-input').value = '';
        const sel = $('#ai-lang');
        sel.value = I18N.storage.get('tp_ai_lang') || defaultAiLang();
        if (!sel.value) sel.value = defaultAiLang();
        markAiCards();
    }

    function markAiCards() {
        const store = aiStore();
        const lang = $('#ai-lang').value;
        $$('#ai-grid .ai-card').forEach((c) => {
            c.classList.toggle('done', !!store[aiKey(c.dataset.ai, lang)]);
            const sug = usage && usage.card === c.dataset.ai;
            c.classList.toggle('suggested', !!sug);
            if (sug) c.querySelector('.ai-card-t').dataset.badge = t('ai.suggested');
        });
        $('#ai-ext').classList.toggle('suggested', !!(usage && usage.ext));
        $('#ai-resume').hidden = !chatLog().length;
    }

    // --- Markdown simple et sûr (le texte est échappé avant toute mise en forme)
    function tsLink(time) {
        return timeTag('ts', time.split(':').map(Number).reduce((a, n) => a * 60 + n, 0), time);
    }

    function mdInline(s) {
        return escapeHtml(s)
            .replace(/\[(\d{1,2}:\d{2}(?::\d{2})?)(?:\s*[-‑–—]\s*\d{1,2}:\d{2}(?::\d{2})?)?\]/g, (m, a) => tsLink(a))
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/(^|[^*])\*([^*\s][^*]*?)\*(?!\*)/g, '$1<em>$2</em>')
            .replace(/`([^`]+)`/g, '<code>$1</code>')
            .replace(/(<\/a>|<\/span>|<\/button>)\s+([.,;:)])/g, '$1$2');
    }

    function renderMarkdown(md) {
        const out = [];
        let list = null;
        const close = () => { if (list) { out.push(`</${list}>`); list = null; } };
        md.replace(/\r/g, '').split('\n').forEach((raw) => {
            const line = raw.replace(/\s+$/, '');
            let m;
            if (!line.trim()) { close(); return; }
            if ((m = line.match(/^\s*(#{1,4})\s+(.*)$/))) {
                close();
                const lvl = Math.min(4, m[1].length + 1);
                out.push(`<h${lvl}>${mdInline(m[2].replace(/#+\s*$/, ''))}</h${lvl}>`);
            } else if ((m = line.match(/^(\s*)[-*•]\s+(.*)$/))) {
                if (list !== 'ul') { close(); out.push('<ul>'); list = 'ul'; }
                out.push(`<li${m[1].length >= 2 ? ' class="sub"' : ''}>${mdInline(m[2])}</li>`);
            } else if ((m = line.match(/^\s*(\d+)[.)]\s+(.*)$/))) {
                if (list !== 'ol') { close(); out.push(`<ol start="${m[1]}">`); list = 'ol'; }
                out.push(`<li>${mdInline(m[2])}</li>`);
            } else if ((m = line.match(/^>\s?(.*)$/))) {
                close();
                out.push(`<blockquote>${mdInline(m[1])}</blockquote>`);
            } else if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) {
                close();
            } else {
                close();
                out.push(`<p>${mdInline(line)}</p>`);
            }
        });
        close();
        return out.join('');
    }

    function renderChapters(text) {
        const items = text.split('\n').map((l) => l.trim().match(/^\[?(\d{1,2}:\d{2}(?::\d{2})?)\]?\s*[-–—:]?\s*(.+)$/)).filter(Boolean);
        if (items.length < 2) return renderMarkdown(text);
        return `<ol class="chapters">${items.map((m) => `<li>${tsLink(m[1])}<span>${mdInline(m[2])}</span></li>`).join('')}</ol>`;
    }

    function renderQuiz(questions) {
        const letters = 'ABCD';
        const html = questions.map((q, i) => `<div class="quiz-q" data-q="${i}">
            <h4><span class="quiz-n">${i + 1}</span><span>${mdInline(q.q)}</span></h4>
            <div class="quiz-choices">${q.choices.map((c, j) =>
                `<button class="quiz-choice" data-c="${j}"><span class="quiz-letter">${letters[j]}</span><span>${mdInline(c)}</span></button>`).join('')}</div>
            <p class="quiz-explain" hidden>${mdInline(q.explain || '')}</p>
        </div>`).join('');
        return `<div class="quiz">${html}<div class="quiz-score" hidden><strong id="quiz-score-text"></strong>
            <button class="ai-mini" id="quiz-again"><span class="ico ico-sm" data-icon="refresh"></span><span>${escapeHtml(t('ai.quizAgain'))}</span></button></div></div>`;
    }

    function bindQuiz(box, questions) {
        let answered = 0, good = 0;
        box.querySelectorAll('.quiz-q').forEach((qEl) => {
            const q = questions[+qEl.dataset.q];
            qEl.querySelectorAll('.quiz-choice').forEach((btn) => btn.addEventListener('click', () => {
                const pick = +btn.dataset.c;
                qEl.querySelectorAll('.quiz-choice').forEach((b) => {
                    b.disabled = true;
                    if (+b.dataset.c === q.answer) b.classList.add('right');
                });
                if (pick !== q.answer) btn.classList.add('wrong');
                else good++;
                fx(pick === q.answer ? 'success' : 'error');
                const ex = qEl.querySelector('.quiz-explain');
                ex.hidden = !q.explain;
                answered++;
                if (answered === questions.length) {
                    const sc = box.querySelector('.quiz-score');
                    sc.hidden = false;
                    sc.querySelector('#quiz-score-text').textContent = t('ai.quizScore', { n: good, t: questions.length });
                    track('ai_quiz_done', { score: good, total: questions.length });
                }
            }));
        });
        const again = box.querySelector('#quiz-again');
        if (again) again.addEventListener('click', () => { showAiResult(aiCurrent, aiResultOf(aiCurrent)); });
    }

    function aiAsText(res) {
        if (!res) return '';
        if (res.format === 'chat') return res.content.map((x) => `## ${x.q}\n\n${x.a}`).join('\n\n');
        if (res.format === 'clips') {
            return res.content.map((c, i) => `${i + 1}. ${c.title}\n   ${clipRange(c)}${c.hook ? `\n   ${t('clip.hook')} : ${c.hook}` : ''}${c.why ? `\n   ${c.why}` : ''}\n\n   ${c.text}`).join('\n\n');
        }
        if (res.format === 'quiz') {
            return res.content.map((q, i) => `${i + 1}. ${q.q}\n` + q.choices.map((c, j) => `   ${'ABCD'[j]}) ${c}`).join('\n')
                + `\n   → ${'ABCD'[q.answer]}${q.explain ? ` — ${q.explain}` : ''}`).join('\n\n');
        }
        if (res.format === 'cards') return res.content.map((c, i) => `${i + 1}. ${c.front}\n   → ${c.back}`).join('\n\n');
        return res.content;
    }

    function renderCards(cards) {
        return `<p class="fcards-hint">${escapeHtml(t('ai.cardsHint'))}</p><div class="fcards">${cards.map((c) =>
            `<details class="fcard"><summary dir="auto">${mdInline(c.front)}</summary><p dir="auto">${mdInline(c.back)}</p></details>`).join('')}</div>`;
    }

    // --- Extraits à publier
    function clipRange(c) {
        return t('clip.range', { a: fmtTime(c.start), b: fmtTime(c.end), d: Math.round(c.end - c.start) });
    }

    function renderClips(clips) {
        const canPlay = !!videoSource();
        return `<ol class="clips">${clips.map((c, i) => `<li class="clip">
            <h4 dir="auto">${escapeHtml(c.title)}</h4>
            <p class="clip-time">${escapeHtml(clipRange(c))}</p>
            ${c.hook ? `<p class="clip-hook"><span>${escapeHtml(t('clip.hook'))}</span> <bdi>${escapeHtml(c.hook)}</bdi></p>` : ''}
            ${c.why ? `<p class="clip-why" dir="auto">${escapeHtml(c.why)}</p>` : ''}
            <details><summary>${escapeHtml(t('clip.text'))}</summary><p dir="auto">${escapeHtml(c.text)}</p></details>
            <div class="clip-actions">
                ${canPlay ? `<button type="button" class="ai-mini" data-clip-play="${i}"><span class="ico ico-sm" data-icon="play"></span><span>${escapeHtml(t('clip.play'))}</span></button>` : ''}
                <button type="button" class="ai-mini" data-clip-srt="${i}"><span class="ico ico-sm" data-icon="download"></span><span dir="auto">${escapeHtml(t('clip.srt'))}</span></button>
            </div></li>`).join('')}</ol>`;
    }

    // Sous-titres du seul extrait, minutés depuis son début, dans la langue affichée
    function clipSrt(c) {
        const sec = (x) => x.split(/[:,]/).map(Number).reduce((a, n, i) => (i === 3 ? a + n / 1000 : a * 60 + n), 0);
        const cues = buildSubs('srt').split(/\r?\n\r?\n/).map((b) => {
            const m = b.match(/(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})\r?\n([\s\S]+)/);
            return m && { a: sec(m[1]), b: sec(m[2]), text: m[3].trim() };
        }).filter((x) => x && x.b > c.start + 0.2 && x.a < c.end - 0.2);
        return cues.map((x, i) => `${i + 1}\n${subTime(Math.max(0, x.a - c.start), ',')} --> ${subTime(Math.min(c.end, x.b) - c.start, ',')}\n${x.text}\n`).join('\n');
    }

    function bindClips(box, clips) {
        box.querySelectorAll('[data-clip-play]').forEach((b) => b.addEventListener('click', () => {
            const c = clips[+b.dataset.clipPlay];
            fx('click');
            playAt(c.start, c.end);
        }));
        box.querySelectorAll('[data-clip-srt]').forEach((b) => b.addEventListener('click', () => {
            const c = clips[+b.dataset.clipSrt];
            const srt = clipSrt(c);
            if (!srt) { toast(t('seg.empty'), 'info'); return; }
            saveBlob(new Blob([srt], { type: 'application/x-subrip;charset=utf-8' }), `${slug(c.title)}.srt`);
            fx('success');
            toast(t('toast.exported', { f: '.SRT' }));
            track('clip_srt', {});
        }));
    }

    // Titre, auteur et adresse de la vidéo en tête des documents Word et PDF
    function docHead(title) {
        const meta = (state.data && state.data.metadata) || {};
        return [{ t: 'h1', text: title }, ...[meta.author, state.sourceUrl && !isDemoUrl(state.sourceUrl) ? state.sourceUrl : '']
            .filter(Boolean).map((text) => ({ t: 'meta', text }))];
    }

    function aiBlocks(res) {
        if (res.format === 'cards') return res.content.flatMap((c, i) => [{ t: 'h3', text: `${i + 1}. ${c.front}` }, { t: 'p', text: c.back }]);
        if (res.format === 'quiz') {
            return res.content.flatMap((q, i) => [{ t: 'h3', text: `${i + 1}. ${q.q}` },
                ...q.choices.map((c, j) => ({ t: 'p', text: `${'ABCD'[j]}) ${c}` })),
                { t: 'quote', text: `→ ${'ABCD'[q.answer]}${q.explain ? `. ${q.explain}` : ''}` }]);
        }
        if (res.format === 'chat') return res.content.flatMap((x) => [{ t: 'h2', text: x.q }, ...TPExport.fromMarkdown(x.a)]);
        if (res.format === 'clips') {
            return res.content.flatMap((c, i) => [{ t: 'h2', text: `${i + 1}. ${c.title}` }, { t: 'meta', text: clipRange(c) },
                ...(c.hook ? [{ t: 'p', text: `${t('clip.hook')} : ${c.hook}` }] : []), ...(c.why ? [{ t: 'p', text: c.why }] : []),
                { t: 'quote', text: c.text }]);
        }
        return TPExport.fromMarkdown(res.content);
    }

    function aiCardsFor(res) {
        if (res.format === 'cards') return res.content;
        return res.content.map((q) => ({
            front: [q.q, ...q.choices.map((c, j) => `${'ABCD'[j]}) ${c}`)].join('\n'),
            back: `${'ABCD'[q.answer]}) ${q.choices[q.answer]}${q.explain ? `\n${q.explain}` : ''}`
        }));
    }

    function saveBlob(blob, name) {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = name;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }

    function aiExport(format) {
        const res = aiResultOf(aiCurrent);
        if (!res) return;
        const { action } = aiCurrent;
        const meta = (state.data && state.data.metadata) || {};
        const title = meta.title || t('txt.untitled');
        const heading = `${aiLabel(action)} — ${title}`;
        const name = `${slug(title)}_${action}`;
        track('ai_download', { action, format });
        const blocks = () => [...docHead(heading), ...aiBlocks(res)];
        if (format === 'pdf') { TPExport.print(blocks(), name); return; }
        if (format === 'docx') saveBlob(TPExport.docx(blocks()), `${name}.docx`);
        else if (format === 'anki') saveBlob(new Blob([TPExport.anki(aiCardsFor(res), title)], { type: 'text/plain;charset=utf-8' }), `${name}_anki.txt`);
        else {
            const head = `# ${heading}\n\n`
                + (state.sourceUrl && !isDemoUrl(state.sourceUrl) ? `${t('md.source')} : ${state.sourceUrl}\n\n` : '');
            saveBlob(new Blob(['\ufeff' + head + aiAsText(res) + '\n'], { type: 'text/markdown;charset=utf-8' }), `${name}.md`);
        }
        fx('success');
        if (format === 'anki') toast(t('toast.anki'), 'ok', 7000);
        else toast(t('toast.exported', { f: `.${format.toUpperCase()}` }));
    }

    function showAiResult(cur, res) {
        const body = $('#ai-body');
        $('#ai-loading').hidden = true;
        $('#ai-note').hidden = false;
        $$('#ai-copy, #ai-redo, [data-ai-export]').forEach((b) => { b.disabled = false; });
        $('[data-ai-export="anki"]').hidden = !['quiz', 'cards'].includes(res.format);
        if (res.format === 'cards') {
            body.innerHTML = renderCards(res.content);
        } else if (res.format === 'quiz') {
            body.innerHTML = renderQuiz(res.content);
            bindQuiz(body, res.content);
        } else if (res.format === 'clips') {
            body.innerHTML = renderClips(res.content);
            bindClips(body, res.content);
        } else if (cur.action === 'chapters') {
            body.innerHTML = renderChapters(res.content);
        } else {
            body.innerHTML = renderMarkdown(res.content);
        }
        body.setAttribute('dir', 'auto');
        Icons.hydrate(body);
        if (hasGsap() && !reduceMotion) {
            gsap.fromTo(body.children, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.5, stagger: 0.03, ease: 'power3.out', clearProps: 'transform' });
        }
    }

    function openAiResult(cur) {
        $('#ai-home').hidden = true;
        $('#ai-result').hidden = false;
        $('#ai-result-ico').innerHTML = Icons.icon(AI_ICONS[cur.action] || 'spark');
        $('#ai-result-title').textContent = aiLabel(cur.action);
        $('#chat-form').hidden = $('#chat-next').hidden = cur.action !== 'ask';
        // Les onglets restent visibles (la marge de défilement tient compte de la barre du haut)
        const wrap = $('.sheet-wrap');
        if (wrap.getBoundingClientRect().top < 0) wrap.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    }

    function setAiLoading(info) {
        const text = $('#ai-loading-text');
        const fill = $('#ai-loading-fill');
        if (!info || info.status === 'queued') { text.textContent = t('ai.queued'); fill.style.transform = 'scaleX(.05)'; return; }
        if (info.stage === 'read' && typeof info.progress === 'number') {
            text.textContent = t('ai.reading', { p: `${Math.round(info.progress * 100)} %` });
            fill.style.transform = `scaleX(${0.08 + info.progress * 0.62})`;
        } else if (info.stage === 'write') {
            text.textContent = t('ai.writing');
            fill.style.transform = 'scaleX(.82)';
        }
    }

    function lockAiActions(on) {
        $$('#ai-copy, #ai-redo, [data-ai-export]').forEach((b) => { b.disabled = on; });
    }

    async function runAi(action, { force = false } = {}) {
        if (!state.original) return;
        const base = state.original;
        const lang = $('#ai-lang').value || defaultAiLang();
        const cur = { action, lang, key: aiKey(action, lang) };
        aiCurrent = cur;
        selectTab('ai', { silent: true });
        openAiResult(cur);
        const cached = aiResultOf(cur);
        if (cached && !force) { showAiResult(cur, cached); return; }
        if (aiRunning) { toast(t('ai.busy'), 'info'); return; }

        aiRunning = cur.key;
        $('#ai-body').innerHTML = '';
        $('#ai-note').hidden = true;
        $('#ai-loading').hidden = false;
        lockAiActions(true);
        $('[data-ai-export="anki"]').hidden = true;
        setAiLoading(null);
        fx('click');
        track('ai_start', { action, language: lang });
        try {
            const res = await askAi(action, lang, {}, (info) => { if (aiCurrent === cur) setAiLoading(info); });
            base.ai = { ...(base.ai || {}), [cur.key]: res };
            if (state.history.some((h) => h.data === base)) persistHistory();
            markAiCards();
            if (aiCurrent === cur) showAiResult(cur, res);
            fx('success');
            track('ai_success', { action, language: lang });
        } catch (e) {
            fx('error');
            if (aiCurrent === cur) {
                $('#ai-loading').hidden = true;
                $('#ai-body').innerHTML = `<p class="empty">${escapeHtml(errorMessage(e))}</p>`;
                $('#ai-redo').disabled = false;
            }
            toast(errorMessage(e), 'error', 6000);
            track('ai_error', { action, reason: e.code || 'unknown' });
        } finally {
            aiRunning = null;
        }
    }

    // --- Conversation avec la vidéo
    function openChat() {
        const cur = { action: 'ask', lang: $('#ai-lang').value || defaultAiLang(), key: 'ask' };
        aiCurrent = cur;
        selectTab('ai', { silent: true });
        openAiResult(cur);
        $('#ai-loading').hidden = true;
        $('[data-ai-export="anki"]').hidden = true;
        renderChat();
        return cur;
    }

    // pending : question en cours ; error : message d'échec pour cette question
    function renderChat({ pending = '', error = '' } = {}) {
        const log = chatLog();
        const item = (q, inner) => `<li class="chat-item"><h4 class="chat-q" dir="auto">${escapeHtml(q)}</h4>${inner}</li>`;
        const wait = `<p class="chat-wait" role="status"><span class="ai-spinner" aria-hidden="true"></span><span id="chat-wait-text">${escapeHtml(t('ai.searching'))}</span></p>`;
        const failed = `<p class="empty" role="alert">${escapeHtml(error)}</p><button type="button" class="ai-mini" id="chat-retry"><span class="ico ico-sm" data-icon="refresh"></span><span>${escapeHtml(t('ai.retry'))}</span></button>`;
        const body = $('#ai-body');
        body.setAttribute('dir', 'auto');
        body.innerHTML = `<ol class="chat">${log.map((x) => item(x.q, `<div class="chat-a" dir="auto">${renderMarkdown(x.a)}</div>`)).join('')}${pending ? item(pending, error ? failed : wait) : ''}</ol>`;
        Icons.hydrate(body);
        const retry = $('#chat-retry');
        if (retry) retry.addEventListener('click', () => ask(pending));
        // Suites proposées par la dernière réponse
        const next = $('#chat-next');
        const ideas = pending ? [] : ((log[log.length - 1] || {}).next || []);
        next.innerHTML = ideas.map((x) => `<button type="button" class="chip" dir="auto">${escapeHtml(x)}</button>`).join('');
        next.hidden = !ideas.length;
        next.querySelectorAll('.chip').forEach((b) => b.addEventListener('click', () => ask(b.textContent)));
        $('#ai-note').hidden = !log.length;
        lockAiActions(!log.length || (!!pending && !error));
        return body.querySelector('.chat-item:last-child');
    }

    async function ask(question) {
        if (!state.original) return;
        question = question.trim();
        if (question.length < 3) { toast(t('ai.askEmpty'), 'info'); return; }
        if (aiRunning) { toast(t('ai.busy'), 'info'); return; }
        const base = state.original;
        const cur = openChat();
        aiRunning = cur.key;
        const show = (opts) => {
            const last = renderChat(opts);
            if (last) keepQuestionVisible(last);
        };
        $('#ai-question').value = '';
        $('#chat-input').value = '';
        show({ pending: question });
        fx('click');
        track('ai_start', { action: 'ask', language: cur.lang });
        const here = () => aiCurrent && aiCurrent.action === 'ask' && state.original === base;
        try {
            const history = chatLog().slice(-3).map((x) => ({ q: x.q, a: x.a }));
            const res = await askAi('ask', cur.lang, { question, history }, (info) => {
                const el = $('#chat-wait-text');
                if (!el || !here()) return;
                el.textContent = info.status === 'queued' ? t('ai.queued')
                    : info.stage === 'write' ? t('ai.writing')
                        : info.progress ? t('ai.reading', { p: `${Math.round(info.progress * 100)} %` }) : t('ai.searching');
            });
            base.chat = [...(base.chat || []), { q: question, a: res.content, next: res.suggestions || [] }].slice(-40);
            if (state.history.some((h) => h.data === base)) persistHistory();
            if (here()) show();
            markAiCards();
            fx('success');
            track('ai_success', { action: 'ask', language: cur.lang });
        } catch (e) {
            fx('error');
            if (here()) show({ pending: question, error: errorMessage(e) });
            track('ai_error', { action: 'ask', reason: e.code || 'unknown' });
        } finally {
            aiRunning = null;
        }
    }

    // La question reste en haut de l'écran, sa réponse se lit dessous
    function keepQuestionVisible(el) {
        const r = el.getBoundingClientRect(), top = readingZone().top;
        if (r.top >= top + 8 && r.bottom <= window.innerHeight - 150) return;
        window.scrollBy({ top: r.top - top - 20, behavior: reduceMotion ? 'auto' : 'smooth' });
    }

    // --- Continuer dans ChatGPT, Claude, Gemini, Copilot
    function aiPrompt(question) {
        const meta = (state.data && state.data.metadata) || {};
        const url = state.sourceUrl && !isDemoUrl(state.sourceUrl) ? state.sourceUrl : '';
        const head = t('ext.intro', { title: meta.title || t('txt.untitled') }) + (url ? `\n${url}` : '');
        const goal = question ? t('ext.question', { q: question }) : t('ext.goal');
        return `${head}\n\n${goal}\n\n${t('ext.transcript')}\n${formatText('para')}`;
    }

    function copySync(text) {
        // Copie lancée pendant le clic (avant l'ouverture de l'onglet qui prendrait le focus)
        let done = false;
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.cssText = 'position:fixed;top:-1000px;opacity:0';
        document.body.appendChild(ta);
        ta.select();
        try { done = document.execCommand('copy'); } catch (e) { done = false; }
        document.body.removeChild(ta);
        if (!done && navigator.clipboard) navigator.clipboard.writeText(text).catch(() => {});
        return true;
    }

    function openExternal(id) {
        const ai = EXT_AI[id];
        if (!ai || !state.data) return;
        const prompt = aiPrompt($('#ai-question').value.trim());
        copySync(prompt);
        const url = ai.q && prompt.length < 1800 ? ai.q + encodeURIComponent(prompt) : ai.url;
        window.open(url, '_blank', 'noopener');
        fx('success');
        toast(t('ext.copied', { ai: ai.name }), 'ok', 6000);
        track('ai_external', { target: id });
    }

    function bindQuick() {
        $$('#quick [data-quick]').forEach((b) => b.addEventListener('click', (e) => {
            const what = b.dataset.quick;
            track('quick_action', { action: what });
            if (what === 'ask') {
                if (chatLog().length) { openChat(); $('#chat-input').focus(); return; }
                selectTab('ai');
                if (!$('#ai-result').hidden) $('#ai-back').click();
                $('#ai-question').focus({ preventScroll: true });
                $('.sheet-wrap').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
                return;
            }
            if (what !== 'translate') { runAi(what); return; }
            const mode = quickTranslateMode();
            if (mode === 'orig') translateTo('orig');
            else if (mode === 'mine') translateTo(I18N.lang);
            else {
                e.stopPropagation();          // sinon le clic refermerait le menu
                $('.toolbar').scrollIntoView({ behavior: 'auto', block: 'start' });
                if (!$('#translate-menu').classList.contains('open')) $('#btn-translate').click();
            }
        }));
    }

    function bindAi() {
        bindQuick();
        $$('#ai-grid .ai-card').forEach((c) => c.addEventListener('click', () => runAi(c.dataset.ai)));
        // Quatre outils visibles, les autres derrière « Plus d'outils » (les outils suggérés ou déjà utilisés restent visibles)
        const aiMore = $('#ai-more');
        aiMore.addEventListener('click', () => {
            const open = !$('#ai-grid').classList.contains('expanded');
            $('#ai-grid').classList.toggle('expanded', open);
            aiMore.setAttribute('aria-expanded', open);
            aiMore.querySelector('[data-i18n]').dataset.i18n = open ? 'ai.less' : 'ai.more';
            aiMore.querySelector('[data-i18n]').textContent = t(open ? 'ai.less' : 'ai.more');
            fx('click');
        });
        $('#ai-ask').addEventListener('submit', (e) => {
            e.preventDefault();
            const input = $('#ai-question');
            if (input.value.trim().length < 3) input.focus();
            ask(input.value);
        });
        $('#chat-form').addEventListener('submit', (e) => { e.preventDefault(); ask($('#chat-input').value); });
        $$('#ai-starters [data-ask]').forEach((b) => b.addEventListener('click', () => ask(t(b.dataset.ask))));
        $('#ai-resume').addEventListener('click', () => { fx('click'); openChat(); });
        $('#ai-lang').addEventListener('change', () => { I18N.storage.set('tp_ai_lang', $('#ai-lang').value); markAiCards(); });
        $('#ai-back').addEventListener('click', () => {
            fx('click');
            aiCurrent = null;
            $('#ai-result').hidden = true;
            $('#ai-home').hidden = false;
            markAiCards();
            if (hasGsap() && !reduceMotion) gsap.fromTo('#ai-home', { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.4, ease: 'power3.out' });
        });
        $('#ai-redo').addEventListener('click', () => {
            if (!aiCurrent) return;
            if (aiCurrent.action !== 'ask') { runAi(aiCurrent.action, { force: true }); return; }
            // Conversation : seule la dernière réponse est refaite
            if (aiRunning) { toast(t('ai.busy'), 'info'); return; }
            const last = chatLog().pop();
            if (last) ask(last.q);
        });
        $('#ai-copy').addEventListener('click', async () => {
            const res = aiResultOf(aiCurrent);
            if (!res) return;
            if (await copyText(aiAsText(res))) {
                fx('success');
                toast(t('ai.copied'));
                const b = $('#ai-copy');
                b.classList.add('copied');
                setTimeout(() => b.classList.remove('copied'), 1400);
                track('ai_copy', { action: aiCurrent.action });
            }
        });
        $$('[data-ai-export]').forEach((b) => b.addEventListener('click', () => aiExport(b.dataset.aiExport)));
        $$('#ai-ext [data-ext]').forEach((b) => b.addEventListener('click', () => openExternal(b.dataset.ext)));
    }

    // Après une transcription : met en avant l'outil du cas d'usage de la page
    function applyUsage() {
        if (!usage) return;
        if (usage.card || usage.ext) {
            const tab = $('.tab-ai');
            if (tab) {
                tab.classList.add('pulse');
                setTimeout(() => tab.classList.remove('pulse'), 4200);
            }
        }
        if (usage.translate) {
            const b = $('#btn-translate');
            b.classList.add('pulse');
            setTimeout(() => b.classList.remove('pulse'), 4200);
        }
    }

    // =====================================================================
    // Onglets
    // =====================================================================
    function moveTabInk() {
        const active = $('.tab.active');
        const ink = $('#tab-ink');
        if (!active || !ink) return;
        const parent = active.parentElement.getBoundingClientRect();
        const r = active.getBoundingClientRect();
        const x = r.left - parent.left;
        if (hasGsap() && !reduceMotion) gsap.to(ink, { x, width: r.width, duration: 0.5, ease: 'expo.out' });
        else { ink.style.transform = `translateX(${x}px)`; ink.style.width = `${r.width}px`; }
    }

    function selectTab(name, { silent = false } = {}) {
        state.tab = name;
        $$('.tab').forEach((b) => {
            const on = b.dataset.tab === name;
            b.classList.toggle('active', on);
            b.setAttribute('aria-selected', on);
        });
        $$('.view').forEach((v) => v.classList.toggle('active', v.id === `view-${name}`));
        const now = player.lists[name] && player.lists[name].els[player.active[name]];
        if (now && player.follow && window.VideoPlayer && VideoPlayer.isOpen()) requestAnimationFrame(() => keepInView(now));
        $('#sheet').dataset.tab = name;
        moveTabInk();
        if (!silent) {
            fx('click');
            const view = $(`#view-${name}`);
            if (hasGsap() && !reduceMotion) gsap.fromTo(view, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.45, ease: 'power3.out' });
        }
    }

    function bindResult() {
        $$('.tab').forEach((b) => b.addEventListener('click', () => selectTab(b.dataset.tab)));
        window.addEventListener('resize', () => moveTabInk());

        // Mise en page
        $$('#layout-toggle button').forEach((b) => b.addEventListener('click', () => {
            if (state.layout === b.dataset.layout) return;
            state.layout = b.dataset.layout;
            $$('#layout-toggle button').forEach((x) => {
                const on = x === b;
                x.classList.toggle('active', on);
                x.setAttribute('aria-checked', on);
            });
            fx('click');
            if (state.tab !== 'text') selectTab('text');
            renderReading();
            updateSearch();
            revealLines();
        }));

        // Sous-titres SRT / VTT
        $$('#subs-toggle button').forEach((b) => b.addEventListener('click', () => {
            state.subs = b.dataset.subs;
            renderSubs();
            fx('click');
        }));

        // Copie d'un segment
        $('#segments').addEventListener('click', async (e) => {
            const btn = e.target.closest('.seg-copy');
            if (!btn) return;
            const li = btn.closest('.seg');
            const seg = li.querySelector('.seg-text').dataset.raw;
            if (await copyText(seg)) {
                fx('success');
                toast(t('seg.copyLine'));
                li.classList.add('flash');
                setTimeout(() => li.classList.remove('flash'), 700);
            }
        });

        // Recherche
        $('#search-input').addEventListener('input', () => updateSearch());

        // Copie
        $('#btn-copy').addEventListener('click', () => doCopy(state.tab === 'segments' ? 'ts' : state.layout === 'lines' ? 'lines' : 'text'));
        $$('#copy-menu [data-copy]').forEach((b) => b.addEventListener('click', () => { closeMenus(); doCopy(b.dataset.copy); }));

        // Export
        $$('#export-menu [data-format]').forEach((b) => b.addEventListener('click', () => { closeMenus(); doExport(b.dataset.format); }));

        // Traduction
        $$('#translate-menu [data-tr]').forEach((b) => b.addEventListener('click', () => { closeMenus(); translateTo(b.dataset.tr); }));
        // Les 3 langues du site d'abord (celle de la page en tête), les autres derrière « Autres langues »
        const trMenu = $('#translate-menu');
        const pageLang = (document.documentElement.lang || 'fr').slice(0, 2);
        const mine = $(`#translate-menu [data-tr="${pageLang}"]`);
        const orig = $('#translate-menu [data-tr="orig"]');
        if (mine && orig) orig.closest('li').after(mine.closest('li'));
        $('#tr-more-btn').addEventListener('click', () => {
            const open = !trMenu.classList.contains('expanded');
            trMenu.classList.toggle('expanded', open);
            $('#tr-more-btn').setAttribute('aria-expanded', open);
            if (open) { const f = $('#translate-menu .tr-more button'); if (f) f.focus(); }
        });
        $('#btn-bilingual').addEventListener('click', () => {
            state.bilingual = !state.bilingual;
            fx('click');
            updateTranslateUi();
            renderSegments();
            updateSearch();
            if (state.bilingual && state.tab !== 'segments') selectTab('segments');
            track('bilingual_toggle', { on: state.bilingual });
        });

        // Nouvelle transcription
        bindShare();
        bindInstall();
        $('#btn-new').addEventListener('click', () => {
            fx('click');
            const input = $('#url-input');
            input.value = '';
            $('#btn-clear').hidden = true;
            setPlatform('none', { silent: true });
            resetLanguages();
            window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
            setTimeout(() => input.focus({ preventScroll: true }), 450);
        });
    }

    function highlight(raw, re) {
        if (!re) return escapeHtml(raw);
        let out = '';
        let last = 0;
        raw.replace(re, (m, _g, idx) => {
            out += escapeHtml(raw.slice(last, idx)) + `<mark>${escapeHtml(m)}</mark>`;
            last = idx + m.length;
            return m;
        });
        return out + escapeHtml(raw.slice(last));
    }

    function updateSearch({ jump = true } = {}) {
        const q = $('#search-input').value.trim();
        const counter = $('#search-count');
        const re = q ? new RegExp(`(${q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'giu') : null;
        let hits = 0;

        $$('#reading .line').forEach((el) => {
            const raw = el.dataset.raw;
            if (re) { const m = raw.match(re); hits += m ? m.length : 0; }
            el.innerHTML = highlight(raw, re);
            el.classList.toggle('dim', !!re && !re.test(raw));
            if (re) re.lastIndex = 0;
        });
        $$('#segments .seg').forEach((li) => {
            const span = li.querySelector('.seg-text');
            const raw = span.dataset.raw;
            span.innerHTML = highlight(raw, re);
            const match = re ? re.test(raw) : true;
            if (re) re.lastIndex = 0;
            li.classList.toggle('dim', !match);
        });

        counter.textContent = q ? (hits ? t('search.count', { n: hits }) : t('search.none')) : '';
        counter.classList.toggle('none', !!q && !hits);
        const first = $('#reading mark');
        if (first && jump && state.tab === 'text') first.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }

    async function doCopy(kind) {
        if (!state.data) return;
        const text = kind === 'ai' ? aiPrompt('') : kind === 'ts' ? formatTimestamped() : formatText(kind === 'lines' ? 'lines' : 'para');
        const ok = await copyText(text);
        if (ok) {
            fx('success');
            const n = text.split('\n').filter((l) => l.trim()).length;
            track('copy_text', { format: kind });
            toast(kind === 'ai' ? t('ext.copiedAny') : t('toast.copied', { n }));
            const btn = $('#btn-copy');
            btn.classList.add('copied');
            btn.querySelector('.ico').innerHTML = Icons.icon('check');
            setTimeout(() => {
                btn.classList.remove('copied');
                btn.querySelector('.ico').innerHTML = Icons.icon('copy');
            }, 1600);
        } else {
            fx('error');
            toast(t('toast.copyFail'), 'error', 4000);
        }
    }

    function doExport(format) {
        const d = state.data;
        if (!d) return;
        const meta = d.metadata || {};
        const title = meta.title || t('txt.untitled');
        const CRLF = '\r\n';
        let content = '';
        let mime = 'text/plain';

        if (format === 'docx' || format === 'pdf') {
            const lines = formatText(state.layout === 'lines' ? 'lines' : 'para').split(/\n+/).filter((l) => l.trim());
            const blocks = [...docHead(title), ...lines.map((text) => ({ t: 'p', text }))];
            const name = `${slug(title)}${state.view !== 'orig' ? `_${state.view}` : ''}`;
            track('export_file', { format });
            if (format === 'pdf') { TPExport.print(blocks, name); return; }
            saveBlob(TPExport.docx(blocks), `${name}.docx`);
            fx('success');
            toast(t('toast.exported', { f: '.DOCX' }));
            return;
        }
        if (format === 'txt') {
            const head = [title, meta.author, state.sourceUrl && !isDemoUrl(state.sourceUrl) ? state.sourceUrl : '']
                .filter(Boolean).join(CRLF);
            content = '﻿' + head + CRLF + CRLF + formatText(state.layout, CRLF) + CRLF;
        } else if (format === 'md') {
            const lines = [`# ${title}`, ''];
            if (meta.author) lines.push(`*${meta.author}*`, '');
            if (state.sourceUrl && !isDemoUrl(state.sourceUrl)) lines.push(`${t('md.source')} : ${state.sourceUrl}`, '');
            const store = (state.original && state.original.ai) || {};
            const aiSum = Object.keys(store).filter((k) => k.startsWith('summary|')).map((k) => store[k])[0];
            if (aiSum) lines.push(aiSum.content.replace(/^## /gm, '### '), '');
            lines.push(`## ${t('md.transcript')}`, '', formatText(state.layout === 'lines' ? 'lines' : 'para').replace(/([^\n])\n(?!\n)/g, '$1  \n'), '');
            content = lines.join('\n');
            mime = 'text/markdown';
        } else if (format === 'srt' || format === 'vtt') {
            content = buildSubs(format);
            if (format === 'vtt') mime = 'text/vtt';
        } else if (format === 'json') {
            const { chat: _c, notes: _n, ...fields } = d;
            content = JSON.stringify({ ...fields, transcript_formatted: formatText('para'), paragraphs: state.paragraphs }, null, 2);
            mime = 'application/json';
        }

        const blob = new Blob([content], { type: `${mime};charset=utf-8` });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `${slug(title)}${state.view !== 'orig' ? `_${state.view}` : ''}.${format}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        fx('success');
        toast(t('toast.exported', { f: `.${format.toUpperCase()}` }));
        track('export_file', { format });
    }

    // =====================================================================
    // Menus déroulants (langue, copie, export)
    // =====================================================================
    const MENUS = [
        ['#btn-copy-more', '#copy-menu'],
        ['#btn-translate', '#translate-menu'],
        ['#btn-export', '#export-menu']
    ];

    function closeMenus(except) {
        MENUS.forEach(([b, m]) => {
            if (m === except) return;
            $(m).classList.remove('open');
            $(b).setAttribute('aria-expanded', 'false');
        });
    }

    function bindMenus() {
        MENUS.forEach(([b, m]) => {
            const btn = $(b), menu = $(m);
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const open = !menu.classList.contains('open');
                closeMenus(m);
                menu.classList.toggle('open', open);
                btn.setAttribute('aria-expanded', open);
                fx('click');
                if (open && hasGsap() && !reduceMotion) {
                    gsap.fromTo(menu.querySelectorAll('li'), { opacity: 0, y: -6 }, { opacity: 1, y: 0, stagger: 0.035, duration: 0.3, ease: 'power2.out' });
                }
                if (open) { const first = menu.querySelector('button'); if (first) first.focus({ preventScroll: true }); }
            });
            menu.addEventListener('click', (e) => e.stopPropagation());
            menu.addEventListener('keydown', (e) => {
                const items = $$('button', menu).filter((el) => el.offsetParent !== null);
                const i = items.indexOf(document.activeElement);
                if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length].focus(); }
                if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
            });
        });
        document.addEventListener('click', () => closeMenus());

    }

    // =====================================================================
    // Historique (stocké uniquement dans ce navigateur : IndexedDB,
    // avec repli sur localStorage si IndexedDB est indisponible)
    // =====================================================================
    const HISTORY_MAX = 100;
    const LEGACY_KEY = 'tp_history_v2';

    const HistoryStore = (() => {
        const DB_NAME = 'transcription-page';
        const STORE = 'kv';
        const KEY = 'history';
        let dbPromise = null;

        function openDb() {
            if (dbPromise) return dbPromise;
            dbPromise = new Promise((resolve, reject) => {
                if (!window.indexedDB) return reject(new Error('no-idb'));
                let req;
                try { req = indexedDB.open(DB_NAME, 1); } catch (e) { return reject(e); }
                req.onupgradeneeded = () => req.result.createObjectStore(STORE);
                req.onsuccess = () => resolve(req.result);
                req.onerror = () => reject(req.error);
                req.onblocked = () => reject(new Error('blocked'));
            }).catch((e) => { dbPromise = null; throw e; });
            return dbPromise;
        }

        function tx(mode, fn) {
            return openDb().then((db) => new Promise((resolve, reject) => {
                const tr = db.transaction(STORE, mode);
                const req = fn(tr.objectStore(STORE));
                tr.oncomplete = () => resolve(req && req.result);
                tr.onerror = () => reject(tr.error);
                tr.onabort = () => reject(tr.error);
            }));
        }

        function readLegacy() {
            try {
                const v = JSON.parse(I18N.storage.get(LEGACY_KEY) || '[]');
                return Array.isArray(v) ? v : [];
            } catch (e) { return []; }
        }

        async function load() {
            try {
                const items = await tx('readonly', (st) => st.get(KEY));
                if (Array.isArray(items)) return items;
                // Première visite avec IndexedDB : on reprend l'ancien historique (localStorage)
                const legacy = readLegacy();
                if (legacy.length) {
                    await tx('readwrite', (st) => st.put(legacy, KEY));
                    try { localStorage.removeItem(LEGACY_KEY); } catch (e) { /* rien */ }
                }
                return legacy;
            } catch (e) {
                return readLegacy();
            }
        }

        async function save(items) {
            try {
                await tx('readwrite', (st) => st.put(items, KEY));
            } catch (e) {
                // Repli : localStorage (limité à ~5 Mo, on garde les plus récents)
                for (let n = items.length; n >= 0; n = n ? Math.floor(n / 2) : -1) {
                    try { localStorage.setItem(LEGACY_KEY, JSON.stringify(items.slice(0, n))); return; }
                    catch (err) { if (!n) return; }
                }
            }
        }

        // Demande au navigateur de ne pas effacer cet historique en cas de manque d'espace
        function persist() {
            try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {}); }
            catch (e) { /* rien */ }
        }

        return { load, save, persist };
    })();

    const validItem = (h) => h && typeof h === 'object' && h.data && typeof h.data === 'object'
        && typeof (h.data.transcript || '') === 'string' && (h.data.transcript || (h.data.segments || []).length);

    function normalizeHistory(items) {
        const seen = new Set();
        return items
            .filter(validItem)
            .map((h) => ({ at: Number(h.at) || Date.now(), url: typeof h.url === 'string' ? h.url : '', data: h.data }))
            .sort((a, b) => b.at - a.at)
            .filter((h) => {
                const k = h.url || (h.data.metadata || {}).title || h.data.transcript.slice(0, 80);
                if (seen.has(k)) return false;
                seen.add(k);
                return true;
            })
            .slice(0, HISTORY_MAX);
    }

    async function loadHistory() {
        try { state.history = normalizeHistory(await HistoryStore.load()); }
        catch (e) { state.history = []; }
    }

    function persistHistory() {
        return HistoryStore.save(state.history);
    }

    function saveHistory(data, url) {
        const title = data.metadata && data.metadata.title;
        // Fichiers de l'ordinateur : « cours.mp3 » et « cours.mp4 » ont le même titre, on garde les deux
        const isFile = url.startsWith('file:');
        state.history = state.history.filter((h) => h.url !== url && (isFile || (h.data.metadata || {}).title !== title));
        state.history.unshift({ at: Date.now(), url, data });
        state.history = state.history.slice(0, HISTORY_MAX);
        persistHistory();
        renderHistory();
        if (state.history.length === 1) HistoryStore.persist();
    }

    function exportHistory() {
        if (!state.history.length) { toast(t('history.nothing'), 'info'); return; }
        const payload = { app: 'transcription.page', type: 'history', version: 1, exported_at: new Date().toISOString(), items: state.history };
        const blob = new Blob([JSON.stringify(payload)], { type: 'application/json;charset=utf-8' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `transcription-page-${t('history.fileName')}-${new Date().toISOString().slice(0, 10)}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        fx('success');
        toast(t('history.exported', { n: state.history.length }));
        track('history_export', { count: state.history.length });
    }

    async function importHistory(file) {
        if (!file) return;
        if (file.size > 50 * 1024 * 1024) { toast(t('history.importFail'), 'error'); return; }
        let items;
        try {
            const parsed = JSON.parse(await file.text());
            items = Array.isArray(parsed) ? parsed : (parsed && Array.isArray(parsed.items) ? parsed.items : null);
        } catch (e) { items = null; }
        const valid = (items || []).filter(validItem);
        if (!valid.length) { toast(t('history.importFail'), 'error', 4000); return; }
        const before = state.history.length;
        state.history = normalizeHistory(valid.concat(state.history));
        await persistHistory();
        renderHistory();
        HistoryStore.persist();
        const added = Math.max(0, state.history.length - before);
        fx('success');
        toast(added ? t('history.imported', { n: added }) : t('history.importNone'), added ? 'ok' : 'info');
        track('history_import', { count: added });
    }

    // Recherche sans tenir compte des accents, des voyelles arabes ni des variantes d'alef
    const fold = (x) => String(x || '').toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ـ/g, '');
    const folded = new WeakMap();
    function foldedText(data) {
        if (!folded.has(data)) {
            const m = data.metadata || {};
            const text = data.transcript || (data.segments || []).map((x) => x.text).join(' ');
            folded.set(data, { head: fold(`${m.title || ''} ${m.author || ''}`), body: fold(text), raw: text });
        }
        return folded.get(data);
    }

    // Quelques mots autour du passage trouvé
    function historySnippet(data, q) {
        const f = foldedText(data), i = f.body.indexOf(q);
        if (i < 0) return '';
        const at = Math.round(i * f.raw.length / (f.body.length || 1));      // les accents retirés décalent à peine
        const from = Math.max(0, at - 40);
        const piece = clean(f.raw.slice(from, at + q.length + 60));
        return `${from ? '… ' : ''}${piece} …`;
    }

    function renderHistory() {
        const list = $('#history-list');
        const count = $('#history-count');
        count.hidden = !state.history.length;
        count.textContent = state.history.length;
        const info = $('#history-info');
        if (info) info.textContent = t('history.info', { n: state.history.length, max: HISTORY_MAX });
        const exp = $('#btn-history-export');
        if (exp) exp.disabled = !state.history.length;
        const clr = $('#btn-history-clear');
        if (clr) clr.hidden = !state.history.length;
        const q = fold(clean($('#history-search').value));
        $('#history-find').hidden = state.history.length < 4 && !q;
        if (!state.history.length) {
            list.innerHTML = `<div class="drawer-empty"><span class="ico" data-icon="history"></span><p>${escapeHtml(t('history.empty'))}</p></div>`;
            Icons.hydrate(list);
            return;
        }
        const df = new Intl.DateTimeFormat(I18N.meta.locale, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
        const found = state.history.map((h, i) => ({ h, i })).filter(({ h }) => {
            if (!q) return true;
            const f = foldedText(h.data);
            return f.head.includes(q) || f.body.includes(q);
        });
        if (!found.length) {
            list.innerHTML = `<div class="drawer-empty"><span class="ico" data-icon="search"></span><p>${escapeHtml(t('history.noMatch', { q: clean($('#history-search').value) }))}</p></div>`;
            Icons.hydrate(list);
            return;
        }
        list.innerHTML = found.map(({ h, i }) => {
            const m = h.data.metadata || {};
            const p = h.data.platform || 'unknown';
            const bit = q ? historySnippet(h.data, q) : '';
            return `<div class="h-item" data-i="${i}" role="button" tabindex="0">
                <span class="h-thumb">${m.thumbnail ? `<img src="${escapeHtml(m.thumbnail)}" alt="" loading="lazy" onerror="this.remove()">` : ''}<span class="h-logo">${Icons.logo(p)}</span></span>
                <span class="h-body">
                    <span class="h-title" dir="auto">${escapeHtml(m.title || t('txt.untitled'))}</span>
                    <span class="h-meta">${escapeHtml(p === 'file' ? t('media.file') : PLATFORM_NAMES[p] || p)}<span class="sep"></span>${escapeHtml(df.format(new Date(h.at)))}</span>
                    ${bit ? `<span class="h-bit" dir="auto">${escapeHtml(bit)}</span>` : ''}
                </span>
                <button class="h-del" data-del="${i}" aria-label="${escapeHtml(t('history.clear'))}">${Icons.icon('trash')}</button>
            </div>`;
        }).join('');
    }

    function openDrawer(open) {
        const d = $('#drawer');
        const wasOpen = d.classList.contains('open');
        d.classList.toggle('open', open);
        $('#drawer-scrim').classList.toggle('open', open);
        // Fermé : hors du clavier et des lecteurs d'écran ; ouvert : le reste de la page est mis en retrait
        d.inert = !open;
        ['main', '.topbar', '.site-footer'].forEach((sel) => { const el = $(sel); if (el) el.inert = open; });
        if (!open && wasOpen) $('#btn-history').focus({ preventScroll: true });
        if (open) {
            renderHistory();
            if (hasGsap() && !reduceMotion) gsap.fromTo('#history-list > *', { opacity: 0, y: 12 }, { opacity: 1, y: 0, stagger: 0.04, duration: 0.45, delay: 0.15, ease: 'power3.out' });
            setTimeout(() => $('#btn-drawer-close').focus(), 50);
        }
    }

    function bindHistory() {
        $('#btn-history').addEventListener('click', () => { fx('click'); openDrawer(true); });
        $('#btn-drawer-close').addEventListener('click', () => openDrawer(false));
        $('#drawer-scrim').addEventListener('click', () => openDrawer(false));
        // Tab reste dans le tiroir tant qu'il est ouvert
        $('#drawer').addEventListener('keydown', (e) => {
            if (e.key !== 'Tab') return;
            const items = $$('button, a[href], input, select, textarea', $('#drawer')).filter((el) => !el.disabled && el.offsetParent !== null);
            if (!items.length) return;
            const first = items[0], last = items[items.length - 1];
            if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
            else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
        });
        const clearBtn = $('#btn-history-clear');
        let clearTimer = null;
        const resetClear = () => {
            clearTimeout(clearTimer);
            clearBtn.classList.remove('confirm');
            clearBtn.textContent = t('history.clear');
        };
        clearBtn.addEventListener('click', () => {
            // Deux clics : le premier demande confirmation, le second efface
            if (!clearBtn.classList.contains('confirm')) {
                clearBtn.classList.add('confirm');
                clearBtn.textContent = t('history.clearConfirm');
                clearTimer = setTimeout(resetClear, 4000);
                return;
            }
            resetClear();
            state.history = [];
            persistHistory();
            renderHistory();
            toast(t('history.cleared'));
        });
        $('#btn-history-export').addEventListener('click', () => { fx('click'); exportHistory(); });
        const fileInput = $('#history-file');
        $('#btn-history-import').addEventListener('click', () => { fx('click'); fileInput.click(); });
        fileInput.addEventListener('change', () => {
            const f = fileInput.files && fileInput.files[0];
            fileInput.value = '';
            importHistory(f);
        });
        const list = $('#history-list');
        const pick = (el) => {
            const h = state.history[+el.dataset.i];
            if (!h) return;
            openDrawer(false);
            const link = /^file:/.test(h.url || '') ? '' : (h.url || '');
            $('#url-input').value = link;
            $('#btn-clear').hidden = !link;
            setPlatform(h.data.platform || parsePlatform(h.url), { silent: true });
            scheduleLanguages(0);
            const words = clean($('#history-search').value);
            showResult(h.data, h.url);
            if (words && foldedText(h.data).body.includes(fold(words))) {      // les mots cherchés sont surlignés dans le texte
                $('#search-input').value = words;
                updateSearch({ jump: false });
            }
            fx('click');
        };
        let typing = 0;
        $('#history-search').addEventListener('input', () => { clearTimeout(typing); typing = setTimeout(renderHistory, 120); });
        list.addEventListener('click', (e) => {
            const del = e.target.closest('[data-del]');
            if (del) {
                e.stopPropagation();
                state.history.splice(+del.dataset.del, 1);
                persistHistory();
                renderHistory();
                return;
            }
            const item = e.target.closest('.h-item');
            if (item) pick(item);
        });
        list.addEventListener('keydown', (e) => {
            const item = e.target.closest('.h-item');
            if (item && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(item); }
        });
    }

    // =====================================================================
    // Divers
    // =====================================================================
    function bindMisc() {
        const sb = $('#btn-sound');
        const sbAlt = $('#btn-sound-alt');
        const syncSound = () => {
            const on = window.SoundFX ? SoundFX.enabled : false;
            [sb, sbAlt].forEach((el) => {
                if (!el) return;
                el.querySelector('.ico').innerHTML = Icons.icon(on ? 'volume' : 'mute');
                el.setAttribute('aria-pressed', on);
            });
            if (sbAlt) {
                const txt = sbAlt.querySelector('.sound-alt-text');
                txt.dataset.i18n = on ? 'sound.on' : 'sound.off';
                txt.textContent = t(txt.dataset.i18n);
            }
        };
        syncSound();
        sb.addEventListener('click', () => {
            if (!window.SoundFX) return;
            const on = SoundFX.toggle();
            syncSound();
            toast(t(on ? 'toast.soundOn' : 'toast.soundOff'), 'info');
        });
        if (sbAlt) sbAlt.addEventListener('click', () => {
            if (!window.SoundFX) return;
            SoundFX.toggle();
            syncSound();
        });

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') { closeMenus(); openDrawer(false); }
            if (e.key === '/' && !/input|textarea|select/i.test(document.activeElement.tagName)) {
                e.preventDefault();
                $('#url-input').focus();
            }
        });

        // En-tête compact au défilement
        const bar = $('#topbar');
        const onScroll = () => {
            bar.classList.toggle('scrolled', window.scrollY > 12);
            document.body.classList.toggle('past-hero', window.scrollY > window.innerHeight * 0.5);
        };
        window.addEventListener('scroll', onScroll, { passive: true });
        onScroll();
    }

    // =====================================================================
    // Démarrage
    // =====================================================================
    function start() {
        $('#lang-subs').label = t('lang.subs');
        $('#lang-spoken').label = t('lang.spoken');
        Icons.hydrate();
        renderHistory();
        loadHistory().then(renderHistory);
        bindInput();
        bindResult();
        bindMenus();
        bindHistory();
        bindAi();
        bindPlayer();
        bindMisc();
        intro();
        receiveShared();
        resumeJob();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
    else start();
})();
