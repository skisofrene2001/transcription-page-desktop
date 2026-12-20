/**
 * three-bg.js
 * Champ d'ondes sonores en 3D (WebGL direct, sans bibliothèque).
 * Les lignes respirent au repos, se creusent sous le curseur,
 * prennent la couleur de la plateforme détectée et s'emballent pendant la transcription.
 */
(function () {
    function init() {
        const canvas = document.getElementById('wave-canvas');
        if (!canvas) return;

        const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        // Téléphone : moins de lignes, 30 images par seconde, pause hors de l'écran d'accueil
        const small = window.matchMedia('(max-width: 720px)').matches;
        const gl = canvas.getContext('webgl', { antialias: !small, alpha: true, powerPreference: 'low-power' });
        if (!gl) return;

        const ROWS = small ? 30 : 42;
        const PTS = small ? 110 : 240;
        const WIDTH = 22;

        const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);

        const vertexShader = `
            precision highp float;
            uniform mat4 uProj, uView;
            uniform float uTime, uAmp, uEnergy, uMouseStr;
            uniform vec2 uMouse;
            attribute vec3 position;
            attribute float aRow;
            varying float vRow;
            varying float vX;
            varying float vH;
            void main() {
                vec3 p = position;
                float t = uTime;
                float env = exp(-(p.x * 0.17) * (p.x * 0.17));
                float voice =
                      sin(p.x * 1.15 + t * 1.10 + aRow * 6.0) * 0.55
                    + sin(p.x * 2.60 - t * 1.70 + aRow * 11.0) * 0.28
                    + sin(p.x * 5.10 + t * 2.60 + aRow * 3.0) * 0.12 * (0.4 + uEnergy);
                float syll = 0.65 + 0.35 * sin(t * 2.2 + aRow * 2.0 + p.x * 0.4);
                float y = voice * env * uAmp * syll * (0.55 + aRow * 0.9);

                float dx = p.x - uMouse.x;
                float dr = aRow - uMouse.y;
                float bump = exp(-dx * dx * 0.22 - dr * dr * 26.0);
                y += bump * uMouseStr * (0.9 + 0.25 * sin(t * 6.0 + p.x * 3.0));

                p.y += y;
                vRow = aRow;
                vX = p.x;
                vH = y;
                gl_Position = uProj * uView * vec4(p, 1.0);
            }
        `;
        const fragmentShader = `
            precision highp float;
            uniform vec3 uColA, uColB;
            uniform float uEnergy;
            varying float vRow;
            varying float vX;
            varying float vH;
            void main() {
                float edge = smoothstep(11.0, 5.0, abs(vX));
                float depth = mix(0.15, 1.0, vRow);
                vec3 c = mix(uColA, uColB, clamp(vX / 18.0 + 0.5 + vH * 0.15, 0.0, 1.0));
                c += abs(vH) * 0.35;
                float a = edge * depth * (0.32 + uEnergy * 0.25 + abs(vH) * 0.35);
                gl_FragColor = vec4(c, a);
            }
        `;

        // Une ligne par rangée : x, y, z, rangée
        const points = new Float32Array(ROWS * PTS * 4);
        for (let r = 0, n = 0; r < ROWS; r++) {
            const row = r / (ROWS - 1);
            for (let i = 0; i < PTS; i++) {
                points[n++] = (i / (PTS - 1) - 0.5) * WIDTH;
                points[n++] = 0;
                points[n++] = -6 + row * 8;
                points[n++] = row;
            }
        }

        let U = null;
        function setup() {
            U = null;
            const prog = gl.createProgram();
            [[gl.VERTEX_SHADER, vertexShader], [gl.FRAGMENT_SHADER, fragmentShader]].forEach(([type, src]) => {
                const sh = gl.createShader(type);
                gl.shaderSource(sh, src);
                gl.compileShader(sh);
                gl.attachShader(prog, sh);
            });
            gl.linkProgram(prog);
            if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return false;
            gl.useProgram(prog);
            gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
            gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
            [['position', 3, 0], ['aRow', 1, 12]].forEach(([name, size, offset]) => {
                const a = gl.getAttribLocation(prog, name);
                gl.enableVertexAttribArray(a);
                gl.vertexAttribPointer(a, size, gl.FLOAT, false, 16, offset);
            });
            gl.disable(gl.DEPTH_TEST);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
            gl.clearColor(0, 0, 0, 0);
            U = {};
            ['uProj', 'uView', 'uTime', 'uAmp', 'uEnergy', 'uMouse', 'uMouseStr', 'uColA', 'uColB']
                .forEach((name) => { U[name] = gl.getUniformLocation(prog, name); });
            return true;
        }
        if (!setup()) return;
        canvas.style.backgroundImage = 'none';      // l'image fixe du téléphone laisse la place à l'animation

        // Caméra en (0, 2.6, 9) qui vise (0, -0.4, 0) ; les lignes sont descendues de 1.4 et tournent à peine autour de y
        const DIST = Math.hypot(3, 9);
        const SIN = 3 / DIST, COS = 9 / DIST;
        const proj = new Float32Array(16);
        const view = new Float32Array(16);
        const v = { time: 0, amp: 0.55, energy: 0, mx: 0, my: 0.5, mouseStr: 0, rot: 0, a: rgb('#8C7CFF'), b: rgb('#47D7E6') };

        function draw() {
            if (!U) return;
            const c = Math.cos(v.rot), s = Math.sin(v.rot), y = -1.4 - 2.6;
            view.set([
                c, s * SIN, -s * COS, 0,
                0, COS, SIN, 0,
                s, -c * SIN, c * COS, 0,
                0, y * COS + 9 * SIN, y * SIN - 9 * COS, 1
            ]);
            gl.uniformMatrix4fv(U.uProj, false, proj);
            gl.uniformMatrix4fv(U.uView, false, view);
            gl.uniform1f(U.uTime, v.time);
            gl.uniform1f(U.uAmp, v.amp);
            gl.uniform1f(U.uEnergy, v.energy);
            gl.uniform2f(U.uMouse, v.mx, v.my);
            gl.uniform1f(U.uMouseStr, v.mouseStr);
            gl.uniform3fv(U.uColA, v.a);
            gl.uniform3fv(U.uColB, v.b);
            gl.clear(gl.COLOR_BUFFER_BIT);
            for (let r = 0; r < ROWS; r++) gl.drawArrays(gl.LINE_STRIP, r * PTS, PTS);
        }

        // État animé
        const state = { amp: 0.55, energy: 0, speed: 1, mouseStr: 0 };
        const target = { amp: 0.55, energy: 0, speed: 1, mouseStr: 0 };
        const mouse = { x: 0, y: 0.5, tx: 0, ty: 0.5 };
        const PALETTES = {
            none: ['#8C7CFF', '#47D7E6'],
            youtube: ['#FF3355', '#FF8A5C'],
            instagram: ['#F9A34A', '#C13584'],
            tiktok: ['#25F4EE', '#FE2C55'],
            facebook: ['#0866FF', '#47A3FF'],
            unknown: ['#8C7CFF', '#47D7E6']
        };
        let colA = rgb(PALETTES.none[0]);
        let colB = rgb(PALETTES.none[1]);
        const lerp = (from, to, k) => { for (let i = 0; i < 3; i++) from[i] += (to[i] - from[i]) * k; };

        function resize() {
            const w = window.innerWidth, h = window.innerHeight;
            const dpr = Math.min(window.devicePixelRatio || 1, small ? 1.5 : 2);
            canvas.width = Math.floor(w * dpr);
            canvas.height = Math.floor(h * dpr);
            gl.viewport(0, 0, canvas.width, canvas.height);
            const f = 1 / Math.tan((w < 700 ? 58 : 42) * Math.PI / 360), near = 0.1, far = 100;
            proj.set([f * h / w, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]);
        }
        resize();
        window.addEventListener('resize', resize);
        canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); U = null; });
        canvas.addEventListener('webglcontextrestored', () => { setup(); resize(); });

        window.addEventListener('pointermove', (e) => {
            const nx = e.clientX / window.innerWidth;
            const ny = e.clientY / window.innerHeight;
            mouse.tx = (nx - 0.5) * 16 * (document.documentElement.dir === 'rtl' ? 1 : 1);
            mouse.ty = Math.min(1, Math.max(0, (ny - 0.35) * 1.6));
            target.mouseStr = 0.75;
        }, { passive: true });
        document.addEventListener('pointerleave', () => { target.mouseStr = 0; });

        let time = 0;
        let last = performance.now();
        let visible = true;
        document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = performance.now(); });

        // Appareil trop lent pour l'animation : le décor se fige (jugé sur les 24 premières images)
        let frames = 0, slow = 0;
        function frame(now) {
            if (small && frames >= 24 && slow > 12) return;
            requestAnimationFrame(frame);
            if (!visible) return;
            if (small) {
                if (document.body.classList.contains('past-hero') && target.energy < 1) { last = now; return; }
                if (now - last < 30) return;
                if (frames < 24) { frames++; if (now - last > 60) slow++; }
            }
            const dt = Math.min(0.05, (now - last) / 1000);
            last = now;
            const k = 1 - Math.pow(0.02, dt);
            state.amp += (target.amp - state.amp) * k;
            state.energy += (target.energy - state.energy) * k;
            state.speed += (target.speed - state.speed) * k;
            state.mouseStr += (target.mouseStr - state.mouseStr) * k * 0.6;
            target.mouseStr *= 0.995;
            mouse.x += (mouse.tx - mouse.x) * k * 1.5;
            mouse.y += (mouse.ty - mouse.y) * k * 1.5;

            time += dt * state.speed;
            v.time = time;
            v.amp = state.amp;
            v.energy = state.energy;
            v.mx = mouse.x;
            v.my = mouse.y;
            v.mouseStr = state.mouseStr;
            v.rot = mouse.x * 0.006;
            lerp(v.a, colA, k * 0.8);
            lerp(v.b, colB, k * 0.8);
            draw();
        }

        if (reduce) {
            v.time = 2.0;
            const still = () => {
                v.a = colA.slice();
                v.b = colB.slice();
                draw();
            };
            still();
            window.addEventListener('resize', still);
            canvas.addEventListener('webglcontextrestored', still);
            window.WaveBG = {
                setMode() {},
                setPlatform(p) { const pal = PALETTES[p] || PALETTES.none; colA = rgb(pal[0]); colB = rgb(pal[1]); still(); },
                pulse() {}
            };
            return;
        }
        requestAnimationFrame(frame);

        const MODES = {
            idle: { amp: 0.55, energy: 0, speed: 1 },
            focus: { amp: 0.75, energy: 0.25, speed: 1.3 },
            busy: { amp: 1.35, energy: 1, speed: 2.8 },
            calm: { amp: 0.35, energy: 0, speed: 0.6 }
        };

        window.WaveBG = {
            setMode(m) { Object.assign(target, MODES[m] || MODES.idle); },
            setPlatform(p) {
                const pal = PALETTES[p] || PALETTES.none;
                colA = rgb(pal[0]);
                colB = rgb(pal[1]);
            },
            pulse() {
                state.amp = 2.2;
                state.energy = 1.4;
            }
        };
    }

    // Ouvrir le contexte graphique bloque la page : on attend un moment libre pour que le formulaire réponde d'abord.
    // Les demandes reçues entre-temps sont rejouées.
    const waiting = [];
    const later = (name) => (arg) => { waiting.push([name, arg]); };
    const stub = window.WaveBG = { setMode: later('setMode'), setPlatform: later('setPlatform'), pulse() {} };
    const start = () => {
        init();
        if (window.WaveBG !== stub) waiting.forEach(([name, arg]) => window.WaveBG[name](arg));
        else stub.setMode = stub.setPlatform = () => {};
    };
    // Téléphone : ouvrir le contexte graphique bloque la page près d'une seconde. Une image fixe des ondes (style.css)
    // suffit pour lire et coller un lien ; l'animation démarre avec la transcription.
    if (window.matchMedia('(max-width: 720px)').matches) {
        let started = false;
        stub.setMode = (m) => {
            waiting.push(['setMode', m]);
            if (m !== 'busy' || started) return;
            started = true;
            setTimeout(start, 60);
        };
        return;
    }
    const idle = () => { if (window.requestIdleCallback) requestIdleCallback(start, { timeout: 1000 }); else setTimeout(start, 50); };
    if (document.readyState === 'complete') idle();
    else window.addEventListener('load', idle);
})();
