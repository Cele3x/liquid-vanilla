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

export { RECOMMENDATION_SIZE, cardImageUrl, type RecommendationRecipe } from './recommendationBatch'

export interface RecommendationQueueOptions {
  /** Warms the browser cache for an image; replaceable in tests. */
  preloadImage?: (url: string) => void
}

export interface RecommendationQueue {
  recommendations: Ref<RecommendationRecipe[]>
  loading: Ref<boolean>
  /** The last page request failed, as opposed to finding nothing */
  failed: Ref<boolean>
  lockedRecipeIds: Ref<Set<string>>
  setFilters: (filters: RecommendationFilters) => Promise<void>
  refresh: () => Promise<void>
  toggleLock: (recipeId: string) => void
  isLocked: (recipeId: string) => boolean
}

/**
 * Recommendation page state with the next batch prepared in the background.
 *
 * After every page shown, one batch is requested ahead of time, excluding what is on
 * screen, and its images are warmed. A refresh then swaps that batch in without a round
 * trip. Locked recipes stay client-side and are never part of the prepared batch, so
 * locking and unlocking never invalidates it.
 *
 * Every filter change starts a new generation: requests in flight are aborted, the
 * prepared batch is dropped, and any response belonging to an older generation is
 * ignored, so recipes matching old filters can never appear.
 *
 * @param options - Hooks replaceable in tests
 * @returns Reactive page state and the actions driving it
 */
export function useRecommendationQueue(
  options: RecommendationQueueOptions = {}
): RecommendationQueue {
  const preloadImage = options.preloadImage ?? preloadWithImageElement

  const recommendations = ref<RecommendationRecipe[]>([])
  const loading = ref(false)
  const failed = ref(false)
  const lockedRecipeIds = ref<Set<string>>(new Set())

  let filters: RecommendationFilters | null = null
  let generation = 0
  let pageController: AbortController | null = null

  let prefetched: RecommendationRecipe[] = []
  let prefetchController: AbortController | null = null
  let prefetchPromise: Promise<void> | null = null

  const isLocked = (recipeId: string): boolean => lockedRecipeIds.value.has(recipeId)

  const toggleLock = (recipeId: string): void => {
    if (isLocked(recipeId)) {
      lockedRecipeIds.value.delete(recipeId)
    } else {
      lockedRecipeIds.value.add(recipeId)
    }
  }

  const lockedRecipes = (): RecommendationRecipe[] =>
    recommendations.value.filter((recipe) => isLocked(recipe.id))

  const fetchBatch = (excludeIds: string[], signal: AbortSignal) =>
    fetchRecommendationBatch({ filters, excludeIds, signal })

  const cancelRequests = (): void => {
    pageController?.abort()
    pageController = null
    prefetchController?.abort()
    prefetchController = null
    prefetchPromise = null
    prefetched = []
  }

  /** Fetch the visible page directly, keeping locked recipes in place. */
  const loadPage = async (): Promise<void> => {
    const ownGeneration = generation
    const locked = lockedRecipes()
    const free = RECOMMENDATION_SIZE - locked.length

    // Show placeholders for the free slots while the request runs
    recommendations.value = locked
    loading.value = true
    failed.value = false

    const controller = new AbortController()
    pageController = controller
    try {
      const lockedIds = locked.map((recipe) => recipe.id)
      const batch = await fetchBatch(lockedIds, controller.signal)
      if (ownGeneration !== generation) return
      recommendations.value = [...locked, ...batch.slice(0, free)]
    } catch (error) {
      if (isCancelled(error)) return
      console.error('Error fetching recommendations:', error)
      if (ownGeneration === generation) failed.value = true
    } finally {
      if (pageController === controller) {
        pageController = null
        loading.value = false
      }
    }
  }

  /** Request the next batch in the background, unless one is ready or on its way. */
  const startPrefetch = (): void => {
    if (prefetchPromise || prefetched.length >= RECOMMENDATION_SIZE) return

    const ownGeneration = generation
    const controller = new AbortController()
    prefetchController = controller

    const known = new Set([
      ...recommendations.value.map((recipe) => recipe.id),
      ...prefetched.map((recipe) => recipe.id)
    ])

    prefetchPromise = fetchBatch([...known], controller.signal)
      .then((batch) => {
        if (ownGeneration !== generation) return
        const fresh = batch.filter((recipe) => !known.has(recipe.id))
        prefetched = [...prefetched, ...fresh].slice(0, RECOMMENDATION_SIZE)
        preloadCardImages(fresh, preloadImage)
      })
      .catch((error: unknown) => {
        if (!isCancelled(error)) console.warn('Error preparing recommendations:', error)
      })
      .finally(() => {
        if (prefetchController === controller) {
          prefetchController = null
          prefetchPromise = null
        }
      })
  }

  /**
   * Apply a new filter selection: discard everything prepared for the old one and load
   * a fresh page.
   *
   * @param next - Filter selection to apply
   */
  const setFilters = async (next: RecommendationFilters): Promise<void> => {
    filters = next
    generation += 1
    cancelRequests()
    await loadPage()
    startPrefetch()
  }

  /** Replace every unlocked recipe, from the prepared batch when it covers the slots. */
  const refresh = async (): Promise<void> => {
    const ownGeneration = generation
    const locked = lockedRecipes()
    const free = RECOMMENDATION_SIZE - locked.length
    if (free <= 0) return

    // A batch is on its way: waiting for it beats starting a second request
    if (prefetched.length < free && prefetchPromise) {
      recommendations.value = locked
      loading.value = true
      await prefetchPromise
      if (ownGeneration !== generation) return
      loading.value = false
    }

    const usable = prefetched.filter((recipe) => !isLocked(recipe.id))
    if (usable.length >= free) {
      recommendations.value = [...locked, ...usable.slice(0, free)]
      prefetched = usable.slice(free)
    } else {
      // Too few recipes left besides those just shown (narrow filters): draw again from
      // everything that matches, previously shown recipes included.
      prefetched = []
      await loadPage()
      if (ownGeneration !== generation) return
    }
    startPrefetch()
  }

  return {
    recommendations,
    loading,
    failed,
    lockedRecipeIds,
    setFilters,
    refresh,
    toggleLock,
    isLocked
  }
}
