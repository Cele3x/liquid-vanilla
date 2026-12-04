import { ref, type Ref } from 'vue'
import type { RecommendationFilters } from '@/types/recommendations'
import {
  RECOMMENDATION_SIZE,
  fetchRecommendationBatch,
  isCancelled,
  preloadCardImages,
  preloadWithImageElement,
  type RecommendationRecipe
} from './recommendationBatch'

/** Recipes kept prepared, images warmed, beyond what is on screen: two pages. */
export const FEED_BUFFER_TARGET = 2 * RECOMMENDATION_SIZE

/**
 * Most recent recipe ids sent as exclusions. Bounds the request URL on a long scroll;
 * a recipe seen hundreds of cards ago may come back, which nobody will notice.
 */
export const FEED_EXCLUDE_LIMIT = 300

export interface RecommendationFeedOptions {
  /** Warms the browser cache for an image; replaceable in tests. */
  preloadImage?: (url: string) => void
}

export interface RecommendationFeed {
  items: Ref<RecommendationRecipe[]>
  loadingMore: Ref<boolean>
  exhausted: Ref<boolean>
  /** The last request for more recipes failed, as opposed to finding nothing */
  failed: Ref<boolean>
  setFilters: (filters: RecommendationFilters) => Promise<void>
  reset: () => Promise<void>
  loadMore: () => Promise<void>
}

/**
 * Endless recommendation feed with two pages prepared ahead of the reader.
 *
 * Appending a page moves recipes out of a buffer whose images are already warm, so
 * scrolling at a normal pace never waits on the network; the buffer is topped up in the
 * background after every page. Each request excludes the recipes already shown or
 * buffered, so the feed does not repeat itself.
 *
 * A filter change or reset starts a new generation: requests in flight are aborted and
 * any response belonging to an older generation is ignored.
 *
 * @param options - Hooks replaceable in tests
 * @returns Reactive feed state and the actions driving it
 */
export function useRecommendationFeed(options: RecommendationFeedOptions = {}): RecommendationFeed {
  const preloadImage = options.preloadImage ?? preloadWithImageElement

  const items = ref<RecommendationRecipe[]>([])
  const loadingMore = ref(false)
  const exhausted = ref(false)
  const failed = ref(false)

  let filters: RecommendationFilters | null = null
  let generation = 0
  let buffer: RecommendationRecipe[] = []
  // Set once a request brought nothing new: every match has been shown
  let backendDry = false
  let fillController: AbortController | null = null
  let fillPromise: Promise<void> | null = null

  const knownIds = (): string[] => [
    ...items.value.map((recipe) => recipe.id),
    ...buffer.map((recipe) => recipe.id)
  ]

  /** Top the buffer up to its target, sharing a request that is already on its way. */
  const fillBuffer = (): Promise<void> => {
    if (fillPromise) return fillPromise
    if (backendDry || buffer.length >= FEED_BUFFER_TARGET) return Promise.resolve()

    const ownGeneration = generation
    const controller = new AbortController()
    fillController = controller
    const known = knownIds()

    fillPromise = fetchRecommendationBatch({
      filters,
      excludeIds: known.slice(-FEED_EXCLUDE_LIMIT),
      signal: controller.signal,
      count: FEED_BUFFER_TARGET - buffer.length
    })
      .then((batch) => {
        if (ownGeneration !== generation) return
        failed.value = false
        const seen = new Set(known)
        const fresh = batch.filter((recipe) => !seen.has(recipe.id))
        if (fresh.length === 0) backendDry = true
        buffer = [...buffer, ...fresh]
        preloadCardImages(fresh, preloadImage)
      })
      .catch((error: unknown) => {
        if (isCancelled(error)) return
        console.warn('Error preparing recommendations:', error)
        if (ownGeneration === generation) failed.value = true
      })
      .finally(() => {
        if (fillController === controller) {
          fillController = null
          fillPromise = null
        }
      })
    return fillPromise
  }

  /** Append the next page, waiting only when the buffer ran dry (very fast scrolling). */
  const loadMore = async (): Promise<void> => {
    if (loadingMore.value || exhausted.value) return
    const ownGeneration = generation

    if (buffer.length < RECOMMENDATION_SIZE && !backendDry) {
      loadingMore.value = true
      await fillBuffer()
      if (ownGeneration !== generation) return
      loadingMore.value = false
    }

    const page = buffer.slice(0, RECOMMENDATION_SIZE)
    buffer = buffer.slice(RECOMMENDATION_SIZE)
    if (page.length) items.value = [...items.value, ...page]
    if (backendDry && buffer.length === 0) exhausted.value = true

    void fillBuffer()
  }

  const restart = async (): Promise<void> => {
    generation += 1
    fillController?.abort()
    fillController = null
    fillPromise = null
    buffer = []
    backendDry = false
    items.value = []
    exhausted.value = false
    failed.value = false
    loadingMore.value = false
    await loadMore()
  }

  /**
   * Apply a new filter selection and start the feed over.
   *
   * @param next - Filter selection to apply
   */
  const setFilters = async (next: RecommendationFilters): Promise<void> => {
    filters = next
    await restart()
  }

  return { items, loadingMore, exhausted, failed, setFilters, reset: restart, loadMore }
}
