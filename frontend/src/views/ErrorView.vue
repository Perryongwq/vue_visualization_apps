<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()
const code = route.query.code || '401'
</script>

<template>
  <div class="min-h-screen bg-base-200 flex items-center justify-center">
    <div class="card bg-base-100 shadow-xl w-full max-w-sm text-center">
      <div class="card-body items-center gap-4">
        <span class="material-icons text-6xl text-error">lock</span>
        <h1 class="text-2xl font-bold text-base-content">Access Denied</h1>
        <p class="text-base-content/60">Error {{ code }} — You do not have permission to access this page.</p>
        <a href="/api/" class="btn btn-primary btn-sm mt-2">Return to Login</a>
      </div>
    </div>
  </div>
</template>
