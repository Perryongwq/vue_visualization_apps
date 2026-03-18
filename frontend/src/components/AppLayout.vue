<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import SideMenu from './SideMenu.vue'

const props = defineProps({
  title: { type: String, default: 'Dashboard' },
  username: { type: String, default: '' },
  menu: { type: Object, default: () => ({}) },
})

const router = useRouter()

// Live clock
const day = ref('')
const daynum = ref('')
const month = ref('')
const year = ref('')
const time = ref('')

const months = ['January','February','March','April','May','June','July','August','September','October','November','December']
const days = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday']

let clockInterval = null

function updateClock() {
  const now = new Date()
  day.value = days[now.getDay()]
  daynum.value = now.getDate()
  month.value = months[now.getMonth()]
  year.value = now.getFullYear()
  time.value = now.toLocaleTimeString('en-US', { hour12: false })
}

onMounted(() => {
  updateClock()
  clockInterval = setInterval(updateClock, 1000)
})

onUnmounted(() => clearInterval(clockInterval))

async function handleLogout() {
  router.push('/logout')
}
</script>

<template>
  <div class="drawer lg:drawer-open min-h-screen" data-theme="light">
    <input id="sidebar-toggle" type="checkbox" class="drawer-toggle" />

    <!-- ── Main area ── -->
    <div class="drawer-content flex flex-col bg-base-200">

      <!-- Top navbar -->
      <header class="navbar bg-base-100 shadow-sm sticky top-0 z-20 min-h-[64px]">
        <!-- Mobile hamburger -->
        <label for="sidebar-toggle" class="btn btn-ghost lg:hidden mr-1">
          <span class="material-icons">menu</span>
        </label>

        <span class="text-lg font-medium text-base-content/70 flex-none">{{ title }}</span>

        <div class="flex-1"></div>

        <!-- Date / time display -->
        <div class="hidden sm:flex flex-col items-end text-sm text-base-content/60 mr-3 leading-tight">
          <span>{{ day }}, {{ daynum }} {{ month }} {{ year }}</span>
          <span class="font-mono text-base font-semibold text-base-content">{{ time }}</span>
        </div>
      </header>

      <!-- Page content slot -->
      <main class="flex-1 p-4">
        <slot />
      </main>

      <!-- Footer -->
      <footer class="footer footer-center p-3 bg-base-100 text-base-content/50 text-xs border-t border-base-300">
        <span>Copyright © {{ year }} &nbsp;·&nbsp; Support by SP5143</span>
      </footer>
    </div>

    <!-- ── Sidebar ── -->
    <div class="drawer-side z-30">
      <label for="sidebar-toggle" class="drawer-overlay"></label>

      <aside class="flex flex-col w-64 min-h-full" style="background-color:#263238; color:#ECEFF1;">

        <!-- Drawer header: logo + user -->
        <div class="p-4 border-b border-white/10">
          <img src="/slogan_m_red_2.png" alt="Logo" class="h-12 mb-5 mx-auto" />
          <div class="flex items-center gap-2">
            <span class="text-sm font-medium truncate flex-1">{{ username }}</span>
            <!-- Logout dropdown -->
            <div class="dropdown dropdown-end">
              <button tabindex="0" class="btn btn-ghost btn-xs btn-circle text-white/70 hover:text-white">
                <span class="material-icons text-base">arrow_drop_down</span>
              </button>
              <ul tabindex="0" class="dropdown-content menu bg-base-100 rounded-box shadow-lg w-36 text-base-content z-50">
                <li><a @click.prevent="handleLogout">Logout</a></li>
              </ul>
            </div>
          </div>
        </div>

        <!-- Navigation -->
        <nav class="flex-1 py-2" style="background-color:#37474F;">
          <SideMenu :menu="menu" />
        </nav>

      </aside>
    </div>
  </div>
</template>
