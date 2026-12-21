function showScenario() {
  modal('Rate scenario', `<p>Shift updated borrowing rates across this entire workspace. A 100 bp change equals one percentage point. Rates stop at zero.</p>
 <form id="rates"><label>Change in basis points<input id="shift" type="number" required min="-1000" max="1000" step="1" value="${db.bps}"></label>
 <div class="presets">${[-200,-100,0,100,200].map(n=>`<button type="button" data-bps="${n}">${n===0?'Reset':(n>0?'+':'')+n+' bp'}</button>`).join('')}</div>
 <div id="preview" aria-live="polite"></div><div class="foot"><small>Compared with ${db.bps} bp now</small><button class="primary" id="apply" disabled>Apply scenario</button></div></form>`)
  const f = $('rates'),
    input = $('shift'),
    box = $('preview'),
    apply = $('apply')
  let request = 0,
    delay
  const refresh = () => {
    const seq = ++request,
      bps = +input.value
    clearTimeout(delay);
    apply.disabled = true
    if (!input.validity.valid) {
      box.textContent = 'Use a whole number between −1000 and 1000.';
      return
    }
    box.textContent = 'Calculating…'
    delay = setTimeout(async () => {
      if (!f.isConnected) return
      try {
        const p = await api('preview', {
          mode: spaceName(),
          revision,
          bps
        })
        if (seq !== request || !f.isConnected) return
        box.innerHTML = `<div class="limits"><div><small>Ready to revisit</small><strong>${p.before} → ${p.after}</strong></div><div><small>Potential fees</small><strong>${money(p.fees)}</strong><span>${Math.abs(p.difference)<.005?'No change':(p.difference>0?'+':'−')+money(Math.abs(p.difference))}</span></div></div>
       <h3>${p.moves.length?'Status changes ('+p.moves.length+')':'No status changes'}</h3>` +
          p.moves.map(m => `<div class="pair"><span><b>${esc(m.name)}</b><small>${esc(m.buyer)} · ${pct(m.previous)} → ${pct(m.current)}</small></span><div>${badge(m.original)} → ${badge(m.updated)}</div></div>`).join('')
        apply.disabled = bps === db.bps
      } catch (err) {
        if (seq === request) box.textContent = err.message
      }
    }, 140)
  }
  input.oninput = refresh
  f.querySelectorAll('[data-bps]').forEach(b => b.onclick = () => {
    input.value = b.dataset.bps;
    refresh()
  })
  f.onsubmit = e => {
    e.preventDefault();
    if (!apply.disabled) persist(db.rows, +input.value)
  }
  refresh()
}

function downloadTemplate() {
  const data = 'Deal,Buyer,Sector,Shelved,Updated,EV_USDm,Debt_USDm,Old_EBITDA_USDm,EBITDA_USDm,Old_Rate_pct,Rate_pct,Growth_pct,Cash_conversion_pct,Exit_multiple,Hurdle_pct,Fee_pct,Blocker,Original_note,Source\r\nProject Olive,Harbor Equity,Industrials,2023-11-15,2026-05-12,480,210,48,61,10,7,5,65,10,20,1.25,Return hurdle,Returns missed the investment threshold,Fictional management update\r\n'
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([data], {
    type: 'text/csv;charset=utf-8'
  }))
  a.download = 'Revisit-template.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000)
}

function showImport() {
  modal('Import deal archive', `<p>Append deals to <b>${demo?'Demo workspace':'My workspace'}</b>. Replace the fictional row in the template with your data.</p>
 <button data-act="template">${icon('file')} Download CSV template</button>
 <p>Use USD millions, YYYY-MM-DD dates and plain percentages (7 for 7%). Blocker must be “Return hurdle” or “Other unresolved issue”.</p>
 <form id="csvForm"><label>CSV file · UTF-8 · 1 MB maximum<input id="csv" required type="file" accept=".csv,text/csv"></label>
 <div id="staged" aria-live="polite"></div>
 <div class="foot"><small>Nothing is saved until you confirm.</small><button id="accept" class="primary" disabled>Import deals</button></div></form>`)
  const f = $('csvForm'),
    input = $('csv'),
    box = $('staged'),
    accept = $('accept')
  let staged
  input.onchange = async () => {
    const file = input.files[0];
    accept.disabled = true;
    staged = null;
    box.textContent = ''
    if (!file) return
    try {
      if (file.size > 1e6) throw Error('File exceeds 1 MB.')
      box.textContent = 'Checking rows…'
      const text = new TextDecoder('utf-8', {
        fatal: true
      }).decode(await file.arrayBuffer())
      if (input.files[0] !== file || !f.isConnected) return
      const res = await api('import', {
        text,
        mode: spaceName(),
        revision
      })
      if (input.files[0] !== file || !f.isConnected) return
      staged = res.rows
      box.innerHTML = `<p><b>${staged.length} deals · ${res.ready} ready to revisit · ${money(res.fees)} potential fees</b></p>` +
        staged.slice(0, 5).map(d => `<div class="pair"><span>${esc(d.name)} · ${esc(d.buyer)}</span><b>${money(d.ev)}</b></div>`).join('') +
        (staged.length > 5 ? '<small>Plus ' + (staged.length - 5) + ' more</small>' : '')
      accept.disabled = false
    } catch (err) {
      if (input.files[0] === file) box.textContent = err.message
    }
  }
  f.onsubmit = e => {
    e.preventDefault();
    if (staged) persist([...staged, ...db.rows], db.bps, () => focusDeal(staged[0].id))
  }
}
