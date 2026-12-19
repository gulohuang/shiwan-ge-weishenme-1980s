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
}
