{
 const root = document.body;
 const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}}, set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
 const groups = {
  py: v => { root.classList.remove('py-first','py-all','py-every','py-none'); root.classList.add(v); },
  fs: v => root.style.setProperty('--fs', v)
 };
 for (const [id, apply] of Object.entries(groups)) {
  const box = document.getElementById(id);
  if (!box) continue;
  const pick = v => {
   const btn = box.querySelector(`[data-v="${v}"]`);
   if (!btn) return;
   box.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
   apply(v);
   store.set('swhy-kids-' + id, v);
  };
  box.addEventListener('click', e => { const b = e.target.closest('button'); if (b) pick(b.dataset.v); });
  const saved = store.get('swhy-kids-' + id);
  if (saved) pick(saved);
 }

 // 打印本篇：只印这一篇的题目、正文、想一想和生词（带拼音），不印参考答案和改动说明；
 // 排成 A4 纸一页：先按 A4 版心（210×297 毫米减去 12 毫米页边）排好，太长就把字一点点缩小。
 const PAGE_H = Math.round((297 - 24) * 96 / 25.4 * 0.97);
 function fitPage(art, h) {
  let z = 1;
  art.style.setProperty('--pz', z);
  while (art.getBoundingClientRect().height > h && z > 0.55) {
   z = Math.round((z - 0.03) * 100) / 100;
   art.style.setProperty('--pz', z);
  }
  return z;
 }
 const pyForPrint = () => ['py-all', 'py-every'].find(c => root.classList.contains(c)) || 'py-first';  // 选了“不标”，打印时仍按“第一次标”

 // 打印时不动整页：整页有几万个注音，让浏览器打印整页，每次都要把整页重新排版，
 // 打印窗口关掉以后要等很久才能打下一篇。现在把这一篇放进一个看不见的小 iframe，只打印它。
 // 每次都换一个新的 iframe，Chrome 对同一个页面“连续打印”的限制也不会起作用。
 let frame = null, cssCache = '';
 async function printHere(art, b) {
  if (b.dataset.busy) return;
  b.dataset.busy = '1';
  const t = b.dataset.label || (b.dataset.label = b.textContent);
  b.textContent = '正在准备…';
  try {
   if (frame) frame.remove();
   const css = cssCache || (cssCache = await pageCss());
   const c = art.cloneNode(true);
   c.querySelectorAll('.src,details,.prt').forEach(x => x.remove());
   c.removeAttribute('id');
   c.classList.add('pl');
   const h = art.querySelector('h2').cloneNode(true);
   h.querySelectorAll('rt').forEach(x => x.remove());
   const no = art.querySelector('.no').textContent.replace(/\s/g, '');
   const vol = (art.querySelector('.subj') || {}).textContent || '';
   const fonts = [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href).filter(u => /^https:/.test(u) && !u.startsWith(location.origin) && !/fonts\.googleapis/.test(u));
   const fs = getComputedStyle(root).getPropertyValue('--fs').trim() || '22px';
   const f = frame = document.createElement('iframe');
   f.setAttribute('aria-hidden', 'true');
   f.tabIndex = -1;
   f.style.cssText = 'position:fixed;left:-10000px;top:0;width:210mm;height:297mm;border:0;pointer-events:none';
   document.body.append(f);
   const d = f.contentDocument;
   d.open();
   d.write(`<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>${esc(vol + ' ' + no + ' ' + h.textContent.trim())}</title>${fonts.map(u => `<link rel="stylesheet" href="${esc(u)}">`).join('')}<style>${css}
html,body{background:#fff;margin:0;padding:0}body.nofont{--kai:"Kaiti SC","STKaiti",KaiTi,"楷体",serif}</style></head><body class="${pyForPrint()}" style="--fs:${esc(fs)}">${c.outerHTML}</body></html>`);
   d.close();
   // 楷体字体主页面已经下载过，从缓存里取很快；3 秒还没好就用电脑自带的楷体。
   const a = d.querySelector('article');
   const ready = Promise.all([...d.querySelectorAll('link')].map(l => l.sheet ? 0 : new Promise(r => { l.onload = l.onerror = r; })))
    .then(() => d.fonts.load('1em "LXGW WenKai Screen"', a.textContent).catch(() => {}))
    .then(() => d.fonts.ready).then(() => true);
   const ok = await Promise.race([ready, new Promise(r => setTimeout(() => r(false), 3000))]);
   if (!ok) d.body.classList.add('nofont');
   fitPage(a, PAGE_H);
   b.textContent = t;
   f.contentWindow.focus();
   f.contentWindow.print();
  } finally {
   b.textContent = t;
   delete b.dataset.busy;
  }
 }

 // 在 Claude 的网页预览里不能直接打印：改成下载这一篇的打印文件，打开文件就会弹出打印窗口。
 const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
 async function pageCss() {
  const own = [...document.styleSheets].filter(s => !s.href || s.href.startsWith(location.origin));
  let css = own.map(s => { try { return [...s.cssRules].map(r => r.cssText).join('\n'); } catch (e) { return ''; } }).join('\n');
  if (!/\.pl\b/.test(css)) css = await fetch('style.css').then(r => r.ok ? r.text() : '').catch(() => '');
  return css;
 }
 function printFile(art, css) {
  const c = art.cloneNode(true);
  c.querySelectorAll('.src,details,.prt').forEach(x => x.remove());
  c.classList.remove('print-me');
  c.classList.add('pl');
  c.style.removeProperty('--pz');
  const h = art.querySelector('h2').cloneNode(true);
  h.querySelectorAll('rt').forEach(x => x.remove());
  const no = art.querySelector('.no').textContent.replace(/\s/g, '');
  const vol = (art.querySelector('.subj') || {}).textContent || '';
  // 只带正文用的楷体字体；不再用会卡住页面的 <link>，改由脚本去下载，下载太慢就用电脑自带的楷体。
  const fonts = [...document.querySelectorAll('link[rel=stylesheet]')].map(l => l.href).filter(h => /^https:/.test(h) && !h.startsWith(location.origin) && !/fonts\.googleapis/.test(h));
  const fs = getComputedStyle(root).getPropertyValue('--fs').trim() || '22px';
  const html = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(vol + ' ' + no + ' ' + h.textContent.trim())}</title><style>${css}
.hint{font:15px/1.6 system-ui,sans-serif;color:#555;margin:0 0 14px;display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}.hint button{font:inherit;font-size:16px;min-height:44px;padding:0 22px;border:0;border-radius:999px;background:#13264a;color:#fff;cursor:pointer}
body.nofont{--kai:"Kaiti SC","STKaiti",KaiTi,"楷体",serif}@media print{.hint{display:none}}body{padding:12px}@media print{body{padding:0}}</style></head>
<body class="${pyForPrint()}" style="--fs:${esc(fs)}"><p class="hint"><button type="button" id="go" disabled>正在准备…</button><span id="msg">正在下载字体，准备好后会自动弹出打印窗口。</span></p>${c.outerHTML}
<script>{
const fitPage=${fitPage.toString()};
const art=document.querySelector('article'),go=document.getElementById('go'),msg=document.getElementById('msg');
const fonts=${JSON.stringify(fonts).replace(/</g, '\\u003c')};
const links=fonts.map(h=>{const l=document.createElement('link');l.rel='stylesheet';l.href=h;document.head.append(l);return l});
const loaded=Promise.all(links.map(l=>new Promise(r=>{l.onload=r;l.onerror=r})));
const fontsDone=loaded.then(async()=>{fitPage(art,${PAGE_H});await document.fonts.load('1em "LXGW WenKai Screen"',art.textContent).catch(()=>{});await document.fonts.ready;return true});
const slow=new Promise(r=>setTimeout(()=>r(false),8000));
let done=false;
const doPrint=()=>{fitPage(art,${PAGE_H});requestAnimationFrame(()=>requestAnimationFrame(()=>print()))};
go.addEventListener('click',doPrint);
Promise.race([fontsDone,slow]).then(ok=>{
 if(done)return;done=true;
 if(!ok){links.forEach(l=>l.remove());document.body.classList.add('nofont');}
 go.disabled=false;go.textContent='打印';
 msg.textContent='如果打印窗口没有弹出，或者一直显示“正在加载预览”，请关掉它，再点“打印”，或者按 Ctrl+P（苹果电脑按 ⌘P）。';
 doPrint();
});
}<\/script></body></html>`;
  return { filename: `${vol}${no}.html`, data: html };
 }
 const say = (b, text, keep) => { const t = b.dataset.label || (b.dataset.label = b.textContent); b.textContent = text; clearTimeout(b._t); if (!keep) b._t = setTimeout(() => { b.textContent = t; }, 6000); };

 // 生成一页 A4 的 PDF：把这一篇按打印版式排好，用 html2canvas 画成图，再写进 PDF。
 // 下载以后用 Chrome 自带的 PDF 查看器打印，不经过网页的打印预览。
 const H2C = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js';
 let h2cLoading = null;
 const loadH2C = () => h2cLoading || (h2cLoading = new Promise((ok, bad) => {
  if (window.html2canvas) return ok(window.html2canvas);
  const s = document.createElement('script');
  s.src = H2C;
  s.onload = () => window.html2canvas ? ok(window.html2canvas) : bad(new Error('html2canvas'));
  s.onerror = () => { h2cLoading = null; bad(new Error('html2canvas')); };
  document.head.append(s);
 }));
 async function snapshot(art) {
  const h2c = await loadH2C();
  const was = ['py-first', 'py-all', 'py-every', 'py-none'].find(c => root.classList.contains(c));
  const py = pyForPrint();
  const box = document.createElement('div');
  box.style.cssText = 'position:absolute;left:-12000px;top:0;background:#fff;color-scheme:light';
  const c = art.cloneNode(true);
  c.removeAttribute('id');
  c.querySelectorAll('.src,details,.prt').forEach(x => x.remove());
  c.classList.remove('print-me');
  c.classList.add('pl');
  c.style.removeProperty('--pz');
  box.append(c);
  if (was !== py) root.classList.replace(was, py);
  document.body.append(box);
  try {
   unruby(c);
   c.classList.add('snap');
   await document.fonts.ready;
   fitPage(c, PAGE_H);
   await document.fonts.ready;
   return await h2c(c, { scale: 3, backgroundColor: '#ffffff', logging: false });
  } finally {
   box.remove();
   if (was !== py) root.classList.replace(py, was);
  }
 }
 // html2canvas 画 <ruby> 时，字会偏到左边；生成 PDF 前把注音改成普通的上下两行（拼音在上，字在下）。
 function unruby(el) {
  el.querySelectorAll('ruby').forEach(r => {
   const out = document.createElement('span');
   out.className = r.className;
   let base = '';
   const flush = rt => {
    if (!base && !rt) return;
    const show = rt && getComputedStyle(rt).display !== 'none';
    const b = document.createElement('span');
    b.className = 'b';
    b.textContent = base;
    if (show) {
     const box = document.createElement('span');
     box.className = 'rb';
     const p = document.createElement('span');
     p.className = 'r';
     p.textContent = rt.textContent;
     box.append(p, b);
     out.append(box);
    } else out.append(b);
    base = '';
   };
   r.childNodes.forEach(n => {
    if (n.nodeName === 'RT') flush(n);
    else if (n.nodeName !== 'RP') base += n.textContent;
   });
   flush(null);
   r.replaceWith(out);
  });
 }
 function pdfTitle(s) {  // PDF 里的中文标题：UTF-16BE 十六进制
  let h = 'FEFF';
  for (const ch of s) { const u = ch.codePointAt(0); const units = u > 0xffff ? [0xd800 + ((u - 0x10000) >> 10), 0xdc00 + ((u - 0x10000) & 0x3ff)] : [u]; units.forEach(x => { h += x.toString(16).padStart(4, '0').toUpperCase(); }); }
  return '<' + h + '>';
 }
 function makePdf(jpg, w, h, title) {
  const A4W = 595.28, A4H = 841.89, M = 12 / 25.4 * 72;   // A4，页边 12 毫米
  const iw = A4W - 2 * M, ih = Math.min(h / w * iw, A4H - 2 * M);
  const draw = `q ${iw.toFixed(2)} 0 0 ${ih.toFixed(2)} ${M.toFixed(2)} ${(A4H - M - ih).toFixed(2)} cm /Im0 Do Q`;
  const enc = new TextEncoder();
  const parts = [], offs = [];
  let len = 0;
  const put = p => { const b = typeof p === 'string' ? enc.encode(p) : p; parts.push(b); len += b.length; };
  const obj = (n, body) => { offs[n] = len; put(`${n} 0 obj\n`); body(); put('\nendobj\n'); };
  put('%PDF-1.4\n');
  put(new Uint8Array([37, 226, 227, 207, 211, 10]));
  obj(1, () => put('<</Type/Catalog/Pages 2 0 R>>'));
  obj(2, () => put('<</Type/Pages/Kids[3 0 R]/Count 1>>'));
  obj(3, () => put(`<</Type/Page/Parent 2 0 R/MediaBox[0 0 ${A4W} ${A4H}]/Resources<</XObject<</Im0 4 0 R>>>>/Contents 5 0 R>>`));
  obj(4, () => { put(`<</Type/XObject/Subtype/Image/Width ${w}/Height ${h}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${jpg.length}>>\nstream\n`); put(jpg); put('\nendstream'); });
  obj(5, () => put(`<</Length ${draw.length}>>\nstream\n${draw}\nendstream`));
  obj(6, () => put(`<</Title ${pdfTitle(title)}/Creator(shiwan-ge-weishenme kids reader)>>`));
  const x = len;
  put(`xref\n0 7\n0000000000 65535 f \n${offs.slice(1).map(o => String(o).padStart(10, '0') + ' 00000 n \n').join('')}`);
  put(`trailer\n<</Size 7/Root 1 0 R/Info 6 0 R>>\nstartxref\n${x}\n%%EOF\n`);
  return new Blob(parts, { type: 'application/pdf' });
 }
 async function articlePdf(art) {
  const canvas = await snapshot(art);
  const blob = await new Promise(r => canvas.toBlob(r, 'image/jpeg', 0.92));
  const jpg = new Uint8Array(await blob.arrayBuffer());
  const no = art.querySelector('.no').textContent.replace(/\s/g, '');
  const vol = (art.querySelector('.subj') || {}).textContent || '';
  const h = art.querySelector('h2').cloneNode(true);
  h.querySelectorAll('rt').forEach(x => x.remove());
  const title = `${vol} ${no} ${h.textContent.trim()}`;
  return { filename: `${vol}${no}.pdf`, data: makePdf(jpg, canvas.width, canvas.height, title) };
 }

 async function saveFile(art, b) {
  if (b.dataset.busy) return;
  b.dataset.busy = '1';
  try {
   const dl = await window.claude.use('downloads').catch(() => null);
   if (!dl) { say(b, '这里不能打印'); return; }
   say(b, '正在生成 PDF…', true);
   let file, pdf = true;
   try { file = await articlePdf(art); }
   catch (e) { pdf = false; file = printFile(art, await pageCss()); }   // 生成 PDF 失败时，退回下载网页文件
   try {
    await dl.save(file);
    say(b, pdf ? '已下载 PDF，打开后打印' : '已下载，打开文件就能打印');
   } catch (err) {
    say(b, err && err.code === 'declined' ? '没有下载' : err && err.code === 'rate_limited' ? '请稍等再试' : '这里不能打印');
   }
  } finally { delete b.dataset.busy; }
 }
 if (window.claude && window.claude.use) window.claude.use('downloads').catch(() => null);
 document.addEventListener('click', e => {
  const b = e.target.closest('[data-print]');
  if (!b) return;
  const art = b.closest('article');
  if (window.claude && window.claude.use) saveFile(art, b);
  else printHere(art, b);
 });
}
