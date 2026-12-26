(() => {
  const menu = document.getElementById('addToPlaylistMenu');
  if (!menu) return;
  const submit = document.getElementById('addTrackToCheckedPlaylists');
  const choices = () => [...menu.querySelectorAll('.add-playlist-switch')];
  const syncSubmit = () => {
    const enabled = choices().some((choice) => choice.checked);
    submit.disabled = !enabled;
    submit.setAttribute('aria-disabled', String(!enabled));
  };
  const isTrigger = (button) => {
    if (!button || button.closest('#addToPlaylistMenu')) return false;
    if (button.classList.contains('card-menu-btn')) return true;
    return Boolean(button.querySelector('.bi-plus, .bi-plus-lg') && button.closest('.player-actions,.card-controls,.playlist-track-actions,.profile-track-actions'));
  };
  const close = window.SonaryUI.popover(menu, 'add-to-playlist', isTrigger, syncSubmit);
  menu.addEventListener('change', (event) => { if (event.target.matches('.add-playlist-switch')) syncSubmit(); });
  menu.addEventListener('click', async event => {
    event.stopPropagation(); if (!event.target.closest('#addTrackToCheckedPlaylists') || submit.disabled) return;
    const trackId = menu.dataset.trackId;
    if (!trackId) {window.SonaryUI?.notify(window.SonaryI18n.t('playlist_backend.unavailable'), 'error'); return;}
    const data = new FormData(); data.set('track_id', trackId);
    choices().filter(choice => choice.checked).forEach(choice => data.append('playlist_ids', choice.value));
    submit.disabled = true; try {if (await window.SonaryPlaylists.send('/playlists/add-track', data)) close();} finally {syncSubmit();}
  });
  syncSubmit();
})();
