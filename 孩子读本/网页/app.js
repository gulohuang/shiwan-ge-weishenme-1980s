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
 const PAGE_H = (297 - 24) * 96 / 25.4 * 0.97;
 let undo = null;
 const restore = () => { if (undo) { undo(); undo = null; } };
 document.addEventListener('click', e => {
  const b = e.target.closest('[data-print]');
  if (!b) return;
  restore();
  const art = b.closest('article');
  const hidPy = root.classList.contains('py-none');
  if (hidPy) root.classList.replace('py-none', 'py-first');  // 选了“不标”，打印时仍按“第一次标”
  root.classList.add('print-one');
  art.classList.add('print-me', 'pl');
  let z = 1;
  art.style.setProperty('--pz', z);
  while (art.getBoundingClientRect().height > PAGE_H && z > 0.55) {
   z = Math.round((z - 0.03) * 100) / 100;
   art.style.setProperty('--pz', z);
  }
  undo = () => {
   art.classList.remove('print-me', 'pl');
   art.style.removeProperty('--pz');
   root.classList.remove('print-one');
   if (hidPy) root.classList.replace('py-first', 'py-none');
  };
  window.print();
 });
 window.addEventListener('afterprint', restore);
}
