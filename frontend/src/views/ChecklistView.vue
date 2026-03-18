<script setup>
import { onMounted, ref } from 'vue'
import AppLayout from '../components/AppLayout.vue'
import { ct600Menu } from '../menu'
import { useCt600Store } from '../stores/ct600'

const store = useCt600Store()
const loading = ref(true)
const error = ref('')

const start = ref(null)
const end = ref(null)
const rows = ref([])

async function reload() {
  loading.value = true
  error.value = ''
  try {
    if (!store.metadata) await store.fetchMetadata()
    const res = await store.fetchChecklist({ start: start.value, end: end.value })
    rows.value = res.rows || []
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || 'Failed to load checklist'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await store.fetchMetadata()
  start.value = store.metadata?.min_date ?? null
  end.value = store.metadata?.max_date ?? null
  await reload()
})
</script>

<template>
  <AppLayout title="CT600 — Checklist" username="CT600 Dashboard" :menu="ct600Menu">
    <div class="max-w-6xl mx-auto space-y-4">
      <div v-if="error" class="alert alert-error">
        <span class="material-icons">error</span>
        <span>{{ error }}</span>
      </div>

      <div class="card bg-base-100 shadow-sm">
        <div class="card-body">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <fieldset class="fieldset">
              <legend class="fieldset-legend">Start date</legend>
              <input class="input input-bordered w-full" type="date" v-model="start" />
            </fieldset>
            <fieldset class="fieldset">
              <legend class="fieldset-legend">End date</legend>
              <input class="input input-bordered w-full" type="date" v-model="end" />
            </fieldset>
            <div class="flex items-end justify-end">
              <button class="btn btn-primary w-full md:w-auto" @click="reload" :disabled="loading">
                <span class="material-icons text-base mr-1">refresh</span>
                Reload
              </button>
            </div>
          </div>
        </div>
      </div>

      <div v-if="loading" class="flex justify-center items-center h-48">
        <span class="loading loading-spinner loading-lg text-primary"></span>
      </div>

      <div v-else class="card bg-base-100 shadow-sm">
        <div class="card-body">
          <div class="overflow-x-auto">
            <table class="table table-zebra">
              <thead>
                <tr>
                  <th>Machine</th>
                  <th>User</th>
                  <th>Last Inspected</th>
                  <th>AI Judgment</th>
                  <th>Human Judgment</th>
                  <th>Y-Diff (µm)</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in rows" :key="r.machine">
                  <td class="font-mono">{{ (r.machine || '').toUpperCase() }}</td>
                  <td>{{ r.username || '' }}</td>
                  <td>{{ r.last_inspected ? new Date(r.last_inspected).toLocaleString() : '' }}</td>
                  <td>{{ r.ai_judgment || '' }}</td>
                  <td>{{ r.human_judgment || '' }}</td>
                  <td>{{ r.y_diff || '' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

