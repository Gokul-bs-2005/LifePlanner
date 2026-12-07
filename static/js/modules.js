let prodChartInstance = null;
let timeChartInstance = null;
let finChartInstance = null;
let calendarMode = 'daily';

async function loadTasks() {
  const data = await apiFetch('/api/tasks');
  const container = document.getElementById('tasksContainer');
  const renderList = (title, items, badgeCls) => `
    <div class="surface-card mb-3">
      <h6 class="fw-bold mb-2">${title} <span class="badge ${badgeCls}">${items.length}</span></h6>
      ${items.map(t => `
        <div class="d-flex justify-content-between align-items-center py-2 border-bottom">
          <div>
            <div class="fw-semibold">${t.title} <span class="badge bg-light text-dark border ms-1">${t.category}</span></div>
            <small class="text-muted">${t.ai_reason || ''} ${t.due_date ? ' | Due: ' + formatTime12h(t.due_date) : ''}</small>
          </div>
          <div class="d-flex gap-1">
            ${t.status !== 'Completed' ? `<button class="btn btn-sm btn-outline-success" onclick="completeTaskUI(${t.id})"><i class="fa-solid fa-check"></i></button>` : ''}
            <button class="btn btn-sm btn-outline-danger" onclick="deleteTaskUI(${t.id})"><i class="fa-solid fa-trash"></i></button>
          </div>
        </div>`).join('') || '<p class="text-muted small mb-0">None.</p>'}
    </div>`;
  container.innerHTML = renderList('Overdue Tasks', data.overdue, 'bg-danger')
    + renderList('AI-Prioritized Pending Tasks', data.pending, 'bg-primary')
    + renderList('Completed History', data.completed, 'bg-success');
}

async function createTaskUI() {
  const title = document.getElementById('taskTitle').value.trim();
  if (!title) return;
  await apiFetch('/api/tasks', {
    method: 'POST',
    body: JSON.stringify({
      title,
      category: document.getElementById('taskCategory').value,
      priority: document.getElementById('taskPriority').value,
      due_date: document.getElementById('taskDue').value || null,
      estimated_minutes: Number(document.getElementById('taskMins').value || 45)
    })
  });
  document.getElementById('taskTitle').value = '';
  loadTasks();
  loadBriefing();
}

async function completeTaskUI(id) {
  await apiFetch(`/api/tasks/${id}`, { method: 'PATCH', body: JSON.stringify({ status: 'Completed' }) });
  loadTasks();
  loadBriefing();
}

async function deleteTaskUI(id) {
  if (!confirm('Delete this task?')) return;
  await apiFetch(`/api/tasks/${id}`, { method: 'DELETE' });
  loadTasks();
  loadBriefing();
}

function setCalendarView(mode, btn) {
  calendarMode = mode;
  btn.parentElement.querySelectorAll('button').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  loadCalendar();
}

async function loadCalendar() {
  const data = await apiFetch('/api/calendar/events');
  const todayStr = new Date().toISOString().slice(0, 10);
  let events = data.events || [];
  if (calendarMode === 'daily') {
    events = events.filter(e => e.start_datetime.startsWith(todayStr));
  }
  document.getElementById('calendarEventsList').innerHTML = `<h6 class="fw-bold mb-2">Events (${calendarMode})</h6>` + (
    events.map(e => `
      <div class="d-flex justify-content-between align-items-center py-2 border-bottom">
        <div>
          <strong>${e.title}</strong> <span class="badge bg-info text-dark">${e.event_type}</span>
          <div class="small text-muted">${formatTime12h(e.start_datetime)} – ${formatTime12h(e.end_datetime)}</div>
        </div>
        <button class="btn btn-sm btn-outline-danger" onclick="deleteEventUI(${e.id})"><i class="fa-solid fa-trash"></i></button>
      </div>`).join('') || '<p class="text-muted small mb-0">No events in this view.</p>'
  );
  document.getElementById('remindersList').innerHTML = `<h6 class="fw-bold mb-2">Reminders</h6>` + (
    (data.reminders || []).map(r => `
      <div class="d-flex justify-content-between align-items-center py-2 border-bottom small">
        <div><strong>${r.title}</strong><div class="text-muted">${formatTime12h(r.remind_at)}</div></div>
        ${r.is_completed ? '<span class="badge bg-success">Done</span>' : `<button class="btn btn-sm btn-outline-success py-0" onclick="completeReminderUI(${r.id})">Done</button>`}
      </div>`).join('') || '<p class="text-muted small mb-0">No reminders.</p>'
  );
}

async function createEventUI() {
  const title = document.getElementById('evTitle').value.trim();
  const start = document.getElementById('evStart').value;
  const end = document.getElementById('evEnd').value;
  if (!title || !start || !end) return;
  const res = await apiFetch('/api/calendar/events', {
    method: 'POST',
    body: JSON.stringify({ title, event_type: document.getElementById('evType').value, start_datetime: start, end_datetime: end })
  });
  const alertEl = document.getElementById('calendarConflictAlert');
  if (res.has_conflict) {
    const alts = (res.suggested_alternatives || []).map(a => a.label).join(', ');
    alertEl.textContent = `Schedule conflict detected! Suggested free slots: ${alts}`;
    alertEl.classList.remove('d-none');
  } else {
    alertEl.classList.add('d-none');
  }
  document.getElementById('evTitle').value = '';
  loadCalendar();
  loadBriefing();
}

async function deleteEventUI(id) {
  await apiFetch(`/api/calendar/events/${id}`, { method: 'DELETE' });
  loadCalendar();
  loadBriefing();
}

async function completeReminderUI(id) {
  await apiFetch(`/api/reminders/${id}/complete`, { method: 'POST' });
  loadCalendar();
  loadBriefing();
}

async function loadGoals() {
  const data = await apiFetch('/api/goals');
  document.getElementById('goalsList').innerHTML = (data.goals || []).map(g => `
    <div class="col-md-6">
      <div class="surface-card">
        <div class="d-flex justify-content-between"><strong>${g.title}</strong><span class="badge bg-primary">${g.horizon}</span></div>
        <div class="progress my-2" style="height:8px;"><div class="progress-bar bg-success" style="width:${g.progress_pct}%"></div></div>
        <div class="d-flex justify-content-between align-items-center small">
          <span>${g.progress_pct}% complete</span>
          <div class="d-flex gap-1">
            <button class="btn btn-sm btn-outline-success py-0" onclick="bumpGoal(${g.id}, ${Math.min(100, g.progress_pct + 20)})">+20%</button>
            <button class="btn btn-sm btn-outline-danger py-0" onclick="deleteGoal(${g.id})"><i class="fa-solid fa-trash"></i></button>
          </div>
        </div>
      </div>
    </div>`).join('') || '<div class="col-12 text-muted">No goals yet.</div>';
}

async function createGoalUI() {
  const title = document.getElementById('goalTitle').value.trim();
  if (!title) return;
  await apiFetch('/api/goals', {
    method: 'POST',
    body: JSON.stringify({
      title,
      horizon: document.getElementById('goalHorizon').value,
      target_date: document.getElementById('goalTargetDate').value || null
    })
  });
  document.getElementById('goalTitle').value = '';
  loadGoals();
}

async function bumpGoal(id, pct) {
  await apiFetch(`/api/goals/${id}`, { method: 'PATCH', body: JSON.stringify({ progress_pct: pct, status: pct >= 100 ? 'Completed' : 'Active' }) });
  loadGoals();
}

async function deleteGoal(id) {
  await apiFetch(`/api/goals/${id}`, { method: 'DELETE' });
  loadGoals();
}

async function loadHabits() {
  const data = await apiFetch('/api/habits');
  document.getElementById('habitsList').innerHTML = (data.habits || []).map(h => `
    <div class="col-md-4">
      <div class="surface-card">
        <div class="d-flex justify-content-between"><strong>${h.name}</strong><span class="badge bg-warning text-dark"><i class="fa-solid fa-fire"></i> ${h.current_streak}d</span></div>
        <div class="small text-muted my-2">Best streak: ${h.best_streak} days | ${h.target_minutes} min</div>
        <div class="d-flex gap-2">
          <button class="btn btn-sm ${h.completed_today ? 'btn-success' : 'btn-outline-success'} flex-grow-1" onclick="checkinHabit(${h.id})">
            ${h.completed_today ? 'Checked In Today' : 'Check In'}
          </button>
          <button class="btn btn-sm btn-outline-danger" onclick="deleteHabit(${h.id})"><i class="fa-solid fa-trash"></i></button>
        </div>
      </div>
    </div>`).join('') || '<div class="col-12 text-muted">No habits yet.</div>';
}

async function createHabitUI() {
  const name = document.getElementById('habitName').value.trim();
  if (!name) return;
  await apiFetch('/api/habits', {
    method: 'POST',
    body: JSON.stringify({ name, preferred_time: document.getElementById('habitTime').value, target_minutes: Number(document.getElementById('habitMins').value || 30) })
  });
  document.getElementById('habitName').value = '';
  loadHabits();
}

async function checkinHabit(id) {
  await apiFetch(`/api/habits/${id}/checkin`, { method: 'POST' });
  loadHabits();
}

async function deleteHabit(id) {
  await apiFetch(`/api/habits/${id}`, { method: 'DELETE' });
  loadHabits();
}

async function loadFinance() {
  const data = await apiFetch('/api/finance');
  document.getElementById('finIncome').textContent = data.total_income.toLocaleString();
  document.getElementById('finExpense').textContent = data.total_expense.toLocaleString();
  document.getElementById('finSavings').textContent = data.net_savings.toLocaleString();

  const cats = Object.keys(data.by_category || {});
  const vals = Object.values(data.by_category || {});
  if (finChartInstance) finChartInstance.destroy();
  finChartInstance = new Chart(document.getElementById('financeChart'), {
    type: 'doughnut',
    data: { labels: cats, datasets: [{ data: vals, backgroundColor: ['#2563eb', '#7c3aed', '#0d9488', '#f59e0b', '#ef4444', '#64748b'] }] }
  });

  document.getElementById('financeDetails').innerHTML = `
    <h6 class="fw-bold">Budget Alerts & Recent Expenses</h6>
    ${(data.alerts || []).map(a => `<div class="alert alert-warning py-1 small">${a}</div>`).join('')}
    ${(data.suggestions || []).map(s => `<div class="alert alert-info py-1 small">${s}</div>`).join('')}
    <div class="small">${(data.recent_expenses || []).map(e => `<div class="d-flex justify-content-between py-1 border-bottom"><span>${e.title} (${e.category})</span><strong>${e.amount}</strong></div>`).join('')}</div>
  `;
}

async function addExpenseUI() {
  const title = document.getElementById('expTitle').value.trim();
  const amount = Number(document.getElementById('expAmt').value || 0);
  if (!title || amount <= 0) return;
  await apiFetch('/api/finance/expense', { method: 'POST', body: JSON.stringify({ title, category: document.getElementById('expCat').value, amount }) });
  document.getElementById('expTitle').value = '';
  document.getElementById('expAmt').value = '';
  loadFinance();
}

async function addIncomeUI() {
  const source = document.getElementById('incSource').value.trim();
  const amount = Number(document.getElementById('incAmt').value || 0);
  if (!source || amount <= 0) return;
  await apiFetch('/api/finance/income', { method: 'POST', body: JSON.stringify({ source, amount }) });
  document.getElementById('incSource').value = '';
  document.getElementById('incAmt').value = '';
  loadFinance();
}

async function loadInsights() {
  const data = await apiFetch('/api/insights');
  if (prodChartInstance) prodChartInstance.destroy();
  prodChartInstance = new Chart(document.getElementById('productivityChart'), {
    type: 'bar',
    data: { labels: data.daily_trend.labels, datasets: [{ label: 'Completed', data: data.daily_trend.completed_counts, backgroundColor: '#2563eb' }] }
  });

  if (timeChartInstance) timeChartInstance.destroy();
  timeChartInstance = new Chart(document.getElementById('timeDistChart'), {
    type: 'pie',
    data: { labels: Object.keys(data.time_distribution), datasets: [{ data: Object.values(data.time_distribution), backgroundColor: ['#7c3aed', '#0d9488', '#2563eb', '#f59e0b', '#ec4899'] }] }
  });

  document.getElementById('insightsRecommendations').innerHTML = `<h6 class="fw-bold">AI Recommendations (Data-Backed)</h6>`
    + (data.recommendations || []).map(r => `<div class="small py-1">&bull; ${r}</div>`).join('');

  const rev = await apiFetch('/api/weekly-review');
  const rep = rev.report?.report || {};
  document.getElementById('weeklyReviewCard').innerHTML = `
    <h6 class="fw-bold">Weekly Life Review (${rev.report.week_start} to ${rev.report.week_end})</h6>
    <div class="small"><strong>Completed:</strong> ${rep.what_was_completed || ''}</div>
    <div class="small"><strong>Missed:</strong> ${rep.what_was_missed || ''}</div>
    <div class="small"><strong>Improved:</strong> ${(rep.what_improved || []).join(', ')}</div>
  `;
}

async function generateWeeklyReviewUI() {
  await apiFetch('/api/weekly-review', { method: 'POST' });
  loadInsights();
}

async function saveProfileUI() {
  const modes = Array.from(document.querySelectorAll('.life-mode-cb:checked')).map(c => c.value);
  await apiFetch('/api/profile', {
    method: 'PUT',
    body: JSON.stringify({
      full_name: document.getElementById('profName').value,
      occupation: document.getElementById('profOcc').value,
      life_modes: modes
    })
  });
  alert('Profile & Life Modes saved!');
}

async function loadMemories() {
  const data = await apiFetch('/api/memories');
  document.getElementById('memoriesList').innerHTML = (data.memories || []).map(m => `
    <div class="d-flex justify-content-between align-items-center py-1 border-bottom small">
      <div><strong>${m.key}:</strong> ${m.value}</div>
      <button class="btn btn-sm btn-link text-danger p-0" onclick="deleteMemoryUI(${m.id})"><i class="fa-solid fa-trash"></i></button>
    </div>`).join('') || '<p class="text-muted small">No memories stored yet.</p>';
}

async function addMemoryUI() {
  const key = document.getElementById('memKey').value.trim();
  const value = document.getElementById('memVal').value.trim();
  if (!key || !value) return;
  await apiFetch('/api/memories', { method: 'POST', body: JSON.stringify({ key, value }) });
  document.getElementById('memKey').value = '';
  document.getElementById('memVal').value = '';
  loadMemories();
}

async function deleteMemoryUI(id) {
  await apiFetch(`/api/memories/${id}`, { method: 'DELETE' });
  loadMemories();
}

async function saveSettingsUI() {
  applyAppearanceSettings(true);
  saveAssistantVoice();
  await apiFetch('/api/profile', {
    method: 'PUT',
    body: JSON.stringify({
      wake_time: document.getElementById('setWake').value,
      sleep_time: document.getElementById('setSleep').value,
      work_start: document.getElementById('setWorkStart').value,
      work_end: document.getElementById('setWorkEnd').value,
      daily_travel_minutes: Number(document.getElementById('setTravel').value || 0),
      energy_level: document.getElementById('setEnergy').value,
      auto_speak: document.getElementById('setAutoSpeak').checked
    })
  });
  window.LIFEPILOT_AUTO_SPEAK = document.getElementById('setAutoSpeak').checked;
  alert('Settings saved!');
  loadBriefing();
}
