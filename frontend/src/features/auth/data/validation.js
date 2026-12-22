export const LOGIN_ID_FIELD = {
  name: 'login_id',
  label: '아이디',
  type: 'text',
  autocomplete: 'username',
  minlength: 3,
  maxlength: 50,
  pattern: '[A-Za-z0-9_.\\-]+',
  placeholder: '아이디를 입력해 주세요',
  hint: '3~50자 · 영문, 숫자, 점(.), 밑줄(_), 하이픈(-) 사용',
}

const MESSAGES = {
  login_id: {
    valueMissing: '아이디를 입력해 주세요.',
    tooShort: '아이디는 3자 이상 입력해 주세요.',
    tooLong: '아이디는 50자 이내로 입력해 주세요.',
    patternMismatch: '아이디는 영문, 숫자, 점(.), 밑줄(_), 하이픈(-)만 사용할 수 있어요.',
  },
  email: {
    valueMissing: '이메일 주소를 입력해 주세요.',
    typeMismatch:
      '이메일 주소를 name@example.com 형식으로 입력해 주세요. 예: test123@example.com',
    tooLong: '이메일 주소는 254자 이내로 입력해 주세요.',
  },
  password: {
    valueMissing: '비밀번호를 입력해 주세요.',
    tooShort: '비밀번호는 8자 이상 입력해 주세요.',
    tooLong: '비밀번호는 128자 이내로 입력해 주세요.',
  },
  admin_signup_key: {
    valueMissing: '관리자 가입키를 입력해 주세요.',
  },
}

export function validationMessage(name, validity) {
  const messages = MESSAGES[name]
  const key = Object.keys(messages).find((item) => validity[item])
  return messages[key] ?? '입력한 내용을 확인해 주세요.'
}
