(() => {
  const menu = document.getElementById('queueActionMenu');
  if (!menu) return;
  const isTrigger = (button) => {
    if (!button?.querySelector('.bi-music-note-list')) return false;
    if (button.closest('.sonary-queue-panel,.queue-action-menu,.player-actions')) return false;
    const label = `${button.getAttribute('aria-label') || ''} ${button.title || ''}`.toLowerCase();
    return label.includes('очеред') || Boolean(button.closest('.playlist-track-actions,.profile-track-actions,.card-controls,.track-detail-actions'));
  };
  const close = window.SonaryUI.popover(menu, 'queue-action', isTrigger);
  menu.addEventListener('click', async (event) => { event.stopPropagation(); const button = event.target.closest('button'); if (!button) return; const id = menu.dataset.trackId; if (id) await window.SonaryPlayer?.enqueue(id, button.hasAttribute('data-queue-next')); close(); });
})();
