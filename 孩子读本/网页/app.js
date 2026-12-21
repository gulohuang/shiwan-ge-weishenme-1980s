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
