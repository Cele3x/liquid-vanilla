<script setup lang="ts">
import { ref, onMounted, computed, onUnmounted } from 'vue'
import placeholderImageDark from '@/assets/recipe-dark.png'
import RecommendationFilters from '@/components/RecommendationFilters.vue'
// Aliased: the component above already holds the RecommendationFilters name here
import type { RecommendationFilters as Filters } from '@/types/recommendations'
import { useTagStore } from '@/stores/tagStore'
import {
  RECOMMENDATION_SIZE,
  cardImageUrl,
  useRecommendationQueue
} from '@/composables/useRecommendationQueue'
import { useRecommendationFeed } from '@/composables/useRecommendationFeed'

// Below Tailwind's md breakpoint the page is an endless feed without locks; above it,
// a grid of 8 whose unlocked cards are replaced on demand.
const MOBILE_QUERY = '(max-width: 767px)'

// Start loading the next page this far before the end of the feed comes into view
const FEED_PRELOAD_MARGIN = '0px 0px 150% 0px'

const tagStore = useTagStore()

// Recipes carry tag ids; resolve them to the handful of names a card can show.
const cardTags = computed(() => (tagIds: string[]) => tagStore.cardTags(tagIds))

const mediaQuery = window.matchMedia(MOBILE_QUERY)
const isMobile = ref(mediaQuery.matches)

const queue = useRecommendationQueue()
const feed = useRecommendationFeed()
const { lockedRecipeIds, toggleLock, isLocked } = queue

let currentFilters: Filters | null = null

// The filter bar knows whether any filter narrows the results; the empty state points to it
const filterBar = ref<InstanceType<typeof RecommendationFilters> | null>(null)
const hasRestrictions = computed(() => (filterBar.value?.restrictions.length ?? 0) > 0)

const shownRecipes = computed(() =>
  isMobile.value ? feed.items.value : queue.recommendations.value
)
const loading = computed(() => (isMobile.value ? feed.loadingMore.value : queue.loading.value))
// A failed request also leaves the page empty, but the filters are not to blame then
const failed = computed(() => (isMobile.value ? feed.failed.value : queue.failed.value))

const loadingPlaceholders = computed(() => {
  if (!loading.value) return 0
  // The feed waits for a whole page; the grid only for its unlocked slots
  if (isMobile.value) return RECOMMENDATION_SIZE
  return Math.max(0, RECOMMENDATION_SIZE - queue.recommendations.value.length)
})

// End-of-feed sentinel: while it is near the viewport, keep appending pages
const sentinel = ref<HTMLElement | null>(null)
let sentinelNear = false
let pumping = false
let observer: IntersectionObserver | null = null

const pumpFeed = async () => {
  if (pumping) return
  pumping = true
  try {
    while (sentinelNear && isMobile.value && !feed.exhausted.value) {
      const before = feed.items.value.length
      await feed.loadMore()
      // Nothing arrived (request failed): stop rather than spin; scrolling retries
      if (feed.items.value.length === before) break
    }
  } finally {
    pumping = false
  }
}

const loadRecommendations = async () => {
  if (!currentFilters) return
  if (isMobile.value) {
    await feed.setFilters(currentFilters)
    pumpFeed()
  } else {
    await queue.setFilters(currentFilters)
  }
}

const onFiltersChanged = (filters: Filters) => {
  currentFilters = filters
  // New filters start a new list, which begins at the top
  window.scrollTo({ top: 0 })
  loadRecommendations()
}

const fetchRecommendations = async () => {
  if (isMobile.value) {
    await feed.reset()
    pumpFeed()
  } else {
    await queue.refresh()
  }
}

const onBreakpointChange = (event: MediaQueryListEvent) => {
  isMobile.value = event.matches
  loadRecommendations()
}

// Pull-to-refresh variables
const pullToRefresh = ref(false)
const startY = ref(0)
const currentY = ref(0)
const pullDistance = ref(0)
const isPulling = ref(false)
const refreshThreshold = 80

// Pull-to-refresh functionality
const handleTouchStart = (event: TouchEvent) => {
  if (!isMobile.value || window.scrollY > 0 || loading.value) return
  // Scrolling the open filter sheet must not pull the page
  if ((event.target as Element | null)?.closest?.('.recommendation-filters')) return
  startY.value = event.touches[0].clientY
  isPulling.value = true
}

const handleTouchMove = (event: TouchEvent) => {
  if (!isPulling.value || loading.value) return

  currentY.value = event.touches[0].clientY
  pullDistance.value = Math.max(0, currentY.value - startY.value)

  if (pullDistance.value > 0) {
    pullToRefresh.value = true
    // Prevent default scrolling when pulling down from top
    if (window.scrollY === 0) {
      event.preventDefault()
    }
  }
}

const handleTouchEnd = () => {
  if (!isPulling.value) return

  isPulling.value = false

  if (pullDistance.value >= refreshThreshold) {
    // Trigger refresh
    fetchRecommendations()
  }

  // Reset pull state
  pullToRefresh.value = false
  pullDistance.value = 0
  startY.value = 0
  currentY.value = 0
}

onMounted(() => {
  tagStore.fetchTags()

  mediaQuery.addEventListener('change', onBreakpointChange)

  // Touch handlers check the breakpoint themselves, so rotating a tablet just works
  document.addEventListener('touchstart', handleTouchStart, { passive: false })
  document.addEventListener('touchmove', handleTouchMove, { passive: false })
  document.addEventListener('touchend', handleTouchEnd)

  if (sentinel.value && 'IntersectionObserver' in window) {
    observer = new IntersectionObserver(
      ([entry]) => {
        sentinelNear = entry.isIntersecting
        if (sentinelNear) pumpFeed()
      },
      { rootMargin: FEED_PRELOAD_MARGIN }
    )
    observer.observe(sentinel.value)
  }
})

onUnmounted(() => {
  mediaQuery.removeEventListener('change', onBreakpointChange)
  document.removeEventListener('touchstart', handleTouchStart)
  document.removeEventListener('touchmove', handleTouchMove)
  document.removeEventListener('touchend', handleTouchEnd)
  observer?.disconnect()
})

// Initial load will be triggered by RecommendationFilters component
// after it loads persisted filters from localStorage
</script>

<template>
  <div class="container mx-auto px-4 py-8">
    <!-- Pull-to-refresh indicator (mobile only) -->
    <div
      v-if="pullToRefresh && isPulling"
      class="fixed top-0 left-0 right-0 z-50 flex justify-center pt-4 md:hidden transition-opacity duration-200"
      :style="{ transform: `translateY(${Math.min(pullDistance * 0.5, 40)}px)` }"
    >
      <div
        class="bg-gold-light dark:bg-gold text-primary px-4 py-2 flex items-center gap-2 shadow-lg"
      >
        <svg class="w-4 h-4 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
          />
        </svg>
        <span class="text-sm font-medium">
          {{
            pullDistance >= refreshThreshold
              ? 'Loslassen zum Aktualisieren'
              : 'Herunterziehen zum Aktualisieren'
          }}
        </span>
      </div>
    </div>

    <!-- Filter Component -->
    <!-- Edge to edge on phones: cancel the page padding so the sticky bar spans the screen -->
    <RecommendationFilters
      ref="filterBar"
      class="mb-8 -mx-4 md:mx-0"
      @filters-changed="onFiltersChanged"
    />

    <div v-if="!isMobile" class="text-center mb-8">
      <button
        @click="fetchRecommendations"
        :disabled="loading || lockedRecipeIds.size >= RECOMMENDATION_SIZE"
        class="bg-gold-light dark:bg-gold hover:bg-gold-hover-light dark:hover:bg-gold-hover text-primary font-montserrat font-medium py-3 px-6 transition-colors duration-200 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {{ loading ? 'Lädt...' : 'Neue Empfehlungen holen' }}
      </button>
    </div>

    <div
      v-if="shownRecipes.length || loadingPlaceholders > 0"
      class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6"
    >
      <!-- Regular Recipe Cards -->
      <div
        v-for="recipe in shownRecipes"
        :key="recipe.id"
        class="relative overflow-hidden shadow-lg transition-all duration-300 ease-in-out hover:shadow-2xl"
        :class="{
          'ring-2 ring-gold-light dark:ring-gold ring-opacity-60': !isMobile && isLocked(recipe.id)
        }"
      >
        <!-- Lock/Unlock Button -->
        <button
          v-if="!isMobile"
          @click="toggleLock(recipe.id)"
          class="absolute top-3 right-3 z-10 p-3 transition-all duration-200 hover:scale-110 cursor-pointer"
          :class="
            isLocked(recipe.id)
              ? 'bg-gold-light dark:bg-gold text-primary shadow-lg hover:bg-gold-hover-light dark:hover:bg-gold-hover'
              : 'bg-black/40 text-white hover:bg-gold-light dark:hover:bg-gold hover:text-primary'
          "
          :title="isLocked(recipe.id) ? 'Rezept entsperren' : 'Rezept sperren'"
        >
          <svg
            v-if="isLocked(recipe.id)"
            class="w-6 h-6"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
            />
          </svg>
          <svg v-else class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              stroke-width="2"
              d="M8 11V7a4 4 0 118 0m-4 8v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2z"
            />
          </svg>
        </button>

        <a
          :href="recipe.sourceUrl"
          target="_blank"
          rel="noopener noreferrer"
          class="block relative recipe-item"
        >
          <!-- Recipe Image -->
          <div class="relative overflow-hidden h-48 w-full">
            <img
              :src="cardImageUrl(recipe) || placeholderImageDark"
              :alt="recipe.title"
              loading="lazy"
              class="recipe-image object-cover w-full h-full transition-transform duration-300 ease-in-out"
            />
          </div>

          <!-- Recipe Subsection -->
          <div class="p-4 min-h-[120px]">
            <!-- Recipe Tags -->
            <div
              v-if="cardTags(recipe.tagIds ?? []).names.length"
              class="flex items-center justify-center flex-nowrap gap-3 mb-3"
            >
              <span
                v-for="tag in cardTags(recipe.tagIds ?? []).names"
                :key="tag"
                class="text-gold-light dark:text-gold text-xs font-montserrat font-medium tracking-wider truncate hover:text-gold-hover-light dark:hover:text-gold-hover transition-colors duration-200"
              >
                {{ tag.toUpperCase() }}
              </span>
              <span
                v-if="cardTags(recipe.tagIds ?? []).hiddenCount"
                :title="cardTags(recipe.tagIds ?? []).allNames.join(' · ')"
                class="text-gold-light/70 dark:text-gold/70 text-xs font-montserrat font-medium tracking-wider shrink-0 cursor-pointer hover:text-gold-hover-light dark:hover:text-gold-hover transition-colors duration-200"
              >
                +{{ cardTags(recipe.tagIds ?? []).hiddenCount }}
              </span>
            </div>

            <!-- Recipe Title -->
            <h3
              class="text-dark dark:text-light font-raleway text-lg font-normal tracking-wide text-center mb-3"
            >
              {{ recipe.title.toUpperCase() }}
            </h3>

            <!-- Recipe Rating -->
            <div
              v-if="recipe.rating"
              class="recipe-rating flex items-center justify-center gap-3 text-gold-light dark:text-gold"
            >
              <div class="tracking-wider text-sm flex items-center gap-2">
                <div class="flex">
                  <span v-for="n in Math.floor(recipe.rating)" :key="n">★</span>
                  <span v-if="recipe.rating % 1 >= 0.5" class="opacity-40">★</span>
                </div>
                <span class="font-montserrat text-xs">{{ recipe.rating.toFixed(1) }}</span>
              </div>
              <span class="text-[8px] text-gold-light dark:text-gold">◆</span>
              <span class="font-montserrat text-xs font-medium tracking-wider">
                {{ recipe.sourceRatingVotes || 0 }} STIMMEN
              </span>
            </div>
          </div>
        </a>
      </div>

      <!-- Loading Placeholder Cards -->
      <div
        v-for="n in loadingPlaceholders"
        :key="'loading-' + n"
        class="relative overflow-hidden shadow-lg transition-all duration-300 ease-in-out border border-gray-300 dark:border-gray-600"
      >
        <!-- Image Area -->
        <div
          class="relative overflow-hidden h-48 w-full bg-transparent flex items-center justify-center"
        >
          <!-- Big Loading Spinner -->
          <svg
            class="animate-spin h-16 w-16 text-dark dark:text-gold-light"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle
              class="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              stroke-width="4"
            ></circle>
            <path
              class="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
            ></path>
          </svg>
        </div>

        <!-- Content Area -->
        <div class="p-4 min-h-[120px]">
          <!-- Empty content to match recipe card height -->
        </div>
      </div>
    </div>

    <!-- End of the feed: nearing it appends the next page -->
    <div ref="sentinel" class="h-px" aria-hidden="true"></div>

    <p
      v-if="isMobile && feed.exhausted.value && shownRecipes.length"
      class="text-center mt-8 text-dark dark:text-light"
    >
      Keine weiteren Empfehlungen für diese Filter.
    </p>

    <div
      v-if="!loading && !shownRecipes.length && loadingPlaceholders === 0"
      class="text-center mt-8"
    >
      <template v-if="failed">
        <p class="text-dark dark:text-light text-lg mb-4">
          Empfehlungen konnten nicht geladen werden.
        </p>
        <button
          type="button"
          class="h-9 px-5 text-sm font-montserrat font-medium bg-gold-light dark:bg-gold text-primary hover:bg-gold-hover-light dark:hover:bg-gold-hover transition-colors cursor-pointer"
          @click="loadRecommendations"
        >
          Erneut versuchen
        </button>
      </template>
      <template v-else>
        <p class="text-dark dark:text-light text-lg">Keine Rezepte für diese Filter.</p>
        <p v-if="hasRestrictions" class="text-sm text-secondary dark:text-accent mt-2">
          Entferne oben einen Filter mit ×, um mehr Rezepte zu sehen.
        </p>
      </template>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.recipe-item:hover .recipe-image {
  transform: scale(1.05);
}

.recipe-rating:hover {
  @extend .text-gold-hover !optional;
}
</style>
