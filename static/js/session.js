// The server owns the idle deadline. Passive checks never renew the session.
(() => {
  const dialog = document.getElementById('idle-warning');
  if (!dialog) return;
  const counter = document.getElementById('idle-time');
  const resume = document.getElementById('idle-continue');
  const root = document.documentElement;
  const title = dialog.querySelector('#idle-heading');
  const text = dialog.querySelector('#idle-instructions');
  const clock = dialog.querySelector('#idle-clock');
  const original = [title.textContent, text.textContent, resume.textContent];
  let offline = false;
  let deadline = 0;
  let warning = 60;
  let timer;
  let stopped = false;
  let leaving = false;
  let pending;

  function pauseWorkspace() {
    offline = true;
    title.textContent = 'Waiting for the local workspace';
    text.textContent = 'The app may still be processing a scan. Check that the launcher is open and retry. Unsaved work can be restored if your session is still active.';
    resume.textContent = 'Check connection';
    clock.hidden = true;
    root.classList.add('session-paused');
    root.classList.remove('session-checking');
    if (!dialog.open) dialog.showModal();
  }

  function closeWorkspace(reason) {
    stopped = true;
    clearTimeout(timer);
    if (dialog.open) dialog.close();
    document.title = 'Session ended — VeriShield';
    const main = document.createElement('main');
    main.className = 'session-card';
    const heading = document.createElement('h2');
    heading.textContent = 'Workspace hidden';
    const message = document.createElement('p');
    message.textContent = reason;
    const link = document.createElement('a');
    link.href = dialog.dataset.login;
    link.textContent = 'Return to sign in';
    main.append(heading, message, link);
    document.body.replaceChildren(main);
    document.body.className = 'session-ended';
    root.classList.remove('session-paused');
    root.classList.remove('session-checking');
    link.focus();
  }

  function tick() {
    clearTimeout(timer);
    if (stopped || leaving || document.hidden) return;
    const remaining = Math.ceil((deadline - Date.now()) / 1000);
    if (remaining <= 0) {
      root.classList.add('session-checking');
      check(false);
      return;
    }
    if (remaining <= warning) {
      counter.textContent = remaining + (remaining === 1 ? ' second' : ' seconds');
      if (!dialog.open) dialog.showModal();
      timer = setTimeout(tick, 1000);
    } else {
      if (dialog.open) dialog.close();
      // Recheck before displaying the warning in case a different tab is active.
      timer = setTimeout(() => check(false), Math.min(30, remaining - warning) * 1000);
    }
  }

  async function check(extend) {
    if (stopped || leaving) return;
    if (pending) {
      if (!extend) return;
      pending.abort();
    }
    const controller = new AbortController();
    pending = controller;
    const timeout = setTimeout(() => controller.abort(), 8000);
    clearTimeout(timer);
    const headers = {'X-Workspace-View': dialog.dataset.view};
    if (extend) {
      resume.disabled = true;
      headers['X-CSRF-Token'] = dialog.dataset.token;
    }
    try {
      const response = await fetch(extend ? dialog.dataset.continue : dialog.dataset.state, {
        method: extend ? 'POST' : 'GET', headers, cache: 'no-store',
        credentials: 'same-origin', signal: controller.signal
      });
      if (pending !== controller || leaving) return;
      if (response.status >= 500) {
        pauseWorkspace();
        return;
      }
      if (!response.ok) {
        closeWorkspace('Your session expired or changed. Sign in again to review the current record.');
        return;
      }
      const state = await response.json();
      if (pending !== controller || leaving) return;
      if (!Number.isFinite(state.remaining) || state.remaining <= 0) throw new Error('Missing deadline');
      if (offline) {
        offline = false;
        root.classList.remove('session-paused');
        [title.textContent, text.textContent, resume.textContent] = original;
        clock.hidden = false;
      }
      deadline = Date.now() + state.remaining * 1000;
      warning = state.warning;
      root.classList.remove('session-checking');
      tick();
    } catch {
      if (!leaving && pending === controller) {
        pauseWorkspace();
      }
    } finally {
      clearTimeout(timeout);
      if (pending === controller) {
        pending = null;
        resume.disabled = false;
      }
    }
  }

  resume.addEventListener('click', () => check(!offline));
  dialog.addEventListener('cancel', event => event.preventDefault());
  document.addEventListener('visibilitychange', () => {
    if (stopped) return;
    if (document.hidden) {
      clearTimeout(timer);
      root.classList.add('session-checking');
    } else {
      check(false);
    }
  });
  window.addEventListener('pagehide', () => {
    leaving = true;
    clearTimeout(timer);
    if (pending) pending.abort();
    pending = null;
    if (!stopped) root.classList.add('session-checking');
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted && !stopped) {
      leaving = false;
      check(false);
    }
  });
  check(false);
})();
