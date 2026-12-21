// Shared by the authenticated workspace and the public, snapshot-only demo.
function multiple(n) {
  return n == null ? '—' : n.toFixed(2) + '×'
}

function valuation(d) {
  const m = d.m
  return `<div class="metricstrip">${[
  ['Entry EV / EBITDA',multiple(m.entry_multiple),money(d.ev)+' entry EV'],
  ['Exit EV / EBITDA',multiple(d.x),money(m.exit_ev)+' exit EV'],
  ['Equity MOIC',multiple(m.multiple),money(m.exit_equity)+' proceeds'],
  ['Sponsor IRR',pct(d.now),d.h+'% hurdle']
 ].map(([label,n,v])=>`<div><small>${label}</small><strong>${n}</strong><small>${v}</small></div>`).join('')}</div>`
}

function credit(d) {
  const m = d.m
  return `<div class="credit ${m.issues.length?'breach':''}"><b>${m.issues.length?'Financing fails':'Credit checks pass'}</b><p>Entry leverage ${multiple(m.entry_leverage)} / ${d.maxLev}× max · Minimum coverage ${multiple(m.min_coverage)} / ${d.minCover}× floor</p>${m.issues.length?'<p>'+m.issues.map(esc).join('<br>')+'</p>':''}</div>`
}

function fundingTable(d) {
  const sources = [
    ['Senior loan', d.debt - d.sub],
    ['Subordinated debt', d.sub],
    ['Sponsor equity', d.m.entry_equity]
  ]
  const uses = [
    ['Purchase EV', d.ev],
    ['Transaction costs', d.m.fees]
  ]
  return `<h3>Sources and uses</h3><div class="sources">${[['Sources',sources],['Uses',uses]].map(([label,rows])=>`<div>${rows.map(([k,v])=>`<div class="pair"><span>${k}</span><b>${money(v)}</b></div>`).join('')}<div class="pair"><b>Total ${label.toLowerCase()}</b><b>${money(rows.reduce((sum,row)=>sum+row[1],0))}</b></div></div>`).join('')}</div>`
}

function schedule(d) {
  const rows = [
    ['EBITDA', 'ebitda'],
    ['Senior opening', 'opening'],
    ['Senior interest', 'senior_interest'],
    ['Sub interest', 'sub_interest'],
    ['Post-interest cash flow', 'flow'],
    ['Required amortisation', 'required'],
    ['Senior sweep', 'sweep'],
    ['Senior closing', 'senior'],
    ['Sub closing', 'sub'],
    ['Cash balance', 'cash'],
    ['Total debt', 'debt'],
    ['Gross leverage', 'leverage'],
    ['Interest cover', 'coverage']
  ]
  return `<h3>Debt schedule · USD millions</h3><p>Senior rate ${rateText(d.rate)} · Sub rate ${rateText(d.subRate)} · Amortisation ${d.amort}% · Cash sweep ${d.sweep}%</p><div class="table"><table><thead><tr><th>Fiscal year</th>${[1,2,3,4,5].map(i=>'<th>Y'+i+'</th>').join('')}</tr></thead><tbody>${rows.map(([label,k])=>`<tr><th scope="row">${label}</th>${d.m.schedule.map(y=>`<td>${['leverage','coverage'].includes(k)?multiple(y[k]):y[k].toFixed(2)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
}

function modelView(d) {
  return `${valuation(d)}${fundingTable(d)}${credit(d)}${schedule(d)}
 <p>Annual EBITDA growth ${pct(d.growth)} · Pre-interest cash conversion ${pct(d.conversion)}. Interest is charged on opening balances. Required repayments use original senior principal. The sweep applies to remaining annual flow. Sub debt is due at exit.</p>
 <p>Negative cash indicates missing funding. No debt is added. Exit equity is exit EV plus cash less closing debt, floored at zero. Five-year IRR assumes no distributions before exit. Transaction costs equal ${d.tx}% of entry EV.</p>`
}

function grids(d) {
  function table(data, label, corner, rowLabel, colLabel) {
    return `<h3>${label}</h3><div class="table"><table class="heat"><thead><tr><th>${corner}</th>${data.cols.map(v=>'<th>'+colLabel(v)+'</th>').join('')}</tr></thead>
  <tbody>${data.values.map((row,i)=>`<tr><th scope="row">${rowLabel(data.rows[i])}</th>${row.map((n,j)=>`<td class="${i===2&&j===2?'base ':''}${n===null?'fail':n+1e-9>=d.h?'pass':'miss'}">${n===null?'—':pct(n)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
  }
  return `<p class="legend">Five-year equity IRR · <b>Boxed</b> = current case · Green meets ${d.h}% · Amber misses · — invalid price or financing</p>${table(d.tables.multiples,'Entry multiple by exit multiple','In / out',multiple,multiple)}${table(d.tables.funding,'Senior rate by entry EBITDA','Rate / $M',rateText,n=>n.toFixed(1))}<p>The first grid changes EV while holding debt and EBITDA fixed. The second holds EV and debt fixed. Other assumptions are unchanged.</p>`
}
