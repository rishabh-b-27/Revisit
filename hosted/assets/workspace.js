const $ = id => document.getElementById(id)
const pct = n => n.toFixed(2) + '%',
  rateText = pct,
  money = n => '$' + n.toFixed(2) + 'M'
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
const labels = {
  name: 'Project name',
  ev: 'Entry EV ($M)',
  e: 'EBITDA ($M)',
  debt: 'Total debt ($M)',
  sub: 'Sub debt ($M)',
  subRate: 'Sub rate (%)',
  oldR: 'Original senior rate (%)',
  spread: 'SOFR spread (bp)',
  amort: 'Annual amortisation (%)',
  sweep: 'Cash sweep (%)',
  tx: 'Transaction costs (%)',
  maxLev: 'Max leverage (×)',
  minCover: 'Min interest cover (×)',
  growth: 'Annual growth (%)',
  conversion: 'Cash conversion (%)',
  x: 'Exit multiple (×)',
  h: 'IRR hurdle (%)'
}
let points = [],
  deals = [],
  revision = 0,
  editing = -1,
  active = 0,
  ready = false,
  busy = false,
  owner
const fields = Object.keys(labels)
$('fields').innerHTML = fields.map(k => '<label>' + labels[k] + '<input required name="' + k + '" ' + (k === 'name' ? 'maxlength="70"' : 'type="number" step="any" min="' + ({
  growth: -50,
  x: 0.1,
  ev: 0.01,
  e: 0.01
} [k] ?? 0) + '" max="' + ({
  ev: 1e6,
  e: 1e6,
  debt: 1e6,
  sub: 1e6,
  spread: 5000,
  growth: 50,
  tx: 50
} [k] ?? 100) + '"') + '></label>').join('')

function read() {
  const data = new FormData($('edit'))
  return Object.fromEntries(fields.map(k => [k, k === 'name' ? data.get(k).trim() : Number(data.get(k))]))
}

function render() {
  if (!ready) return
  $('list').innerHTML = deals.map((d, i) => {
    let detail = 'Awaiting rates'
    if (points.length) {
      const c = evaluate(d, points[0].value),
        prior = evaluate(d, points[1].value)
      const fresh = c.status === 'Revisit' && prior.status !== 'Revisit'
      detail = pct(c.rate) + ' senior · ' + pct(c.now) + ' IRR · <b>' + (fresh ? 'New crossing · ' : '') + c.status + '</b>'
    }
    return '<div class="dealRow"><strong>' + esc(d.name) + '</strong><span>' + detail + '</span><button data-open="' + i + '">Model</button><button data-edit="' + i + '">Edit</button></div>'
  }).join('') || '<p>No saved deals yet. Add a deal to start monitoring.</p>'
  const d = deals[active]
  $('report').hidden = !d || !points.length
  if (d && points.length) {
    const c = evaluate(d, points[0].value)
    $('report').innerHTML = '<h2>' + esc(d.name) + '</h2><p>Original IRR ' + pct(c.old) + ' → ' + pct(c.now) + ' at SOFR + ' + d.spread + ' bp · Hurdle ' + pct(d.h) + '</p>' + modelView(c)
  }
  preview()
}

function preview() {
  if ($('edit').hidden) return
  const d = read()
  $('preview').textContent = !$('edit').checkValidity() || d.debt >= d.ev || d.sub > d.debt ? 'Check the inputs. Debt must be below EV and sub debt cannot exceed total debt.' : points.length ? 'Current IRR ' + pct(evaluate(d, points[0].value).now) + ' · ' + evaluate(d, points[0].value).status : 'Waiting for live SOFR.'
}

function edit(i) {
  if (busy) return
  if (!$('edit').hidden && !confirm('Discard unsaved changes?')) return
  editing = i
  for (const k of fields) $('edit').elements.namedItem(k).value = (deals[i] || cases[2])[k]
  $('formTitle').textContent = i < 0 ? 'Add deal' : 'Edit deal'
  $('edit').hidden = false
  $('remove').hidden = i < 0
  preview()
  $('edit').scrollIntoView({
    block: 'center'
  })
}
async function persist(next) {
  if (busy) return
  busy = true
  $('edit').inert = true
  $('message').textContent = 'Saving…'
  try {
    const r = await fetch('/api/workspace', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        revision,
        deals: next,
        owner
      })
    })
    if (!r.ok) throw Error(r.status === 409 ? 'Another tab saved changes. Copy your edits and reload before saving.' : r.status === 401 || r.status === 403 ? 'Sign in again and reload your workspace.' : 'Could not save. Check the values and try again.')
    revision = (await r.json()).revision
    deals = next
    $('edit').hidden = true
    active = editing < 0 ? deals.length - 1 : Math.max(0, Math.min(editing, deals.length - 1))
    $('message').textContent = 'Workspace saved.'
    render()
  } catch (e) {
    $('message').textContent = e.message
  } finally {
    busy = false;
    $('edit').inert = false
  }
}
$('new').onclick = () => deals.length >= 50 ? alert('Limit of 50 deals per workspace.') : edit(-1)
$('list').onclick = e => {
  const {
    open,
    edit: index
  } = e.target.dataset
  if (index !== undefined) edit(+index)
  if (open !== undefined) {
    active = +open;
    render();
    if (points.length) $('report').scrollIntoView()
  }
}
$('cancel').onclick = () => {
  $('edit').hidden = true
}
$('remove').onclick = () => {
  if (editing >= 0 && confirm('Delete this deal?')) persist(deals.filter((_, i) => i !== editing))
}
$('edit').oninput = preview
$('edit').onsubmit = e => {
  e.preventDefault()
  const d = read()
  if (!d.name || d.debt >= d.ev || d.sub > d.debt) return alert('Check the name and debt amounts.')
  const copy = deals.slice()
  copy[editing < 0 ? copy.length : editing] = d
  persist(copy)
}
window.addEventListener('prices', e => {
  points = e.detail;
  render()
})
async function init() {
  const r = await fetch('/api/workspace', {
    cache: 'no-store'
  })
  if (r.status === 401) return
  if (!r.ok) throw Error()
  const data = await r.json();
  ({
    revision,
    deals,
    owner
  } = data)
  ready = true
  $('gatePanel').hidden = true
  $('logout').hidden = $('desk').hidden = false
  render()
}
init().catch(() => {
  $('gatePanel').prepend('Workspace unavailable. Please retry shortly. ')
})