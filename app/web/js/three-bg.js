/**
 * three-bg.js
 * Champ d'ondes sonores en 3D (Three.js + shaders).
 * Les lignes respirent au repos, se creusent sous le curseur,
 * prennent la couleur de la plateforme détectée et s'emballent pendant la transcription.
 */
(function () {
    function init() {
        const canvas = document.getElementById('wave-canvas');
        if (!window.THREE || !canvas) return;

        const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        let renderer;
        try {
            renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' });
        } catch (e) { return; }
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setClearColor(0x000000, 0);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
        camera.position.set(0, 2.6, 9);
        camera.lookAt(0, -0.4, 0);

        const ROWS = 42;
        const PTS = 240;
        const WIDTH = 22;

        const uniforms = {
            uTime: { value: 0 },
            uAmp: { value: 0.55 },
            uEnergy: { value: 0 },
            uMouse: { value: new THREE.Vector2(0, 0.5) },
            uMouseStr: { value: 0 },
            uColA: { value: new THREE.Color('#8C7CFF') },
            uColB: { value: new THREE.Color('#47D7E6') }
        };

        const vertexShader = `
            uniform float uTime, uAmp, uEnergy, uMouseStr;
            uniform vec2 uMouse;
            attribute float aRow;
            varying float vRow;
            varying float vX;
            varying float vH;
            void main() {
                vec3 p = position;
                float t = uTime;
                float env = exp(-pow(p.x * 0.17, 2.0));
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
                gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
            }
        `;
        const fragmentShader = `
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

        const material = new THREE.ShaderMaterial({
            uniforms, vertexShader, fragmentShader,
            transparent: true, depthWrite: false, blending: THREE.AdditiveBlending
        });

        const group = new THREE.Group();
        for (let r = 0; r < ROWS; r++) {
            const row = r / (ROWS - 1);
            const pos = new Float32Array(PTS * 3);
            const rowAttr = new Float32Array(PTS);
            for (let i = 0; i < PTS; i++) {
                const x = (i / (PTS - 1) - 0.5) * WIDTH;
                pos[i * 3] = x;
                pos[i * 3 + 1] = 0;
                pos[i * 3 + 2] = -6 + row * 8;
                rowAttr[i] = row;
            }
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
            g.setAttribute('aRow', new THREE.BufferAttribute(rowAttr, 1));
            group.add(new THREE.Line(g, material));
        }
        group.position.y = -1.4;
        scene.add(group);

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
        const colA = new THREE.Color(PALETTES.none[0]);
        const colB = new THREE.Color(PALETTES.none[1]);

        function resize() {
            const w = window.innerWidth, h = window.innerHeight;
            renderer.setSize(w, h, false);
            camera.aspect = w / h;
            camera.fov = w < 700 ? 58 : 42;
            camera.updateProjectionMatrix();
        }
        resize();
        window.addEventListener('resize', resize);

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

        function frame(now) {
            requestAnimationFrame(frame);
            if (!visible) return;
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
            uniforms.uTime.value = time;
            uniforms.uAmp.value = state.amp;
            uniforms.uEnergy.value = state.energy;
            uniforms.uMouse.value.set(mouse.x, mouse.y);
            uniforms.uMouseStr.value = state.mouseStr;
            uniforms.uColA.value.lerp(colA, k * 0.8);
            uniforms.uColB.value.lerp(colB, k * 0.8);

            group.rotation.y = mouse.x * 0.006;
            renderer.render(scene, camera);
        }

        if (reduce) {
            uniforms.uTime.value = 2.0;
            renderer.render(scene, camera);
            const still = () => {
                uniforms.uColA.value.copy(colA);
                uniforms.uColB.value.copy(colB);
                renderer.render(scene, camera);
            };
            window.addEventListener('resize', still);
            window.WaveBG = {
                setMode() {},
                setPlatform(p) { const pal = PALETTES[p] || PALETTES.none; colA.set(pal[0]); colB.set(pal[1]); still(); },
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
                colA.set(pal[0]);
                colB.set(pal[1]);
            },
            pulse() {
                state.amp = 2.2;
                state.energy = 1.4;
            }
        };
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
