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

function show(node, text, kind) {          // kind: 'error' | 'ok' | '' (hides)
  node.textContent = text || '';
  node.className = text ? 'msg ' + kind : '';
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
  nav.replaceChildren();                   // clear old links so repeated calls never duplicate them
  const add = (href, label) => {
    const a = el('a', label); a.href = href;
    if (href === location.pathname) a.setAttribute('aria-current', 'page');
    nav.appendChild(a);
  };
  if (!user) { add('/login', 'Login'); add('/register', 'Register'); }
  else if (user.role === 'applicant') add('/apply', 'My application');
  else { add('/dashboard', 'Rankings'); add('/pipeline', 'Pipeline'); }
  add('/architecture', 'Architecture'); add('/compare', 'Compare');
  if (user) {
    const out = el('button', 'Logout', 'secondary');
    out.title = 'Signed in as ' + user.name;
    out.addEventListener('click', async () => {
      try { await api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* leave anyway */ }
      location.href = '/login';
    });
    nav.appendChild(out);
  }
  return user;
}

function goHome(user) { location.href = user.role === 'applicant' ? '/apply' : '/dashboard'; }