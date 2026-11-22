<template>
  <!-- Sticky below the header and sliding with it, so filters stay reachable anywhere -->
  <div
    class="recommendation-filters sticky z-30 transition-[top] duration-300 ease-in-out"
    :style="{ top: headerHidden ? '0px' : `${HEADER_HEIGHT}px` }"
  >
    <!-- Backdrop: tapping outside the open panel closes it -->
    <div
      v-if="showFilters"
      class="fixed inset-0 bg-black/30 -z-10"
      aria-hidden="true"
      @click="showFilters = false"
    ></div>

    <!-- Filter Toggle Button -->
    <button
      @click="showFilters = !showFilters"
      class="w-full flex items-center justify-between bg-light dark:bg-secondary hover:bg-secondary-light dark:hover:bg-primary px-4 py-3 transition-colors text-dark dark:text-light cursor-pointer"
      :class="{ 'bg-gold-light/20 dark:bg-gold/20 border-2 border': activeFiltersCount > 0 }"
    >
      <div class="flex items-center gap-2">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707v4.586l-4-2V12a1 1 0 00-.293-.707L3.293 4.707A1 1 0 013 4z"
          />
        </svg>
        <span class="font-medium">Rezept-Filter</span>
        <span
          v-if="activeFiltersCount > 0"
          class="bg-gold-light dark:bg-gold text-white text-sm px-2 py-1"
        >
          {{ activeFiltersCount }}
        </span>
      </div>
      <svg
        class="w-5 h-5 transition-transform duration-200"
        :class="{ 'rotate-180': showFilters }"
        fill="none"
        stroke="currentColor"
        viewBox="0 0 24 24"
      >
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
      </svg>
    </button>

    <!-- Filter Panel -->
    <div
      v-show="showFilters"
      class="absolute left-0 right-0 top-full max-h-[calc(100dvh-8rem)] overflow-y-auto overscroll-contain shadow-lg bg-white dark:bg-secondary border border p-4 space-y-6"
    >
      <!-- Quality Filter -->
      <div class="filter-section">
        <label class="block text-base font-medium text-dark dark:text-light mb-3">
          Qualität: {{ scoreLabel(filters.minScore) }}
        </label>
        <p class="text-sm text-secondary dark:text-accent mb-3">
          Vergleicht jedes Rezept mit den anderen der gleichen Seite, damit Rezepte von streng und
          großzügig bewertenden Seiten gemeinsam gefiltert werden können.
        </p>
        <div class="flex items-center gap-2 mb-2">
          <button
            v-for="preset in scorePresets"
            :key="preset"
            @click="filters.minScore = preset"
            class="px-3 py-1 text-sm border transition-colors cursor-pointer"
            :class="
              filters.minScore === preset
                ? 'bg-gold-light dark:bg-gold text-white border'
                : 'bg-white dark:bg-primary hover:bg-secondary-light dark:hover:bg-secondary border text-dark dark:text-light'
            "
          >
            {{ scoreLabel(preset) }}
          </button>
        </div>
        <input
          v-model.number="filters.minScore"
          type="range"
          min="0"
          max="5"
          step="0.1"
          class="w-full h-2 bg-gold-light dark:bg-gold appearance-none cursor-pointer slider"
        />
      </div>

      <!-- Votes Filter -->
      <div class="filter-section">
        <label class="block text-base font-medium text-dark dark:text-light mb-3">
          Mindest-Stimmen: {{ filters.minVotes }}
        </label>
        <div class="flex items-center gap-2 mb-2">
          <button
            v-for="preset in votePresets"
            :key="preset"
            @click="filters.minVotes = preset"
            class="px-3 py-1 text-sm border transition-colors cursor-pointer"
            :class="
              filters.minVotes === preset
                ? 'bg-gold-light dark:bg-gold text-white border'
                : 'bg-white dark:bg-primary hover:bg-secondary-light dark:hover:bg-secondary border text-dark dark:text-light'
            "
          >
            {{ preset }}+
          </button>
        </div>
        <input
          v-model.number="filters.minVotes"
          type="range"
          min="0"
          max="250"
          step="5"
          class="w-full h-2 bg-gold-light dark:bg-gold appearance-none cursor-pointer slider"
        />
      </div>

      <!-- Sources Filter -->
      <div v-if="availableSources.length > 1" class="filter-section">
        <label class="block text-base font-medium text-dark dark:text-light mb-3">Quellen</label>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="source in availableSources"
            :key="source"
            @click="toggleSource(source)"
            class="px-3 py-1 text-sm border transition-colors cursor-pointer"
            :class="
              isSourceSelected(source)
                ? 'bg-gold-light dark:bg-gold text-white border'
                : 'bg-white dark:bg-primary hover:bg-secondary-light dark:hover:bg-secondary border text-dark dark:text-light'
            "
          >
            {{ source }}
          </button>
        </div>
      </div>

      <!-- Has Image Toggle -->
      <div class="filter-section">
        <label class="flex items-center justify-between">
          <span class="text-base font-medium text-dark dark:text-light"
            >Nur Rezepte mit Bildern</span
          >
          <div
            @click="filters.hasImage = !filters.hasImage"
            class="relative inline-flex items-center h-6 w-11 cursor-pointer transition-colors"
            :class="filters.hasImage ? 'bg-gold-light dark:bg-gold' : 'bg-accent'"
          >
            <span
              class="inline-block w-4 h-4 transform bg-white transition-transform"
              :class="filters.hasImage ? 'translate-x-6' : 'translate-x-1'"
            ></span>
          </div>
        </label>
      </div>

      <!-- Tags Filter -->
      <div class="filter-section">
        <label class="block text-base font-medium text-dark dark:text-light mb-3">Tags</label>

        <!-- Selected Tags (always visible) -->
        <div v-if="selectedTags.length > 0" class="mb-3">
          <span class="block text-sm text-dark dark:text-light mb-1">Enthalten</span>
          <div class="flex flex-wrap gap-1">
            <button
              v-for="tag in selectedTags"
              :key="tag.id"
              @click="removeTag(tag.id)"
              class="inline-flex items-center gap-1 px-2 py-1 text-sm bg-gold-light dark:bg-gold text-white hover:bg-gold-hover-light dark:hover:bg-gold-hover transition-colors cursor-pointer"
            >
              {{ tag.name }}
              <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </button>
          </div>
        </div>

        <!-- Excluded Tags (always visible) -->
        <div v-if="excludedTags.length > 0" class="mb-3">
          <span class="block text-sm text-dark dark:text-light mb-1">Ausgeschlossen</span>
          <div class="flex flex-wrap gap-1">
            <button
              v-for="tag in excludedTags"
              :key="tag.id"
              @click="removeExcludedTag(tag.id)"
              class="inline-flex items-center gap-1 px-2 py-1 text-sm line-through border border-dark dark:border-light text-dark dark:text-light hover:bg-light dark:hover:bg-accent transition-colors cursor-pointer"
            >
              {{ tag.name }}
              <svg
                class="w-3 h-3 no-underline"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </button>
          </div>
        </div>

        <!-- Search Input -->
        <div class="mb-3">
          <input
            v-model="searchTags"
            type="text"
            placeholder="Tags suchen zum Hinzufügen..."
            class="w-full px-3 py-2 text-sm border border bg-white dark:bg-secondary text-dark dark:text-light placeholder-secondary dark:placeholder-light focus:outline-none focus:border dark:focus:border-gold"
          />
        </div>

        <!-- Search Results (only when searching) -->
        <div v-if="searchTags" class="max-h-32 overflow-y-auto space-y-1">
          <div
            v-for="tag in searchResults"
            :key="tag.id"
            class="flex items-center gap-2 w-full p-1 hover:bg-light dark:hover:bg-accent transition-colors"
          >
            <span class="text-sm text-dark dark:text-light flex-1 text-left">{{ tag.name }}</span>
            <button
              @click="addTag(tag.id)"
              class="px-2 py-0.5 text-sm border border-gold-light dark:border-gold text-gold-light dark:text-gold hover:bg-gold-light dark:hover:bg-gold hover:text-white transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-default"
              :disabled="filters.tagIds.includes(tag.id)"
              :title="`${tag.name} verlangen`"
            >
              Nur mit
            </button>
            <button
              @click="excludeTag(tag.id)"
              class="px-2 py-0.5 text-sm border border-dark dark:border-light text-dark dark:text-light hover:bg-dark dark:hover:bg-light hover:text-light dark:hover:text-dark transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-default"
              :disabled="filters.excludeTagIds.includes(tag.id)"
              :title="`${tag.name} ausschließen`"
            >
              Ohne
            </button>
          </div>
          <div v-if="searchResults.length === 0" class="p-2 text-sm text-gold-light dark:text-gold">
            Keine Tags gefunden für "{{ searchTags }}"
          </div>
        </div>
      </div>

      <!-- Difficulty Filter -->
      <div class="filter-section">
        <label class="block text-base font-medium text-dark dark:text-light mb-3"
          >Schwierigkeit</label
        >
        <div class="flex gap-2">
          <button
            v-for="level in [1, 2, 3]"
            :key="level"
            @click="toggleDifficulty(level)"
            class="flex-1 py-2 px-3 text-base font-medium border-2 transition-colors cursor-pointer"
            :class="
              filters.difficulty.includes(level)
                ? 'bg-gold-light dark:bg-gold text-white border'
                : 'bg-white dark:bg-primary text-dark dark:text-light border hover:bg-secondary-light dark:hover:bg-secondary'
            "
          >
            {{ level === 1 ? 'Einfach' : level === 2 ? 'Mittel' : 'Schwer' }}
          </button>
        </div>
      </div>

      <!-- Action Buttons -->
      <div class="flex gap-2 pt-4">
        <button
          @click="resetFilters"
          class="flex-1 py-2 px-4 text-base font-medium text-dark dark:text-light bg-white dark:bg-primary hover:bg-secondary-light dark:hover:bg-secondary border transition-colors cursor-pointer"
        >
          Zurücksetzen
        </button>
        <button
          @click="applyFilters"
          class="flex-1 py-2 px-4 text-base font-medium text-white bg-gold-light dark:bg-gold hover:bg-gold-hover-light dark:hover:bg-gold-hover border transition-colors cursor-pointer"
        >
          Filter anwenden
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { tagService } from '@/services/tagService'
import { HEADER_HEIGHT, useHeaderVisibility } from '@/composables/useHeaderVisibility'
import { recipeService } from '@/services/recipeService'
import type { RecommendationFilters } from '@/types/recommendations'

const emit = defineEmits<{
  'filters-changed': [filters: RecommendationFilters]
}>()

const showFilters = ref(false)

const { hidden: headerHidden, pin: pinHeader, unpin: unpinHeader } = useHeaderVisibility()

// The open panel hangs below the header; keep the header in place while it is open
watch(showFilters, (open) => (open ? pinHeader() : unpinHeader()))
onUnmounted(() => {
  if (showFilters.value) unpinHeader()
})
const availableTags = ref<Array<{ id: string; name: string }>>([])
const availableSources = ref<string[]>([])
const searchTags = ref('')

// Default filters - the quality floor keeps recommendations worth showing, everything
// else stays permissive so the user only ever narrows.
const defaultFilters: RecommendationFilters = {
  minScore: 3.5, // Top 30% of every source
  minVotes: 0, // Start permissive, user can increase
  maxVotes: null,
  hasImage: true, // Only recipes with images by default
  tagIds: [],
  excludeTagIds: [],
  difficulty: [1, 2, 3], // All difficulties allowed by default
  sources: [] // Empty means every source
}

// Versioned because the stored rating filter used to mean stars and now means rank;
// carrying the old value over would silently apply a filter the user never chose.
const STORAGE_KEY = 'recommendationFilters.v2'

// Load filters from localStorage or use defaults
const loadFiltersFromStorage = (): RecommendationFilters => {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored) {
      const parsed = JSON.parse(stored)
      // Merge with defaults to handle any missing properties
      return { ...defaultFilters, ...parsed }
    }
  } catch (error) {
    console.warn('Failed to load filters from localStorage:', error)
  }
  return { ...defaultFilters }
}

const filters = ref<RecommendationFilters>(loadFiltersFromStorage())

// Preset values. The score is a rank inside its own source, so a threshold selects the
// same share of every site; the vote presets stay inside the range the smaller source
// actually reaches.
const scorePresets = [0, 3.0, 3.5, 4.0, 4.5]
const votePresets = [0, 5, 10, 25, 50]

/**
 * Describe a score threshold as the share of recipes it keeps.
 *
 * @param score - Minimum score between 0 and 5
 * @returns Label for the button or heading
 */
const scoreLabel = (score: number): string => {
  if (!score) return 'Beliebig'
  return `Top ${Math.round((1 - score / 5) * 100)}%`
}

// Computed properties
const selectedTags = computed(() => {
  if (!availableTags.value || !filters.value.tagIds) return []
  return availableTags.value.filter((tag) => filters.value.tagIds.includes(tag.id))
})

const excludedTags = computed(() => {
  if (!availableTags.value || !filters.value.excludeTagIds) return []
  return availableTags.value.filter((tag) => filters.value.excludeTagIds.includes(tag.id))
})

const searchResults = computed(() => {
  if (!searchTags.value || !availableTags.value) {
    return []
  }
  return availableTags.value
    .filter((tag) => tag.name.toLowerCase().includes(searchTags.value.toLowerCase()))
    .slice(0, 20) // Limit to 20 results
})

const activeFiltersCount = computed(() => {
  let count = 0

  // Check if quality is different from default
  if (filters.value.minScore !== defaultFilters.minScore) {
    count++
  }

  // Check if votes is different from default
  if (filters.value.minVotes !== defaultFilters.minVotes) {
    count++
  }

  // Check if has image is different from default
  if (filters.value.hasImage !== defaultFilters.hasImage) {
    count++
  }

  // Check if difficulty is different from default
  if (filters.value.difficulty.length !== 3) {
    count++
  }

  // Check if tags are selected
  if (filters.value.tagIds.length > 0) {
    count++
  }

  // Check if tags are excluded
  if (filters.value.excludeTagIds.length > 0) {
    count++
  }

  // Check if the sources are restricted
  if (filters.value.sources.length > 0) {
    count++
  }

  return count
})

// Methods
const isSourceSelected = (source: string): boolean =>
  filters.value.sources.length === 0 || filters.value.sources.includes(source)

/**
 * Add or remove a source from the selection.
 *
 * An empty selection means every source, so the first click has to start from the full
 * list rather than from nothing - otherwise deselecting one site would select it.
 *
 * @param source - Source to toggle
 */
const toggleSource = (source: string) => {
  const selected =
    filters.value.sources.length === 0 ? [...availableSources.value] : [...filters.value.sources]
  const index = selected.indexOf(source)
  if (index > -1) {
    selected.splice(index, 1)
  } else {
    selected.push(source)
  }
  // Selecting every source, or none at all, both mean "no restriction" - a selection
  // that matches nothing would only ever return an empty page.
  filters.value.sources = selected.length === availableSources.value.length ? [] : selected
}

const toggleDifficulty = (level: number) => {
  const index = filters.value.difficulty.indexOf(level)
  if (index > -1) {
    filters.value.difficulty.splice(index, 1)
  } else {
    filters.value.difficulty.push(level)
  }
  filters.value.difficulty.sort()
}

/**
 * Require a tag, dropping any exclusion of it.
 *
 * A tag held on both lists would ask for recipes that carry it and do not, which
 * matches nothing, so the two selections are kept mutually exclusive.
 *
 * @param tagId - Tag to require
 */
const addTag = (tagId: string) => {
  removeExcludedTag(tagId)
  if (!filters.value.tagIds.includes(tagId)) {
    filters.value.tagIds.push(tagId)
  }
  // Clear search after adding
  searchTags.value = ''
}

const removeTag = (tagId: string) => {
  const index = filters.value.tagIds.indexOf(tagId)
  if (index > -1) {
    filters.value.tagIds.splice(index, 1)
  }
}

/**
 * Rule a tag out, dropping any requirement of it.
 *
 * @param tagId - Tag no recommendation may carry
 */
const excludeTag = (tagId: string) => {
  removeTag(tagId)
  if (!filters.value.excludeTagIds.includes(tagId)) {
    filters.value.excludeTagIds.push(tagId)
  }
  // Clear search after adding
  searchTags.value = ''
}

const removeExcludedTag = (tagId: string) => {
  const index = filters.value.excludeTagIds.indexOf(tagId)
  if (index > -1) {
    filters.value.excludeTagIds.splice(index, 1)
  }
}

const resetFilters = () => {
  filters.value = {
    ...defaultFilters,
    difficulty: [...defaultFilters.difficulty], // Create a new array copy
    tagIds: [...defaultFilters.tagIds], // Also copy tagIds array
    excludeTagIds: [...defaultFilters.excludeTagIds],
    sources: [...defaultFilters.sources]
  }
  applyFilters()
}

const applyFilters = () => {
  // Save filters to localStorage
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(filters.value))
  } catch (error) {
    console.warn('Failed to save filters to localStorage:', error)
  }

  // Collapse the filter panel after applying
  showFilters.value = false

  emit('filters-changed', { ...filters.value })
}

// Fetch available tags and sources on component mount
onMounted(async () => {
  try {
    const tagsResponse = await tagService.getTags()
    availableTags.value = tagsResponse || []
  } catch (error) {
    console.warn('Failed to fetch tags:', error)
  }

  try {
    availableSources.value = await recipeService.getSources()
  } catch (error) {
    console.warn('Failed to fetch sources:', error)
  }

  // Emit the initial filters after component is mounted and tags are loaded
  // This ensures the parent gets the persisted filters for the initial load
  emit('filters-changed', { ...filters.value })
})
</script>

<style scoped>
.filter-section {
  border-bottom: 1px solid var(--color-accent);
  padding-bottom: 1rem;
}

.filter-section:last-of-type {
  border-bottom: none;
  padding-bottom: 0;
}

/* Custom slider styling */
.slider::-webkit-slider-thumb {
  appearance: none;
  width: 1rem;
  height: 1rem;
  background-color: var(--color-gold-light);
  cursor: pointer;
}

.slider::-moz-range-thumb {
  width: 1rem;
  height: 1rem;
  background-color: var(--color-gold-light);
  cursor: pointer;
  border: none;
}
</style>
