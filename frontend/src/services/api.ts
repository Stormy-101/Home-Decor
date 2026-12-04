import axios from 'axios'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api',
  headers: { 'Content-Type': 'application/json' },
  timeout: 10000,
})

function getGuestToken() {
  let token = localStorage.getItem('guest_session_token')
  if (!token) { token = crypto.randomUUID(); localStorage.setItem('guest_session_token', token) }
  return token
}

api.interceptors.request.use((config) => {
  const accessToken = localStorage.getItem('access_token')
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  config.headers['X-Guest-Token'] = getGuestToken()
  return config
})
