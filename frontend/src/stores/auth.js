import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const isAuthenticated = computed(() => user.value !== null)

  async function fetchUser(page = 'sample_page_1') {
    try {
      const response = await api.get(`/${page}/`)
      user.value = response.data
      return { ok: true }
    } catch (err) {
      user.value = null
      const status = err.response?.status
      if (status === 403) return { ok: false, reason: 'forbidden' }
      return { ok: false, reason: 'unauthenticated' }
    }
  }

  return { user, isAuthenticated, fetchUser }
})
