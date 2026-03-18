<script setup>
import { useRoute } from 'vue-router'

defineProps({
  menu: { type: Object, default: () => ({}) },
})

const route = useRoute()
</script>

<template>
  <ul class="menu w-full px-0">
    <li v-for="(item, key) in menu" :key="key">
      <router-link
        :to="`/${item.screen}`"
        class="flex items-center gap-3 px-4 py-3 text-sm font-medium rounded-none"
        :class="route.path === `/${item.screen}`
          ? 'bg-white/10 text-white'
          : 'text-blue-grey-100 hover:bg-white/10 hover:text-white'"
        style="color: #ECEFF1;"
        active-class="!bg-white/10 !text-white"
      >
        <span class="material-icons text-xl">{{ item.icon }}</span>
        {{ item.title }}
      </router-link>
    </li>
  </ul>
</template>
