// Dependency-free unit checks for rendering and save state. Run with node test_frontend.cjs.
const fs = require('node:fs'),
  vm = require('node:vm'),
  assert = require('node:assert/strict')
const panel = {
  open: false,
  addEventListener() {},
  querySelector() {
    return null
  },
  close() {
    this.open = false
  }
}
let timers = [],
  els = {
    modal: panel
  }
const doc = {
  body: {},
  addEventListener() {},
  getElementById: k => els[k],
  querySelectorAll: () => []
}
const context = vm.createContext({
  document: doc,
  window: {
    addEventListener() {}
  },
  clearTimeout() {},
  setTimeout: (_, ms) => timers.push(ms),
  assert
})
const run = s => vm.runInContext(s, context)
for (const file of ['app', 'model', 'analysis', 'editor', 'scenarios', 'session']) run(fs.readFileSync(file + '.js', 'utf8'))
run(fs.readFileSync('account.js', 'utf8').split("api('session').then(enter)")[0])
run(`arm(300)`)
assert.deepEqual(timers, [180000, 300000])
run(`
 const fixture={original_gap:-10,block:'Return hurdle',h:20,old:10,mid:12,now:19.996,gap:-.004,buyer:'Smith & Co <X>'}
 assert.ok(insight(fixture).includes('Smith & Co <X>'))
 assert.ok(!insight(fixture).includes('0.0 percentage points below'))
 assert.ok(insight({...fixture,now:20,gap:0}).includes('exactly at'))
`)
const svg = run('chart({...fixture,now:-20})')
const bars = [...svg.matchAll(/<rect x="[^"]+" y="([^"]+)" width="80" height="([^"]+)"/g)]
assert.equal(bars.length, 4)
assert.ok(Math.abs(+bars[0][1] + +bars[0][2] - Number(bars[3][1])) < 1e-8)
assert.ok(Math.abs(Number(bars[3][2]) / Number(bars[0][2]) - 2) < 1e-8)
run(`
 const before={buyer:'Old',ev:400,source:'Note A',note:'First'}
 const different=mergePlan(before,{...before,buyer:'Edited'},{...before,ev:420})
 assert.equal(different.updates.join(','),'ev')
 assert.equal(different.conflicts.length,0)
 const overlap=mergePlan(before,{...before,ev:405,source:'Local'},{...before,ev:420,source:'Saved',note:'Second'})
 assert.equal(overlap.updates.join(','),'note')
 assert.equal(overlap.conflicts.join(','),'ev,source')
 assert.equal(mergePlan(before,{...before,ev:420},{...before,ev:420}).conflicts.length,0)
 const price={rate_limit:1421,limit_bp:1421.722929,rate:14.215,gap:.000967}
 assert.equal(rateTarget(price)[1],'0.22 bp headroom')
 assert.equal(rateTarget({...price,rate:14.219,gap:-.000768})[1],'0.18 bp cut needed')
 assert.equal(rateText(price.rate),'14.215%')
`)
async function test() {
  panel.open = true
  await run(`user='qa';db={rows:[{id:1,note:'test'}],bps:0};queued.set('demo:1',{note:'test',ai:{question:'draft'}});flushReviews()`)
  assert.ok(panel.open)
  assert.equal(run('queued.size'), 1)
  panel.open = false
  await run(`render=()=>{};api=async(op,data)=>({space:data.space,revision:'test'});flushReviews()`)
  assert.equal(run('queued.size'), 0)
  assert.equal(run('db.rows[0].ai.question'), 'draft')
  panel.open = true
  const editor = {
    isConnected: true,
    id: 'editor'
  }
  panel.querySelector = () => editor
  els.saveError = {
    scrollIntoView() {},
    querySelector() {
      return {}
    }
  }
  await run(`api=async()=>{throw Object.assign(Error('Conflict'),{status:409})};persist([])`)
  assert.ok(panel.open)
  assert.match(els.saveError.innerHTML, /Compare saved changes/)
  assert.equal(run('db.rows.length'), 1)
  // Simulate two tabs. Both edit the buyer and price, only the other changes debt.
  const base = {
    id: 42,
    buyer: 'Initial',
    ev: 480,
    debt: 210,
    note: 'Initial note'
  }
  const saved = {
    ...base,
    buyer: 'Other & Co',
    ev: 490,
    debt: 200,
    note: 'Updated note'
  }
  const inputs = {}
  for (const key of run('Object.keys(mergeLabels)')) {
    const original = base[key]
    inputs[key] = typeof original === 'number' ? {
      type: 'number',
      get valueAsNumber() {
        return Number(this.value)
      },
      value: original
    } : {
      value: original
    }
  }
  inputs.buyer.value = 'Mine'
  inputs.ev.value = 485
  const submit = {},
    remove = {},
    groups = []
  const form = {
    dataset: {
      editing: '42'
    },
    isConnected: true,
    unresolved: new Set(),
    elements: {
      namedItem: k => inputs[k]
    },
    querySelectorAll: () => [submit, remove],
    acceptNote: d => assert.equal(d.note, 'Updated note')
  }
  const box = {
    isConnected: true,
    append: g => groups.push(g),
    scrollIntoView() {}
  }
  Object.assign(doc, {
    createElement: () => ({
      replaceChildren() {}
    }),
    createTextNode: t => t
  })
  Object.assign(context, {
    base,
    saved,
    form,
    box
  })
  await run(`db={rows:[base],bps:0};api=async()=>({space:{rows:[saved],bps:0},revision:'latest'});compareChanges(form,box)`)
  assert.equal(inputs.debt.value, 200)
  assert.equal(inputs.note.value, 'Updated note')
  assert.equal(groups.length, 2)
  assert.equal(submit.disabled, true)
  assert.equal(remove.disabled, true)
  groups[0].onchange({
    target: {
      value: 'mine'
    }
  })
  assert.equal(inputs.buyer.value, 'Mine')
  assert.equal(submit.disabled, true)
  groups[1].onchange({
    target: {
      value: 'saved'
    }
  })
  assert.equal(inputs.ev.value, 490)
  assert.equal(submit.disabled, false)
  assert.equal(remove.disabled, false)
  // Later independent changes must use the latest snapshot even if selection changed.
  await run(`sel=99;api=async()=>({space:{rows:[{...saved,debt:180}],bps:0},revision:'later'});compareChanges(form,box)`)
  assert.equal(inputs.debt.value, 180)
  assert.equal(inputs.buyer.value, 'Mine')
  assert.equal(submit.disabled, false)
  await run(`api=async()=>({space:{rows:[],bps:0},revision:'deleted'});compareChanges(form,box)`)
  assert.equal(submit.disabled, true)
  assert.match(box.innerHTML, /deleted in another tab/)
  console.log('Frontend checks passed')
}
test().catch(e => {
  console.error(e);
  process.exitCode = 1
})
