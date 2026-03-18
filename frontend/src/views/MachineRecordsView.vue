<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import AppLayout from '../components/AppLayout.vue'
import { ct600Menu } from '../menu'
import { useCt600Store } from '../stores/ct600'

const store = useCt600Store()
const loading = ref(true)
const error = ref('')

const machine = ref('')
const start = ref(null)
const end = ref(null)

const page = ref(1)
const pageSize = ref(50)

const data = ref({ total: 0, rows: [] })
const images = ref([])

const totalPages = computed(() => Math.max(1, Math.ceil((data.value.total || 0) / pageSize.value)))

const selectedImage = ref('')
const viewMode = ref('single') // 'single' | 'gallery'
const galleryCols = ref(3)
const galleryPage = ref(1)

const imageBaseUrl = computed(() => {
  // backend app mounts /ct600/static/results -> backend/data/results
  return `/api/ct600/static/results/${encodeURIComponent(machine.value)}`
})

async function loadRecords() {
  if (!machine.value) return
  loading.value = true
  error.value = ''
  try {
    data.value = await store.fetchMachineRecords(machine.value, {
      start: start.value,
      end: end.value,
      page: page.value,
      pageSize: pageSize.value,
      sortBy: 'Datetime',
      order: 'desc',
    })
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || 'Failed to load records'
  } finally {
    loading.value = false
  }
}

async function loadImages() {
  images.value = []
  selectedImage.value = ''
  if (!machine.value) return
  try {
    const res = await store.fetchMachineImages(machine.value)
    images.value = res.images || []
    selectedImage.value = images.value[0] || ''
  } catch {
    // non-fatal
  }
}

async function reloadAll() {
  page.value = 1
  await loadRecords()
  await loadImages()
}

onMounted(async () => {
  await store.fetchMetadata()
  start.value = store.metadata?.min_date ?? null
  end.value = store.metadata?.max_date ?? null
  machine.value = store.metadata?.machines?.[0] || ''
  await reloadAll()
})

watch(pageSize, async () => {
  page.value = 1
  await loadRecords()
})
</script>

<template>
  <AppLayout title="CT600 — Machine Records" username="CT600 Dashboard" :menu="ct600Menu">
    <div class="max-w-6xl mx-auto space-y-4">
      <div v-if="error" class="alert alert-error">
        <span class="material-icons">error</span>
        <span>{{ error }}</span>
      </div>

      <div class="card bg-base-100 shadow-sm">
        <div class="card-body">
          <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
            <fieldset class="fieldset md:col-span-2">
              <legend class="fieldset-legend">Machine</legend>
              <select class="select select-bordered w-full" v-model="machine" @change="reloadAll">
                <option v-for="m in store.metadata?.machines || []" :key="m" :value="m">{{ m.toUpperCase() }}</option>
              </select>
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
            <button class="btn btn-primary" @click="reloadAll" :disabled="loading || !machine">
              <span class="material-icons text-base mr-1">refresh</span>
              Reload
            </button>
          </div>
        </div>
      </div>

      <div v-if="loading" class="flex justify-center items-center h-48">
        <span class="loading loading-spinner loading-lg text-primary"></span>
      </div>

      <template v-else>
        <div class="card bg-base-100 shadow-sm">
          <div class="card-body">
            <div class="flex flex-col md:flex-row md:items-center gap-3 justify-between mb-3">
              <div class="text-sm opacity-70">
                {{ (machine || '').toUpperCase() }} — {{ data.total.toLocaleString() }} inspections
              </div>
              <div class="flex gap-2 items-center">
                <select class="select select-bordered select-sm" v-model.number="pageSize">
                  <option :value="25">25</option>
                  <option :value="50">50</option>
                  <option :value="100">100</option>
                </select>
                <div class="join">
                  <button class="btn btn-sm join-item" :disabled="page <= 1" @click="page--; loadRecords()">Prev</button>
                  <button class="btn btn-sm join-item" disabled>Page {{ page }} / {{ totalPages }}</button>
                  <button class="btn btn-sm join-item" :disabled="page >= totalPages" @click="page++; loadRecords()">Next</button>
                </div>
              </div>
            </div>

            <div class="overflow-x-auto">
              <table class="table table-zebra">
                <thead>
                  <tr>
                    <th>Image</th>
                    <th>Y-Diff (µm)</th>
                    <th>AI Judgment</th>
                    <th>Human Judgment</th>
                    <th>Date/Time</th>
                    <th>User</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(r, idx) in data.rows" :key="idx">
                    <td class="font-mono text-xs">{{ r['Image Name'] }}</td>
                    <td>{{ r['Y-Difference (microns)'] }}</td>
                    <td>{{ r['Judgment_Normalized'] }}</td>
                    <td>{{ r['Human_Judgment'] }}</td>
                    <td>{{ r['Datetime'] ? new Date(r['Datetime']).toLocaleString() : '' }}</td>
                    <td>{{ r['Username'] }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div class="card bg-base-100 shadow-sm">
          <div class="card-body">
            <div class="flex flex-col md:flex-row md:items-center gap-3 justify-between">
              <div class="text-sm font-medium">Inspection Image Viewer</div>
              <div class="tabs tabs-boxed">
                <a class="tab" :class="{ 'tab-active': viewMode === 'single' }" @click.prevent="viewMode = 'single'">Single</a>
                <a class="tab" :class="{ 'tab-active': viewMode === 'gallery' }" @click.prevent="viewMode = 'gallery'">Gallery</a>
              </div>
            </div>

            <div v-if="!images.length" class="mt-3 opacity-70">
              No images found for this machine.
            </div>

            <template v-else>
              <div v-if="viewMode === 'single'" class="mt-3 grid grid-cols-1 lg:grid-cols-4 gap-4">
                <div class="lg:col-span-3">
                  <div class="bg-base-200 rounded-box p-2">
                    <img v-if="selectedImage" class="w-full rounded-box" :src="`${imageBaseUrl}/${encodeURIComponent(selectedImage)}`" :alt="selectedImage" />
                    <div class="text-xs font-mono mt-2 opacity-70">{{ selectedImage }}</div>
                  </div>
                </div>
                <div class="lg:col-span-1">
                  <fieldset class="fieldset">
                    <legend class="fieldset-legend">Select Image</legend>
                    <select class="select select-bordered w-full" v-model="selectedImage">
                      <option v-for="img in images" :key="img" :value="img">{{ img }}</option>
                    </select>
                  </fieldset>
                </div>
              </div>

              <div v-else class="mt-3 space-y-3">
                <div class="flex items-center gap-3">
                  <label class="text-sm opacity-70">Cols</label>
                  <input type="range" min="2" max="5" v-model.number="galleryCols" class="range range-sm w-40" />
                  <span class="text-sm w-6">{{ galleryCols }}</span>
                </div>

                <div class="grid gap-3" :style="{ gridTemplateColumns: `repeat(${galleryCols}, minmax(0, 1fr))` }">
                  <div
                    v-for="img in images.slice((galleryPage-1)*galleryCols*3, (galleryPage)*galleryCols*3)"
                    :key="img"
                    class="bg-base-200 rounded-box p-2"
                  >
                    <img class="w-full rounded-box" :src="`${imageBaseUrl}/${encodeURIComponent(img)}`" :alt="img" />
                    <div class="text-[10px] font-mono mt-1 opacity-70 truncate">{{ img }}</div>
                  </div>
                </div>

                <div class="join">
                  <button class="btn btn-sm join-item" :disabled="galleryPage <= 1" @click="galleryPage--">Prev</button>
                  <button class="btn btn-sm join-item" disabled>
                    Page {{ galleryPage }} / {{ Math.max(1, Math.ceil(images.length / (galleryCols*3))) }}
                  </button>
                  <button class="btn btn-sm join-item" :disabled="galleryPage >= Math.max(1, Math.ceil(images.length / (galleryCols*3)))" @click="galleryPage++">
                    Next
                  </button>
                </div>
              </div>
            </template>
          </div>
        </div>
      </template>
    </div>
  </AppLayout>
</template>

