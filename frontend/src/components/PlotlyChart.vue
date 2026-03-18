<script setup>
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import Plotly from 'plotly.js-dist-min'

const props = defineProps({
  data: { type: Array, default: () => [] },
  layout: { type: Object, default: () => ({}) },
  config: { type: Object, default: () => ({ displayModeBar: false, responsive: true }) },
  height: { type: Number, default: 400 },
})

const el = ref(null)

async function render() {
  if (!el.value) return
  const layout = { ...props.layout, height: props.height, margin: props.layout?.margin ?? { t: 20, b: 40, l: 50, r: 20 } }
  await Plotly.react(el.value, props.data, layout, props.config)
}

onMounted(render)
watch(() => [props.data, props.layout, props.height], render, { deep: true })

onBeforeUnmount(() => {
  if (el.value) Plotly.purge(el.value)
})
</script>

<template>
  <div ref="el" />
</template>

