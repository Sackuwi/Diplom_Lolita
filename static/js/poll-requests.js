/**
 * Автообновление статусов в таблице заявок (диспетчер).
 */
const STATUS_LABELS = {
  new: 'Новая',
  assigned: 'Назначена',
  en_route: 'Выехал',
  on_site: 'На месте',
  waiting_parts: 'Ожидание запчастей',
  completed: 'Выполнена',
  closed: 'Закрыта',
};

async function pollOnce() {
  if (!window.DISPATCH_POLL_URL) return;
  try {
    const res = await fetch(window.DISPATCH_POLL_URL, { credentials: 'same-origin' });
    const data = await res.json();
    (data.requests || []).forEach((req) => {
      const row = document.querySelector(`#requestsTable tr[data-req-id="${req.id}"]`);
      if (!row) return;
      const cell = row.querySelector('[data-status-cell]');
      if (!cell) return;
      const label = STATUS_LABELS[req.status] || req.status;
      cell.textContent = label;
      cell.className = 'badge status-badge status-' + req.status;
    });
  } catch (e) {
    console.warn('poll', e);
  }
}

setInterval(pollOnce, 5000);
pollOnce();
