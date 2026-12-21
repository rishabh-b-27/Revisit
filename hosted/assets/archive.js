// The same small index runs in the browser, the MCP server and the benchmark.
const archive = (() => {
  const ignore = new Set(('what which who the an for is are to as at by does did can has have had until be or was were me ' +
    'why this that and of in on how with a about tell show find any deal deals project projects note notes stop pause stopped paused would could').split(' '))
  const words = s => (s.toLowerCase().match(/[a-z0-9]+/g) || []).filter(t => !ignore.has(t))
  // Each axis represents a concept in the desk's vocabulary. No remote embedding service.
  const axes = [
    'succession successor founder leadership handover transition management ceo',
    'pricing price bid ask valuation gap apart',
    'irr return returns hurdle mandate moic profitability yield',
    'debt financing lender rates interest borrowing credit loan',
    'renewal renew contract agreement distribution expiry expiring',
    'restart resume reopen revisit reconsider reopening cheaper',
    'earnings ebitda growth stronger',
    'approval antitrust competition regulator regulatory clearance',
    'customer client revenue sales churn'
  ].map(line => new Set(line.split(' ')))

  function vector(tokens) {
    const v = axes.map(axis => tokens.reduce((n, t) => n + Number(axis.has(t)), 0))
    const length = Math.hypot(...v) || 1
    return v.map(x => x / length)
  }

  function retrieve(question, deals) {
    const q = [...new Set(words(question))]
    if (!q.length || question.length > 300) return []
    const query = vector(q)
    const docs = []
    const named = deals.filter(d => words(d.name).some(w => q.includes(w)))
    const explicit = question.match(/\bproject\s+([a-z0-9]+)/i)
    if (explicit && !named.some(d => words(d.name).includes(explicit[1].toLowerCase()))) return []
    for (const deal of (named.length ? named : deals)) {
      if (!deal.note) continue
      const sentences = deal.note.trim().split(/(?<=[.!?])\s+|[\r\n]+/)
      for (const [i, quote] of sentences.entries()) {
        if (!quote.trim()) continue
        const tokens = words(deal.name + ' ' + deal.buyer + ' ' + quote)
        const v = vector(words(quote))
        docs.push({
          id: deal.id,
          name: deal.name,
          date: deal.date,
          line: i + 1,
          quote,
          tokens,
          similarity: v.reduce((n, x, j) => n + x * query[j], 0),
          fusion: 0
        })
      }
    }
    if (!docs.length) return []
    const avg = docs.reduce((n, d) => n + d.tokens.length, 0) / docs.length || 1
    const idf = q.map(w => Math.log(1 + (docs.length + 0.5) / (0.5 + docs.filter(d => d.tokens.includes(w)).length)))
    for (const doc of docs) {
      doc.bm25 = q.reduce((score, w, i) => {
        const tf = doc.tokens.filter(x => x === w).length
        return score + idf[i] * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * doc.tokens.length / avg))
      }, 0)
    }
    const candidates = new Set()
    for (const key of ['bm25', 'similarity']) {
      docs.filter(d => d[key] > 0).sort((a, b) => b[key] - a[key]).slice(0, 12).forEach((d, i) => {
        d.fusion += 1 / (10 + i)
        candidates.add(d)
      })
    }
    const terms = q.filter(t => !named.some(d => words(d.name).includes(t)))
    for (const d of candidates) {
      const evidence = words(d.quote + ' ' + deals.find(x => x.id === d.id).buyer)
      const overlap = terms.filter(w => evidence.includes(w)).length
      const phrase = terms.length > 1 && evidence.join(' ').includes(terms.join(' '))
      d.relevant = (!terms.length && named.length) || overlap > 0 || d.similarity >= 0.45
      d.score = d.fusion + 0.55 * d.similarity + 0.65 * overlap / (terms.length || 1) + 0.3 * Number(phrase)
    }
    return [...candidates].filter(d => d.relevant).sort((a, b) => b.score - a.score)
      .slice(0, 3).map(({
        id,
        name,
        date,
        line,
        quote
      }) => ({
        id,
        name,
        date,
        line,
        quote
      }))
  }

  function mount(root, deals) {
    root.innerHTML = '<form><label>Ask the archive<input type="search" required maxlength="300" placeholder="Which deal needed a leadership handover?"></label><button class="primary">Search notes</button></form><div aria-live="polite"></div>'
    const output = root.lastElementChild
    root.querySelector('form').onsubmit = e => {
      e.preventDefault()
      const question = root.querySelector('input').value
      const hits = retrieve(question, deals)
      output.replaceChildren()
      if (!hits.length) {
        output.textContent = 'No supporting note found. Try another project or term.';
        return
      }
      const top = hits[0]
      const answer = document.createElement('p')
      answer.textContent = top.name + ' — “' + top.quote + '” [1]'
      output.append(answer)
      hits.forEach((hit, i) => {
        const source = document.createElement('details')
        const title = document.createElement('summary')
        title.textContent = '[' + (i + 1) + '] ' + hit.name + ' · ' + hit.date + ' · sentence ' + hit.line
        const text = document.createElement('blockquote')
        text.textContent = deals.find(d => d.id === hit.id).note
        source.append(title, text)
        output.append(source)
      })
    }
  }
  return {
    retrieve,
    mount
  }
})()
if (typeof module !== 'undefined') module.exports = archive
