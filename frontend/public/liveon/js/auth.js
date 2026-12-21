(() => {
  const sessionKey = 'enshora.auth';
  const message = document.querySelector('#authMessage');
  const form = document.querySelector('#loginForm, #signupForm');
  const isSignup = form.id === 'signupForm';
  const submit = form.querySelector('button[type="submit"]');

  if (!isSignup && new URLSearchParams(location.search).has('registered')) {
    message.textContent = '회원가입이 완료됐어요. 로그인해 주세요.';
    message.classList.add('is-success');
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    message.textContent = '';
    message.classList.remove('is-success');
    if (!form.reportValidity()) return;

    const values = Object.fromEntries(new FormData(form));
    const payload = {
      login_id: values.login_id.trim(),
      password: values.password,
    };
    if (isSignup) payload.email = values.email.trim();

    submit.disabled = true;
    submit.textContent = isSignup ? '가입 중…' : '로그인 중…';
    try {
      const response = await fetch(isSignup ? '/api/signup' : '/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        cache: 'no-store',
        body: JSON.stringify(payload),
      });
      const result = await response.json().catch(() => null);
      const expectedStatus = isSignup ? 201 : 200;
      if (response.status !== expectedStatus) {
        throw new Error(result?.error?.message || '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.');
      }

      if (isSignup) {
        location.assign('/login.html?registered=1');
        return;
      }
      if (!result?.access_token || !result?.expires_in || !result?.user?.login_id) {
        throw new Error('로그인 결과를 확인할 수 없습니다. 다시 시도해 주세요.');
      }
      sessionStorage.setItem(sessionKey, JSON.stringify({
        access_token: result.access_token,
        expires_at: Date.now() + result.expires_in * 1000,
        user: result.user,
      }));
      location.assign('/');
    } catch (error) {
      message.textContent = error instanceof Error
        ? error.message
        : '서버에 연결할 수 없습니다. 연결 상태를 확인해 주세요.';
    } finally {
      submit.disabled = false;
      submit.innerHTML = isSignup
        ? '회원가입 <span aria-hidden="true">→</span>'
        : '로그인 <span aria-hidden="true">→</span>';
    }
  });
})();
