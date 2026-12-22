(() => {
  const sessionKey = 'enshora.auth';
  const message = document.querySelector('#authMessage');
  const form = document.querySelector('#loginForm, #signupForm');
  const isSignup = form.id === 'signupForm';
  const submit = form.querySelector('button[type="submit"]');
  const validationMessages = {
    login_id: {
      valueMissing: '아이디를 입력해 주세요.',
      tooShort: '아이디는 3자 이상 입력해 주세요.',
      tooLong: '아이디는 50자 이내로 입력해 주세요.',
      patternMismatch: '아이디는 영문, 숫자, 점(.), 밑줄(_), 하이픈(-)만 사용할 수 있어요.',
    },
    email: {
      valueMissing: '이메일 주소를 입력해 주세요.',
      typeMismatch: '이메일 주소를 name@example.com 형식으로 입력해 주세요. 예: test123@example.com',
      tooLong: '이메일 주소는 254자 이내로 입력해 주세요.',
    },
    password: {
      valueMissing: '비밀번호를 입력해 주세요.',
      tooShort: '비밀번호는 8자 이상 입력해 주세요.',
      tooLong: '비밀번호는 128자 이내로 입력해 주세요.',
    },
  };

  function validateForm() {
    const invalidInput = [...form.querySelectorAll('input')].find(input => !input.checkValidity());
    if (!invalidInput) return true;

    const fieldMessages = validationMessages[invalidInput.name];
    const validityKey = Object.keys(fieldMessages).find(key => invalidInput.validity[key]);
    invalidInput.setAttribute('aria-invalid', 'true');
    message.textContent = fieldMessages[validityKey] || '입력한 내용을 확인해 주세요.';
    invalidInput.focus();
    return false;
  }

  if (!isSignup && new URLSearchParams(location.search).has('registered')) {
    message.textContent = '회원가입이 완료됐어요. 로그인해 주세요.';
    message.classList.add('is-success');
  }

  form.addEventListener('input', event => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement)) return;
    if (input.checkValidity()) input.removeAttribute('aria-invalid');
    if (!message.classList.contains('is-success') && !form.querySelector('[aria-invalid="true"]')) {
      message.textContent = '';
    }
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    message.textContent = '';
    message.classList.remove('is-success');
    if (!validateForm()) return;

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
