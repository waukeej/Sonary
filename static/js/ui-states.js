(function () {
  const noticeHost = document.createElement('div');
  noticeHost.className = 'ui-notice-host';
  noticeHost.setAttribute('aria-live', 'polite');

  const ensureHost = () => {
    if (!noticeHost.isConnected) document.body.append(noticeHost);
    return noticeHost;
  };

  let timer;
  const clearNotice = () => {
    window.clearTimeout(timer);
    timer = undefined;
    noticeHost.replaceChildren();
  };

  const notify = (message, type = 'notification') => {
    clearNotice();
    const failed = type === 'error';
    window.SonaryDeveloperConsole?.log(
      `${failed ? 'Ошибка' : 'Результат действия'}: ${message}`
    );
    const node = document.createElement('div');
    node.className = 'ui-notice ui-notice--' + (failed ? 'error' : 'notification');
    node.setAttribute('role', failed ? 'alert' : 'status');
    node.dataset.message = message;
    node.textContent = window.SonaryI18n?.translate(message) || message;
    ensureHost().append(node);
    timer = window.setTimeout(clearNotice, failed ? 5000 : 3000);
  };

  document.addEventListener('sonary:language', () => {
    const node = noticeHost.firstElementChild;
    if (node) node.textContent = window.SonaryI18n?.translate(node.dataset.message) || node.dataset.message;
  });
  window.addEventListener('pagehide', clearNotice);
  window.addEventListener('popstate', clearNotice);
  document.addEventListener('sonary:navigate', clearNotice);

  const notifyNext = (message, type = 'notification') => {
    try {
      sessionStorage.setItem('sonary-next-notice', JSON.stringify({ message, type }));
    } catch (_) {
      notify(message, type);
    }
  };

  const showEmpty = (target, title = 'У вас пока нет записей', text = 'Добавьте первую запись, чтобы она появилась здесь.') => {
    target.innerHTML = `<div class="ui-empty-state"><div><h2>${title}</h2><p>${text}</p></div></div>`;
  };

  // The same anchor and viewport rules apply to both music menus.
  const popover = (menu, type, isTrigger, onOpen) => {
    let anchor;
    const close = () => {
      menu.hidden = true;
      delete menu.dataset.trackId;
      anchor = null;
    };
    const position = () => {
      if (!anchor || menu.hidden) return;
      if (!anchor.isConnected) return close();
      const rect = anchor.getBoundingClientRect();
      const left = Math.max(10, Math.min(innerWidth - menu.offsetWidth - 10, rect.right - menu.offsetWidth));
      const above = rect.top - menu.offsetHeight - 8;
      const top = above >= 10 ? above : Math.max(10, Math.min(innerHeight - menu.offsetHeight - 10, rect.bottom + 8));
      menu.style.left = left + 'px';
      menu.style.top = top + 'px';
    };
    document.addEventListener('click', event => {
      if (menu.contains(event.target)) return;
      const button = event.target.closest('button');
      if (!isTrigger(button)) return close();
      event.preventDefault();
      event.stopPropagation();
      if (anchor === button && !menu.hidden) return close();
      document.dispatchEvent(new CustomEvent('sonary:popover-open', {detail:{type}}));
      anchor = button;
      menu.dataset.trackId = button.closest('[data-track-id]')?.dataset.trackId || '';
      menu.hidden = false;
      onOpen?.();
      position();
    }, true);
    document.addEventListener('sonary:popover-open', event => { if (event.detail?.type !== type) close(); });
    document.addEventListener('keydown', event => {
      if (!menu.hidden && event.key === 'Escape') {
        event.preventDefault();
        anchor?.focus();
        close();
      }
    });
    window.addEventListener('resize', position);
    window.addEventListener('scroll', position, true);
    return close;
  };
  window.SonaryUI = { notify, notifyNext, showEmpty, popover };

  document.addEventListener('DOMContentLoaded', () => {
    try {
      const stored = sessionStorage.getItem('sonary-next-notice');
      if (!stored) return;
      sessionStorage.removeItem('sonary-next-notice');
      const notice = JSON.parse(stored);
      if (notice?.message) notify(notice.message, notice.type);
    } catch (_) {}
  });

  document.addEventListener('click', (event) => {
    const action = event.target.closest('button, a');
    if (!action) return;
    if (action.closest('#settingsModal')) return;
    const originalLabel = window.SonaryI18n?.originalText(action) || action.textContent || '';
    const label = `${originalLabel} ${action.getAttribute('aria-label') || ''}`.trim();

    if (/поделиться/i.test(label)) {
      notify('Ссылка скопирована в буфер обмена.');
      return;
    }

    if (/сбросить пароль/i.test(label)) {
      notify('Инструкция по сбросу пароля отправлена на почту.');
      return;
    }


    if (action.classList.contains('apply-filters-btn')) {
      notify('Фильтры применены.');
      return;
    }

    if (action.classList.contains('reset-filters-btn')) {
      notify('Фильтры сброшены.');
    }
  });

  document.addEventListener('change', (event) => {
    const toggle = event.target.closest('.playlist-private-toggle input, .track-private-toggle input');
    if (toggle?.closest('.track-detail-page[data-track-id], .playlist-detail-page[data-playlist-id]')) return;
    if (!toggle) return;
    const entity = toggle.closest('.playlist-private-toggle') ? 'Плейлист' : 'Отзыв';
    notify(toggle.checked ? `${entity} сделан приватным.` : `${entity} теперь публичный.`);
  });
})();
