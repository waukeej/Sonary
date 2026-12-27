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

  const menus = new Set();
  const closeMenus = (except, target, restoreFocus = false) => {
    let closed = false;
    for (const entry of menus) {
      const button = entry.anchor();
      if (entry.type === except || entry.menu.hidden ||
          (target && (entry.menu.contains(target) || button?.contains(target)))) continue;
      entry.close();
      if (restoreFocus) button?.focus();
      closed = true;
    }
    return closed;
  };
  const dismissFrame = () => document.getElementById('sonaryPage')?.contentDocument
    ?.dispatchEvent(new Event('sonary:dismiss-menus'));
  document.addEventListener('pointerdown', event => {
    closeMenus(null, event.target);
    dismissFrame();
  }, true);
  document.addEventListener('click', event => closeMenus(null, event.target), true);
  document.addEventListener('sonary:dismiss-menus', () => closeMenus());
  document.addEventListener('sonary:navigate', () => closeMenus());
  document.addEventListener('sonary:popover-open', event => {
    closeMenus(event.detail?.type);
    dismissFrame();
    if (window.parent !== window && window.parent.SonaryShell) {
      window.parent.document.dispatchEvent(new Event('sonary:dismiss-menus'));
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    dismissFrame();
    if (closeMenus(null, null, true)) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
  }, true);
  const registerMenu = (menu, type, anchor, close) => menus.add({menu, type, anchor, close});
  const anchoredMenu = (button, menu, type, onOpen) => {
    const close = () => {
      menu.hidden = true;
      button.setAttribute('aria-expanded', 'false');
    };
    registerMenu(menu, type, () => button, close);
    button.addEventListener('click', () => {
      if (!menu.hidden) return close();
      document.dispatchEvent(new CustomEvent('sonary:popover-open', {detail:{type}}));
      menu.hidden = false;
      button.setAttribute('aria-expanded', 'true');
      onOpen?.();
    });
    return close;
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
    registerMenu(menu, type, () => anchor, close);
    window.addEventListener('resize', position);
    window.addEventListener('scroll', position, true);
    return close;
  };
  const trackSlide = (area) => {
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    let cancel = () => {};
    reduced.addEventListener?.('change', () => { if (reduced.matches) cancel(); });

    return (direction, update) => {
      cancel();
      if (!direction || reduced.matches || !area.animate || !area.clientWidth) {
        update();
        return;
      }

      const outgoing = area.cloneNode(true);
      outgoing.classList.add('player-track-outgoing');
      outgoing.setAttribute('aria-hidden', 'true');
      outgoing.inert = true;
      outgoing.querySelectorAll('.music-text-run').forEach(run => run.replaceWith(...run.childNodes));
      outgoing.querySelectorAll('.is-scrolling').forEach(node => node.classList.remove('is-scrolling'));
      const incoming = [...area.children];
      update();
      area.append(outgoing);
      const distance = area.clientWidth * direction;
      const options = {duration:260, easing:'cubic-bezier(.25,.7,.25,1)'};
      const slide = (node, from, to) => node.animate(
        [{transform:'translateX(' + from + 'px)'}, {transform:'translateX(' + to + 'px)'}], options);
      const animations = [slide(outgoing, 0, -distance), ...incoming.map(node => slide(node, distance, 0))];
      cancel = () => {
        animations.forEach(animation => animation.cancel());
        outgoing.remove();
        cancel = () => {};
      };
      animations[0].addEventListener('finish', cancel, {once:true});
    };
  };
  window.SonaryUI = { notify, notifyNext, showEmpty, popover, anchoredMenu, trackSlide };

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
