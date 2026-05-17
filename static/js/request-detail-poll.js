/**
 * Обновление бейджа статуса на карточке заявки без перезагрузки.
 */
async function pollDetail() {
  if (!window.REQUEST_SNAPSHOT_URL) return;
  try {
    const res = await fetch(window.REQUEST_SNAPSHOT_URL, { credentials: 'same-origin' });
    const data = await res.json();
    const badge = document.getElementById('reqStatusBadge');
    const updated = document.getElementById('reqUpdated');
    if (badge) {
      badge.textContent = data.status_display;
      badge.className = 'badge status-badge status-' + data.status + ' fs-6';
    }
    if (updated && data.updated_at) {
      const d = new Date(data.updated_at);
      updated.textContent = d.toLocaleString('ru-RU');
    }
  } catch (e) {
    console.warn('detail poll', e);
  }
}

setInterval(pollDetail, 4000);
pollDetail();
