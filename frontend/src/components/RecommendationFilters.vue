<template>
  <!-- Sticky below the header and sliding with it, so filters stay reachable anywhere -->
  <div
    class="recommendation-filters sticky z-30 transition-[top] duration-300 ease-in-out"
    :style="{ top: headerHidden ? '0px' : `${HEADER_HEIGHT}px` }"
  >
    <!-- Backdrop: tapping outside the open panel closes it -->
    <div
      v-if="showFilters"
      class="fixed inset-0 bg-black/30 md:bg-transparent"
      aria-hidden="true"
      data-test="backdrop"
      @click="closePanel"
    ></div>

    <!-- Filter bar: the panel toggle and every active filter as a removable chip -->
    <div
      class="relative flex items-center gap-2 px-4 py-2 bg-light dark:bg-secondary border-b border-secondary-light/60 dark:border-accent/20"
    >
      <button
        type="button"
        class="shrink-0 inline-flex items-center gap-1.5 h-9 px-3 text-sm font-montserrat font-medium bg-gold-light dark:bg-gold text-primary hover:bg-gold-hover-light dark:hover:bg-gold-hover transition-colors cursor-pointer"
        :aria-expanded="showFilters"
        :aria-controls="PANEL_ID"
        data-test="toggle"
        @click="showFilters = !showFilters"
      >
        <svg
          class="w-4 h-4"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <path
            stroke-linecap="round"
            stroke-linejoin="round"
            stroke-width="2"
            d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707v4.586l-4-2V12a1 1 0 00-.293-.707L3.293 4.707A1 1 0 013 4z"
          />
        </svg>
        Filter
      </button>

      <div class="flex-1 min-w-0 flex items-center gap-2 overflow-x-auto no-scrollbar">
        <button
          v-for="chip in restrictions"
          :key="chip.key"
          type="button"
          class="shrink-0 inline-flex items-center gap-1 h-8 px-2.5 text-sm whitespace-nowrap border border-gold-light/60 dark:border-gold/60 text-dark dark:text-light hover:bg-gold-light/15 dark:hover:bg-gold/20 transition-colors cursor-pointer"
          :aria-label="`${chip.label} entfernen`"
          data-test="chip"
          @click="chip.clear()"
        >
          {{ chip.label }}
          <svg
            class="w-3 h-3"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            aria-hidden="true"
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

      <button
        v-if="!isDefault"
        type="button"
        class="shrink-0 text-sm text-secondary dark:text-accent underline-offset-2 hover:underline hover:text-dark dark:hover:text-light cursor-pointer"
        data-test="reset"
        @click="resetFilters"
      >
        Zurücksetzen
      </button>
    </div>

    <!-- Panel: a bottom sheet on phones, a narrow popover under the button from md up -->
    <div
      v-show="showFilters"
      :id="PANEL_ID"
      role="dialog"
      aria-label="Rezept-Filter"
      class="fixed inset-x-0 bottom-0 max-h-[85dvh] md:absolute md:inset-x-auto md:bottom-auto md:left-4 md:top-full md:mt-1 md:w-[28rem] md:max-h-[calc(100dvh-8rem)] flex flex-col shadow-lg bg-light dark:bg-secondary border-t md:border border-secondary-light dark:border-accent/40"
      data-test="panel"
    >
      <div class="flex-1 overflow-y-auto overscroll-contain p-4 space-y-5">
        <!-- Quality -->
        <section>
          <div class="flex items-center gap-2 mb-2">
            <h3 :class="SECTION_LABEL">Qualität</h3>
            <button
              type="button"
              class="w-5 h-5 inline-flex items-center justify-center text-xs border border-secondary-light dark:border-accent/60 text-secondary dark:text-accent hover:text-dark dark:hover:text-light cursor-pointer"
              :aria-expanded="showQualityInfo"
              aria-label="Was bedeutet Qualität?"
              :title="QUALITY_INFO"
              @click="showQualityInfo = !showQualityInfo"
            >
              i
            </button>
          </div>
          <p v-if="showQualityInfo" class="text-xs text-secondary dark:text-accent mb-2">
            {{ QUALITY_INFO }}
          </p>
          <div :class="SEGMENTED" role="group" aria-label="Qualität">
            <button
              v-for="preset in SCORE_PRESETS"
              :key="preset"
              type="button"
              :class="[SEGMENT, filters.minScore === preset ? SEGMENT_ON : SEGMENT_OFF]"
              :aria-pressed="filters.minScore === preset"
              data-test="score"
              @click="filters.minScore = preset"
            >
              {{ scoreLabel(preset) }}
            </button>
          </div>
        </section>

        <!-- Tags -->
        <section>
          <h3 :class="[SECTION_LABEL, 'mb-1']">Tags</h3>
          <p class="text-xs text-secondary dark:text-accent mb-2">
            Antippen: <span class="text-dark dark:text-light">mit</span> → ohne → egal
          </p>
          <input
            v-model="searchTags"
            type="search"
            placeholder="Tags suchen…"
            aria-label="Tags suchen"
            class="w-full h-9 px-3 mb-2 text-sm border border-secondary-light dark:border-accent/40 bg-light dark:bg-primary text-dark dark:text-light placeholder-secondary dark:placeholder-accent focus:outline-none focus:border-gold-light dark:focus:border-gold"
            data-test="tag-search"
          />
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="tag in visibleTags"
              :key="tag.id"
              type="button"
              class="inline-flex items-center gap-1 h-8 px-2.5 text-sm border transition-colors cursor-pointer"
              :class="TAG_STATE_CLASSES[tagState(tag.id)]"
              :aria-label="`${tag.name}: ${TAG_STATE_NAMES[tagState(tag.id)]}`"
              data-test="tag"
              @click="cycleTag(tag.id)"
            >
              <span v-if="tagState(tag.id) === 'include'" aria-hidden="true">+</span>
              <span v-else-if="tagState(tag.id) === 'exclude'" aria-hidden="true">−</span>
              <span :class="{ 'line-through': tagState(tag.id) === 'exclude' }">{{
                tag.name
              }}</span>
            </button>
            <p
              v-if="searchTags && visibleTags.length === 0"
              class="text-sm text-secondary dark:text-accent"
            >
              Keine Tags gefunden für „{{ searchTags }}“
            </p>
          </div>
        </section>

        <!-- Sources -->
        <section v-if="availableSources.length > 1">
          <h3 :class="[SECTION_LABEL, 'mb-2']">Quellen</h3>
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="source in availableSources"
              :key="source"
              type="button"
              class="h-8 px-2.5 text-sm border transition-colors cursor-pointer"
              :class="
                isSourceSelected(source) ? TAG_STATE_CLASSES.include : TAG_STATE_CLASSES.neutral
              "
              :aria-pressed="isSourceSelected(source)"
              data-test="source"
              @click="toggleSource(source)"
            >
              {{ source }}
            </button>
          </div>
        </section>

        <!-- Images -->
        <section class="flex items-center justify-between">
          <span id="has-image-label" class="text-sm text-dark dark:text-light">
            Nur Rezepte mit Bild
          </span>
          <button
            type="button"
            role="switch"
            :aria-checked="filters.hasImage"
            aria-labelledby="has-image-label"
            class="relative inline-flex items-center h-6 w-11 cursor-pointer transition-colors"
            :class="
              filters.hasImage
                ? 'bg-gold-light dark:bg-gold'
                : 'bg-secondary-light dark:bg-accent/40'
            "
            data-test="has-image"
            @click="filters.hasImage = !filters.hasImage"
          >
            <span
              class="inline-block w-4 h-4 transform bg-light dark:bg-primary transition-transform"
              :class="filters.hasImage ? 'translate-x-6' : 'translate-x-1'"
            ></span>
          </button>
        </section>
      </div>

      <!-- Changes apply on their own; the footer only resets or closes -->
      <div
        class="flex items-center justify-between gap-2 px-4 py-3 border-t border-secondary-light/60 dark:border-accent/20"
      >
        <button
          type="button"
          class="text-sm text-secondary dark:text-accent hover:underline hover:text-dark dark:hover:text-light cursor-pointer"
          @click="resetFilters"
        >
          Zurücksetzen
        </button>
        <button
          type="button"
          class="h-9 px-5 text-sm font-montserrat font-medium bg-gold-light dark:bg-gold text-primary hover:bg-gold-hover-light dark:hover:bg-gold-hover transition-colors cursor-pointer"
          data-test="done"
          @click="closePanel"
        >
          Fertig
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
import type { FilterRestriction, RecommendationFilters } from '@/types/recommendations'

interface FilterTag {
  id: string
  name: string
  usage_count?: number
}

type TagState = 'neutral' | 'include' | 'exclude'

const emit = defineEmits<{
  'filters-changed': [filters: RecommendationFilters]
}>()

const PANEL_ID = 'recommendation-filter-panel'

/** Pause after the last change before the feed reloads, so quick taps reload once. */
const APPLY_DELAY_MS = 300

/** Tags offered before the user types: the most used ones. */
const POPULAR_TAG_COUNT = 12

/** Most search hits listed at once. */
const SEARCH_RESULT_LIMIT = 20

// Versioned because the stored rating filter used to mean stars and now means rank;
// carrying the old value over would silently apply a filter the user never chose.
const STORAGE_KEY = 'recommendationFilters.v2'

// The score is a rank inside its own source, so a threshold selects the same share of
// every site.
const SCORE_PRESETS = [0, 3.0, 3.5, 4.0, 4.5]

const QUALITY_INFO =
  'Jedes Rezept wird mit den anderen seiner Seite verglichen. So lassen sich Seiten, die streng oder großzügig bewerten, gemeinsam filtern.'

const SECTION_LABEL =
  'text-xs font-montserrat font-medium uppercase tracking-wider text-secondary dark:text-accent'
const SEGMENTED =
  'flex border border-secondary-light dark:border-accent/40 divide-x divide-secondary-light dark:divide-accent/40'
const SEGMENT = 'flex-1 h-9 text-sm transition-colors cursor-pointer'
const SEGMENT_ON = 'bg-gold-light dark:bg-gold text-primary font-medium'
const SEGMENT_OFF = 'text-dark dark:text-light hover:bg-secondary-light/30 dark:hover:bg-primary/40'

const TAG_STATE_CLASSES: Record<TagState, string> = {
  neutral:
    'border-secondary-light dark:border-accent/40 text-dark dark:text-light hover:bg-secondary-light/30 dark:hover:bg-primary/40',
  include:
    'border-gold-light dark:border-gold bg-gold-light dark:bg-gold text-primary font-medium hover:bg-gold-hover-light dark:hover:bg-gold-hover',
  exclude:
    'border-dark dark:border-light text-dark dark:text-light hover:bg-secondary-light/30 dark:hover:bg-primary/40'
}

const TAG_STATE_NAMES: Record<TagState, string> = {
  neutral: 'egal',
  include: 'nur mit',
  exclude: 'ohne'
}

// The quality floor keeps recommendations worth showing; everything else stays
// permissive so the user only ever narrows.
const DEFAULT_FILTERS: RecommendationFilters = {
  minScore: 3.5, // Top 30% of every source
  hasImage: true,
  tagIds: [],
  excludeTagIds: [],
  sources: [] // Empty means every source
}

const freshDefaults = (): RecommendationFilters => ({
  ...DEFAULT_FILTERS,
  tagIds: [],
  excludeTagIds: [],
  sources: []
})

/**
 * Snap a score to the closest preset.
 *
 * Older versions had a slider, so a stored value may sit between presets, where no
 * button would show as selected.
 *
 * @param score - Stored minimum score
 * @returns The nearest preset
 */
const nearestPreset = (score: number): number =>
  SCORE_PRESETS.reduce((best, preset) =>
    Math.abs(preset - score) < Math.abs(best - score) ? preset : best
  )

/**
 * Load the saved filters, keeping only the fields the panel still offers.
 *
 * Difficulty and minimum votes were removed from the panel; a stored value for either
 * would narrow the results with no way to see or undo it, so they are dropped.
 *
 * @returns Filters to start from
 */
const loadFiltersFromStorage = (): RecommendationFilters => {
  const filters = freshDefaults()
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (!stored) return filters
    const parsed = JSON.parse(stored) as Partial<RecommendationFilters>
    if (typeof parsed.minScore === 'number') filters.minScore = nearestPreset(parsed.minScore)
    if (typeof parsed.hasImage === 'boolean') filters.hasImage = parsed.hasImage
    if (Array.isArray(parsed.tagIds)) filters.tagIds = [...parsed.tagIds]
    if (Array.isArray(parsed.excludeTagIds)) filters.excludeTagIds = [...parsed.excludeTagIds]
    if (Array.isArray(parsed.sources)) filters.sources = [...parsed.sources]
  } catch (error) {
    console.warn('Failed to load filters from localStorage:', error)
  }
  return filters
}

const showFilters = ref(false)
const showQualityInfo = ref(false)
const availableTags = ref<FilterTag[]>([])
const availableSources = ref<string[]>([])
const searchTags = ref('')
const filters = ref<RecommendationFilters>(loadFiltersFromStorage())

const { hidden: headerHidden, pin: pinHeader, unpin: unpinHeader } = useHeaderVisibility()

// The open panel hangs below the header; keep the header in place while it is open
watch(showFilters, (open) => (open ? pinHeader() : unpinHeader()))

const closePanel = (): void => {
  showFilters.value = false
}

const onKeydown = (event: KeyboardEvent): void => {
  if (event.key === 'Escape' && showFilters.value) closePanel()
}

/**
 * Describe a score threshold as the share of recipes it keeps.
 *
 * @param score - Minimum score between 0 and 5
 * @returns Label for the button or chip
 */
const scoreLabel = (score: number): string => {
  if (!score) return 'Alle'
  return `Top ${Math.round((1 - score / 5) * 100)}%`
}

const tagName = (tagId: string): string =>
  availableTags.value.find((tag) => tag.id === tagId)?.name ?? '…'

const tagState = (tagId: string): TagState => {
  if (filters.value.tagIds.includes(tagId)) return 'include'
  if (filters.value.excludeTagIds.includes(tagId)) return 'exclude'
  return 'neutral'
}

const removeTag = (tagId: string): void => {
  filters.value.tagIds = filters.value.tagIds.filter((id) => id !== tagId)
}

const removeExcludedTag = (tagId: string): void => {
  filters.value.excludeTagIds = filters.value.excludeTagIds.filter((id) => id !== tagId)
}

/**
 * Move a tag one step along neutral → required → excluded → neutral.
 *
 * A tag is never on both lists: that would ask for recipes that carry it and do not.
 *
 * @param tagId - Tag that was tapped
 */
const cycleTag = (tagId: string): void => {
  const state = tagState(tagId)
  if (state === 'neutral') {
    filters.value.tagIds = [...filters.value.tagIds, tagId]
  } else if (state === 'include') {
    removeTag(tagId)
    filters.value.excludeTagIds = [...filters.value.excludeTagIds, tagId]
  } else {
    removeExcludedTag(tagId)
  }
}

// Chosen tags stay listed first so they can be cycled back without searching for them
const visibleTags = computed<FilterTag[]>(() => {
  const query = searchTags.value.trim().toLowerCase()
  if (query) {
    return availableTags.value
      .filter((tag) => tag.name.toLowerCase().includes(query))
      .slice(0, SEARCH_RESULT_LIMIT)
  }
  const chosen = new Set([...filters.value.tagIds, ...filters.value.excludeTagIds])
  const chosenTags = availableTags.value.filter((tag) => chosen.has(tag.id))
  const popular = [...availableTags.value]
    .filter((tag) => !chosen.has(tag.id))
    .sort((a, b) => (b.usage_count ?? 0) - (a.usage_count ?? 0))
    .slice(0, POPULAR_TAG_COUNT)
  return [...chosenTags, ...popular]
})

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
const toggleSource = (source: string): void => {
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

const tagRestrictions = (): FilterRestriction[] => [
  ...filters.value.tagIds.map((id) => ({
    key: `tag-${id}`,
    label: `Mit ${tagName(id)}`,
    clear: () => removeTag(id)
  })),
  ...filters.value.excludeTagIds.map((id) => ({
    key: `exclude-${id}`,
    label: `Ohne ${tagName(id)}`,
    clear: () => removeExcludedTag(id)
  }))
]

const sourceRestriction = (): FilterRestriction[] =>
  filters.value.sources.length
    ? [
        {
          key: 'sources',
          label: filters.value.sources.join(', '),
          clear: () => (filters.value.sources = [])
        }
      ]
    : []

// Everything that narrows the results, defaults included, as one list: the bar shows
// it, and each × lifts that restriction. Showing the defaults matters - the quality
// floor and the image filter can be what leaves nothing to show.
const restrictions = computed<FilterRestriction[]>(() => {
  const list: FilterRestriction[] = []
  if (filters.value.minScore > 0) {
    list.push({
      key: 'score',
      label: `Qualität: ${scoreLabel(filters.value.minScore)}`,
      clear: () => (filters.value.minScore = 0)
    })
  }
  if (filters.value.hasImage) {
    list.push({
      key: 'image',
      label: 'Nur mit Bild',
      clear: () => (filters.value.hasImage = false)
    })
  }
  return [...list, ...tagRestrictions(), ...sourceRestriction()]
})

const isDefault = computed(() => JSON.stringify(filters.value) === JSON.stringify(freshDefaults()))

const resetFilters = (): void => {
  filters.value = freshDefaults()
}

// Changes apply on their own: wait for a pause, then save and announce them once
let lastEmitted = ''
let applyTimer: ReturnType<typeof setTimeout> | undefined

const commitFilters = (): void => {
  clearTimeout(applyTimer)
  applyTimer = undefined
  const serialized = JSON.stringify(filters.value)
  if (serialized === lastEmitted) return
  lastEmitted = serialized
  try {
    localStorage.setItem(STORAGE_KEY, serialized)
  } catch (error) {
    console.warn('Failed to save filters to localStorage:', error)
  }
  emit('filters-changed', JSON.parse(serialized) as RecommendationFilters)
}

watch(
  filters,
  () => {
    clearTimeout(applyTimer)
    applyTimer = setTimeout(commitFilters, APPLY_DELAY_MS)
  },
  { deep: true }
)

defineExpose({ restrictions })

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)

  const [tags, sources] = await Promise.allSettled([
    tagService.getTags(),
    recipeService.getSources()
  ])
  if (tags.status === 'fulfilled') availableTags.value = tags.value || []
  else console.warn('Failed to fetch tags:', tags.reason)
  if (sources.status === 'fulfilled') availableSources.value = sources.value
  else console.warn('Failed to fetch sources:', sources.reason)

  // The parent waits for this first announcement to load the initial recommendations
  commitFilters()
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  // Keep a change made just before leaving the page
  if (applyTimer) commitFilters()
  if (showFilters.value) unpinHeader()
})
</script>

<style scoped>
.no-scrollbar {
  scrollbar-width: none;
}

.no-scrollbar::-webkit-scrollbar {
  display: none;
}
</style>
