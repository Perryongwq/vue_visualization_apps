<script setup>
import { onMounted } from 'vue'

onMounted(() => {
  // Full browser navigation — backend clears cookie then redirects to SSO logout
  window.location.href = '/api/logout'
})
</script>

<template>
  <div class="min-h-screen bg-base-200 flex items-center justify-center">
    <div class="card bg-base-100 shadow-xl w-full max-w-sm text-center">
      <div class="card-body items-center gap-4">
        <span class="loading loading-spinner loading-lg text-primary"></span>
        <p class="text-base-content/60 text-sm">Signing out…</p>
      </div>
    </div>
  </div>
</template>
