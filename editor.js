async function review(note, button, box) {
  if (!note.trim()) {
    toast('Add a note first');
    return
  }
  button.disabled = true;
  box.textContent = 'Reviewing the note…'
  try {
    const a = await api('review', {
      note
    });
    box.innerHTML = finding(a);
    return a
  } catch (err) {
    box.textContent = err.message
  } finally {
    button.disabled = false
  }
}
const fields = {
  name: 'Deal name',
  buyer: 'Buyer',
  sector: 'Sector',
  date: 'Shelved on',
  ev: 'Entry EV ($M)',
  debt: 'Total entry debt ($M)',
  oldE: 'Original EBITDA ($M)',
  e: 'Updated EBITDA ($M)',
  oldR: 'Original rate (%)',
  r: 'Senior rate / fallback (%)',
  growth: 'EBITDA growth (%)',
  conversion: 'Cash conversion (%)',
  x: 'Exit multiple (×)',
  h: 'IRR hurdle (%)',
  fee: 'Fee (%)',
  asof: 'Updated on',
  sub: 'Sub debt within total ($M)',
  subRate: 'Fixed sub rate (%)',
  amort: 'Annual senior amort. (%)',
  sweep: 'Excess cash sweep (%)',
  tx: 'Transaction costs (% EV)',
  maxLev: 'Max gross leverage (×)',
  minCover: 'Min interest cover (×)',
  spread: 'SOFR spread (bp, −1 manual)'
}

function editor(d) {
  let ai = d?.ai
  modal(d ? 'Edit deal' : 'Add stalled deal', `<form id="editor"><p>USD millions · 5-year hold · ${demo?'Demo workspace':'My workspace'}</p><label>Original deal note<textarea required maxlength="4500" name="note" placeholder="Paste the deal team’s notes on why talks stopped…">${esc(d?.note)}</textarea></label>
 <div class="line"><input aria-label="Load text note" type="file" id="upload" accept=".txt,.md"><button type="button" data-act="analyze">${icon('spark')} Analyze note</button></div><div id="analysis">${finding(ai)}</div>
 <label>What stopped the deal?<select name="block" required><option value="">Confirm the blocker</option>${['Return hurdle','Other unresolved issue'].map(k=>`<option ${d?.block===k?'selected':''}>${k}</option>`).join('')}</select></label>
 <div class="fields">${Object.entries(fields).map(([k,v],i)=>`<label>${v}<input name="${k}" required ${i<3?'maxlength="70" pattern=".*\\S.*"':k==='date'||k==='asof'?'type="date"':'type="number" step="any" min="'+(k==='spread'?-1:k==='growth'?-99:['ev','oldE','e','x'].includes(k)?.001:0)+'" max="'+(k==='spread'?10000:['ev','debt','sub','oldE','e'].includes(k)?1e7:100)+'"'} value="${esc(d?.[k]??({growth:5,conversion:65,h:20,fee:1,sub:0,subRate:11,amort:2,sweep:75,tx:2,maxLev:5,minCover:2,spread:-1,asof:new Date().toLocaleDateString('sv-SE')})[k])}"></label>`).join('')}</div>
 <p>Use −1 for manual rates. Any nonnegative spread uses overnight SOFR plus that spread. The quote is used if SOFR is unavailable.</p><label>Source of updated assumptions<input required name="source" maxlength="300" value="${esc(d?.source)}" placeholder="e.g. Management update and lender quote"></label>
 <div class="foot">${d?'<button type="button" data-act="delete">Delete deal</button>':'<span></span>'}<button class="primary">Save and screen</button></div></form>`)
  const f = $('editor'),
    note = f.elements.note
  if (d) f.dataset.editing = String(d.id)
  f.acceptNote = saved => {
    ai = saved.ai
    $('analysis').innerHTML = finding(ai)
  }
  f.unresolved = new Set()
  note.oninput = () => {
    ai = null;
    $('analysis').innerHTML = ''
  }
  $('upload').onchange = async e => {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 18000) return toast('File too large. Use a short text excerpt.');
    const s = await file.text();
    if (!note.isConnected) return;
    if (s.length > 4500) return toast('Use a note of up to 4,500 characters');
    note.value = s;
    note.oninput()
  }
  f.querySelector('[data-act=analyze]').onclick = async e => {
    const n = note.value,
      a = await review(n, e.currentTarget, $('analysis'));
    if (!note.isConnected) return;
    if (n !== note.value) $('analysis').innerHTML = '';
    else if (a) ai = a;
    else if (ai) $('analysis').insertAdjacentHTML('beforeend', finding(ai))
  }
  f.onsubmit = e => {
    e.preventDefault()
    if (f.unresolved.size || f.comparing) return toast('Resolve the saved changes first.')
    let row = {
      ...d,
      ...Object.fromEntries(new FormData(f)),
      ai,
      id: d?.id || Date.now()
    }
    const latest = db.rows.find(x => x.id === row.id)
    if (latest) {
      row.saved = latest.saved
      if (latest.note === row.note && (d?.ai === ai || !ai)) row.ai = latest.ai
    }
    for (const field of f.querySelectorAll('[type=number]')) row[field.name] = +field.value
    if (!row.note.trim() || !row.source.trim()) return toast('Enter both the original note and the updated source.')
    if (db.rows.length >= 500 && !d) return toast('This workspace is full.')
    if (row.sub > row.debt) return toast('Sub debt cannot exceed total entry debt.')
    if (!Number.isInteger(row.spread)) return toast('Enter whole basis points or −1 for manual pricing.')
    if (row.ev - row.debt < .000001) return toast('Entry debt must be less than enterprise value')
    if (row.asof < row.date) return toast('Update date must follow the archived date')
    persist([row, ...db.rows.filter(x => x.id !== row.id)], db.bps, () => focusDeal(row.id))
  }
}
