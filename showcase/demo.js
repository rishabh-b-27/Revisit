const $ = id => document.getElementById(id)
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const money = n => '$' + Number(n.toFixed(2)) + 'M',
  pct = n => n.toFixed(2) + '%',
  rateText = pct
let selected = 0,
  view = 0

function graph() {
  const y = n => 164 - (n - 17) * 37
  const points = cases.map((c, i) => [56 + i * 172, y(c.now)])
  const coords = points.map(p => p.join(',')).join(' ')
  return `<svg viewBox="0 0 456 214" role="img" aria-label="Equity IRR rises from ${pct(cases[0].now)} to ${pct(cases[2].now)} as financing costs fall">
 <defs><linearGradient id="shade" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#8dedbc" stop-opacity=".28"/><stop offset="1" stop-color="#8dedbc" stop-opacity=".02"/></linearGradient></defs>
 <g font-size="14" fill="#c6e2d7"><text x="10" y="16">Equity IRR</text><text x="10" y="45" fill="#ffda99">20% hurdle</text></g>
 <path d="M10 ${y(20)}H446" stroke="#e2bd7f" stroke-dasharray="5 5"/>
 <path d="M10 168H446" stroke="#ffffff33"/>
 <polygon points="56,168 ${coords} 400,168" fill="url(#shade)"/>
 <polyline points="${coords}" fill="none" stroke="#86e0af" stroke-width="3"/>
 ${points.map(([x,v],i)=>`<g text-anchor="middle"><circle cx="${x}" cy="${v}" r="${selected===i?11:5}" fill="${selected===i?'#e3fff0':'#114235'}" stroke="#85e5b6" stroke-width="3"/><text x="${x}" y="${v-20}" font-size="18" font-weight="600" fill="white">${pct(cases[i].now)}</text><text x="${x}" y="192" font-size="14" fill="#def7eb">${pct(cases[i].rate)} debt</text></g>`).join('')}</svg>`
}

function overview(d) {
  const delta = d.ceiling - d.ev
  return valuation(d) + `<div class="why"><div><h3>Where the bid clears</h3><p>With fixed debt and a ${d.tx}% transaction fee, the 20% equity hurdle supports <b>${money(d.ceiling)}</b> of enterprise value. That’s ${money(Math.abs(delta))} ${delta<0?'below':'above'} the seller’s ask.</p></div>
 <div><h3>What to check next</h3><p>${selected===2?'Confirm a binding quote and test whether the 10× exit is defensible. A small change in price or earnings could erase the margin.':'Ask the lender for a senior quote at or below 7.49% or renegotiate the purchase price. Keep the $40M junior loan fixed.'}</p></div></div>` + credit(d)
}

function note(d) {
  return `<blockquote>“${esc(d.note)}”</blockquote><div class="why"><div><h3>Model output · recorded run</h3><p>Blocker · ${esc(reading.blocker)}<br>Price gap · ${esc(reading.price_gap)}<br>Reopening · ${esc(reading.reopen||'Not captured')}</p><p>Apple Foundation Models plus rules. The model selected the correct sentence but misclassified the blocker.</p></div><div><h3>Analyst review</h3><p>The return hurdle is binding. The recorded gap is consistent with the stress case. The model’s precise rate limit is ${(d.limit_bp/100).toFixed(4)}%, just below the rounded quote in the note.</p><p>On 30 fictional notes, the hybrid pipeline identified 27 blockers correctly and matched all four fields on 21.</p></div></div>`
}

function paint() {
  const d = cases[selected]
  $('status').innerHTML = `<b class="${d.status}">${d.status}</b> ${Math.abs(d.gap*100).toFixed(1)} bp ${d.gap<0?'below':'above'} hurdle`
  $('decision').textContent = ['The current bid falls short.', 'The gap is narrowing.', 'Time to call Summit Ridge.'][selected]
  $('explain').textContent = ['Try a lower senior rate. Keep the $480M ask and $59M of EBITDA fixed to isolate the cost of debt.', 'At 11.17%, the deal still misses its return target. Test the SOFR-linked case to see whether it clears.', 'The return clears 20% by a narrow margin. Recheck pricing and coverage before reopening talks.'][selected]
  $('plot').innerHTML = graph()
  document.querySelectorAll('.buttons button').forEach((b, i) => b.setAttribute('aria-pressed', i === selected))
  document.querySelectorAll('.tabs button').forEach((b, i) => b.setAttribute('aria-pressed', i === view))
  $('content').innerHTML = [overview, modelView, grids, note][view](d)
  $('excel').href = 'Meridian-' + selected + '.xlsx'
}
document.querySelectorAll('.buttons button').forEach((b, i) => b.onclick = () => {
  selected = i;
  paint()
})
document.querySelectorAll('.tabs button').forEach((b, i) => b.onclick = () => {
  view = i;
  paint()
})
paint()
