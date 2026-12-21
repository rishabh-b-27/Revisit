const queued = new Map()
async function flushReviews() {
  if (!queued.size || busy || paused || !user || !db?.rows || $('modal').open) return
  const matching = []
  const rows = db.rows.map(x => {
    const key = spaceName() + ':' + x.id
    const task = queued.get(key)
    if (!task) return x
    if (task.note !== x.note) {
      queued.delete(key);
      return x
    }
    matching.push([key, task])
    return {
      ...x,
      ai: task.ai
    }
  })
  if (!matching.length) return
  const ok = await persist(rows, db.bps, () => {
    for (const [key, value] of matching)
      if (queued.get(key) === value) queued.delete(key)
  }, true)
  if (!ok && !paused) list()
  if (ok && queued.size) flushReviews()
}
const finding = a => a ? `<div class="finding"><b>${esc(a.blocker||'Draft')} · ${esc(a.method||'Review')}</b><span>Evidence</span>${a.evidence?'“'+esc(a.evidence)+'”':'No exact quote found.'}<span>Explicit price gap</span>${esc(a.price_gap||'Not stated')}<span>Reopening condition</span>${esc(a.reopen||'Not identified')}<p>${esc(a.question)}</p><small>Verify these fields against the note before selecting the blocker.</small></div>` : ''
