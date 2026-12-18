/**
 * audio-fx.js
 * Micro-sons synthétisés (Web Audio API) — aucun fichier audio.
 */
(function () {
    let ctx = null;
    let enabled = true;
    try { enabled = localStorage.getItem('tp_sound') !== 'off'; } catch (e) { /* ignore */ }

    function ac() {
        if (!ctx) {
            const C = window.AudioContext || window.webkitAudioContext;
            if (!C) return null;
            ctx = new C();
        }
        if (ctx.state === 'suspended') ctx.resume();
        return ctx;
    }

    function tone(freq, dur, { type = 'sine', gain = 0.05, delay = 0, slide = 0 } = {}) {
        if (!enabled) return;
        const c = ac();
        if (!c) return;
        const t0 = c.currentTime + delay;
        const o = c.createOscillator();
        const g = c.createGain();
        o.type = type;
        o.frequency.setValueAtTime(freq, t0);
        if (slide) o.frequency.exponentialRampToValueAtTime(freq * slide, t0 + dur);
        g.gain.setValueAtTime(0.0001, t0);
        g.gain.exponentialRampToValueAtTime(gain, t0 + 0.012);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
        o.connect(g).connect(c.destination);
        o.start(t0);
        o.stop(t0 + dur + 0.02);
    }

    window.SoundFX = {
        click() { tone(880, 0.06, { type: 'triangle', gain: 0.03, slide: 0.7 }); },
        tick() { tone(1400, 0.03, { type: 'sine', gain: 0.015 }); },
        detect(platform) {
            const base = { youtube: 523, instagram: 587, tiktok: 659, facebook: 698 }[platform] || 494;
            tone(base, 0.12, { gain: 0.04 });
            tone(base * 1.5, 0.16, { gain: 0.03, delay: 0.07 });
        },
        success() {
            [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.22, { gain: 0.035, delay: i * 0.07 }));
        },
        error() { tone(220, 0.25, { type: 'sawtooth', gain: 0.02, slide: 0.6 }); },
        toggle() {
            enabled = !enabled;
            try { localStorage.setItem('tp_sound', enabled ? 'on' : 'off'); } catch (e) { /* ignore */ }
            if (enabled) this.click();
            return enabled;
        },
        get enabled() { return enabled; }
    };
})();
