<script setup>
import AppLayout from '../components/AppLayout.vue'
import { ct600Menu } from '../menu'
</script>

<template>
  <AppLayout title="CT600 — Email Records" username="CT600 Dashboard" :menu="ct600Menu">
    <div class="max-w-4xl mx-auto">
      <div class="card bg-base-100 shadow-sm">
        <div class="card-body">
          <h2 class="card-title">Email Notification Record</h2>
          <p class="opacity-70">Email notification history and status will be displayed here.</p>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

