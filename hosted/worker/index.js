const feed = 'https://markets.newyorkfed.org/api/rates/secured/sofr/last/2.json'
const headers = {
  'Cache-Control': 'private, no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'same-origin'
}
const json = (data, status = 200) => Response.json(data, {
  status,
  headers
})
let cache
async function rates() {
  const now = Date.now()
  if (cache?.until > now) return json(cache.body)
  try {
    const res = await fetch(feed, {
      redirect: 'error',
      headers: {Accept:'application/json'}, signal: AbortSignal.timeout(9000)
    })
    if (!res.ok) throw Error('NY Fed HTTP '+res.status)
    const points = (await res.json()).refRates.map(({
      effectiveDate: date,
      percentRate: value,
      type
    }) => {
      if (type !== 'SOFR' || !Number.isFinite(value) || value < -5 || value > 50 || !/^\d{4}-\d\d-\d\d$/.test(date) || !(Date.parse(date) <= now)) throw Error()
      return {
        date,
        value
      }
    }).sort((a, b) => b.date.localeCompare(a.date))
    if (points.length !== 2 || points[0].date === points[1].date || now - Date.parse(points[0].date) > 8 * 86400000) throw Error()
    cache = {
      until: now + 900000,
      body: {
        points
      }
    }
    return json(cache.body)
  } catch (err) {
    console.error('Rate feed unavailable',err.message)
    return json({
      points: []
    }, 503)
  }
}
const limits = {
  ev: [0.01, 1e6],
  e: [0.01, 1e6],
  debt: [0, 1e6],
  sub: [0, 1e6],
  subRate: [0, 100],
  amort: [0, 100],
  sweep: [0, 100],
  tx: [0, 50],
  maxLev: [0, 100],
  minCover: [0, 100],
  spread: [0, 5000],
  oldR: [0, 100],
  x: [0.1, 100],
  h: [0, 100],
  growth: [-50, 50],
  conversion: [0, 100]
}

function valid(d) {
  return d && typeof d.name === 'string' && d.name.trim().length && d.name.length <= 70 &&
    Object.keys(d).length === Object.keys(limits).length + 1 &&
    Object.entries(limits).every(([key, [min, max]]) => Number.isFinite(d[key]) && d[key] >= min && d[key] <= max) &&
    d.debt < d.ev && d.sub <= d.debt
}
async function workspace(request, db) {
  const owner = request.headers.get('oai-authenticated-user-id')
  if (!owner) return json({
    error: 'Sign in first'
  }, 401)
  const get = () => db.prepare('SELECT revision,deals FROM workspaces WHERE owner=?').bind(owner).first()
  if (request.method === 'GET') {
    const row = await get()
    return json(row ? {
      owner,
      revision: row.revision,
      deals: JSON.parse(row.deals)
    } : {
      owner,
      revision: 0,
      deals: []
    })
  }
  if (request.method !== 'PUT' || request.headers.get('origin') !== new URL(request.url).origin || request.headers.get('content-type') !== 'application/json') return json({}, 403)
  if (!(Number(request.headers.get('content-length') || Infinity) <= 48000)) return json({}, 413)
  const data = await request.json().catch(() => null)
  if (data?.owner !== owner) return json({}, 403)
  if (!Number.isSafeInteger(data?.revision) || data.revision < 0 || !Array.isArray(data.deals) || data.deals.length > 50 || !data.deals.every(valid)) return json({}, 400)
  const records = JSON.stringify(data.deals)
  const result = data.revision === 0 ?
    await db.prepare('INSERT OR IGNORE INTO workspaces(owner,revision,deals) VALUES (?,1,?)').bind(owner, records).run() :
    await db.prepare('UPDATE workspaces SET revision=revision+1,deals=? WHERE owner=? AND revision=?').bind(records, owner, data.revision).run()
  return result.meta.changes === 1 ? json({
    revision: data.revision + 1
  }) : json({}, 409)
}
export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname
    if (path === '/api/workspace') return workspace(request, env.DB)
    if (request.method !== 'GET' && request.method !== 'HEAD') return json({}, 405)
    if (path === '/api/sofr') return rates()
    const file = path === '/' ? '/index.html' : path === '/workspace' ? '/workspace.html' : path
    if (!Object.hasOwn(assets, file)) return json({}, 404)
    const ext = file.split('.').pop()
    const types = {
      js: 'text/javascript',
      css: 'text/css',
      html: 'text/html',
      xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    }
    const body = ext === 'xlsx' ? Uint8Array.from(atob(assets[file]), c => c.charCodeAt(0)) : assets[file]
    return new Response(request.method === 'HEAD' ? null : body, {
      headers: {
        ...headers,
        'Content-Type': types[ext] + (ext === 'xlsx' ? '' : '; charset=utf-8'),
        'Content-Security-Policy': "default-src 'self'; connect-src 'self' https://markets.newyorkfed.org; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'self'"
      }
    })
  }
}