/**
 * icons.js
 * Icônes en ligne (aucune dépendance), logos officiels des plateformes et drapeaux.
 */
(function () {
    const stroke = (d) =>
        `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;

    const ICONS = {
        paste: '<rect x="8" y="3" width="8" height="4" rx="1"/><path d="M16 5h2a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2"/>',
        copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
        download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
        upload: '<path d="M12 15V3"/><path d="m7 8 5-5 5 5"/><path d="M5 21h14"/>',
        search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
        history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
        volume: '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M19 5a10 10 0 0 1 0 14"/>',
        mute: '<path d="M11 5 6 9H2v6h4l5 4z"/><path d="m22 9-6 6"/><path d="m16 9 6 6"/>',
        close: '<path d="M18 6 6 18M6 6l12 12"/>',
        check: '<path d="M20 6 9 17l-5-5"/>',
        sliders: '<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
        spark: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 16v4M17 18h4"/>',
        link: '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
        chevron: '<path d="m6 9 6 6 6-6"/>',
        play: '<path d="M7 4.5v15l12-7.500z"/>',
        follow: '<path d="M4 6h9M4 18h9M4 12h6"/><path d="m14 8 6 4-6 4z"/>',
        scissors: '<circle cx="6" cy="6" r="2.600"/><circle cx="6" cy="18" r="2.600"/><path d="M8.200 7.500 20 17M8.200 16.500 20 7"/>',
        plus: '<path d="M12 5v14M5 12h14"/>',
        clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        external: '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
        alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>',
        text: '<path d="M4 6h16M4 10h16M4 14h16M4 18h9"/>',
        lines: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
        mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
        trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
        book: '<path d="M4 19.5V5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19.5A2 2 0 0 0 6 21.5h13"/><path d="M9 7h6M9 11h4"/>',
        help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.6 2.6 0 0 1 5 1c0 1.8-2.5 2.2-2.5 4"/><path d="M12 17.5h.01"/>',
        bulb: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
        outline: '<path d="M4 5h6M8 10h12M8 15h12M4 20h6"/><circle cx="5" cy="10" r=".6"/><circle cx="5" cy="15" r=".6"/>',
        pen: '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
        share: '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="m8.2 10.8 7.6-4.4M8.2 13.2l7.6 4.4"/>',
        steps: '<path d="M10 6h10M10 12h10M10 18h10"/><path d="M4 6h1v4M4 10h2"/><path d="M4 14.5c0-.8.7-1.5 1.5-1.5S7 13.7 7 14.5c0 1.2-3 2-3 3.5h3"/>',
        quote: '<path d="M7 7h4v5c0 2.5-1.5 4.5-4 5"/><path d="M15 7h4v5c0 2.5-1.5 4.5-4 5"/>',
        chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 21 12z"/><path d="M8.5 11h.01M12 11h.01M15.5 11h.01"/>',
        back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
        refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
        send: '<path d="M4 12 20 4l-6 16-3-7z"/><path d="m11 13 9-9"/>',
        columns: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
        arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
        graduation: '<path d="M2 9 12 4l10 5-10 5z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/><path d="M22 9v6"/>',
        cards: '<rect x="3" y="7" width="13" height="14" rx="2"/><path d="M8 3h11a2 2 0 0 1 2 2v12"/><path d="M7 12h5M7 16h3"/>',
        video: '<rect x="3" y="5" width="13" height="14" rx="2"/><path d="m16 10 5-3v10l-5-3"/>',
        globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18"/>',
        translate: '<path d="M4 5h8M8 3v2M10 5c-.6 3.6-2.8 6.4-6 8"/><path d="M6 9c1 1.8 2.6 3.3 4.5 4"/><path d="m12 21 4.5-10 4.5 10M13.6 17.5h5.8"/>'
    };

    // Logos officiels (tracés Simple Icons, CC0)
    const YT = 'M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z';
    const IG = 'M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077';
    const TT = 'M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z';

    const FB = 'M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z';

    let uid = 0;
    const LOGOS = {
        youtube: () =>
            `<svg viewBox="0 0 24 24" aria-label="YouTube" role="img"><rect x="6" y="7" width="12" height="10" fill="#fff"/><path fill="#FF0033" d="${YT}"/></svg>`,
        instagram: () => {
            const id = 'igg' + (++uid);
            return `<svg viewBox="0 0 24 24" aria-label="Instagram" role="img"><defs><radialGradient id="${id}" cx="0.28" cy="1.05" r="1.25"><stop offset="0" stop-color="#FFD776"/><stop offset=".2" stop-color="#F9A34A"/><stop offset=".45" stop-color="#EE2A7B"/><stop offset=".72" stop-color="#C13584"/><stop offset="1" stop-color="#5B51D8"/></radialGradient></defs><path fill="url(#${id})" d="${IG}"/></svg>`;
        },
        tiktok: () =>
            `<svg viewBox="-1 -1 26 26" aria-label="TikTok" role="img"><path fill="#25F4EE" transform="translate(-0.7 -0.6)" d="${TT}"/><path fill="#FE2C55" transform="translate(0.7 0.6)" d="${TT}"/><path fill="#fff" d="${TT}"/></svg>`,
        facebook: () =>
            `<svg viewBox="0 0 24 24" aria-label="Facebook" role="img"><circle cx="12" cy="12" r="11" fill="#fff"/><path fill="#0866FF" d="${FB}"/></svg>`
    };

    const FLAGS = {
        dz: () => {
            const id = 'dzm' + (++uid);
            return `<svg viewBox="0 0 30 20" aria-label="Algérie" role="img"><rect width="15" height="20" fill="#006233"/><rect x="15" width="15" height="20" fill="#fff"/><mask id="${id}"><rect width="30" height="20" fill="#fff"/><circle cx="16.3" cy="10" r="4.1" fill="#000"/></mask><circle cx="15" cy="10" r="5" fill="#D21034" mask="url(#${id})"/><polygon fill="#D21034" points="15.3,10 16.71,9.5 16.75,8 17.66,9.19 19.1,8.77 18.25,10 19.1,11.23 17.66,10.81 16.75,12 16.71,10.5"/></svg>`;
        },
        fr: () =>
            `<svg viewBox="0 0 30 20" aria-label="France" role="img"><rect width="10" height="20" fill="#002395"/><rect x="10" width="10" height="20" fill="#fff"/><rect x="20" width="10" height="20" fill="#ED2939"/></svg>`,
        us: () => {
            const h = 20 / 13;
            let stripes = '';
            for (let i = 0; i < 13; i += 2) stripes += `<rect y="${(i * h).toFixed(3)}" width="30" height="${h.toFixed(3)}" fill="#B22234"/>`;
            let stars = '';
            for (let r = 0; r < 5; r++) {
                for (let c = 0; c < 6; c++) {
                    const x = 1.1 + c * 2 + (r % 2 ? 1 : 0);
                    if (r % 2 && c === 5) continue;
                    stars += `<circle cx="${x.toFixed(2)}" cy="${(1.15 + r * 2.1).toFixed(2)}" r="0.42" fill="#fff"/>`;
                }
            }
            return `<svg viewBox="0 0 30 20" aria-label="United States" role="img"><rect width="30" height="20" fill="#fff"/>${stripes}<rect width="12.5" height="${(7 * h).toFixed(3)}" fill="#3C3B6E"/>${stars}</svg>`;
        }
    };

    function icon(name) {
        return ICONS[name] ? stroke(ICONS[name]) : '';
    }

    function hydrate(root = document) {
        root.querySelectorAll('[data-icon]').forEach((el) => {
            const n = el.getAttribute('data-icon');
            if (el.dataset.rendered === n) return;
            el.innerHTML = icon(n);
            el.dataset.rendered = n;
        });
        root.querySelectorAll('[data-logo]').forEach((el) => {
            const n = el.getAttribute('data-logo');
            if (el.dataset.rendered === n || !LOGOS[n]) return;
            el.innerHTML = LOGOS[n]();
            el.dataset.rendered = n;
        });
        root.querySelectorAll('[data-flag]').forEach((el) => {
            const n = el.getAttribute('data-flag');
            if (el.dataset.rendered === n || !FLAGS[n]) return;
            el.innerHTML = FLAGS[n]();
            el.dataset.rendered = n;
        });
    }

    window.Icons = {
        icon,
        logo: (n) => (LOGOS[n] ? LOGOS[n]() : icon('link')),
        flag: (n) => (FLAGS[n] ? FLAGS[n]() : ''),
        hydrate
    };
})();
