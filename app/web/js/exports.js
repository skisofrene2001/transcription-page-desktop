/**
 * exports.js
 * Documents prêts à garder : Word (.docx), PDF (par l'impression du navigateur) et cartes Anki (.txt).
 * Tout est fabriqué dans le navigateur, sans bibliothèque ni envoi au serveur.
 */
(function () {
    'use strict';

    const RTL = /[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFC]/;
    const isRtl = (s) => { const m = String(s).match(/\p{L}/u); return !!m && RTL.test(m[0]); };
    const xml = (s) => String(s)
        .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/g, '')
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

    // Markdown simple (celui des outils IA) -> [{ t: 'h1'|'h2'|'h3'|'p'|'li'|'ol'|'quote'|'meta', text, n, sub }]
    function fromMarkdown(md) {
        const out = [];
        String(md).replace(/\r/g, '').split('\n').forEach((raw) => {
            const line = raw.trimEnd();
            let m;
            if (!line.trim() || /^\s*(-{3,}|\*{3,})\s*$/.test(line)) return;
            if ((m = line.match(/^\s*(#{1,4})\s+(.*)$/))) out.push({ t: m[1].length < 3 ? 'h2' : 'h3', text: m[2].replace(/#+\s*$/, '') });
            else if ((m = line.match(/^(\s*)[-*•]\s+(.*)$/))) out.push({ t: 'li', text: m[2], sub: m[1].length >= 2 });
            else if ((m = line.match(/^\s*(\d+)[.)]\s+(.*)$/))) out.push({ t: 'ol', n: m[1], text: m[2] });
            else if ((m = line.match(/^>\s?(.*)$/))) out.push({ t: 'quote', text: m[1] });
            else out.push({ t: 'p', text: line.trim() });
        });
        return out;
    }

    // **gras** -> [[texte, gras]] ; le reste du balisage est retiré
    function runs(text) {
        return String(text).split(/(\*\*.+?\*\*)/).filter(Boolean).map((part) => {
            const bold = /^\*\*.+\*\*$/.test(part);
            return [(bold ? part.slice(2, -2) : part).replace(/(^|[^*])\*([^*\s][^*]*?)\*(?!\*)/g, '$1$2').replace(/`([^`]+)`/g, '$1'), bold];
        });
    }

    // ------------------------------------------------------------------ archive zip (sans compression)
    const crc32 = (() => {
        const table = new Uint32Array(256);
        for (let n = 0; n < 256; n++) {
            let c = n;
            for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
            table[n] = c >>> 0;
        }
        return (bytes) => {
            let c = 0xFFFFFFFF;
            for (let i = 0; i < bytes.length; i++) c = table[(c ^ bytes[i]) & 255] ^ (c >>> 8);
            return (c ^ 0xFFFFFFFF) >>> 0;
        };
    })();

    function zip(files) {
        const enc = new TextEncoder();
        const parts = [], central = [];
        let offset = 0;
        const header = (sig, fields) => {
            const v = new DataView(new ArrayBuffer(fields.reduce((a, f) => a + f[0], 4)));
            v.setUint32(0, sig, true);
            let p = 4;
            fields.forEach(([len, val]) => { if (len === 2) v.setUint16(p, val, true); else v.setUint32(p, val, true); p += len; });
            return new Uint8Array(v.buffer);
        };
        files.forEach(([name, content]) => {
            const n = enc.encode(name), data = enc.encode(content);
            // version, drapeaux (noms UTF-8), méthode, heure, date, crc, tailles, longueurs
            const common = [[2, 20], [2, 0x0800], [2, 0], [2, 0], [2, 33], [4, crc32(data)], [4, data.length], [4, data.length], [2, n.length], [2, 0]];
            parts.push(header(0x04034B50, common), n, data);
            central.push(header(0x02014B50, [[2, 20], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, offset]]), n);
            offset += 30 + n.length + data.length;
        });
        const size = central.reduce((a, c) => a + c.length, 0);
        return [...parts, ...central, header(0x06054B50, [[2, 0], [2, 0], [2, files.length], [2, files.length], [4, size], [4, offset], [2, 0]])];
    }

    // ------------------------------------------------------------------ Word
    const STYLE = { h1: 'Title', h2: 'Heading1', h3: 'Heading2', li: 'Liste', ol: 'Liste', quote: 'Citation', meta: 'Source' };

    function paragraph(b) {
        const rtl = isRtl(b.text);
        const lead = b.t === 'li' ? '•\t' : b.t === 'ol' ? `${b.n}.\t` : '';
        const run = (text, bold) => text.split('\t').map((piece, i) =>
            `<w:r><w:rPr>${bold ? '<w:b/><w:bCs/>' : ''}${rtl ? '<w:rtl/>' : ''}</w:rPr>${i ? '<w:tab/>' : ''}<w:t xml:space="preserve">${xml(piece)}</w:t></w:r>`).join('');
        const ppr = (STYLE[b.t] ? `<w:pStyle w:val="${STYLE[b.t]}"/>` : '') + (rtl ? '<w:bidi/>' : '')
            + (b.sub ? '<w:ind w:left="1080" w:hanging="360"/>' : '');
        return `<w:p>${ppr ? `<w:pPr>${ppr}</w:pPr>` : ''}${lead ? run(lead, false) : ''}${runs(b.text).map(([s, bold]) => run(s, bold)).join('')}</w:p>`;
    }

    function docx(blocks) {
        const W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"';
        const HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';
        const size = (n) => `<w:sz w:val="${n}"/><w:szCs w:val="${n}"/>`;
        const style = (id, name, ppr, rpr) => `<w:style w:type="paragraph" w:styleId="${id}"><w:name w:val="${name}"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>${ppr}</w:pPr><w:rPr>${rpr}</w:rPr></w:style>`;
        const styles = `${HEAD}<w:styles ${W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Arial"/>${size(23)}</w:rPr></w:rPrDefault>`
            + '<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="300" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            + '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
            + style('Title', 'Title', '<w:spacing w:after="80" w:line="260" w:lineRule="auto"/>', `<w:b/><w:bCs/>${size(38)}`)
            + style('Heading1', 'heading 1', '<w:keepNext/><w:spacing w:before="320" w:after="100"/><w:outlineLvl w:val="0"/>', `<w:b/><w:bCs/>${size(28)}`)
            + style('Heading2', 'heading 2', '<w:keepNext/><w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="1"/>', `<w:b/><w:bCs/>${size(25)}`)
            + style('Liste', 'Liste', '<w:tabs><w:tab w:val="left" w:pos="540"/></w:tabs><w:spacing w:after="80"/><w:ind w:left="540" w:hanging="360"/>', '')
            + style('Citation', 'Citation', '<w:ind w:left="540"/>', '<w:i/><w:iCs/>')
            + style('Source', 'Source', '<w:spacing w:after="60"/>', `<w:color w:val="60668E"/>${size(19)}`)
            + '</w:styles>';
        const body = `${HEAD}<w:document ${W}><w:body>${blocks.map(paragraph).join('')}`
            + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1247" w:right="1247" w:bottom="1247" w:left="1247" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>';
        const REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
        const PKG = 'http://schemas.openxmlformats.org/package/2006';
        const CT = 'application/vnd.openxmlformats-officedocument.wordprocessingml';
        return new Blob(zip([
            ['[Content_Types].xml', `${HEAD}<Types xmlns="${PKG}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="${CT}.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="${CT}.styles+xml"/></Types>`],
            ['_rels/.rels', `${HEAD}<Relationships xmlns="${PKG}/relationships"><Relationship Id="rId1" Type="${REL}/officeDocument" Target="word/document.xml"/></Relationships>`],
            ['word/_rels/document.xml.rels', `${HEAD}<Relationships xmlns="${PKG}/relationships"><Relationship Id="rId1" Type="${REL}/styles" Target="styles.xml"/></Relationships>`],
            ['word/styles.xml', styles],
            ['word/document.xml', body]
        ]), { type: `${CT}.document` });
    }

    // ------------------------------------------------------------------ PDF
    // Le navigateur sait déjà écrire toutes les langues (arabe compris) : on imprime une page propre, « Enregistrer en PDF ».
    function print(blocks, title) {
        let box = document.getElementById('print-doc');
        if (!box) {
            box = document.createElement('div');
            box.id = 'print-doc';
            document.body.appendChild(box);
        }
        const TAG = { h1: 'h1', h2: 'h2', h3: 'h3', quote: 'blockquote' };
        box.innerHTML = blocks.map((b) => {
            const tag = TAG[b.t] || 'p';
            const lead = b.t === 'li' ? '• ' : b.t === 'ol' ? `${xml(b.n)}. ` : '';
            const cls = b.t === 'li' || b.t === 'ol' ? ` class="pd-li${b.sub ? ' pd-sub' : ''}"` : b.t === 'meta' ? ' class="pd-meta"' : '';
            return `<${tag}${cls} dir="${isRtl(b.text) ? 'rtl' : 'ltr'}">${lead}${runs(b.text).map(([s, bold]) => (bold ? `<strong>${xml(s)}</strong>` : xml(s))).join('')}</${tag}>`;
        }).join('');
        const before = document.title;
        document.title = title;                     // nom proposé pour le fichier
        document.body.classList.add('printing');
        window.addEventListener('afterprint', () => {
            document.title = before;
            document.body.classList.remove('printing');
        }, { once: true });
        window.print();
    }

    // ------------------------------------------------------------------ Anki
    // Fichier texte à importer (ordinateur : Fichier > Importer ; AnkiDroid : menu > Importer)
    function anki(cards, deck) {
        const cell = (s) => `"${xml(String(s).trim()).replace(/&quot;/g, '""').replace(/\t/g, ' ').replace(/\r?\n/g, '<br>')}"`;
        const name = String(deck).replace(/::|[\t\r\n"]/g, ' ').trim().slice(0, 80);
        return ['#separator:tab', '#html:true', `#deck:${name}`, ...cards.map((c) => `${cell(c.front)}\t${cell(c.back)}`), ''].join('\n');
    }

    window.TPExport = { fromMarkdown, docx, print, anki };
})();
