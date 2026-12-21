let hosted = false,
  csrf = '',
  user = '',
  revision = 0,
  expiry, timer, busy = false
const spaceName = () => demo ? 'demo' : 'private'

function lock() {
  removeWarnings()
  user = '';
  db = {
    rows: [],
    bps: 0
  };
  sel = null
  $('modal').close();
  $('modal').replaceChildren()
  $('archive')?.replaceChildren()
  for (const id of ['list', 'stats', 'detail', 'controls', 'mode', 'login']) $(id).replaceChildren()
  document.body.classList.remove('signed')
  authForm('login')
}
let alarm, paused = false

function removeWarnings() {
  clearTimeout(timer);
  clearTimeout(alarm)
  document.querySelectorAll('.expiry').forEach(n => n.remove())
}

function arm(seconds) {
  removeWarnings()
  const lifetime = Math.max(0, seconds * 1000)
  expiry = Date.now() + lifetime
  alarm = setTimeout(warn, lifetime > 120000 ? lifetime - 120000 : 0)
  timer = setTimeout(pause, lifetime)
}

function warn() {
  if (!user || paused) return
  const warning = document.createElement('div')
  warning.className = 'expiry'
  warning.setAttribute('role', 'alert')
  warning.innerHTML = 'Session ending soon. <button type="button">Sign in again</button>'
  warning.querySelector('button').onclick = pause
  const panel = $('modal')
  document.querySelectorAll('.expiry').forEach(n => n.remove())
  const target = panel.open ? panel : document.body
  target.prepend(warning)
}
// Detach open forms during reauthentication. Nothing is serialized into browser storage.
function pause() {
  if (paused || !user) return
  paused = true
  removeWarnings()
  const owner = user,
    panel = $('modal'),
    saved = document.createDocumentFragment()
  const resume = panel.open
  while (panel.firstChild) saved.append(panel.firstChild)
  if (resume) panel.close()
  document.body.classList.remove('signed')
  $('login').innerHTML = `<form id="resume"><h1>Resume your session</h1><p>Sign in to continue. Any open work is held in this tab until you reload or discard it.</p><label>Username<input name="username" autocomplete="username" required></label><label>Password<input name="password" type="password" autocomplete="current-password" required></label><p role="alert"></p><button class="primary">Resume</button><button class="link" type="button" id="discard">Discard and return to sign-in</button></form>`
  $('discard').onclick = async () => {
    if (resume && !confirm('Discard the open dialog and any unsaved work?')) return
    try {
      const current = await api('session')
      if (current.user === owner) await api('logout', {})
      location.reload()
    } catch {
      $('resume').querySelector('[role=alert]').textContent = 'Could not sign out. Try again.'
    }
  }
  $('resume').onsubmit = async e => {
    e.preventDefault()
    const form = e.target,
      payload = Object.fromEntries(new FormData(form)),
      button = form.querySelector('.primary')
    button.disabled = true
    try {
      if (payload.username.trim().toLowerCase() !== owner) throw Error('Use the original account to resume.')
      const check = await api('session')
      if (check.user && check.user !== owner) throw Error('Sign out of the other account first.')
      csrf = check.csrf
      const current = await api('login', payload)
      if (current.user !== owner) throw Error('Account mismatch.')
      paused = false
      arm(current.remaining)
      $('login').replaceChildren()
      document.body.classList.add('signed')
      if (resume) {
        panel.replaceChildren(saved);
        panel.showModal()
      }
      if (!db?.scores && !resume) await enter(current)
      else if (!resume) flushReviews()
    } catch (err) {
      form.querySelector('[role=alert]').textContent = err.message
    } finally {
      button.disabled = false
    }
  }
}
async function api(action, data) {
  let response = await fetch('/api/' + action, data ? {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrf
    },
    body: JSON.stringify(data)
  } : {})
  if (!paused && user && (response.status === 403 || response.status === 401)) {
    pause();
    throw Error('Sign in again and retry.')
  }
  if (!user && response.status === 403) {
    await api('session');
    throw Error('Sign-in refreshed. Please try again.')
  }
  if (response.status === 413) throw Error('Workspace is too large.')
  let result = await response.json().catch(() => ({
    error: 'Server error. Try again.'
  }))
  if (!response.ok) throw Object.assign(Error(result.error || 'Request failed'), {
    status: response.status
  })
  if (result.csrf && (!user || result.user === user)) {
    csrf = result.csrf;
    hosted = result.invite;
    document.body.classList.toggle("hosted", hosted)
  }
  return result
}

function authForm(action) {
  const signup = action === 'register',
    reset = action === 'recover',
    title = signup ? 'Create account' : reset ? 'Reset password' : 'Welcome back'
  $('login').innerHTML = `<form id="loginForm"><h1>${title}</h1><p>${signup?'Create your private workspace.':reset?'Use your single-use recovery code.':'Sign in to your deal workspace.'}</p>
 ${signup&&hosted?'<label>Invitation code<input type="password" name="invite" required autocomplete="off"></label>':''}<label>Username<input name="username" required autocomplete="username" maxlength="40" minlength="3" pattern="[a-zA-Z0-9_.\\-]{3,40}" placeholder="Your username"></label>${signup?'<small>3–40 letters, numbers, dots, dashes or underscores</small>':''}
 ${reset?'<label>Recovery code<input name="token" required autocomplete="off"></label>':''}
 <label>${reset?'New password':'Password'}<input type="password" name="password" autocomplete="${signup||reset?'new':'current'}-password" required minlength="${signup||reset?15:1}" maxlength="128" placeholder="${reset||signup?'At least 15 characters':'Enter your password'}"></label>
 ${signup||reset?'<label>Confirm password<input type="password" name="confirm" required autocomplete="new-password"></label>':'<button type="button" class="link" data-auth="recover">Forgot password?</button>'}
 <p role="alert"></p><button class="primary">${signup||reset?title:'Sign in'} ${icon('arrow')}</button>
 <div class="alt">${signup||reset?'Already have an account?':'New to Revisit?'} <button class="link" type="button" data-auth="${signup||reset?'login':'register'}">${signup||reset?'Sign in':'Create account'}</button></div><p><a href="/demo/">Try the fictional demo without signing in</a></p></form>`
  $('login').querySelectorAll('[data-auth]').forEach(b => b.onclick = () => authForm(b.dataset.auth))
  $('loginForm').onsubmit = async e => {
    e.preventDefault()
    const f = e.target,
      payload = Object.fromEntries(new FormData(f)),
      b = f.querySelector('.primary')
    try {
      if ('confirm' in payload && payload.password !== payload.confirm) throw Error('Passwords must match.')
      b.disabled = true
      delete payload.confirm
      let res = await api(action, payload)
      await enter(res)
    } catch (err) {
      f.querySelector('[role=alert]').textContent = err.message
    } finally {
      b.disabled = false
    }
  }
}

function recovery(code) {
  return new Promise(resolve => {
    modal('Save your recovery code', `<p>Save the single-use code for <b>${esc(user)}</b> in a password manager. This replaces your previous code.</p><code>${esc(code)}</code><button class="primary" id="acknowledge">I’ve saved it</button>`)
    const panel = $('modal')
    panel.querySelector('[data-act=close]').remove()
    panel.oncancel = e => e.preventDefault()
    $('acknowledge').onclick = () => {
      panel.oncancel = null
      panel.close()
      panel.replaceChildren()
      resolve()
    }
    $('acknowledge').focus()
  })
}
async function enter(res) {
  user = res.user
  if (!user) {
    authForm('login');
    return
  }
  arm(res.remaining)
  $('login').innerHTML = '<p>Opening workspace…</p>'
  if (res.code) await recovery(res.code)
  demo = sessionStorage.getItem('mode:' + user) !== 'private'
  try {
    await loadSpace(demo)
    $('login').replaceChildren()
    document.body.classList.add('signed')
  } catch (err) {
    if (!paused) $('login').innerHTML = '<p>Could not open workspace. Your account is saved.</p><button data-act="reload">Retry</button><button data-act="logout">Sign out</button>'
  }
}
