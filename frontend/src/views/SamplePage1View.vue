<script setup>
import { useAuthStore } from '../stores/auth'
import AppLayout from '../components/AppLayout.vue'

const auth = useAuthStore()
</script>

<template>
  <AppLayout title="Sample Page 1">
    <div v-if="auth.user" class="max-w-4xl mx-auto">
      <div class="card bg-base-100 shadow-md">
        <div class="card-title px-6 py-4 rounded-t-2xl text-white"
             style="background: linear-gradient(135deg,#667eea 0%,#764ba2 100%);">
          <span class="material-icons text-3xl mr-3">dashboard</span>
          <h2 class="text-2xl font-medium">Sample Page 1</h2>
        </div>
        <div class="card-body">
          <form @submit.prevent>
            <div class="grid gap-5">

              <fieldset class="fieldset">
                <legend class="fieldset-legend">Field 1 <span class="text-error">*</span></legend>
                <input type="text" class="input input-bordered w-full" placeholder="Enter value" required />
              </fieldset>

              <fieldset class="fieldset">
                <legend class="fieldset-legend">Field 2</legend>
                <input type="text" class="input input-bordered w-full" placeholder="Enter value" />
              </fieldset>

              <fieldset class="fieldset">
                <legend class="fieldset-legend">Payroll <span class="text-error">*</span></legend>
                <input type="text" class="input input-bordered w-full bg-base-200"
                       :value="auth.user.payroll" disabled />
              </fieldset>

              <div class="flex justify-center gap-3 pt-2">
                <button type="submit" class="btn btn-primary">
                  <span class="material-icons text-base mr-1">save</span> Submit
                </button>
                <button type="reset" class="btn btn-ghost">
                  <span class="material-icons text-base mr-1">refresh</span> Reset
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
    <div v-else class="flex justify-center items-center h-48">
      <span class="loading loading-spinner loading-lg text-primary"></span>
    </div>
  </AppLayout>
</template>
