document.addEventListener('DOMContentLoaded', () => {
  const settings = document.getElementById('settingsModal');
  const panel = document.getElementById('settings-security');
  const modal = document.getElementById('securityFlowModal');
  if (!panel || !modal) return;
  const p = name => panel.querySelector(`[data-security-${name}]`);
  const f = name => modal.querySelector(`[data-flow-${name}]`);
  const t = text => window.SonaryI18n?.translate(text) || text;
  const name = method => method === 'telegram' ? 'Telegram' : t(method === 'totp' ? 'Приложение-аутентификатор' : 'Электронная почта');
  let state = {}, operation, stage, busy = false, generation = 0, recovery = false, sent = false, prepared = false, returnFocus;
  let factorMethod, pollTimer;
  const stopPolling = () => {
    clearInterval(pollTimer);
    f('link').removeAttribute('href');
    f('link').hidden = true;
  };
  const request = (path, values = {}) => {
    const data = new FormData();
    Object.entries(values).forEach(([key, value]) => data.set(key, value));
    return window.SonaryAuth.request('/settings/security/' + path, data);
  };
  const error = message => {
    f('error').textContent = t(message || '');
    f('error').hidden = !message;
    const input = stage === 'password' ? f('password') : recovery ? f('recovery-code') : f('code');
    input.setAttribute('aria-invalid', String(!!message));
  };
  const syncSlots = () => {
    window.SonaryInputs.sync(f('code'));
  };
  const controls = () => {
    modal.querySelectorAll('input, button').forEach(node => { node.disabled = busy; });
    settings.querySelectorAll('.settings-tab').forEach(node => { node.disabled = busy; });
    f('submit').disabled = busy || stage === 'checking' || (stage === 'setup' && !prepared) || (stage === 'factor' && factorMethod !== 'totp' && !recovery && !sent);
    f('code').disabled = busy || (stage === 'factor' && factorMethod !== 'totp' && !sent) || (stage === 'setup' && !prepared);
    if (stage === 'factor' || stage === 'setup') f('submit').disabled ||= recovery && stage === 'factor' ? !f('recovery-code').value.trim() : !/^\d{6}$/.test(f('code').value);
    f('send').disabled = busy || sendCooldown.remaining() > 0;
    syncSlots();
  };
  const sendCooldown = window.SonaryInputs.cooldown(f('send'), seconds => {
    const sentAlready = stage === 'factor' ? sent : prepared;
    f('send').textContent = window.SonaryInputs.resendLabel(seconds, sentAlready);
    f('send').disabled = busy || seconds > 0;
  });
  const focusInput = () => {
    const target = stage === 'password' ? f('password') : !f('recovery-area').hidden ? f('recovery-code') : !f('code-area').hidden && !f('code').disabled ? f('code') : !f('send').hidden ? f('send') : f('submit');
    target.focus();
  };
  const run = async task => {
    if (busy) return;
    busy = true;
    const stamp = generation;
    error('');
    controls();
    try { await task(() => stamp === generation && !settings.hidden); }
    catch (failure) {
      if (stamp === generation) {
        if (stage === 'checking' && operation.action === 'link') {
          showOverview();
          p('status').textContent = t(failure.message);
          return;
        }
        if (stage === 'checking') { stage = 'password'; show(); }
        error(failure.message);
        if (failure.retryAfter) sendCooldown.start(failure.retryAfter);
        if (failure.sourceMessage === 'Подтверждение истекло. Начните заново.') {
          panel.hidden = true;
          modal.hidden = false;
          recovery = sent = false;
          stage = 'password';
          show();
          error(failure.message);
        }
      }
    } finally {
      busy = false;
      controls();
      if (stamp === generation && !modal.hidden) focusInput();
      else if (stamp !== generation) await request('gate', { step: 'cancel' }).catch(() => {});
    }
  };
  const node = (tag, text, cls) => {
    const element = document.createElement(tag);
    if (text) element.textContent = t(text);
    if (cls) element.className = cls;
    return element;
  };
  const actionButton = (label, action, method, danger = false) => {
    const button = node('button', label, 'settings-secondary' + (danger ? ' security-danger' : ''));
    button.type = 'button';
    button.addEventListener('click', () => begin(action, method, button));
    return button;
  };
  const render = next => {
    state = { ...state, ...next };
    p('connected-list').replaceChildren();
    p('available-list').replaceChildren();
    ['totp', 'email', 'telegram'].forEach(method => {
      const enabled = method === 'telegram' ? state.telegram_linked : !!state[method];
      const card = node('article', '', 'security-method-card');
      const icon = node('i', '', 'bi ' + (method === 'totp' ? 'bi-shield-lock' : method === 'email' ? 'bi-envelope' : 'bi-telegram'));
      icon.setAttribute('aria-hidden', 'true');
      const info = node('div', '', 'security-method-info');
      const title = node('strong', method === 'telegram' ? 'Telegram' : name(method));
      const description = node('p', method === 'totp' ? 'Используйте приложение для кодов.' : method === 'telegram' ? 'Получайте коды подтверждения и уведомления в Telegram.' : 'Получайте код на email аккаунта.');
      if (enabled && method === 'email') description.textContent = t('Код отправляется на') + ' ' + state.masked_email;
      if (enabled && method === 'telegram') {
        description.textContent = (state.telegram_username ? '@' + state.telegram_username + ' · ' : '') +
          t(state.telegram ? '2FA включена' : '2FA выключена');
      }
      info.append(title, description);
      card.append(icon, info);
      const actions = node('div', '', 'security-method-actions');
      if (enabled) {
        const badge = node('span', state.primary === method ? 'Основной' : 'Подключён', 'security-method-badge');
        badge.prepend('✓ ');
        actions.append(badge);
        const menu = node('details', '', 'security-method-menu');
        const summary = node('summary', '•••');
        summary.setAttribute('aria-label', t('Действия') + ': ' + name(method));
        const options = node('div', '', 'security-menu-options');
        if (state[method] && state.primary !== method) options.append(actionButton('Сделать основным', 'primary', method));
        if (method === 'telegram') {
          if (state.telegram) options.append(actionButton('Выключить Telegram 2FA', 'disable', method, true));
          else if (state.telegram_available) options.append(actionButton('Включить Telegram 2FA', 'setup', method));
          options.append(actionButton('Настройки уведомлений', 'preferences', method),
            actionButton('Отключить Telegram', 'unlink', method, true));
        } else options.append(actionButton('Перенастроить', 'setup', method), actionButton('Отключить', 'disable', method, true));
        menu.append(summary, options);
        menu.addEventListener('toggle', () => {
          if (menu.open) panel.querySelectorAll('details').forEach(other => { if (other !== menu) other.open = false; });
        });
        actions.append(menu);
      } else if (method === 'telegram') {
        if (state.telegram_available === false) {
          description.textContent = t('Telegram временно недоступен.');
        } else {
          actions.append(actionButton('Настроить', 'link', method));
        }
      } else actions.append(actionButton('Настроить', 'setup', method));
      card.append(actions);
      p(enabled ? 'connected-list' : 'available-list').append(card);
    });
    p('connected').hidden = !state.enabled && !state.telegram_linked;
    p('available').hidden = !p('available-list').childElementCount;
    p('status').textContent = '';
  };
  const show = () => {
    error('');
    f('notice').textContent = '';
    f('preferences').hidden = stage !== 'preferences';
    f('alternatives').hidden = true;
    if (stage !== 'link') stopPolling();
    f('password').value = '';
    f('code').value = '';
    f('recovery-code').value = '';
    f('password-area').hidden = stage !== 'password';
    f('email').hidden = true;
    f('send').hidden = true;
    f('totp').hidden = true;
    f('code-area').hidden = true;
    f('recovery-area').hidden = true;
    f('recovery').hidden = stage !== 'factor';
    f('codes-area').hidden = stage !== 'codes';
    f('submit').hidden = false;
    f('submit').classList.toggle('security-danger', stage === 'confirm');
    f('submit').textContent = t('Подтвердить');
    const title = document.getElementById('securityFlowTitle');
    title.textContent = t('Подтвердите, что это вы');
    f('description').textContent = '';
    if (stage === 'checking') {
      f('description').textContent = t('Загрузка…');
    } else if (stage === 'password') {
      f('submit').textContent = t('Продолжить');
      f('qr').removeAttribute('src');
      f('secret').textContent = '';
      prepared = false;
    } else if (stage === 'link') {
      title.textContent = 'Telegram';
      f('description').textContent = t('Откройте Telegram для завершения подключения. Ссылка действует 5 минут.');
      f('link').hidden = false;
      f('submit').textContent = t('Проверить подключение');
    } else if (stage === 'preferences') {
      title.textContent = t('Настройки уведомлений');
      f('alerts').checked = state.security_notifications;
      f('regular').checked = state.regular_notifications;
      f('submit').textContent = t('Сохранить');
    } else if (stage === 'factor') {
      f('description').textContent = t(recovery ? 'Введите резервный код' : factorMethod === 'telegram' ? (sent ? 'Введите код, отправленный в Telegram.' : 'Запросите код в Telegram.') : factorMethod === 'totp' ? 'Введите код из приложения-аутентификатора' : 'Получите код на email аккаунта.');
      f('email').hidden = recovery || factorMethod === 'totp';
      f('email').textContent = factorMethod === 'telegram' ? '@sonary_notice_bot' : state.masked_email;
      f('alternatives').hidden = recovery || !f('alternatives').childElementCount;
      f('send').hidden = recovery || factorMethod === 'totp';
      f('send').textContent = t(sent ? 'Отправить повторно' : 'Отправить код');
      f('code-area').hidden = recovery;
      f('recovery-area').hidden = !recovery;
      f('recovery').textContent = t(recovery ? 'Использовать текущий способ' : 'Использовать резервный код');
    } else if (stage === 'setup') {
      title.textContent = name(operation.method);
      f('description').textContent = t(operation.method === 'telegram' ? (prepared ? 'Введите код, отправленный в Telegram.' : 'Запросите код в Telegram.') : operation.method === 'totp' ? 'Отсканируйте QR в приложении-аутентификаторе или добавьте ключ вручную.' : 'Получайте код на email аккаунта.');
      f('email').hidden = operation.method === 'totp';
      f('email').textContent = operation.method === 'telegram' ? '@sonary_notice_bot' : state.masked_email;
      f('send').hidden = operation.method === 'totp';
      f('send').textContent = t(prepared ? 'Отправить повторно' : 'Отправить код');
      f('totp').hidden = operation.method !== 'totp' || !prepared;
      f('code-area').hidden = false;
      f('submit').textContent = t(operation.method === 'telegram' ? 'Включить' : 'Подключить');
    } else if (stage === 'confirm') {
      title.textContent = t(operation.action === 'unlink' ? 'Отключить Telegram?' : 'Отключить способ?');
      const lastTelegram = operation.action === 'unlink' && state.primary === 'telegram' && !state.email && !state.totp;
      f('submit').hidden = lastTelegram;
      f('description').textContent = name(operation.method) + '. ' + t(operation.action === 'unlink' ? (lastTelegram ? 'Сначала выключите Telegram 2FA или подключите другой способ.' : 'Коды и уведомления больше не будут приходить в Telegram.') : [state.email, state.totp, state.telegram].filter(Boolean).length > 1 ? 'Вы больше не сможете использовать этот способ для подтверждения входа.' : 'После этого двухфакторная аутентификация будет отключена.');
      f('submit').textContent = t('Отключить');
    } else if (stage === 'codes') {
      title.textContent = t('Резервные коды');
      f('description').textContent = t('Сохраните эти коды в безопасном месте. Каждый код можно использовать только один раз.') + ' ' + t('После закрытия этого окна коды нельзя будет посмотреть повторно.');
      f('submit').textContent = t('Готово');
    }
    syncSlots();
    controls();
  };
  const clearSecrets = () => {
    stopPolling();
    sendCooldown.start(0);
    f('alternatives').replaceChildren();
    f('password').value = f('code').value = f('recovery-code').value = '';
    f('secret').textContent = f('codes').textContent = '';
    f('qr').removeAttribute('src');
    syncSlots();
    error('');
  };
  const showOverview = () => {
    modal.hidden = true;
    panel.hidden = false;
    clearSecrets();
    stage = 'overview';
    (returnFocus?.isConnected ? returnFocus : settings.querySelector('[data-settings-tab="security"]'))?.focus();
  };
  const close = () => {
    const unverified = stage === 'password' || stage === 'factor' || stage === 'checking';
    generation++;
    modal.hidden = true;
    clearSecrets();
    request('gate', { step: 'cancel' }).catch(() => {});
    if (unverified) settings.querySelector('[data-settings-tab="general"]').click();
    else load();
  };
  const finish = result => {
    render(result.state);
    if (result.recovery_codes) {
      stage = 'codes';
      show();
      f('codes').textContent = result.recovery_codes.join('\n');
    } else {
      showOverview();
      window.SonaryUI?.notify('Настройки сохранены.');
    }
  };
  const checkLink = async live => {
    const response = await fetch('/settings/security', { cache: 'no-store', headers: { Accept: 'application/json' } });
    if (!live() || stage !== 'link') return;
    if (!response.ok) {
      if (response.status !== 401) throw new Error(t('Telegram временно недоступен.'));
      stopPolling();
      stage = 'password';
      operation = { action: 'resume-link', method: 'telegram' };
      show();
      return;
    }
    const result = await response.json();
    if (!live() || stage !== 'link') return;
    if (!result.telegram_linked) {
      f('notice').textContent = t('Ожидаем подключения Telegram.');
      return;
    }
    stopPolling();
    render(result);
    if (result.telegram) return finish({ state: result });
    operation = { action: 'setup', method: 'telegram' };
    await execute(live);
  };
  const execute = async live => {
    if (operation.action === 'overview') {
      await loadOverview(live);
    } else if (operation.action === 'resume-link') {
      const current = await fetch('/settings/security', { cache: 'no-store', headers: { Accept: 'application/json' } });
      if (!current.ok) throw new Error(t('Telegram временно недоступен.'));
      const result = await current.json();
      if (!live()) return;
      if (!result.telegram_linked || result.telegram) return finish({ state: result });
      operation = { action: 'setup', method: 'telegram' };
      await execute(live);
    } else if (operation.action === 'link') {
      const result = await request('telegram/link', { language: document.documentElement.lang });
      if (!live()) return;
      stage = 'link';
      f('link').href = result.url;
      show();
      const deadline = Date.now() + 300000;
      pollTimer = setInterval(() => {
        if (!live() || stage !== 'link' || Date.now() >= deadline) {
          stopPolling();
          return;
        }
        if (!busy) run(checkLink);
      }, 3000);
    } else if (operation.action === 'preferences') {
      stage = 'preferences';
      show();
    } else if (operation.action === 'setup') {
      prepared = false;
      if (operation.method === 'totp') {
        const result = await request('setup', { use_gate: '1', method: operation.method });
        if (!live()) return;
        prepared = true;
        f('secret').textContent = result.secret;
        f('qr').src = result.qr;
      }
      stage = 'setup';
      show();
      if (operation.method === 'telegram') await sendSetup(live);
    } else if (operation.action === 'primary') {
      const result = await request('manage', { ...operation, use_gate: '1' });
      if (live()) finish(result);
    } else {
      stage = 'confirm';
      show();
    }
  };
  const begin = (action, method, button) => {
    if (busy) return;
    operation = { action, method };
    f('alternatives').replaceChildren();
    sendCooldown.start(0);
    returnFocus = button;
    recovery = sent = prepared = false;
    panel.querySelectorAll('details').forEach(menu => { menu.open = false; });
    stage = 'checking';
    generation++;
    show();
    panel.hidden = true;
    modal.hidden = false;
    run(async live => {
      const result = await request('gate', { step: 'status' });
      if (!live()) return;
      if (result.verified) await execute(live);
      else { stage = 'password'; show(); }
    });
  };
  f('form').addEventListener('submit', event => {
    event.preventDefault();
    if (stage === 'codes') { close(); return; }
    run(async live => {
      if (stage === 'password') {
        const result = await request('gate', { action: 'overview', method: '', step: 'password', password: f('password').value });
        f('password').value = '';
        if (!live()) return;
        state = { ...state, primary: result.primary, masked_email: result.masked_email };
        factorMethod = result.primary;
        renderAlternatives(result);
        if (result.verified) await execute(live);
        else {
          stage = 'factor';
          show();
          if (factorMethod === 'telegram') await sendFactor(live, 'telegram');
        }
      } else if (stage === 'factor') {
        await request('gate', { step: 'factor', code: (recovery ? f('recovery-code') : f('code')).value.trim(), recovery: recovery ? '1' : '0' });
        if (live()) await execute(live);
      } else if (stage === 'setup' && prepared) {
        const result = await request('confirm', { use_gate: '1', code: f('code').value.trim() });
        if (live()) finish(result);
      } else if (stage === 'link') {
        await checkLink(live);
      } else if (stage === 'preferences') {
        const result = await request('telegram/preferences', { security: Number(f('alerts').checked), regular: Number(f('regular').checked) });
        if (live()) finish(result);
      } else if (stage === 'confirm' && operation.action === 'unlink') {
        const result = await request('telegram/unlink', { confirm: '1' });
        if (live()) finish(result);
      } else if (stage === 'confirm') {
        const result = await request('manage', { ...operation, use_gate: '1' });
        if (live()) finish(result);
      }
    });
  });
  const renderAlternatives = result => {
    const alternatives = f('alternatives');
    alternatives.replaceChildren();
    for (const other of result.alternatives || []) {
      if (other === (result.method || factorMethod)) continue;
      const button = node('button', name(other), 'settings-secondary');
      button.type = 'button';
      button.addEventListener('click', () => run(active => sendFactor(active, other)));
      alternatives.append(button);
    }
    alternatives.hidden = !alternatives.childElementCount;
  };
  const sendFactor = async (live, method) => {
    const result = await request('gate', { step: 'send', method });
    if (!live()) return;
    if (!result.sent) {
      f('notice').textContent = '';
      error(result.error);
      sendCooldown.start(result.resend_after || 0);
      if (method === factorMethod) renderAlternatives(result);
      return;
    }
    factorMethod = result.method || method;
    renderAlternatives(result);
    sent = true;
    show();
    sendCooldown.start(result.resend_after ?? (factorMethod === 'totp' ? 0 : 60));
  };
  const sendSetup = async live => {
    f('notice').textContent = '';
    const result = await request(prepared ? 'resend' : 'setup',
      { method: operation.method, use_gate: '1' });
    if (!live() || stage !== 'setup') return;
    prepared = true;
    show();
    sendCooldown.start(result.resend_after ?? 60);
  };
  f('send').addEventListener('click', () => run(live =>
    stage === 'factor' ? sendFactor(live, factorMethod) : sendSetup(live)));
  f('recovery').addEventListener('click', () => { recovery = !recovery; show(); focusInput(); });
  modal.querySelectorAll('input').forEach(input => input.addEventListener('input', () => { error(''); syncSlots(); controls(); }));
  modal.querySelectorAll('[data-security-close]').forEach(button => button.addEventListener('click', close));
  modal.addEventListener('keydown', event => {
    if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); if (!busy) close(); }
  });
  const copy = async text => {
    try { await navigator.clipboard.writeText(text); f('notice').textContent = t('Скопировано.'); }
    catch { error('Не удалось скопировать. Выделите и сохраните коды вручную.'); }
  };
  f('copy-secret').addEventListener('click', () => copy(f('secret').textContent));
  f('copy-codes').addEventListener('click', () => copy(f('codes').textContent));
  document.addEventListener('click', event => panel.querySelectorAll('details[open]').forEach(menu => { if (!menu.contains(event.target)) menu.open = false; }));
  const loadOverview = async live => {
      const response = await fetch('/settings/security', { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
      const result = await response.json();
      if (!response.ok) {
        const failure = new Error(t(result.error));
        failure.sourceMessage = result.error;
        throw failure;
      }
      if (!live()) return;
      render(result);
      showOverview();
  };
  const leave = () => {
    generation++;
    panel.hidden = modal.hidden = true;
    clearSecrets();
    request('gate', { step: 'cancel' }).catch(() => {});
  };
  const load = () => {
    if (busy) return;
    begin('overview', '', settings.querySelector('[data-settings-tab="security"]'));
  };
  window.SonarySecurity = {
    load, leave,
    cancelGate: () => {
      if (modal.hidden) return false;
      if (!busy) close();
      return true;
    }
  };
  p('reload').addEventListener('click', load);
  new MutationObserver(() => {
    if (settings.hidden) leave();
    else if (settings.querySelector('[data-settings-tab="security"]').classList.contains('active')) load();
  }).observe(settings, { attributes: true, attributeFilter: ['hidden'] });
  const reminder = document.getElementById('securityReminder');
  if (!reminder || window.self !== window.top) return;
  reminder.querySelector('[data-security-later]').addEventListener('click', () => window.SonaryModal.close(reminder));
  reminder.querySelector('[data-security-connect]').addEventListener('click', () => {
    window.SonaryModal.close(reminder, () => {
      window.SonaryModal.open(settings);
      settings.querySelector('[data-settings-tab="security"]').click();
    });
  });
  request('reminder').then(result => { if (result.show) window.SonaryModal.open(reminder); }).catch(() => {});
});
