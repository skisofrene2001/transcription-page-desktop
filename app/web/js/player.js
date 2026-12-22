/**
 * player.js
 * Lecteur de la vidéo d'origine, piloté par la page : YouTube et TikTok (lecteurs officiels intégrés),
 * ou fichier de l'ordinateur (application de bureau). Rien n'est chargé avant le clic du visiteur.
 *
 * VideoPlayer.open(boite, source, { start, until, onTime, onError })
 *   source : { kind: 'youtube' | 'tiktok', id } ou { kind: 'file', file }
 * VideoPlayer.seek(secondes, jusqua)   VideoPlayer.close()   VideoPlayer.isOpen()
 */
(function () {
    'use strict';

    const YT = 'https://www.youtube-nocookie.com';
    const TT = 'https://www.tiktok.com';
    let cur = null;

    // ---- Position : les lecteurs l'envoient par à-coups, on la complète entre deux messages
    function setTime(p, time) {
        p.time = time;
        p.at = performance.now();
        if (p.until != null && (time < p.from - 2 || time > p.until + 3)) p.until = null;   // le visiteur est allé ailleurs
    }

    function now(p) {
        const late = p.playing ? Math.min(1.2, (performance.now() - p.at) / 1000) : 0;
        return p.time + late;
    }

    function tick(p) {
        if (p.time == null) return;
        const time = now(p);
        if (p.until != null && p.playing && time >= p.until) {
            p.until = null;
            p.pause();
        }
        p.onTime(time, p.playing);
    }

    function fail(p, reason) {
        if (cur !== p) return;
        const { onError } = p;
        close();
        onError(reason);
    }

    // ---- Lecteurs intégrés : échanges par messages, sans charger de script externe
    function frame(box, src, title) {
        const f = document.createElement('iframe');
        f.src = src;
        f.title = title;
        f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
        f.allowFullscreen = true;
        f.referrerPolicy = 'strict-origin-when-cross-origin';   // YouTube refuse la lecture sans provenance
        box.appendChild(f);
        return f;
    }

    function youtube(p, box, src, title) {
        const q = new URLSearchParams({
            enablejsapi: 1, autoplay: 1, playsinline: 1, rel: 0, start: Math.floor(p.time || 0),
            hl: (document.documentElement.lang || 'fr').slice(0, 2), origin: location.origin
        });
        const f = frame(box, `${YT}/embed/${encodeURIComponent(src.id)}?${q}`, title);
        const send = (msg) => { if (f.contentWindow) f.contentWindow.postMessage(JSON.stringify({ id: 1, channel: 'widget', ...msg }), YT); };
        const command = (func, args = []) => send({ event: 'command', func, args });
        let heard = false;
        const hello = setInterval(() => { if (heard) clearInterval(hello); else send({ event: 'listening' }); }, 250);
        const listen = (e) => {
            if (e.origin !== YT || e.source !== f.contentWindow) return;
            let d;
            try { d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data; } catch (err) { return; }
            if (!heard) {
                heard = true;
                command('addEventListener', ['onError']);
                if (p.wanted != null) { command('seekTo', [p.wanted, true]); p.wanted = null; }
            }
            if (d.event === 'onError') { fail(p, `youtube_${d.info}`); return; }
            const info = d.info;
            if (!info || typeof info !== 'object') return;
            if (typeof info.playerState === 'number') p.playing = info.playerState === 1;
            if (typeof info.currentTime === 'number') setTime(p, info.currentTime);
        };
        window.addEventListener('message', listen);
        p.seek = (s) => { if (heard) { command('seekTo', [s, true]); command('playVideo'); } else p.wanted = s; };
        p.pause = () => command('pauseVideo');
        p.stop = () => { clearInterval(hello); window.removeEventListener('message', listen); f.remove(); };
    }

    function tiktok(p, box, src, title) {
        const f = frame(box, `${TT}/player/v1/${encodeURIComponent(src.id)}?autoplay=1&rel=0&description=0&music_info=0`, title);
        const send = (type, value) => { if (f.contentWindow) f.contentWindow.postMessage({ type, value, 'x-tiktok-player': true }, TT); };
        let ready = false;
        if (p.time) p.wanted = p.time;
        const listen = (e) => {
            if (e.origin !== TT || e.source !== f.contentWindow) return;
            const d = e.data;
            if (!d || typeof d !== 'object') return;
            if (d.type === 'onPlayerReady') {
                ready = true;
                if (p.wanted != null) { send('seekTo', p.wanted); p.wanted = null; }
                send('unMute');                 // il démarre muet
                send('play');
            } else if (d.type === 'onStateChange') p.playing = d.value === 1;
            else if (d.type === 'onCurrentTime' && d.value) setTime(p, Number(d.value.currentTime) || 0);
            // 3002 : lecture automatique refusée par le navigateur, le bouton du lecteur suffit
            else if (d.type === 'onPlayerError' && !(d.value && d.value.errorCode === 3002)) fail(p, 'tiktok');
        };
        window.addEventListener('message', listen);
        p.seek = (s) => { if (ready) { send('seekTo', s); send('play'); } else p.wanted = s; };
        p.pause = () => send('pause');
        p.stop = () => { window.removeEventListener('message', listen); f.remove(); };
    }

    function file(p, box, src, title) {
        const v = document.createElement('video');
        const url = URL.createObjectURL(src.file);
        v.controls = true;
        v.playsInline = true;
        v.title = title;
        v.src = url;
        v.addEventListener('loadedmetadata', () => { if (p.time) v.currentTime = p.time; }, { once: true });
        ['timeupdate', 'seeked'].forEach((n) => v.addEventListener(n, () => setTime(p, v.currentTime)));
        ['play', 'playing'].forEach((n) => v.addEventListener(n, () => { p.playing = true; }));
        ['pause', 'ended', 'waiting'].forEach((n) => v.addEventListener(n, () => { p.playing = false; }));
        v.addEventListener('error', () => fail(p, 'file'));
        box.appendChild(v);
        v.play().catch(() => {});
        p.seek = (s) => { v.currentTime = s; v.play().catch(() => {}); };
        p.pause = () => v.pause();
        p.stop = () => { v.pause(); v.removeAttribute('src'); v.load(); v.remove(); URL.revokeObjectURL(url); };
    }

    // ---- Commandes
    function open(box, src, { start = 0, until = null, title = '', onTime, onError } = {}) {
        close();
        const p = { time: start, at: performance.now(), playing: false, from: start, until, wanted: null,
            onTime: onTime || (() => {}), onError: onError || (() => {}) };
        cur = p;
        ({ youtube, tiktok, file })[src.kind](p, box, src, title);
        p.timer = setInterval(() => tick(p), 200);
    }

    function seek(time, until = null) {
        if (!cur) return;
        cur.from = time;
        cur.until = null;
        setTime(cur, time);
        cur.until = until;
        cur.seek(time);
        cur.onTime(time, true);
    }

    function close() {
        if (!cur) return;
        const p = cur;
        cur = null;
        clearInterval(p.timer);
        p.stop();
    }

    window.VideoPlayer = { open, seek, close, isOpen: () => !!cur };
})();
