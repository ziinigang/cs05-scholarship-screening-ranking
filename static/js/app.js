
// Shared helpers for every page.
async function api(path, options = {}) {
  const init = { credentials: 'same-origin', ...options };

  if (init.body && !(init.body instanceof FormData)) {
    init.headers = {
      'Content-Type': 'application/json',
      ...(init.headers || {})
    };
    init.body = JSON.stringify(init.body);
  }

  let res;

  try {
    res = await fetch(path, init);
  } catch (e) {
    const err = new Error('Cannot reach the server. Check your connection.');
    err.status = 0;
    throw err;
  }

  let data = null;

  if (res.status !== 204) {
    try {
      data = await res.json();
    } catch (e) {
      data = null;
    }
  }

  if (!res.ok) {
    const err = new Error(
      (data && data.error) || 'Something went wrong'
    );
    err.status = res.status;
    throw err;
  }

  return data;
}

function show(node, text, kind) {
  node.textContent = text || '';
  node.className = text ? 'msg ' + kind : '';
}

function el(tag, text, cls) {
  const node = document.createElement(tag);

  if (text !== undefined) {
    node.textContent = text;
  }

  if (cls) {
    node.className = cls;
  }

  return node;
}

async function loadNav() {
  const nav = document.getElementById('nav-links');

  let user = null;

  try {
    user = await api('/api/auth/me');
  } catch (e) {
    user = null;
  }

  nav.replaceChildren();

  const add = (href, label) => {
    const a = el('a', label);
    a.href = href;

    if (href === location.pathname) {
      a.setAttribute('aria-current', 'page');
    }

    nav.appendChild(a);
  };

  if (!user) {
    add('/login', 'Login');
    add('/register', 'Register');
  } else if (user.role === 'applicant') {
    add('/applicant-dashboard', 'Dashboard');
    add('/apply', 'My Application');
  } else {
    add('/dashboard', 'Dashboard');
    add('/pipeline', 'Pipeline');

    if (user.role === 'committee' || user.role === 'coordinator') {
      add('/audit-trail', 'Audit Trail');
    }
  }

  add('/architecture', 'Architecture');
  add('/compare', 'Compare');

  if (user) {
    const out = el('button', 'Logout', 'secondary');

    out.title = 'Signed in as ' + user.name;

    out.addEventListener('click', async () => {
      try {
        await api('/api/auth/logout', { method: 'POST' });
      } catch (e) {
        // Continue to login even if logout request fails.
      }

      location.href = '/login';
    });

    nav.appendChild(out);
  }

  return user;
}

function goHome(user) {
  if (!user) {
    location.href = '/login';
    return;
  }

  location.href = user.role === 'applicant'
    ? '/applicant-dashboard'
    : '/dashboard';
}
