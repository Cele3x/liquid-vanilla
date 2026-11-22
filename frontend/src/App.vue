<script setup lang="ts">
import { onMounted } from 'vue'
import { RouterView } from 'vue-router'
import NavigationBar from './components/NavigationBar.vue'
import { useDarkMode } from './composables/useDarkMode'
import { useHeaderVisibility } from './composables/useHeaderVisibility'

const { initializeDarkMode } = useDarkMode()
// The header slides away while scrolling down and returns on any upward scroll
const { hidden: headerHidden } = useHeaderVisibility()

onMounted(() => {
  initializeDarkMode()
})
</script>

<template>
  <div class="min-h-screen bg-primary-light dark:bg-primary text-dark dark:text-light">
    <header
      class="sticky top-0 z-40 transition-transform duration-300 ease-in-out"
      :class="{ '-translate-y-full': headerHidden }"
    >
      <NavigationBar />
    </header>
    <main class="container mx-auto">
      <RouterView />
    </main>
  </div>
</template>
