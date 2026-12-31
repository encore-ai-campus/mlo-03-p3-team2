import { ref } from 'vue'
import { isSending } from '../../live/hooks/useSending.js'
import { useSession } from './useSession.js'

export const needsLogin = ref(false)

export function expireSession(router) {
  useSession().logout()
  if (isSending.value) {
    needsLogin.value = true
    return
  }
  return router.replace({ name: 'admin-login' })
}
