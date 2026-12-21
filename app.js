const $ = id => document.getElementById(id),
  esc = s => String(s ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;').replaceAll('>', '&gt;')
const paths = {
  radar: 'M20 6a10 10 0 1 1-6-4 M16 9a5 5 0 1 1-5-2 M12 12 21 3',
  star: 'M12 2l3 6.6 7 1-5 5 1.2 7L12 18l-6.2 3.6L7 14.6l-5-5 7-1Z',
  sliders: 'M3 7h5m4 0h9M3 17h10m4 0h4M8 4h4v6H8zM13 14h4v6h-4z',
  plus: 'M12 5v14M5 12h14',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  spark: 'M10 4Q10 13 2 13Q10 13 10 22Q10 13 18 13Q10 13 10 4M19 2v6m-3-3h6',
  close: 'M5 5l14 14M19 5 5 19',
  file: 'M5 2h9l5 5v15H5zM9 12h6m-6 4h6',
  up: 'M3 18 10 11l4 4 7-9M15 6h6v6',
  edit: 'M4 16 17 3l4 4L8 20l-5 1z'
}
const icon = (name, fill = false) => `<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" fill="${fill?'currentColor':'none'}"><path d="${paths[name]}"/></svg>`
let demo = true,
  db, sel, tab = 0,
  watch = false,
  filter = 'All',
  query = '',
  sort = 'Priority',
  pending
const pct = n => n.toFixed(1) + '%',
  money = n => '$' + Number(n.toFixed(2)).toLocaleString('en-US') + 'M',
  delta = n => (n > 0 ? '+' : '') + n.toFixed(1) + ' pp',
  date = s => new Date(s + 'T12:00').toLocaleDateString('en-US', {
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  })

function calc(d) {
  return {
    ...d,
    ...db.scores[d.id]
  }
}
const rank = ['Revisit', 'Monitor', 'Parked'],
  badge = s => `<span class="pill ${s}">${s}</span>`

function mark(d) {
  const shapes = ['M2 24 11 5h5L7 24Zm9 0 8-17 9 17h-6l-3-7-3 7Z', 'M2 15a13 13 0 0 1 26 0ZM3 17h24v3H3zm4 5h16v3H7z', 'M1 5h7l7 13L22 5h7L18 26h-6z', 'M11 2h8v9h9v8h-9v9h-8v-9H2v-8h9Z', 'M2 9 15 2l13 7-13 7zm0 5 13 7 13-7v6l-13 7-13-7Z']
  let i = (Number(d.id) - 1) % 5
  return `<span class="mark c${i}"><svg width="25" height="25" viewBox="0 0 30 30"><path fill="currentColor" d="${shapes[i]}"/></svg></span>`
}

function render() {
  displayMarket();
  if ($('archive') && (!$('archive').firstChild || $('archive').dataset.version !== spaceName()+':'+revision)) {
    archive.mount($('archive'),db.rows)
    $('archive').dataset.version=spaceName()+':'+revision
  }
  $('avatar').textContent = user.slice(0, 2).toUpperCase()

  $('nav').innerHTML = ['Deal radar', 'Watchlist'].map((x, i) => `<button class="${watch===!!i?'active':''}" data-act="nav" data-id="${i}">${icon(i?'star':'radar')}${x}</button>`).join('')
  $('mode').innerHTML = `<button data-act="mode">${demo?'Demo workspace':'My workspace'} ▾</button>`
  $('market').innerHTML = icon('sliders') + (db.bps ? db.bps + ' bp scenario' : 'Rate scenario')
  $('add').innerHTML = icon('plus') + 'Add deal'
  $('title').textContent = watch ? 'Watchlist' : 'Deal radar'
  $('subtitle').textContent = watch ? 'Deals you’ve starred for follow-up.' : 'Find stalled deals worth reopening.'
  const all = db.rows.filter(d => !watch || d.saved).map(calc),
    ready = all.filter(x => x.status === 'Revisit')
  let lines = Array.from({
    length: 29
  }, (_, i) => `<path d="M0 ${145+i*4} Q95 ${-40+i*8} 175 ${66+i*3} T400 ${-87+i*7}"/>`).join('')
  $('stats').innerHTML = `<svg class="waves" viewBox="0 0 400 150" preserveAspectRatio="none" stroke="#81dab4" fill="none" opacity=".33">${lines}</svg>` + [
    ['Deals screened', all.length],
    ['Ready to revisit', ready.length],
    ['Potential fees', money(ready.reduce((a, b) => a + b.fees, 0))]
  ].map(([k, v]) => `<div><small>${k}</small><strong>${v}</strong></div>`).join('')
  $('controls').innerHTML = `<div class="line"><h3>Deal pipeline</h3><select id="sort" aria-label="Sort deals">${['Priority','Highest IRR','Largest fee'].map(x=>`<option ${sort===x?'selected':''}>${x}</option>`).join('')}</select></div><label class="search">${icon('search')}<input id="query" aria-label="Search deals, buyers, sectors" placeholder="Search deals, buyers, sectors" value="${esc(query)}"></label><div class="filters">${['All',...rank].map(x=>`<button data-act="filter" aria-pressed="${filter===x}" data-id="${x}" class="${filter===x?'on':''}">${x}</button>`).join('')}</div>`
  $('query').oninput = e => {
    query = e.target.value;
    list()
  }
  $('sort').onchange = e => {
    sort = e.target.value;
    list()
  }
  list()
}

function list() {
  let rows = db.rows.filter(d => (!watch || d.saved) && [d.name, d.sector, d.buyer].join(' ').toLowerCase().includes(query.trim().toLowerCase())).map(calc).filter(d => filter === 'All' || d.status === filter)
  rows.sort((a, b) => sort === 'Largest fee' ? b.fees - a.fees : sort === 'Highest IRR' ? b.now - a.now : rank.indexOf(a.status) - rank.indexOf(b.status) || b.gap - a.gap)
  if (!rows.some(d => d.id === sel)) {
    sel = rows[0]?.id;
    tab = 0
  }
  $('list').innerHTML = rows.map(d => `<button class="row ${d.id===sel?'selected':''}" data-act="pick" data-id="${d.id}">${mark(d)}<span><b>${esc(d.name)}</b>${d.crossed?'<small>New SOFR crossing</small>':''}<small>${esc(d.sector)} · ${money(d.ev)}</small></span><span class="num"><b>${pct(d.now)}</b>${badge(d.status)}</span></button>`).join('') || '<p class="empty">No matching deals</p>'
  detail(rows.find(d => d.id === sel))
}

function chart(d) {
  let low = Math.min(0, d.old, d.mid, d.now),
    top = Math.max(d.old, d.mid, d.now, d.h) * 1.26 + 1,
    y = n => 154 - 134 * (n - low) / (top - low)
  let a = [0, d.old, d.mid, 0],
    b = [d.old, d.mid, d.now, d.now]
  return `<svg class="chart" viewBox="0 0 600 192" role="img" aria-label="Original IRR ${pct(d.old)}, EBITDA ${delta(d.mid-d.old)}, rate ${delta(d.now-d.mid)}, current IRR ${pct(d.now)}, hurdle ${d.h} percent">
 ${[0,.5,1].map(t=>`<path d="M0 ${154-t*134}h600" stroke="#edf0ee"/>`).join('')}
 <path d="M0 ${y(0)}h600" stroke="#aabcb6"/><path d="M0 ${y(d.h)}h600" stroke="#ba8743" stroke-dasharray="5 4"/><text x="595" y="${y(d.h)-7}" text-anchor="end" fill="#996423" font-size="12">${d.h}% hurdle</text>
 ${b.map((v,i)=>{let x=18+126*i,t=Math.min(y(v),y(a[i])),h=Math.abs(y(v)-y(a[i]))
 return `<rect x="${x}" y="${t}" width="80" height="${Math.max(1,h)}" rx="3" fill="${['#92a4ac','#5db69a','#5db69a','#067858'][i]}" ${v<a[i]?'class="negative"':''}/>${i<3?`<path d="M${x+80} ${y(v)}h46" stroke="#8aa599" stroke-dasharray="3 2"/>`:''}<g text-anchor="middle"><text x="${x+40}" y="${t-8}" font-weight="600" fill="#153931" font-size="14">${i===0||i===3?pct(v):delta(v-a[i])}</text><text x="${x+40}" y="180" fill="#576761" font-size="13">${['Original','EBITDA','Debt cost','Current'][i]}</text></g>`}).join('')}</svg>`
}

function shownIRR(v, h) {
  const difference = v - h
  if (Math.abs(difference) > 1e-9 && pct(v) === pct(h)) return (difference < 0 ? 'just below ' : 'just above ') + h + '%'
  return pct(v)
}

function insight(d) {
  if (d.m?.issues?.length) return 'Financing does not clear the model. ' + d.m.issues[0] + '. Check the debt schedule before proceeding.'
  if (d.block !== 'Return hurdle') return 'A separate blocker needs review. Confirm it has cleared before reopening talks.'
  if (d.original_gap >= 0) return 'The original model already met the hurdle. Verify the reason the deal stalled.'
  const distance = Math.abs(d.gap) < .05 ? 'less than 0.05' : Math.abs(d.gap).toFixed(1)
  const position = d.gap === 0 ? 'exactly at' : distance + ' percentage points ' + (d.gap > 0 ? 'above' : 'below')
  return 'Modeled IRR ' + (d.now === d.old ? 'stayed at ' + pct(d.now) : (d.now > d.old ? 'rose' : 'fell') + ' from ' + pct(d.old) + ' to ' + shownIRR(d.now, d.h)) + ', ' + position + ' ' + d.buyer + '’s ' + d.h + '% hurdle.'
}

function detail(d) {
  if (!d && (query || filter !== 'All')) {
    $('detail').innerHTML = '<div class="empty"><h2>No matches</h2><p>Try a different buyer or status.</p><button data-act="resetFilters">Clear filters</button></div>';
    return
  }
  if (!d) {
    $('detail').innerHTML = '<div class="empty"><h2>' + (!db.rows.length ? 'Start with a stalled deal' : watch ? 'Star deals from your radar' : 'No deal selected') + '</h2><p>Add a deal or change your filters.</p><button data-act="add">Add deal</button></div>';
    return
  }
  const line = (k, v) => `<div class="pair"><span>${k}</span><b>${v}</b></div>`
  $('detail').innerHTML = `<div class="line head"><div class="identity">${mark(d)}<div><h2>${esc(d.name)} ${badge(d.status)}</h2><p>${esc(d.buyer)} · Shelved ${date(d.date)}</p></div></div><div class="actions"><button aria-label="Edit deal" title="Edit deal" data-act="edit">${icon('edit')}</button><button title="Toggle watchlist" aria-label="Toggle watchlist" data-act="star" aria-pressed="${!!d.saved}">${icon('star',d.saved)}</button></div></div>
 <div class="tabs" role="tablist" aria-label="Deal details">${['Overview','LBO model','Sensitivity','Evidence'].map((x,i)=>`<button role="tab" aria-selected="${tab===i}" tabindex="${tab===i?0:-1}" data-act="tab" data-id="${i}" class="${tab===i?'active':''}">${x}</button>`).join('')}</div>
 ${tab===0?`<div class="insight">${icon('spark')}<div><b>${d.status==='Revisit'?'Why revisit now':d.status==='Monitor'?'What to watch':'Why it’s parked'}</b><p>${esc(insight(d))}</p></div></div>
 ${valuation(d)}${thresholds(d)}<div class="line"><h3>Equity IRR bridge</h3><small>5-year hold</small></div>${chart(d)}
 ${d.spread>=0?line('Senior pricing',d.linked?'SOFR + '+d.spread+' bp · '+db.bps+' bp scenario':'Manual fallback'):''}${line('Entry EBITDA',money(d.oldE)+' → '+money(d.e))}${line('Senior rate',rateText(d.oldR)+' → '+rateText(d.rate))}${line('Potential advisory fee',money(d.fees))}`:
 tab===1?modelView(d)+'<button data-act="edit">Edit assumptions</button>':tab===2?grids(d):
 `<h3>Archived note · ${date(d.date)}</h3><blockquote>${esc(d.note)}</blockquote><button data-act="review">${icon('spark')} Analyse deal note</button><div id="reviewed">${finding(queued.get(spaceName()+':'+d.id)?.ai||d.ai)}${queued.has(spaceName()+':'+d.id)?'<button data-act="retryAI">Retry saving review</button>':''}</div><h3>Current inputs · ${date(d.asof)}</h3><p>${esc(d.source)}</p>${line('Manual rate shift',db.bps+' bp')}${line('Blocker classification',esc(d.block))}<p>Financing must pass. Only a move from below to at least the hurdle with a return-only blocker qualifies. Other cases within 2 points of the hurdle or above it are monitored. Fees assume the stated rate on enterprise value.</p>`}
 <button class="back" data-act="back">Back to pipeline</button><div class="foot"><small>${demo?'Illustrative deal':'User inputs'} · ${date(d.asof)}</small><div class="actions"><button data-act="excel">Download Excel</button><button class="primary" data-act="brief">Call brief</button></div></div>`
}

function modal(title, body) {
  $('modal').oncancel = null;
  $('modal').setAttribute('aria-labelledby', 'dialogTitle');
  $('modal').innerHTML = `<div class="line"><h2 id="dialogTitle">${title}</h2><button data-act="close" aria-label="Close">${icon('close')}</button></div>` + body;
  $('modal').showModal();
  if (expiry - Date.now() < 120000) warn()
}

function toast(s) {
  if ($('modal').open) {
    let box = $('warning')
    if (!box) {
      box = document.createElement('p');
      box.id = 'warning';
      box.setAttribute('role', 'alert');
      $('modal').append(box)
    }
    box.textContent = s;
    box.scrollIntoView({
      block: 'nearest'
    });
    return
  }
  $('toast').textContent = s;
  clearTimeout(pending);
  pending = setTimeout(() => $('toast').textContent = '', 3500)
}

function focusDeal(id) {
  sel = id;
  watch = false;
  query = '';
  filter = 'All';
  tab = 0
}
document.addEventListener('keydown', e => {
  if (!e.target.matches('[role=tab]')) return
  const next = {
    ArrowRight: (tab + 1) % 4,
    ArrowLeft: (tab + 3) % 4,
    Home: 0,
    End: 3
  } [e.key]
  if (next !== undefined) {
    e.preventDefault();
    document.querySelectorAll('[role=tab]')[next].click()
  }
})
document.onclick = async e => {
  const btn = e.target.closest('[data-act]');
  if (!btn) return
  const {
    act,
    id
  } = btn.dataset, row = db?.rows.find(x => x.id === sel), d = row && calc(row)
  switch (act) {
    case 'close':
      $('modal').close();
      $('modal').replaceChildren();
      break
    case 'nav':
      watch = !!+id;
      filter = 'All';
      query = '';
      sel = null;
      render();
      break
    case 'filter':
      filter = id;
      render();
      document.querySelector('.filters .on').focus({
        preventScroll: true
      });
      break
    case 'pick':
      sel = +id;
      tab = 0;
      list();
      if (innerWidth <= 820) $('detail').scrollIntoView();
      break
    case 'tab':
      tab = +id;
      detail(d);
      document.querySelector('[role=tab][aria-selected=true]').focus({
        preventScroll: true
      });
      break
    case 'star':
      await persist(db.rows.map(x => x === row ? {
        ...x,
        saved: !x.saved
      } : x));
      (document.querySelector('[data-act=star]') || $('query')).focus({
        preventScroll: true
      });
      break
    case 'add':
      editor();
      break
    case 'edit':
      editor(row);
      break
    case 'review': {
      const mode = spaceName(),
        owner = user
      const result = await review(d.note, btn, $('reviewed'))
      if (result && user === owner) {
        queued.set(mode + ':' + d.id, {
          mode,
          id: d.id,
          note: d.note,
          ai: result
        })
        await flushReviews()
      }
      break
    }
    case 'retryAI':
      await flushReviews();
      break
    case 'delete': {
      const form = btn.form
      if (form.unresolved.size || form.comparing) return toast('Resolve the saved changes first.')
      const dealId = Number(form.dataset.editing)
      if (confirm('Permanently delete this deal from your account?')) await persist(db.rows.filter(x => x.id !== dealId))
      break
    }
    case 'market':
      showScenario();
      break
    case 'import':
      showImport();
      break
    case 'template':
      downloadTemplate();
      break
    case 'back':
      $('queue').scrollIntoView();
      break
    case 'resetFilters':
      filter = 'All';
      query = '';
      render();
      break
    case 'mode':
      modal('Workspace', `<p>Demo deals are fictional. My workspace starts empty. Deal records are encrypted in the database for your account. There is no cloud backup. Only use approved, redacted data.</p><p>Financial inputs are manual. ${hosted?'Hosted note review uses rules.':'Local review uses Apple Intelligence when available and falls back to rules.'}</p><button class="primary" data-act="switch">Switch to ${demo?'my workspace':'demo workspace'}</button>`);
      break
    case 'switch':
      try {
        await loadSpace(!demo);
        $('modal').close()
      } catch (err) {
        toast(err.message)
      }
      break
    case 'reload':
      location.reload();
      break
    case 'account':
      account();
      break
    case 'password':
      passwordForm();
      break
    case 'logout':
      try {
        await api('logout', {});
        lock();
        location.reload()
      } catch (err) {
        toast(err.message)
      }
      break
    case 'excel':
      await downloadModel(d, btn);
      break
    case 'brief':
      const brief = [d.name + ' — ' + d.buyer, (demo ? 'FICTIONAL DEMO · ' : '') + 'Internal discussion draft · ' + date(d.asof) + ' · ' + d.status, 'Why talks stopped', d.note, 'Updated case', insight(d) + ' Entry EV ' + money(d.ev) + ', EBITDA ' + money(d.oldE) + ' → ' + money(d.e) + ', cost of debt ' + rateText(d.oldR) + ' → ' + rateText(d.rate) + ' (' + db.bps + ' bp scenario).', thresholdText(d), 'Source: ' + d.source, 'Questions for ' + d.buyer, '1. ' + (d.ai?.question || 'Does the original blocker still apply?'), '2. Can we confirm the ' + money(d.e) + ' earnings base and obtain a fresh financing quote?', '3. Would the original ' + money(d.ev) + ' valuation and ' + d.h + '% return hurdle still apply?', d.status === 'Revisit' ? 'Next step — verify the assumptions before contacting the buyer.' : 'Next step — keep on hold until outstanding issues are resolved.', 'Internal fee estimate: ' + money(d.fees) + ' at ' + d.fee + '% of EV.'].join('\n\n')
      modal('Call brief', '<textarea id="brief">' + esc(brief) + '</textarea><div class="foot"><button data-act="download">Save .txt</button><button class="primary" data-act="copy">Copy brief</button></div>');
      break
    case 'copy':
      try {
        await navigator.clipboard.writeText($('brief').value);
        btn.textContent = 'Copied'
      } catch {
        $('brief').select()
      }
      break
    case 'download': {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([$('brief').value], {
        type: 'text/plain'
      }));
      a.download = 'Revisit call brief.txt';
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000)
    }
  }
}

const rateText = n => Number(n.toFixed(8)) + '%'

function rateTarget(d) {
  if (d.rate_limit === null && d.debt) return ['Fixed rate', 'Sub debt only']
  if (d.rate_limit === null) return ['Unlevered', 'No debt outstanding']
  if (d.rate_limit === -1) return ['Insufficient', 'Even at a 0% rate']
  const limit = d.limit_bp ?? d.rate_limit
  const cutoff = limit === 11000 ? '≥ 110%' : (limit / 100).toFixed(4) + '%'
  const remaining = limit - d.rate * 100
  // Classify using the actual scenario, even inside the displayed rounding interval.
  if (d.gap === 0 && !d.m?.issues?.length) return [cutoff, 'At rate limit']
  const magnitude = Math.abs(remaining)
  const amount = magnitude < .01 ? '<0.01' : Number(magnitude.toFixed(2))
  const direction = d.gap < 0 || d.m?.issues?.length ? 'cut needed' : 'headroom'
  return [cutoff, (limit === 11000 ? '≥ ' : '') + amount + ' bp ' + direction]
}

function bidTarget(d) {
  if (d.m?.issues?.length) return ['Blocked', 'Review credit checks']
  if (d.ceiling <= d.debt) return ['No equity bid', 'Exit equity is zero']
  const spread = d.ceiling - d.ev
  return [money(d.ceiling), Math.abs(spread) < .005 ? 'At target price' : money(Math.abs(spread)) + (spread > 0 ? ' above ask' : ' below ask')]
}

function thresholdText(d) {
  const bid = bidTarget(d),
    rate = rateTarget(d)
  return 'Maximum EV at fixed debt ' + bid.join(' · ') + '. Maximum senior rate at current EV ' + rate.join(' · ') + '.'
}

function thresholds(d) {
  return '<div class="limits">' + [
    ['Maximum EV', ...bidTarget(d)],
    ['Maximum senior rate', ...rateTarget(d)]
  ].map(([title, value, sub]) =>
    `<div><small>${title}</small><strong>${esc(value)}</strong><span>${esc(sub)}</span></div>`).join('') + '</div><small class="limitsNote">Each limit holds other inputs fixed at the ' + d.h + '% IRR hurdle. The maximum rate is approximate. One basis point is 0.01%.</small>'
}

function displayMarket() {
  const market = db.market,
    point = market?.points?.[0]
  const newDeals = db.rows.filter(d => db.scores[d.id].crossed)
  $('ratesBar').innerHTML = `<div class="marketline"><span>${point?`<b>SOFR ${rateText(point.value)}</b> · ${date(point.date)} · ${market.state} · ${newDeals.length} new crossings vs ${date(market.points[1].date)}`:market?.state==='Manual'?'Manual rates · Set a SOFR spread on a deal to track the benchmark.':'SOFR unavailable or stale · Using manual fallback rates.'}</span><a href="/demo/" target="_blank" rel="noopener">Read-only demo</a></div>`
}
// Refresh derived outputs only. Never replace an open editor or change the saved revision.
async function refreshBenchmark() {
  if (document.hidden || busy || paused || !user || $('modal').open || !db?.rows.some(d => d.spread >= 0)) return
  const expected = revision
  try {
    const result = await api('load', {
      mode: spaceName()
    })
    if (queued.size || busy || paused || !user || $('modal').open || expected !== revision || expected !== result.revision) return
    db = result.space
    displayMarket()
    if (document.activeElement !== $('query')) render()
  } catch (err) {
    if (!paused) toast('Benchmark refresh failed. Last displayed rates retained.')
  }
}
async function downloadModel(d, button) {
  button.disabled = true
  try {
    const res = await fetch('/api/excel', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrf
      },
      body: JSON.stringify({
        id: d.id,
        mode: spaceName(),
        revision,
        rate: d.rate
      })
    })
    if ([401, 403].includes(res.status)) {
      pause();
      return
    }
    if (!res.ok) throw Error((await res.json()).error)
    const url = URL.createObjectURL(await res.blob()),
      link = document.createElement('a')
    link.href = url;
    link.download = 'Revisit-' + d.name.replace(/[^a-zA-Z0-9_-]/g, '-') + '.xlsx'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
  } catch (e) {
    toast(e.message || 'Export failed. Refresh and retry.')
  } finally {
    button.disabled = false
  }
}
