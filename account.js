async function loadSpace(next) {
  const response = await api('load', {
    mode: next ? 'demo' : 'private'
  })
  demo = next;
  sessionStorage.setItem('mode:' + user, spaceName())
  db = response.space;
  revision = response.revision;
  sel = null;
  watch = false;
  tab = 0;
  query = '';
  filter = 'All';
  render()
}
async function persist(rows, bps = db.bps, afterSave = () => {}, background = false) {
  if (busy || !user || paused) return
  const panel = $('modal'),
    form = panel.querySelector('form'),
    opened = panel.open
  busy = true;
  document.body.inert = true
  try {
    const result = await api('save', {
      mode: spaceName(),
      revision,
      space: {
        rows,
        bps
      }
    })
    if (!user) return
    db = result.space
    revision = result.revision
    if (opened && panel.open && form && form.isConnected) {
      panel.close();
      panel.replaceChildren()
    }
    afterSave()
    render()
    return true
  } catch (err) {
    if (!user) return
    if (paused) return false
    if (background) {
      toast('Review pending. Check Evidence and retry saving.');
      return false
    }
    if (!opened) modal('Could not save', '')
    if (opened && form && !form.isConnected) return
    let box = $('saveError')
    if (!box) {
      box = document.createElement('div')
      box.id = 'saveError'
      box.setAttribute('role', 'alert')
      panel.append(box)
    }
    box.innerHTML = '<p>' + esc(err.message) + '</p>'
    if (err.status === 409) {
      if (form?.id === 'editor') {
        box.innerHTML += '<p>Load the latest saved deals, then review this draft before submitting again.</p><button type="button">Compare saved changes</button>'
        box.querySelector('button').onclick = () => compareChanges(form, box)
      } else box.innerHTML += '<button data-act="reload">Reload saved version</button>'
    }
    box.scrollIntoView({
      block: 'nearest'
    })
    return false
  } finally {
    busy = false;
    document.body.inert = false;
    if (!background) flushReviews()
  }
}
async function account() {
  modal('Account', `<p>Signed in as <b>${esc(user)}</b>. Session ends at ${new Date(expiry).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}.</p>
 <div class="actions"><button data-act="password">Change password</button><button class="primary" data-act="logout">Sign out</button></div>
 <h3>Recent account activity</h3><div id="log"></div>`)
  try {
    let {
      events
    } = await api('events', {})
    if ($('log')) $('log').innerHTML = events.map(x => `<div class="pair">${esc(({register:'Account created',login:'Signed in',recover:'Password reset'})[x.action]||x.action)}<small>${new Date(x.at).toLocaleString()}</small></div>`).join('')
  } catch (e) {
    toast(e.message)
  }
}

function passwordForm() {
  modal('Change password', `<form id="change"><label>Current password<input type="password" autocomplete="current-password" name="current" required maxlength="128"></label><label>New password<input type="password" name="password" required minlength="15" maxlength="128" autocomplete="new-password"></label><label>Confirm password<input type="password" name="confirm" required autocomplete="new-password"></label><p>This replaces your recovery code and invalidates other sessions on their next request.</p><p role="alert"></p><button class="primary">Change password</button></form>`)
  $('change').onsubmit = async e => {
    e.preventDefault();
    const f = e.target,
      {
        password,
        current,
        confirm
      } = Object.fromEntries(new FormData(f))
    try {
      if (confirm !== password) throw Error('Passwords must match.')
      const result = await api('password', {
        current,
        password
      });
      arm(result.remaining);
      recovery(result.code)
    } catch (err) {
      f.querySelector('[role=alert]').textContent = err.message
    }
  }
}
window.addEventListener('pageshow', e => {
  if (e.persisted) location.reload()
})
document.addEventListener('visibilitychange', async () => {
  if (!document.hidden && user) {
    try {
      if (!paused) {
        const state = await api('session');
        if (state.user !== user || Date.now() >= expiry) pause();
        else arm(state.remaining)
      }
    } catch {
      if (Date.now() >= expiry) pause()
    }
  }
})
$('modal').addEventListener('close', () => {
  if (!paused && user) {
    if (expiry - Date.now() < 120000) warn();
    flushReviews()
  }
})


// Compare each field with the saved snapshot from which this draft started.
const mergeLabels = {
  ...fields,
  note: 'Original deal note',
  source: 'Source',
  block: 'Blocker'
}

function mergePlan(base, draft, saved) {
  const updates = [],
    conflicts = []
  for (const key of Object.keys(mergeLabels)) {
    if (saved[key] === base[key] || draft[key] === saved[key]) continue
    if (draft[key] === base[key]) updates.push(key)
    else conflicts.push(key)
  }
  return {
    updates,
    conflicts
  }
}

function applyField(form, key, saved) {
  form.elements.namedItem(key).value = saved[key]
  if (key === 'note') form.acceptNote(saved)
}

function setMergeState(form) {
  const blocked = !!form.comparing || form.unresolved.size > 0
  for (const b of form.querySelectorAll('.foot button')) b.disabled = blocked
}
async function compareChanges(form, box) {
  if (form.comparing) return
  form.comparing = true
  setMergeState(form)
  try {
    const latest = await api('load', {
      mode: spaceName()
    })
    if (!form.isConnected || !box.isConnected) return
    const id = Number(form.dataset.editing)
    const base = db.rows.find(x => x.id === id)
    const saved = latest.space.rows.find(x => x.id === id)
    if (id && (!base || !saved)) {
      form.unresolved.add('deleted')
      box.innerHTML = '<p>This deal was deleted in another tab. Copy your draft before reopening the workspace.</p><button data-act="reload">Discard and reload</button>'
      return
    }
    const draft = {}
    for (const key of Object.keys(mergeLabels)) {
      const field = form.elements.namedItem(key)
      draft[key] = field.type === 'number' ? field.valueAsNumber : field.value
    }
    const {
      updates,
      conflicts
    } = id ? mergePlan(base, draft, saved) : {
      updates: [],
      conflicts: []
    }
    for (const key of updates) applyField(form, key, saved)
    form.unresolved = new Set(conflicts)
    const shift = latest.space.bps
    box.innerHTML = '<p>Latest workspace loaded. Your edits are still in the form.</p>'
    if (shift !== db.bps) box.innerHTML += '<p>Rate scenario changed to ' + shift + ' bp.</p>'
    if (updates.length) box.innerHTML += '<p>Updated from the other tab</p>' + updates.map(key =>
      '<p><b>' + esc(mergeLabels[key]) + '</b> · ' + esc(saved[key]) + '</p>').join('')
    if (conflicts.length) box.innerHTML += '<p>Both tabs changed these fields. Choose a value for each before saving.</p>'
    for (const key of conflicts) {
      const group = document.createElement('fieldset')
      group.innerHTML = `<legend>${esc(mergeLabels[key])}</legend>
      <label><input type="radio" name="resolve-${key}" value="mine">Keep my edit<span>${esc(draft[key])}</span></label>
      <label><input type="radio" name="resolve-${key}" value="saved">Use saved value<span>${esc(saved[key])}</span></label>`
      const field = form.elements.namedItem(key)
      field.disabled = true
      if (key === 'note') form.querySelector('#upload').disabled = true
      group.onchange = e => {
        field.disabled = false
        if (key === 'note') form.querySelector('#upload').disabled = false
        if (e.target.value === 'saved') applyField(form, key, saved)
        group.replaceChildren(document.createTextNode(mergeLabels[key] + ' · ' + (e.target.value === 'saved' ? 'Using saved value' : 'Keeping your edit')))
        form.unresolved.delete(key)
        setMergeState(form)
      }
      box.append(group)
    }
    db = latest.space
    revision = latest.revision
    render()
    box.scrollIntoView({
      block: 'nearest'
    })
  } catch (err) {
    if (form.isConnected) toast(err.message)
  } finally {
    form.comparing = false;
    setMergeState(form)
  }
}
api('session').then(enter).catch(() => {
  $('login').innerHTML = '<p>Unable to connect. Restart Revisit and reload.</p>'
})
setInterval(refreshBenchmark, 15 * 60 * 1000)
