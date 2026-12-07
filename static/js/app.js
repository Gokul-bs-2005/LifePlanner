const CSRF_TOKEN = document.querySelector('meta[name="csrf-token"]')?.content || '';
const APPEARANCE_STORAGE_KEY = 'lifepilot-appearance';
let immediateAlertsChecked = false;

function formatTime12h(value) {
  const input = String(value || '').trim();
  const match = input.match(/^(?:(.*?)T|(\d{4}-\d{2}-\d{2})\s)?(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?$/);
  if (!match) return input;

  const hour = Number(match[3]);
  const minute = Number(match[4]);
  if (hour > 23 || minute > 59) return input;

  const clock = `${hour % 12 || 12}:${String(minute).padStart(2, '0')} ${hour < 12 ? 'AM' : 'PM'}`;
  const date = match[1] || match[2];
  return date ? `${date} ${clock}` : clock;
}

function getSavedAppearance() {
  try {
    const saved = JSON.parse(localStorage.getItem(APPEARANCE_STORAGE_KEY) || '{}');
    return saved && typeof saved === 'object' ? saved : {};
  } catch (error) {
    console.warn('Could not read saved appearance settings.', error);
    return {};
  }
}

function applyAppearanceSettings(save = false) {
  const root = document.documentElement;
  const paletteSelect = document.getElementById('accentPalette');
  const contrastSelect = document.getElementById('contrastMode');
  const colorInput = document.getElementById('customAccentColor');
  const saved = getSavedAppearance();
  const palette = paletteSelect?.value || saved.palette || 'blue';
  const contrast = contrastSelect?.value || saved.contrast || 'standard';
  const customColor = colorInput?.value || saved.customColor || '#2563eb';

  root.dataset.accent = palette;
  root.dataset.contrast = contrast;
  if (palette === 'custom' && /^#[0-9a-f]{6}$/i.test(customColor)) {
    root.style.setProperty('--accent-blue', customColor);
    root.style.setProperty('--context-heading', customColor);
    const channels = customColor.slice(1).match(/.{2}/g).map(channel => parseInt(channel, 16) / 255);
    const luminance = channels.map(value => (
      value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4
    )).reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
    root.style.setProperty('--accent-on-color', luminance > 0.45 ? '#172033' : '#ffffff');
  } else {
    root.style.removeProperty('--accent-blue');
    root.style.removeProperty('--context-heading');
    root.style.removeProperty('--accent-on-color');
  }

  if (save) {
    try {
      localStorage.setItem(APPEARANCE_STORAGE_KEY, JSON.stringify({ palette, contrast, customColor }));
    } catch (error) {
      console.warn('Could not save appearance settings.', error);
    }
  }
}

function initializeAppearanceSettings() {
  const saved = getSavedAppearance();
  const paletteSelect = document.getElementById('accentPalette');
  const contrastSelect = document.getElementById('contrastMode');
  const colorInput = document.getElementById('customAccentColor');
  if (paletteSelect) paletteSelect.value = saved.palette || 'blue';
  if (contrastSelect) contrastSelect.value = saved.contrast || 'standard';
  if (colorInput && /^#[0-9a-f]{6}$/i.test(saved.customColor || '')) colorInput.value = saved.customColor;
  applyAppearanceSettings();
}

function updateAppearancePreview() {
  applyAppearanceSettings(true);
}

function selectCustomAccent() {
  const paletteSelect = document.getElementById('accentPalette');
  if (paletteSelect) paletteSelect.value = 'custom';
  updateAppearancePreview();
}

async function apiFetch(url, options = {}) {
  const headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
  if (options.method && options.method !== 'GET' && !(options.body instanceof FormData)) {
    headers['X-CSRF-Token'] = CSRF_TOKEN;
  } else if (options.body instanceof FormData) {
    delete headers['Content-Type'];
    headers['X-CSRF-Token'] = CSRF_TOKEN;
  }
  const resp = await fetch(url, Object.assign({}, options, { headers }));
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

function toggleSidebar() {
  document.getElementById('leftSidebar').classList.toggle('collapsed');
}

function toggleRightPanel() {
  document.getElementById('rightPanel').classList.toggle('collapsed');
}

function toggleContextSection(button) {
  const section = button.closest('.context-section');
  const panel = document.getElementById(button.getAttribute('aria-controls'));
  if (!section || !panel) return;

  const expanded = button.getAttribute('aria-expanded') === 'true';
  button.setAttribute('aria-expanded', String(!expanded));
  panel.setAttribute('aria-hidden', String(expanded));
  section.classList.toggle('is-collapsed', expanded);
}

function switchView(viewName, btnEl) {
  document.querySelectorAll('.app-view').forEach(el => el.classList.add('d-none'));
  const target = document.getElementById(`view-${viewName}`);
  if (target) target.classList.remove('d-none');

  document.querySelectorAll('.nav-item-btn').forEach(b => b.classList.remove('active'));
  if (btnEl) btnEl.classList.add('active');
  document.getElementById('activeViewTitle').textContent = btnEl ? btnEl.textContent.trim() : viewName;

  if (viewName === 'planner') loadDailyPlan();
  if (viewName === 'tasks') loadTasks();
  if (viewName === 'calendar') loadCalendar();
  if (viewName === 'goals') loadGoals();
  if (viewName === 'habits') loadHabits();
  if (viewName === 'finance') loadFinance();
  if (viewName === 'insights') loadInsights();
  if (viewName === 'profile') loadMemories();
}

async function loadBriefing() {
  const checkImmediateAlerts = !immediateAlertsChecked;
  try {
    const data = await apiFetch('/api/briefing');
    if (checkImmediateAlerts) {
      immediateAlertsChecked = true;
      showImmediateAlerts(data.immediate_alerts || []);
    }
    document.getElementById('briefingGreeting').textContent = data.greeting;
    document.getElementById('briefingFocus').textContent =
      'One small win can change the whole mood of your day.';

    document.getElementById('ctxDate').textContent = data.today_date;
    document.getElementById('ctxProgressLabel').textContent = `${data.progress_pct}%`;
    document.getElementById('ctxProgressBar').style.width = `${data.progress_pct}%`;

    const acts = (data.schedule?.activities || []).slice(0, 6);
    document.getElementById('ctxSchedule').innerHTML = acts.length
      ? acts.map(a => `<div class="context-item context-schedule-item"><span>${formatTime12h(a.start_time)} ${a.title}</span><span class="badge context-status-badge">${a.status}</span></div>`).join('')
      : '<span class="context-empty">No schedule generated yet.</span>';

    document.getElementById('ctxTasks').innerHTML = (data.pending_tasks || []).slice(0, 5)
      .map(t => `<div class="context-item context-task-item"><span class="badge bg-${t.priority === 'Critical' ? 'danger' : (t.priority === 'High' ? 'warning text-dark' : 'secondary')} me-1">${t.priority}</span><span>${t.title}</span></div>`).join('') || '<span class="context-empty">All caught up!</span>';

    document.getElementById('ctxDeadlines').innerHTML = (data.upcoming_deadlines || []).length
      ? data.upcoming_deadlines.map(d => `<div class="context-item context-deadline-item"><i class="fa-solid fa-clock"></i><span>${d.title} (${d.hours_left}h left)</span></div>`).join('')
      : '<span class="context-empty">No urgent deadlines in next 48h.</span>';

    document.getElementById('ctxReminders').innerHTML = (data.reminders || []).length
      ? data.reminders.map(r => `<div class="context-item context-reminder-item"><i class="fa-solid fa-bell"></i><span>${r.title}</span></div>`).join('')
      : '<span class="context-empty">No active reminders.</span>';

    const badge = document.getElementById('notifBadge');
    if (data.unread_notifications > 0) {
      badge.textContent = data.unread_notifications;
      badge.classList.remove('d-none');
    } else {
      badge.classList.add('d-none');
    }
  } catch (e) {
    console.error('Briefing error:', e);
  }
}

function showImmediateAlerts(alerts) {
  if (!alerts.length) return;

  const list = document.getElementById('urgentAlertList');
  list.replaceChildren();
  alerts.forEach(alert => {
    const item = document.createElement('div');
    item.className = 'urgent-alert-item';

    const heading = document.createElement('div');
    heading.className = 'urgent-alert-heading';

    const title = document.createElement('strong');
    title.textContent = alert.title;

    const priority = document.createElement('span');
    priority.className = `urgent-alert-priority priority-${String(alert.priority).toLowerCase()}`;
    priority.textContent = alert.priority;

    const reason = document.createElement('span');
    reason.className = 'urgent-alert-reason';
    reason.textContent = alert.reason;

    heading.append(title, priority);
    item.append(heading, reason);
    list.appendChild(item);
  });

  bootstrap.Modal.getOrCreateInstance(document.getElementById('urgentAlertModal')).show();
}

function openUrgentTasks() {
  const tasksButton = document.querySelector('.nav-item-btn[data-view="tasks"]');
  bootstrap.Modal.getInstance(document.getElementById('urgentAlertModal'))?.hide();
  switchView('tasks', tasksButton);
  tasksButton?.focus();
}

async function changeLanguage(lang) {
  window.LIFEPILOT_LANG = lang;
  await apiFetch('/api/profile', { method: 'PUT', body: JSON.stringify({ preferred_language: lang }) });
  loadBriefing();
}

async function openNotifications() {
  const data = await apiFetch('/api/notifications');
  const body = document.getElementById('notifModalBody');
  body.innerHTML = (data.notifications || []).length
    ? data.notifications.map(n => `<div class="p-2 border-bottom"><strong>${n.title}</strong><div class="small text-muted">${n.message}</div></div>`).join('')
    : '<p class="text-muted mb-0">No notifications.</p>';
  new bootstrap.Modal(document.getElementById('notifModal')).show();
  await apiFetch('/api/notifications', { method: 'POST' });
  document.getElementById('notifBadge').classList.add('d-none');
}

async function toggleEmergencyMode() {
  const btn = document.getElementById('emergencyBtn');
  const enable = !btn.classList.contains('btn-danger');
  const res = await apiFetch('/api/agent/emergency-mode', { method: 'POST', body: JSON.stringify({ enabled: enable }) });
  btn.classList.toggle('btn-danger', res.emergency_mode);
  btn.classList.toggle('btn-outline-danger', !res.emergency_mode);
  loadBriefing();
  if (!document.getElementById('view-planner').classList.contains('d-none')) loadDailyPlan();
}

document.addEventListener('DOMContentLoaded', () => {
  const dateInput = document.getElementById('plannerDate');
  if (dateInput) {
    const localOffset = new Date().getTimezoneOffset() * 60000;
    dateInput.value = new Date(Date.now() - localOffset).toISOString().slice(0, 10);
  }
  initializeAppearanceSettings();
  loadBriefing();
  loadConversations();
});
