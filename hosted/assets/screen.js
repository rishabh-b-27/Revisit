function projection(d, rate) {
  let opening = d.debt - d.sub,
    senior = opening,
    cash = 0
  const issues = [],
    schedule = [],
    covers = []
  if (d.debt / d.e > d.maxLev + 1e-9) issues.push('Entry leverage exceeds limit')
  for (let i = 1; i <= 5; i++) {
    const ebitda = d.e * (1 + d.growth / 100) ** i
    const senior_interest = senior * rate / 100,
      sub_interest = d.sub * d.subRate / 100
    const interest = senior_interest + sub_interest,
      flow = ebitda * d.conversion / 100 - interest
    const required = Math.min(senior, opening * d.amort / 100)
    const sweep = Math.min(senior - required, Math.max(flow - required, 0) * d.sweep / 100)
    const start = senior
    senior -= required + sweep
    cash += flow - required - sweep
    const debt = senior + d.sub,
      leverage = debt / ebitda,
      coverage = interest > 0 ? ebitda / interest : null
    if (coverage !== null) covers.push(coverage)
    if (coverage !== null && coverage < d.minCover - 1e-9) issues.push('Y' + i + ' low coverage')
    if (leverage > d.maxLev + 1e-9) issues.push('Y' + i + ' high leverage')
    if (cash < -1e-9) issues.push('Y' + i + ' cash shortfall')
    schedule.push({
      ebitda,
      opening: start,
      senior_interest,
      sub_interest,
      flow,
      required,
      sweep,
      senior,
      sub: d.sub,
      cash,
      debt,
      coverage,
      leverage
    })
  }
  const fees = d.ev * d.tx / 100,
    entry_equity = d.ev + fees - d.debt
  const exit_ev = schedule[4].ebitda * d.x,
    exit_equity = Math.max(0, exit_ev - senior - d.sub + cash)
  const multiple = exit_equity / entry_equity
  return {
    fees,
    entry_equity,
    exit_ev,
    exit_equity,
    multiple,
    entry_multiple: d.ev / d.e,
    entry_leverage: d.debt / d.e,
    schedule,
    issues,
    min_coverage: covers.length ? Math.min(...covers) : null,
    irr: 100 * (multiple ** 0.2 - 1)
  }
}

function evaluate(d, sofr) {
  const rate = Math.max(0, sofr + d.spread / 100),
    m = projection(d, rate),
    old = projection(d, d.oldR).irr
  const gap = m.irr - d.h
  const status = gap >= -1e-9 && old < d.h - 1e-9 && !m.issues.length ? 'Revisit' : gap >= -2 - 1e-9 ? 'Monitor' : 'Parked'
  return {
    ...d,
    rate,
    m,
    old,
    status,
    now: m.irr
  }
}