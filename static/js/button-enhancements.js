(() => {
  const iconTitles = {
    'bi-play-fill':'Воспроизвести трек','bi-play':'Воспроизвести трек','bi-pause-fill':'Поставить на паузу',
    'bi-heart':'Добавить в понравившиеся','bi-heart-fill':'Убрать из понравившихся','bi-plus-lg':'Добавить в плейлист',
    'bi-music-note-list':'Добавить в очередь','bi-skip-start':'Предыдущий трек','bi-skip-end':'Следующий трек',
    'bi-x-lg':'Закрыть','bi-trash3':'Удалить','bi-pencil':'Редактировать','bi-gear':'Открыть настройки',
    'bi-calendar2-week':'Выбрать дату','bi-grid':'Изменить вид','bi-card-list':'Изменить вид','bi-menu-app':'Открыть или закрыть меню',
    'bi-three-dots':'Дополнительные действия','bi-grip-vertical':'Перетащить'
  };
  const inferTitle = (button) => {
    if (button.title) return button.title;
    const aria = button.getAttribute('aria-label'); if (aria) return aria;
    if (button.id === 'addTrackBtn') return 'Добавить трек';
    if (button.id === 'playlistAddAction') return 'Создать плейлист';
    if (button.id === 'createPlaylistFromMenu') return 'Создать плейлист';
    if (button.id === 'addTrackToCheckedPlaylists') return 'Добавить в выбранные плейлисты';
    if (button.id === 'deleteTrackBtn') return 'Удалить трек';
    if (button.id === 'deletePlaylistBtn') return 'Удалить плейлист';
    if (button.classList.contains('card-play-btn') || button.classList.contains('playlist-track-play')) return 'Воспроизвести трек';
    if (button.classList.contains('card-menu-btn')) return 'Добавить в плейлист';
    const icon = button.querySelector('.bi'); if (icon) { const key = [...icon.classList].find((name) => iconTitles[name]); if (key) return iconTitles[key]; }
    const text = button.textContent.trim().replace(/\s+/g,' '); return text || 'Выполнить действие';
  };
  const process = root => {
    const buttons = root.matches?.('button') ? [root] : root.querySelectorAll('button');
    const roundButtons = '.playlist-more-btn,.track-more-btn,.track-edit-btn,.profile-settings-btn,.playlist-round-action,.profile-avatar-btn,.delete-card-selector';
    buttons.forEach((button)=>{
      // A period label can still be empty while Calendar initializes its locale.
      const iconOnly = !button.matches('.calendar-period-toggle') &&
        !!button.querySelector('.bi') && !button.textContent.trim();
      button.classList.toggle('ui-square-button', iconOnly && !button.matches(roundButtons));
      button.title=inferTitle(button);
    });
  };
  document.addEventListener('click',(event)=>{const player=event.target.closest('.player-bar');const isControl=event.target.closest('button,.player-volume,.progress-container,.progress-bar,.progress-thumb,input[type="range"],[role="slider"]');if(!player||isControl||!player.dataset.trackId)return;window.SonaryNavigation.go(`/track/${player.dataset.trackId}`);});
  process(document);
  new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) {
      if (node.nodeType === 1) process(node);
    }
  }).observe(document.body,{childList:true,subtree:true});
})();
