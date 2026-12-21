const live = document.querySelector('#live')
async function getPoints() {
  try {
    const response = await fetch('https://markets.newyorkfed.org/api/rates/secured/sofr/last/2.json', {
      credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error',
      cache: 'no-store', signal: AbortSignal.timeout(6000)
    })
    if (!response.ok) throw Error()
    const points = (await response.json()).refRates.map(row => {
      const date = row.effectiveDate, value = row.percentRate
      if (row.type !== 'SOFR' || !Number.isFinite(value) || value < -5 || value > 50 ||
          !/^\d{4}-\d\d-\d\d$/.test(date) || !(Date.parse(date) <= Date.now())) throw Error()
      return {date, value}
    }).sort((a,b) => b.date.localeCompare(a.date))
    if (points.length !== 2 || points[0].date === points[1].date ||
        Date.now() - Date.parse(points[0].date) > 8 * 86400000) throw Error()
    return points
  } catch {
    const response = await fetch('/api/sofr', {cache: 'no-store'})
    if (!response.ok) throw Error()
    return (await response.json()).points
  }
}
async function refresh() {
  try {
    const points = await getPoints()
    const [now, prev] = points
    const bps = Math.round((now.value - prev.value) * 100)
    const example = evaluate(cases[2], now.value)
    live.textContent = 'NY Fed SOFR ' + now.value.toFixed(2) + '% · ' + now.date + ' · ' + (bps > 0 ? '+' : '') + bps + ' bp vs ' + prev.date + '   /   Meridian at +300 bp → ' + example.now.toFixed(2) + '% IRR · ' + example.status
    window.dispatchEvent(new CustomEvent('prices', {
      detail: points
    }))
  } catch {
    live.textContent = 'SOFR unavailable or stale. Live screening paused.'
    window.dispatchEvent(new CustomEvent('prices', {
      detail: []
    }))
  }
}
refresh()
setInterval(refresh, 900000)