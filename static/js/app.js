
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
    const err = new Error(
      'Cannot reach the server. Check your connection.'
    );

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

function formatNotificationDate(value) {
  if (!value) return '';

  const date = new Date(value.replace(' ', 'T') + 'Z');

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString();
}

// Adds a normal Notifications sidebar link without a bell or popup.
function addNotificationLink(nav) {
  const link = el('a', 'Notifications', 'sidebar-link');

  link.href = '/notifications';

  if (location.pathname === '/notifications') {
    link.setAttribute('aria-current', 'page');
  }

  nav.appendChild(link);

  async function updateUnreadCount() {
    try {
      const data = await api('/api/my-notifications');
      const notifications = data.notifications || [];

      const unread = notifications.filter(
        item => Number(item.is_read) === 0
      ).length;

      const oldCount = link.querySelector('.notification-count');

      if (oldCount) {
        oldCount.remove();
      }

      if (unread > 0) {
        const count = el(
          'span',
          unread > 99 ? '99+' : String(unread),
          'notification-count'
        );

        link.appendChild(count);
      }
    } catch (err) {
      console.error(
        'Unable to load notification count:',
        err
      );
    }
  }

  updateUnreadCount();
}

async function loadNav() {
  const nav = document.getElementById('nav-links');

  if (!nav) return null;

  // Prevent multiple calls from adding duplicate links.
  if (nav.dataset.loading === 'true') {
    return null;
  }

  nav.dataset.loading = 'true';

  let user = null;

  try {
    user = await api('/api/auth/me');
  } catch (e) {
    user = null;
  }

  nav.replaceChildren();

  const add = (href, label) => {
    const a = el('a', label, 'sidebar-link');

    a.href = href;

    if (href === location.pathname) {
      a.setAttribute('aria-current', 'page');
    }

    nav.appendChild(a);
  };

  // Navigation for users who are not logged in.
  if (!user) {
    add('/login', 'Login');
    add('/register', 'Register');
  } else if (user.role === 'applicant') {
    // Applicant navigation.
    add('/applicant-dashboard', 'Dashboard');
    add('/apply', 'My Application');

    addNotificationLink(nav);
  } else {
    // Committee and coordinator navigation.
    add('/dashboard', 'Dashboard');
    add('/pipeline', 'Pipeline');

    if (
      user.role === 'committee' ||
      user.role === 'coordinator'
    ) {
      add('/audit-trail', 'Audit Trail');
    }
  }

  // Shared navigation links.
  add('/architecture', 'Architecture');
  add('/compare', 'Compare');

  // Logout button for logged-in users.
  if (user) {
    const out = el('button', 'Logout', 'sidebar-link');

    out.type = 'button';
    out.title = 'Signed in as ' + user.name;

    out.addEventListener('click', async () => {
      try {
        await api('/api/auth/logout', {
          method: 'POST'
        });
      } catch (e) {
        // Continue to login even if logout request fails.
      }

      location.href = '/login';
    });

    nav.appendChild(out);
  }

  nav.dataset.loading = 'false';

  return user;
}

// Redirect users to the correct dashboard after login or registration.
function goHome(user) {
  if (!user) {
    location.href = '/login';
    return;
  }

  location.href =
    user.role === 'applicant'
      ? '/applicant-dashboard'
      : '/dashboard';
}
