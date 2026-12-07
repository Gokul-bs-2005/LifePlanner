let draggedActivityId = null;
let editingActivityId = null;
let activitiesById = new Map();

function localPlannerDate() {
  const now = new Date();
  const localOffset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - localOffset).toISOString().slice(0, 10);
}

function goToToday() {
  document.getElementById('plannerDate').value = localPlannerDate();
  loadDailyPlan();
}

async function loadDailyPlan() {
  const dateVal = document.getElementById('plannerDate').value || localPlannerDate();
  const data = await apiFetch(`/api/planner/daily?date=${dateVal}`);
  const acts = data.schedule?.activities || [];
  activitiesById = new Map(acts.map(activity => [activity.id, activity]));
  const tbody = document.getElementById('plannerTableBody');
  tbody.innerHTML = acts.map(a => `
    <tr draggable="true" data-act-id="${a.id}" ondragstart="draggedActivityId=${a.id}" ondragover="event.preventDefault()" ondrop="dropReorder(${a.id})">
      <td class="text-nowrap fw-semibold">${formatTime12h(a.start_time)} – ${formatTime12h(a.end_time)}</td>
      <td>${a.title}</td>
      <td><span class="badge bg-light text-dark border">${a.category}</span></td>
      <td><span class="badge bg-${a.priority === 'High' || a.priority === 'Critical' ? 'danger' : (a.priority === 'Medium' ? 'primary' : 'secondary')}">${a.priority}</span></td>
      <td>
        <select class="form-select form-select-sm" style="width:auto;" onchange="updateActivityStatus(${a.id}, this.value)">
          ${['Pending', 'Completed', 'Partial', 'Skipped', 'Postponed'].map(st => `<option ${a.status === st ? 'selected' : ''}>${st}</option>`).join('')}
        </select>
      </td>
      <td>
        <button class="btn btn-sm btn-outline-primary py-0 me-1" onclick="editActivity(${a.id})" aria-label="Customize activity" title="Customize activity"><i class="fa-solid fa-pen"></i></button>
        <button class="btn btn-sm btn-outline-danger py-0" onclick="deleteActivity(${a.id})"><i class="fa-solid fa-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="6" class="text-center text-muted py-4">Your timetable is empty for this date. Add your first activity below.</td></tr>';
}

async function addManualActivity() {
  const dateVal = document.getElementById('plannerDate').value || localPlannerDate();
  const title = document.getElementById('newActTitle').value.trim();
  const startTime = document.getElementById('newActStart').value;
  const endTime = document.getElementById('newActEnd').value;
  if (!title) {
    document.getElementById('newActTitle').focus();
    return;
  }
  if (!startTime || !endTime || endTime <= startTime) {
    document.getElementById('newActEnd').setCustomValidity('End time must be after start time.');
    document.getElementById('newActEnd').reportValidity();
    document.getElementById('newActEnd').setCustomValidity('');
    return;
  }
  await apiFetch('/api/planner/activity', {
    method: 'POST',
    body: JSON.stringify({
      date: dateVal,
      title,
      category: document.getElementById('newActCategory').value.trim() || 'Personal',
      start_time: startTime,
      end_time: endTime,
      priority: document.getElementById('newActPriority').value
    })
  });
  document.getElementById('newActTitle').value = '';
  await loadDailyPlan();
  await loadBriefing();
}

function editActivity(actId) {
  const activity = activitiesById.get(actId);
  if (!activity) return;
  editingActivityId = actId;
  document.getElementById('editActTitle').value = activity.title;
  document.getElementById('editActStart').value = activity.start_time;
  document.getElementById('editActEnd').value = activity.end_time;
  document.getElementById('editActCategory').value = activity.category || '';
  document.getElementById('editActPriority').value = activity.priority;
  document.getElementById('editActivityError').classList.add('d-none');
  bootstrap.Modal.getOrCreateInstance(document.getElementById('editActivityModal')).show();
}

async function saveActivityChanges() {
  const title = document.getElementById('editActTitle').value.trim();
  const startTime = document.getElementById('editActStart').value;
  const endTime = document.getElementById('editActEnd').value;
  const errorEl = document.getElementById('editActivityError');
  errorEl.classList.add('d-none');
  if (!title || !startTime || !endTime || endTime <= startTime) {
    errorEl.textContent = 'Add a title and make sure the end time is after the start time.';
    errorEl.classList.remove('d-none');
    return;
  }

  try {
    await apiFetch(`/api/planner/activity/${editingActivityId}`, {
      method: 'PATCH',
      body: JSON.stringify({
        title,
        start_time: startTime,
        end_time: endTime,
        category: document.getElementById('editActCategory').value.trim() || 'Personal',
        priority: document.getElementById('editActPriority').value
      })
    });
    bootstrap.Modal.getInstance(document.getElementById('editActivityModal'))?.hide();
    await loadDailyPlan();
    await loadBriefing();
  } catch (error) {
    errorEl.textContent = error.message || 'Could not save this activity.';
    errorEl.classList.remove('d-none');
  }
}

async function updateActivityStatus(actId, status) {
  await apiFetch(`/api/planner/activity/${actId}`, { method: 'PATCH', body: JSON.stringify({ status }) });
  await loadBriefing();
}

async function deleteActivity(actId) {
  await apiFetch(`/api/planner/activity/${actId}`, { method: 'DELETE' });
  await loadDailyPlan();
  await loadBriefing();
}

async function dropReorder(targetId) {
  if (!draggedActivityId || draggedActivityId === targetId) return;
  const rows = Array.from(document.querySelectorAll('#plannerTableBody tr'));
  const targetRow = rows.find(r => Number(r.dataset.actId) === targetId);
  const dragRow = rows.find(r => Number(r.dataset.actId) === draggedActivityId);
  if (targetRow && dragRow) {
    const targetTime = targetRow.children[0].textContent.split('–')[0].trim();
    const dragTime = dragRow.children[0].textContent.split('–')[0].trim();
    await apiFetch(`/api/planner/activity/${draggedActivityId}`, { method: 'PATCH', body: JSON.stringify({ start_time: targetTime }) });
    await apiFetch(`/api/planner/activity/${targetId}`, { method: 'PATCH', body: JSON.stringify({ start_time: dragTime }) });
    await loadDailyPlan();
  }
  draggedActivityId = null;
}
