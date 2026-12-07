let activeConversationId = null;

function escapeHtml(str) {
  return String(str || '').replace(/[&<>"']/g, s => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[s]));
}

function renderMarkdownLite(md) {
  const lines = String(md || '').split('\n');
  let html = '';
  let inTable = false;
  for (let i = 0; i < lines.length; i++) {
    const ln = lines[i].trim();
    if (ln.startsWith('|') && ln.endsWith('|')) {
      if (/^\|[-:\s|]+\|$/.test(ln)) continue;
      const cells = ln.slice(1, -1).split('|').map(c => escapeHtml(c.trim()));
      if (!inTable) {
        html += '<table><thead><tr>' + cells.map(c => `<th>${c}</th>`).join('') + '</tr></thead><tbody>';
        inTable = true;
      } else {
        html += '<tr>' + cells.map(c => `<td>${c}</td>`).join('') + '</tr>';
      }
      continue;
    }
    if (inTable) {
      html += '</tbody></table>';
      inTable = false;
    }
    let formatted = escapeHtml(lines[i])
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/_(.+?)_/g, '<em>$1</em>');
    if (formatted.startsWith('- ')) {
      html += `<div>&bull; ${formatted.slice(2)}</div>`;
    } else if (formatted === '') {
      html += '<div style="height:6px;"></div>';
    } else {
      html += `<div>${formatted}</div>`;
    }
  }
  if (inTable) html += '</tbody></table>';
  return html;
}

function renderActionCards(meta) {
  const cards = meta?.cards || [];
  if (!cards.length) return '';
  return cards.map(c => {
    if (c.type === 'task') {
      return `<div class="mt-2 p-2 rounded border bg-light text-dark small"><i class="fa-solid fa-check-circle text-success me-1"></i><strong>Task Created:</strong> ${escapeHtml(c.data.title)} (${c.data.priority})</div>`;
    }
    if (c.type === 'reminder') {
      return `<div class="mt-2 p-2 rounded border bg-light text-dark small"><i class="fa-solid fa-bell text-warning me-1"></i><strong>Reminder:</strong> ${escapeHtml(c.data.title)}</div>`;
    }
    if (c.type === 'recommendation') {
      return `<div class="mt-2 p-2 rounded border border-primary bg-light text-dark small"><i class="fa-solid fa-bolt text-primary me-1"></i><strong>Next Best Action:</strong> ${escapeHtml(c.data.recommendation)}</div>`;
    }
    if (c.type === 'bus_booking_links') {
      const providers = Array.isArray(c.data?.providers) ? c.data.providers : [];
      const links = providers.map(provider => `
        <a class="btn btn-sm btn-outline-primary" href="${escapeHtml(provider.url)}" target="_blank" rel="noopener noreferrer">
          ${escapeHtml(provider.name)} <i class="fa-solid fa-arrow-up-right-from-square ms-1"></i>
        </a>`).join('');
      return `<div class="mt-2 p-3 rounded border border-primary small">
        <strong><i class="fa-solid fa-bus me-1"></i>Official booking pages</strong>
        <div class="d-flex flex-wrap gap-2 mt-2">${links}</div>
        <div class="text-muted mt-2">LifePilot does not show live fares or seat availability for these operators.</div>
      </div>`;
    }
    return '';
  }).join('');
}

function appendMessageBubble(role, content, meta = {}, lang = 'en') {
  const box = document.getElementById('chatMessages');
  const row = document.createElement('div');
  row.className = `msg-row ${role}`;
  const actions = role === 'assistant' ? `
    <div class="d-flex gap-2 mt-2 pt-1 border-top small" style="border-color:var(--border-color)!important;">
      <button class="btn btn-sm btn-link p-0 text-muted text-decoration-none copy-msg-btn"><i class="fa-regular fa-copy me-1"></i>Copy</button>
      <button class="btn btn-sm btn-link p-0 text-muted text-decoration-none speak-msg-btn"><i class="fa-solid fa-volume-high me-1"></i>Listen</button>
    </div>` : '';

  row.innerHTML = `
    <div class="msg-bubble">
      <div class="msg-body">${renderMarkdownLite(content)}</div>
      ${renderActionCards(meta)}
      ${actions}
    </div>`;

  if (role === 'assistant') {
    row.querySelector('.copy-msg-btn')?.addEventListener('click', () => navigator.clipboard.writeText(content));
    row.querySelector('.speak-msg-btn')?.addEventListener('click', () => speakText(content, lang));
  }
  box.appendChild(row);
  box.scrollTop = box.scrollHeight;
  return row;
}

async function loadConversations() {
  const data = await apiFetch('/api/conversations');
  const list = document.getElementById('conversationList');
  list.innerHTML = '';
  (data.conversations || []).forEach((c, idx) => {
    const div = document.createElement('div');
    div.className = `conv-item ${c.id === activeConversationId ? 'active' : ''}`;
    div.innerHTML = `
      <span class="text-truncate flex-grow-1" onclick="openConversation(${c.id})">${escapeHtml(c.title)}</span>
      <span class="d-flex gap-1 ms-1">
        <button class="btn btn-sm p-0 text-muted" title="Rename" onclick="renameConversation(${c.id}, '${escapeHtml(c.title)}')"><i class="fa-solid fa-pen" style="font-size:0.7rem;"></i></button>
        <button class="btn btn-sm p-0 text-danger" title="Delete" onclick="deleteConversation(${c.id})"><i class="fa-solid fa-trash" style="font-size:0.7rem;"></i></button>
      </span>`;
    list.appendChild(div);
    if (idx === 0 && !activeConversationId) openConversation(c.id);
  });
}

async function openConversation(convId) {
  activeConversationId = convId;
  const data = await apiFetch(`/api/conversations/${convId}`);
  const box = document.getElementById('chatMessages');
  box.innerHTML = '';
  (data.messages || []).forEach(m => appendMessageBubble(m.role, m.content, m.metadata, m.language));
  document.querySelectorAll('#conversationList .conv-item').forEach(el => el.classList.remove('active'));
}

async function createNewChat() {
  const data = await apiFetch('/api/conversations', { method: 'POST', body: JSON.stringify({ title: 'New Conversation' }) });
  activeConversationId = data.conversation.id;
  document.getElementById('chatMessages').innerHTML = '';
  await loadConversations();
  switchView('chat', document.querySelector('[data-view="chat"]'));
}

async function renameConversation(id, currentTitle) {
  const title = prompt('Rename conversation:', currentTitle);
  if (!title) return;
  await apiFetch(`/api/conversations/${id}`, { method: 'PATCH', body: JSON.stringify({ title }) });
  loadConversations();
}

async function deleteConversation(id) {
  if (!confirm('Delete this conversation?')) return;
  await apiFetch(`/api/conversations/${id}`, { method: 'DELETE' });
  if (activeConversationId === id) {
    activeConversationId = null;
    document.getElementById('chatMessages').innerHTML = '';
  }
  loadConversations();
}

async function clearCurrentChat() {
  if (!activeConversationId) return;
  await apiFetch(`/api/conversations/${activeConversationId}/clear`, { method: 'POST' });
  document.getElementById('chatMessages').innerHTML = '';
}

async function regenerateLastReply() {
  if (!activeConversationId) return;
  const data = await apiFetch('/api/chat/regenerate', { method: 'POST', body: JSON.stringify({ conversation_id: activeConversationId }) });
  await openConversation(activeConversationId);
  loadBriefing();
}

function usePrompt(text) {
  document.getElementById('chatInput').value = text;
  sendChatMessage();
}

function handleChatKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendChatMessage();
  }
}

async function sendChatMessage() {
  const input = document.getElementById('chatInput');
  const text = input.value.trim();
  if (!text) return;
  input.value = '';

  appendMessageBubble('user', text);
  const box = document.getElementById('chatMessages');
  const typing = document.createElement('div');
  typing.className = 'msg-row assistant';
  typing.innerHTML = '<div class="msg-bubble"><div class="typing-dots"><span></span><span></span><span></span></div></div>';
  box.appendChild(typing);
  box.scrollTop = box.scrollHeight;

  try {
    const resp = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': CSRF_TOKEN },
      body: JSON.stringify({ conversation_id: activeConversationId, message: text })
    });
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let streamed = '';
    let finalPayload = null;
    const bodyEl = typing.querySelector('.msg-bubble');

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      chunk.split('\n\n').forEach(line => {
        if (!line.startsWith('data: ')) return;
        const payload = JSON.parse(line.slice(6));
        if (payload.delta) {
          streamed += payload.delta;
          bodyEl.innerHTML = renderMarkdownLite(streamed);
          box.scrollTop = box.scrollHeight;
        }
        if (payload.done) finalPayload = payload;
      });
    }
    typing.remove();
    if (finalPayload) {
      activeConversationId = finalPayload.conversation.id;
      const r = finalPayload.reply;
      appendMessageBubble('assistant', r.content, r.metadata, r.language);
      if (window.LIFEPILOT_AUTO_SPEAK) speakText(r.content, r.language);
      loadConversations();
      loadBriefing();
    }
  } catch (e) {
    typing.remove();
    appendMessageBubble('assistant', `Error: ${e.message}`);
  }
}

async function triggerWhatNow() {
  switchView('chat', document.querySelector('[data-view="chat"]'));
  const rec = await apiFetch('/api/agent/what-now', { method: 'POST' });
  appendMessageBubble('assistant', `**What You Should Do Now:** ${rec.recommendation}\n\n_${rec.reason}_`, {
    cards: [{ type: 'recommendation', data: rec }]
  });
}

async function uploadDocumentFromChat(inputEl) {
  const file = inputEl.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append('file', file);
  try {
    const res = await apiFetch('/api/files/upload', { method: 'POST', body: fd });
    const doc = res.document;
    const tasksHtml = (doc.extracted_tasks || []).map(t => `- ${t.title} (${t.priority})`).join('\n') || '- No explicit task lines detected.';
    const msg = `**Analyzed File:** ${doc.original_filename}\n\n**Summary:** ${doc.extracted_summary}\n\n**Extracted Dates:** ${(doc.extracted_dates || []).join(', ') || 'None'}\n\n**Proposed Tasks:**\n${tasksHtml}`;
    const row = appendMessageBubble('assistant', msg);
    if ((doc.extracted_tasks || []).length) {
      const btn = document.createElement('button');
      btn.className = 'btn btn-sm btn-success mt-2';
      btn.textContent = 'Confirm & Add Extracted Tasks';
      btn.onclick = async () => {
        const c = await apiFetch(`/api/files/${doc.id}/confirm-tasks`, { method: 'POST' });
        btn.disabled = true;
        btn.textContent = `Added ${c.created_count} tasks!`;
        loadBriefing();
      };
      row.querySelector('.msg-bubble').appendChild(btn);
    }
  } catch (e) {
    appendMessageBubble('assistant', `Upload failed: ${e.message}`);
  } finally {
    inputEl.value = '';
  }
}
