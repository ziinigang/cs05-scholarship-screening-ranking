// Shared helpers for every page.

async function api(path, options = {}) {
  const init = { credentials: 'same-origin', ...options };

  if (init.body && !(init.body instanceof FormData)) {
    init.headers = { 'Content-Type': 'application/json', ...(init.headers || {}) };
    init.body = JSON.stringify(init.body);
  }

  let res;
  try {
    res = await fetch(path, init);
  } catch (e) {
    const err = new Error('Cannot reach the server. Check your connection and try again.');
    err.status = 0;
    throw err;
  }

  let data = null;
  if (res.status !== 204) {
    try { data = await res.json(); } catch (e) { data = null; }
  }

  if (!res.ok) {
    const err = new Error((data && data.error) || 'Something went wrong. Please try again.');
    err.status = res.status;
    throw err;
  }
  return data;
}

// Current user or null (no error when signed out).
async function currentUser() {
  try { return await api('/api/auth/me'); } catch (e) { return null; }
}

function show(node, text, kind) {
  if (!node) return;
  node.textContent = text || '';
  node.className = text ? 'msg ' + (kind || 'info') : '';
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function svgIcon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(ns, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.appendChild(use);
  return svg;
}

function toast(text, kind) {
  const zone = document.getElementById('toasts');
  if (!zone) return;
  const t = el('div', text, 'toast' + (kind === 'error' ? ' error' : ''));
  zone.appendChild(t);
  setTimeout(() => t.remove(), 4200);
}

const peso = v => '₱' + Number(v || 0).toLocaleString('en-PH', { maximumFractionDigits: 0 });
const num2 = v => (v === null || v === undefined || v === '' || !Number.isFinite(Number(v)))
  ? '-' : Number(v).toFixed(2);

function formatDate(value) {
  if (!value) return '';
  const d = new Date(String(value).length <= 10 ? value + 'T00:00:00' : value.replace(' ', 'T') + 'Z');
  if (Number.isNaN(d.getTime())) return value;
  return String(value).length <= 10
    ? d.toLocaleDateString('en-PH', { year: 'numeric', month: 'short', day: 'numeric' })
    : d.toLocaleString('en-PH', { dateStyle: 'medium', timeStyle: 'short' });
}
const formatNotificationDate = formatDate;

function daysLeft(deadline) {
  if (!deadline) return null;
  const end = new Date(deadline + 'T23:59:59');
  return Math.ceil((end - new Date()) / 86400000);
}

// Badges ---------------------------------------------------------------
const SCHOLARSHIP_STATUS_CLASS = { 'Available': 's-available', 'Full Slots': 's-full', 'Closed': 's-closed' };
const TRACKING_CLASS = {
  'Pending': 't-pending', 'Under Review': 't-under-review', 'Approved': 't-approved',
  'Rejected': 't-rejected', 'Waitlisted': 't-waitlisted'
};
const DECISION_LABELS = { approve: 'Approved', reject: 'Rejected', hold: 'On Hold', waitlist: 'Waitlisted' };
const SCREENING_LABELS = { eligible: 'Eligible', ineligible: 'Not eligible', pending: 'Pending' };

function scholarshipBadge(status) {
  return el('span', status, 'badge ' + (SCHOLARSHIP_STATUS_CLASS[status] || ''));
}
function trackingBadge(status) {
  return el('span', status, 'badge ' + (TRACKING_CLASS[status] || ''));
}

function slotMeter(approved, slots) {
  const wrap = el('div');
  const label = el('div', undefined, 'meter-label');
  label.append(el('span', approved + ' of ' + slots + ' slots filled'),
               el('span', Math.max(0, slots - approved) + ' left'));
  const meter = el('div', undefined, 'meter' + (approved >= slots ? ' full' : ''));
  const fill = el('span');
  fill.style.width = Math.min(100, slots ? (approved / slots) * 100 : 0) + '%';
  meter.append(fill);
  wrap.append(label, meter);
  return wrap;
}

function emptyState(title, text, iconName) {
  const box = el('div', undefined, 'empty');
  box.append(svgIcon(iconName || 'info'), el('h3', title), el('p', text));
  return box;
}

// Scholarship card used on the landing and listing pages.
function fundingBadge(p) {
  const label = p.funding_type === 'public' ? 'Public' :
    p.funding_type === 'private' ? 'Private' : 'Funding to confirm';
  return el('span', label, 'badge plain ' + (p.funding_type ? 'gold' : 'wait'));
}

function coverageLabel(p) {
  if (p.coverage === 'nationwide') return 'Nationwide';
  if (['province', 'municipality'].includes(p.coverage)) {
    const name = p.coverage === 'province' ? p.coverage_province + ' province' :
      [p.coverage_municipality, p.coverage_province || p.coverage_region].filter(Boolean).join(', ');
    return name + (p.coverage_code ? '' : ' (location to confirm)');
  }
  return 'Coverage to be confirmed';
}

function programCard(p, canApply = true) {
  const card = el('article', undefined, 'program-card');
  const top = el('div', undefined, 'row-between');
  top.append(el('span', p.sponsor, 'tag'), scholarshipBadge(p.status));
  top.append(fundingBadge(p));
  const h = el('h3'); const a = el('a', p.title); a.href = '/scholarships/' + p.id; h.append(a);
  const meta = el('div', undefined, 'program-meta');
  const left = daysLeft(p.deadline);
  [['cap', 'GWA ' + num2(p.max_gwa) + ' or better'], ['wallet', 'Up to ' + peso(p.income_ceiling)],
   ['calendar', left === null ? 'No deadline' : (left >= 0 ? left + ' days left' : 'Deadline passed')], ['users', p.applicants + ' applied']]
    .forEach(([ic, text]) => { const d = el('div'); d.append(svgIcon(ic), el('span', text)); meta.append(d); });
  const actions = el('div', undefined, 'program-actions');
  const view = el('a', 'Details', 'btn btn-outline btn-sm'); view.href = '/scholarships/' + p.id;
  const apply = el('a', p.status === 'Available' ? 'Apply' : p.status, 'btn btn-sm');
  if (p.status === 'Available') { apply.href = '/apply?scholarship=' + p.id; }
  else { apply.setAttribute('aria-disabled', 'true'); apply.classList.add('btn-ghost'); }
  actions.append(view);
  if (canApply) actions.append(apply);
  card.append(top, h, el('div', coverageLabel(p), 'hint'), meta, slotMeter(p.approved, p.slots), actions);
  return card;
}

// Only allow same-site paths for ?next= redirects.
function safeNext(value) {
  return value && value.startsWith('/') && !value.startsWith('//') && !/[\\\r\n\t]/.test(value) ? value : null;
}

function goHome(user) {
  if (!user) { location.href = '/login'; return; }
  location.href = user.role === 'applicant' ? '/applicant-dashboard' : '/dashboard';
}

function showVerificationStatus(node, mode) {
  if (mode === 'accepted') {
    show(node, 'Resend accepted the request. Check your inbox and spam folder for the latest link. It expires in 30 minutes. Delivery is unconfirmed.', 'info');
  } else if (mode === 'simulated') {
    show(node, 'Email simulated. No link was sent. Please ask the administrator to configure email or use a demo account.', 'info');
  } else {
    show(node, 'Email request failed. Try requesting a new link in a minute or contact the administrator.', 'error');
  }
}

const verifyPanel = document.getElementById('verify-panel');
const applicantAccount = verifyPanel ? api('/api/auth/me') : null;
if (verifyPanel) {
  const resend = document.getElementById('resend-link');
  const note = document.getElementById('verify-note');
  applicantAccount.then(user => { verifyPanel.hidden = user.email_verified; })
    .catch(err => { verifyPanel.hidden = false; show(note, err.message, 'error'); });
  resend.addEventListener('click', async () => {
    resend.disabled = true;
    show(note, 'Requesting a new link…');
    try {
      const result = await api('/api/auth/resend-verification', { method: 'POST' });
      showVerificationStatus(note, result.mode);
    } catch (err) {
      show(note, err.message, 'error');
    } finally {
      resend.disabled = false;
    }
  });
}

// Sidebar: unread notification count and logout ------------------------
async function updateUnreadCount() {
  const link = document.getElementById('nav-notifications');
  if (!link) return;
  try {
    const data = await api('/api/my-notifications');
    const unread = (data.notifications || []).filter(n => Number(n.is_read) === 0).length;
    const old = link.querySelector('.nav-count');
    if (old) old.remove();
    if (unread > 0) {
      const badge = el('span', unread > 99 ? '99+' : String(unread), 'nav-count');
      badge.setAttribute('aria-label', unread + ' unread');
      link.appendChild(badge);
    }
  } catch (err) { /* the count is optional */ }
}

document.addEventListener('DOMContentLoaded', () => {
  updateUnreadCount();
  const out = document.getElementById('logout');
  if (out) {
    out.addEventListener('click', async () => {
      try { await api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* continue */ }
      location.href = '/login';
    });
  }
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      const shell = document.getElementById('shell');
      if (shell) shell.classList.remove('nav-open');
    }
  });
});
