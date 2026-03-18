<script setup>
import { computed, onMounted, ref } from 'vue'
import AppLayout from '../components/AppLayout.vue'
import PlotlyChart from '../components/PlotlyChart.vue'
import { ct600Menu } from '../menu'
import { useCt600Store } from '../stores/ct600'

const store = useCt600Store()

const loading = ref(true)
const error = ref('')

const machines = ref([])
const start = ref(null)
const end = ref(null)

const overview = ref(null)

const colors = computed(() => store.metadata?.colors ?? {})
const judgments = computed(() => store.metadata?.judgments ?? [])

function toYmd(d) {
  if (!d) return null
  // d is yyyy-mm-dd string already from input[type=date]
  return d
}

async function reload() {
  loading.value = true
  error.value = ''
  try {
    if (!store.metadata) await store.fetchMetadata()
    overview.value = await store.fetchOverview({
      machines: machines.value,
      start: toYmd(start.value),
      end: toYmd(end.value),
    })
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || 'Failed to load overview'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await store.fetchMetadata()
  // default date range (full) if available
  start.value = store.metadata?.min_date ?? null
  end.value = store.metadata?.max_date ?? null
  machines.value = [] // empty = all machines (API global still uses full set)
  await reload()
})

const pieData = computed(() => {
  if (!overview.value) return []
  const counts = overview.value.judgment_counts || {}
  const labels = judgments.value.filter((j) => (counts[j] ?? 0) > 0)
  const values = labels.map((j) => counts[j] ?? 0)
  const markerColors = labels.map((j) => colors.value[j] || '#95a5a6')
  return [
    {
      type: 'pie',
      labels,
      values,
      marker: { colors: markerColors },
      textinfo: 'label+percent',
      hoverinfo: 'label+value+percent',
    },
  ]
})

const pieLayout = computed(() => ({
  title: { text: 'Judgment Distribution', font: { size: 16 } },
  showlegend: true,
}))

const tsData = computed(() => {
  if (!overview.value) return []
  const pts = overview.value.timeseries || []
  const grouped = new Map()
  for (const p of pts) {
    const j = p.judgment || 'Unknown'
    if (!grouped.has(j)) grouped.set(j, [])
    grouped.get(j).push(p)
  }
  const traces = []
  for (const j of judgments.value) {
    const arr = grouped.get(j) || []
    if (!arr.length) continue
    traces.push({
      type: 'scatter',
      mode: 'markers',
      name: j,
      x: arr.map((p) => p.datetime),
      y: arr.map((p) => p.y_diff),
      marker: { color: colors.value[j] || '#95a5a6', size: 8, line: { width: 1, color: 'white' } },
      customdata: arr.map((p) => [p.image, p.machine]),
      hovertemplate:
        '<b>%{customdata[1]}</b><br>' +
        'Image: %{customdata[0]}<br>' +
        'Y-Diff: %{y:.2f} µm<br>' +
        'Time: %{x}<br>' +
        '<extra></extra>',
    })
  }
  return traces
})

const tsLayout = computed(() => ({
  title: { text: 'Y-Difference Over Time', font: { size: 16 } },
  xaxis: { title: 'Date & Time' },
  yaxis: { title: 'Y-Difference (µm)' },
  shapes: [
    {
      type: 'line',
      xref: 'paper',
      x0: 0,
      x1: 1,
      y0: 0,
      y1: 0,
      line: { color: 'gray', dash: 'dash', width: 1 },
      opacity: 0.5,
    },
  ],
}))
</script>

<template>
  <AppLayout title="CT600 — Overview" username="CT600 Dashboard" :menu="ct600Menu">
    <div class="max-w-6xl mx-auto space-y-4">
      <div v-if="error" class="alert alert-error">
        <span class="material-icons">error</span>
        <span>{{ error }}</span>
      </div>

      <div class="card bg-base-100 shadow-sm">
        <div class="card-body">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <fieldset class="fieldset">
              <legend class="fieldset-legend">Machines</legend>
              <select class="select select-bordered w-full" multiple v-model="machines">
                <option v-for="m in store.metadata?.machines || []" :key="m" :value="m">{{ m.toUpperCase() }}</option>
              </select>
              <div class="text-xs opacity-60 mt-1">Empty selection = all machines</div>
            </fieldset>

            <fieldset class="fieldset">
              <legend class="fieldset-legend">Start date</legend>
              <input class="input input-bordered w-full" type="date" v-model="start" />
            </fieldset>

            <fieldset class="fieldset">
              <legend class="fieldset-legend">End date</legend>
              <input class="input input-bordered w-full" type="date" v-model="end" />
            </fieldset>
          </div>

          <div class="flex justify-end gap-2 mt-3">
            <button class="btn btn-primary" @click="reload" :disabled="loading">
              <span class="material-icons text-base mr-1">refresh</span>
              Reload
            </button>
          </div>
        </div>
      </div>

      <div v-if="loading" class="flex justify-center items-center h-48">
        <span class="loading loading-spinner loading-lg text-primary"></span>
      </div>

      <template v-else-if="overview">
        <div class="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div class="stat bg-base-100 rounded-box shadow-sm">
            <div class="stat-title">Total Inspections</div>
            <div class="stat-value text-2xl">{{ overview.global.total.toLocaleString() }}</div>
          </div>
          <div class="stat bg-base-100 rounded-box shadow-sm">
            <div class="stat-title">No. of Machines</div>
            <div class="stat-value text-2xl">{{ overview.global.machines }}</div>
          </div>
          <div class="stat bg-base-100 rounded-box shadow-sm">
            <div class="stat-title">Good Rate</div>
            <div class="stat-value text-2xl">{{ overview.global.good_rate.toFixed(1) }}%</div>
          </div>
          <div class="stat bg-base-100 rounded-box shadow-sm">
            <div class="stat-title">Good Count/Total</div>
            <div class="stat-value text-2xl">{{ overview.global.good }}/{{ overview.global.total }}</div>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div class="card bg-base-100 shadow-sm">
            <div class="card-body">
              <PlotlyChart :data="pieData" :layout="pieLayout" :height="380" />
            </div>
          </div>
          <div class="card bg-base-100 shadow-sm">
            <div class="card-body">
              <div class="text-sm opacity-70 mb-2">Selected filters</div>
              <div class="grid grid-cols-2 gap-3">
                <div class="stat bg-base-200 rounded-box">
                  <div class="stat-title">Selected Total</div>
                  <div class="stat-value text-xl">{{ overview.selected.total.toLocaleString() }}</div>
                </div>
                <div class="stat bg-base-200 rounded-box">
                  <div class="stat-title">Selected Good Rate</div>
                  <div class="stat-value text-xl">{{ overview.selected.good_rate.toFixed(1) }}%</div>
                </div>
                <div class="stat bg-base-200 rounded-box">
                  <div class="stat-title">Min Y-Diff (µm)</div>
                  <div class="stat-value text-xl">{{ overview.selected.min_y === null ? 'N/A' : overview.selected.min_y.toFixed(2) }}</div>
                </div>
                <div class="stat bg-base-200 rounded-box">
                  <div class="stat-title">Max Y-Diff (µm)</div>
                  <div class="stat-value text-xl">{{ overview.selected.max_y === null ? 'N/A' : overview.selected.max_y.toFixed(2) }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="card bg-base-100 shadow-sm">
          <div class="card-body">
            <PlotlyChart :data="tsData" :layout="tsLayout" :height="420" />
          </div>
        </div>
      </template>
    </div>
  </AppLayout>
</template>

