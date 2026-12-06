// Shared helpers for every page.
async function api(path, options = {}) {
  const init = { credentials: 'same-origin', ...options };
  if (init.body && !(init.body instanceof FormData)) {
    init.headers = { 'Content-Type': 'application/json', ...(init.headers || {}) };
    init.body = JSON.stringify(init.body);
  }
  let res;
  try { res = await fetch(path, init); }
  catch (e) { const err = new Error('Cannot reach the server. Check your connection.'); err.status = 0; throw err; }
  let data = null;
  if (res.status !== 204) { try { data = await res.json(); } catch (e) { data = null; } }
  if (!res.ok) {
    const err = new Error((data && data.error) || 'Something went wrong');
    err.status = res.status; throw err;
  }
  return data;
}

function show(el, text, kind) {            // kind: 'error' | 'ok' | '' (hides)
  el.textContent = text || '';
  el.className = text ? 'msg ' + kind : '';
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function loadNav() {
  const nav = document.getElementById('nav-links');
  let user = null;
  try { user = await api('/api/auth/me'); } catch (e) { user = null; }
  const add = (href, label) => { const a = el('a', label); a.href = href; nav.appendChild(a); };
  if (!user) { add('/login', 'Login'); add('/register', 'Register'); }
  else {
    if (user.role === 'applicant') add('/apply', 'My application');
    else { add('/dashboard', 'Rankings'); add('/pipeline', 'Pipeline'); }
    const out = el('button', 'Logout (' + user.name + ')', 'secondary');
    out.addEventListener('click', async () => { await api('/api/auth/logout', { method: 'POST' }); location.href = '/login'; });
    nav.appendChild(out);
  }
  add('/architecture', 'Architecture'); add('/compare', 'Compare');
  return user;
}

function goHome(user) { location.href = user.role === 'applicant' ? '/apply' : '/dashboard'; }
