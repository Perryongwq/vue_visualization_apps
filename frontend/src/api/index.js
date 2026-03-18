import axios from 'axios'

// Vite proxies /api/* to http://localhost:8000/*
const api = axios.create({
  baseURL: '/api',
  withCredentials: true, // send session cookie on every request
})

export default api
