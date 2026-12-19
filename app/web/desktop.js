/**
 * desktop.js — propre a l'application de bureau.
 * Cle Groq dans les reglages, enregistrement des fichiers et liens externes dans la fenetre integree,
 * signe de vie au serveur local (en mode navigateur, l'application s'arrete quand la page est fermee).
 */
(function () {
    'use strict';

    // ---- Signe de vie
    const ping = () => fetch('/api/desktop/ping', { method: 'POST' }).catch(() => {});
    ping();
    setInterval(ping, 15000);

    // ---- Fenetre integree (pywebview) : fichiers et liens externes
    const api = () => (window.pywebview && window.pywebview.api) || null;
    const blobs = new Map();
    const origCreate = URL.createObjectURL.bind(URL);
    URL.createObjectURL = function (obj) {
        const u = origCreate(obj);
        if (obj instanceof Blob) {
            blobs.set(u, obj);
            setTimeout(() => blobs.delete(u), 60000);
        }
        return u;
    };

    function toBase64(blob) {
        return new Promise((resolve, reject) => {
            const r = new FileReader();
            r.onload = () => resolve(String(r.result).split(',', 2)[1] || '');
            r.onerror = reject;
            r.readAsDataURL(blob);
        });
    }

    const origClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () {
        const a = api();
        const blob = blobs.get(this.href);
        if (a && this.download && blob) {
            const name = this.download;
            toBase64(blob).then((b64) => a.save_file(name, b64)).catch(() => {});
            return;
        }
        return origClick.call(this);
    };

    const isExternal = (href) => /^https?:\/\//i.test(href) && new URL(href).host !== location.host;
    const origOpen = window.open;
    window.open = function (url, ...rest) {
        const a = api();
        if (a && url && isExternal(String(url))) {
            a.open_url(String(url));
            return null;
        }
        return origOpen.call(window, url, ...rest);
    };
    document.addEventListener('click', (e) => {
        const link = e.target.closest && e.target.closest('a[href]');
        const a = api();
        if (!link || !a || !isExternal(link.href)) return;
        e.preventDefault();
        a.open_url(link.href);
    }, true);

    // ---- Cle Groq
    function initKey() {
        const box = document.getElementById('desktop-key');
        const input = document.getElementById('groq-key');
        const btn = document.getElementById('groq-key-save');
        const ver = document.getElementById('desktop-version');
        if (!box || !input || !btn) return;
        const status = document.createElement('small');
        status.className = 'desktop-key-status';
        status.setAttribute('role', 'status');
        box.appendChild(status);
        const say = (msg, ok) => { status.textContent = msg; status.dataset.ok = ok ? '1' : '0'; };

        const show = (s) => {
            input.value = '';
            input.placeholder = s.groq ? (s.groq_hint || '••••••••') : 'gsk_…';
            box.dataset.has = s.groq ? '1' : '0';
            if (ver && s.version) ver.textContent = 'v' + s.version;
        };

        fetch('/api/desktop/settings').then((r) => r.json()).then((s) => {
            show(s);
            // Premiere utilisation sans cle : on montre les reglages
            if (!s.groq && !localStorage.getItem('tp_desktop_seen')) {
                localStorage.setItem('tp_desktop_seen', '1');
                const b = document.getElementById('btn-settings');
                if (b && b.getAttribute('aria-expanded') !== 'true') b.click();
            }
        }).catch(() => {});

        async function save() {
            const key = input.value.trim();
            if (!key && box.dataset.has !== '1') return;
            btn.disabled = true;
            try {
                const r = await fetch('/api/desktop/settings', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key }),
                });
                const data = await r.json();
                if (!r.ok) { say(box.dataset.bad, false); return; }
                show(data);
                say(key ? box.dataset.saved : box.dataset.removed, true);
            } catch (e) {
                say(box.dataset.bad, false);
            } finally {
                btn.disabled = false;
            }
        }
        btn.addEventListener('click', save);
        input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); save(); } });
    }

    // ---- Nouvelle version : une ligne discrete dans le pied de page
    function initUpdate() {
        const link = document.getElementById('desktop-update');
        if (!link) return;
        fetch('/api/desktop/update').then((r) => r.json()).then((u) => {
            if (!u.update) return;
            link.textContent = link.dataset.label.replace('{v}', u.version);
            link.href = u.url;
            link.hidden = false;
        }).catch(() => {});
    }

    // ---- Fichiers audio ou video de l'ordinateur : bouton ou glisser-deposer, un par un
    function initFile() {
        const btn = document.getElementById('btn-file');
        const input = document.getElementById('file-input');
        const bar = document.getElementById('omnibar');
        if (!btn || !input || !bar || !window.TPDesktop) return;
        const box = document.getElementById('file-queue');
        const line = box.querySelector('p');
        const stop = document.getElementById('file-queue-stop');
        const wait = (ms) => new Promise((r) => setTimeout(r, ms));
        let queue = [], total = 0, running = false, stopped = false, current = null;
        const fill = (key, v) => box.dataset[key].replace(/\{(\w+)\}/g, (_, k) => v[k]);
        stop.addEventListener('click', () => { queue = []; stopped = true; stop.hidden = true; });

        // Des fichiers ajoutes pendant le travail passent a la suite
        async function run(files) {
            queue.push(...files);
            total += files.length;
            if (running && current) show(...current);
            if (running || !queue.length) return;
            running = true;
            let i = 0, ok = 0;
            const failed = [];
            while (queue.length) {
                const file = queue.shift();
                i++;
                let res;
                for (;;) {
                    show(i, file.name);
                    res = await window.TPDesktop.transcribeFile(file);
                    if (res !== null) break;
                    await wait(500);              // une transcription par lien est en cours
                }
                if (res) ok++; else failed.push(file.name);
            }
            if (total > 1) {
                stop.hidden = true;
                line.textContent = [fill('end', { ok, n: total }), stopped && box.dataset.stopped,
                    failed.length && fill('fail', { names: failed.join(', ') })].filter(Boolean).join('\n');
            }
            total = 0;
            running = stopped = false;
            current = null;
        }
        function show(i, name) {
            current = [i, name];
            box.hidden = total < 2;
            stop.hidden = !queue.length;
            line.textContent = fill('now', { i, n: total, name });
        }
        btn.addEventListener('click', () => input.click());
        input.addEventListener('change', () => { const f = [...input.files]; input.value = ''; run(f); });
        const hasFile = (e) => e.dataTransfer && [...e.dataTransfer.types].includes('Files');
        let depth = 0;
        const mark = (on) => bar.classList.toggle('file-over', on);
        window.addEventListener('dragenter', (e) => { if (hasFile(e)) { depth++; mark(true); } });
        window.addEventListener('dragleave', (e) => { if (hasFile(e) && --depth <= 0) { depth = 0; mark(false); } });
        window.addEventListener('dragover', (e) => { if (hasFile(e)) e.preventDefault(); });
        window.addEventListener('drop', (e) => {
            if (!hasFile(e)) return;
            e.preventDefault();
            depth = 0;
            mark(false);
            run([...e.dataTransfer.files]);
        });
    }

    const init = () => { initKey(); initUpdate(); initFile(); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
