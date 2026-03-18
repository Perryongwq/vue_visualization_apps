import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api'

export const useCt600Store = defineStore('ct600', () => {
  const metadata = ref(null)

  async function fetchMetadata() {
    const res = await api.get('/ct600/metadata')
    metadata.value = res.data
    return metadata.value
  }

  async function fetchOverview({ machines = [], start = null, end = null } = {}) {
    const params = {}
    if (machines?.length) params.machines = machines
    if (start) params.start = start
    if (end) params.end = end
    const res = await api.get('/ct600/overview', { params })
    return res.data
  }

  async function fetchChecklist({ start = null, end = null } = {}) {
    const params = {}
    if (start) params.start = start
    if (end) params.end = end
    const res = await api.get('/ct600/checklist', { params })
    return res.data
  }

  async function fetchMachineRecords(machine, { start = null, end = null, page = 1, pageSize = 50, sortBy = 'Datetime', order = 'desc' } = {}) {
    const params = { page, page_size: pageSize, sort_by: sortBy, order }
    if (start) params.start = start
    if (end) params.end = end
    const res = await api.get(`/ct600/machines/${encodeURIComponent(machine)}/records`, { params })
    return res.data
  }

  async function fetchMachineImages(machine) {
    const res = await api.get(`/ct600/machines/${encodeURIComponent(machine)}/images`)
    return res.data
  }

  return { metadata, fetchMetadata, fetchOverview, fetchChecklist, fetchMachineRecords, fetchMachineImages }
})

