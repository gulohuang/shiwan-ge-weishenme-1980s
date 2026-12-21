{
 const root = document.body;
 const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}}, set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
 const groups = {
  py: v => { root.classList.remove('py-first','py-all','py-none'); root.classList.add(v); },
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
 const pyForPrint = () => root.classList.contains('py-all') ? 'py-all' : 'py-first';  // 选了“不标”，打印时仍按“第一次标”
 let undo = null;
 const restore = () => { if (undo) { undo(); undo = null; } };
 window.addEventListener('afterprint', restore);

 function printHere(art) {
  restore();
  const was = ['py-first', 'py-all', 'py-none'].find(c => root.classList.contains(c));
  const py = pyForPrint();
  if (was !== py) root.classList.replace(was, py);
  root.classList.add('print-one');
  art.classList.add('print-me', 'pl');
  fitPage(art, PAGE_H);
  undo = () => {
   art.classList.remove('print-me', 'pl');
   art.style.removeProperty('--pz');
   root.classList.remove('print-one');
   if (was !== py) root.classList.replace(py, was);
  };
  window.print();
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
  const links = [...document.querySelectorAll('link[rel=stylesheet]')].filter(l => /^https:/.test(l.href) && !l.href.startsWith(location.origin)).map(l => `<link rel="stylesheet" href="${esc(l.href)}">`).join('');
  const fs = getComputedStyle(root).getPropertyValue('--fs').trim() || '22px';
  const html = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(vol + ' ' + no + ' ' + h.textContent.trim())}</title>${links}<style>${css}
.hint{font:15px/1.6 system-ui,sans-serif;color:#555;margin:0 0 12px}@media print{.hint{display:none}}body{padding:12px}@media print{body{padding:0}}</style></head>
<body class="${pyForPrint()}" style="--fs:${esc(fs)}"><p class="hint">如果没有自动弹出打印窗口，请按 Ctrl+P（苹果电脑按 ⌘P）。</p>${c.outerHTML}
<script>const fitPage=${fitPage.toString()};document.fonts.ready.then(()=>{fitPage(document.querySelector('article'),${PAGE_H});setTimeout(()=>print(),150)});<\/script></body></html>`;
  return { filename: `${vol}${no}.html`, data: html };
 }
 const say = (b, text) => { const t = b.dataset.label || (b.dataset.label = b.textContent); b.textContent = text; clearTimeout(b._t); b._t = setTimeout(() => { b.textContent = t; }, 5000); };
 async function saveFile(art, b) {
  const dl = await window.claude.use('downloads').catch(() => null);
  if (!dl) { say(b, '这里不能打印'); return; }
  try {
   await dl.save(printFile(art, await pageCss()));
   say(b, '已下载，打开文件就能打印');
  } catch (err) {
   say(b, err && err.code === 'declined' ? '没有下载' : err && err.code === 'rate_limited' ? '请稍等再试' : '这里不能打印');
  }
 }
 if (window.claude && window.claude.use) window.claude.use('downloads').catch(() => null);
 document.addEventListener('click', e => {
  const b = e.target.closest('[data-print]');
  if (!b) return;
  const art = b.closest('article');
  if (window.claude && window.claude.use) saveFile(art, b);
  else printHere(art);
 });
}
