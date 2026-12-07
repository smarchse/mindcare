(function () {
  const log = document.getElementById('log');
  const form = document.getElementById('chatForm');
  const input = document.getElementById('msg');
  const sendBtn = document.getElementById('sendBtn');
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const history = (window.CHAT_HISTORY || []).slice(-16);
  let busy = false;

  function scrollDown() { log.scrollTop = log.scrollHeight; }

  function addBubble(role, html, isText, extraClass) {
    const row = document.createElement('div');
    row.className = 'd-flex mb-3';
    const b = document.createElement('div');
    b.className = 'bubble ' + role + (extraClass ? ' ' + extraClass : '');
    if (isText) b.textContent = html; else b.innerHTML = html; // html comes from server-side safe formatter
    row.appendChild(b);
    log.appendChild(row);
    scrollDown();
    return row;
  }

  function typing() {
    return addBubble('assistant', '<span class="typing" aria-label="Companion is typing"><span></span><span></span><span></span></span>', false);
  }

  async function send(text) {
    text = text.trim();
    if (!text || busy) return;
    busy = true; sendBtn.disabled = true;
    addBubble('user', text, true);
    history.push({ role: 'user', content: text });
    input.value = ''; autosize();
    const t = typing();
    try {
      const res = await fetch(window.CHAT_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({ messages: history.slice(-16) })
      });
      const data = await res.json();
      t.remove();
      if (!res.ok) throw new Error(data.error || 'Something went wrong.');
      addBubble('assistant', data.reply_html, false, data.crisis ? 'crisis' : '');
      history.push({ role: 'assistant', content: data.reply });
      if (data.crisis) {
        addBubble('assistant',
          '<strong>If you are in danger, please call 112 now.</strong> You can also call 114 (toll-free) or see <a href="/crisis">crisis help</a>.',
          false, 'crisis');
      }
    } catch (err) {
      t.remove();
      history.pop();
      addBubble('assistant', 'Sorry, I could not reply just now. Please try again in a moment. If you need urgent help, call 112.', true);
    } finally {
      busy = false; sendBtn.disabled = false; input.focus();
    }
  }

  function autosize() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 140) + 'px';
  }

  form.addEventListener('submit', e => { e.preventDefault(); send(input.value); });
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input.value); }
  });
  input.addEventListener('input', autosize);
  document.querySelectorAll('.suggestion').forEach(b => b.addEventListener('click', () => send(b.textContent)));

  const clearBtn = document.getElementById('clearBtn');
  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      if (clearBtn.dataset.ok) { document.getElementById('clearForm').submit(); return; }
      clearBtn.dataset.ok = '1';
      clearBtn.classList.replace('btn-outline-secondary', 'btn-danger');
      clearBtn.innerHTML = 'Click again to clear';
    });
  }
  scrollDown();
})();
