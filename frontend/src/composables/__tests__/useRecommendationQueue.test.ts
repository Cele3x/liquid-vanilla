import { describe, it, expect, beforeEach, vi } from 'vitest'
import { useRecommendationQueue, RECOMMENDATION_SIZE } from '../useRecommendationQueue'
import { recipeService } from '@/services/recipeService'
import type { RecommendationFilters } from '@/types/recommendations'

vi.mock('@/services/recipeService', () => ({
  recipeService: { getRecommendations: vi.fn() }
}))

const getRecommendations = vi.mocked(recipeService.getRecommendations)

const filters: RecommendationFilters = {
  minScore: 0,
  hasImage: true,
  tagIds: [],
  excludeTagIds: [],
  sources: []
}

let counter = 0
const batch = (size = RECOMMENDATION_SIZE) =>
  Array.from({ length: size }, () => {
    counter += 1
    return {
      id: `r${counter}`,
      title: `Recipe ${counter}`,
      rating: 4,
      sourceRatingVotes: 1,
      previewImageUrlTemplate: `https://img/<format>/${counter}.jpg`,
      sourceUrl: `https://src/${counter}`,
      tagIds: []
    }
  })

const respondWith = (recipes: ReturnType<typeof batch>) =>
  Promise.resolve({ recommendations: recipes })

/** A response the test resolves by hand, to model a request still in flight. */
const deferred = () => {
  let resolve!: (value: { recommendations: ReturnType<typeof batch> }) => void
  const promise = new Promise<{ recommendations: ReturnType<typeof batch> }>((r) => (resolve = r))
  return { promise, resolve }
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0))
const ids = (recipes: { id: string }[]) => recipes.map((recipe) => recipe.id)

describe('useRecommendationQueue', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    counter = 0
  })

  it('serves a refresh from the prepared batch without a new page request', async () => {
    const first = batch()
    const next = batch()
    getRecommendations
      .mockReturnValueOnce(respondWith(first))
      .mockReturnValueOnce(respondWith(next))
      .mockReturnValue(respondWith([]))
    const preloadImage = vi.fn()
    const queue = useRecommendationQueue({ preloadImage })

    await queue.setFilters(filters)
    await flush()
    expect(ids(queue.recommendations.value)).toEqual(ids(first))
    expect(preloadImage).toHaveBeenCalledWith('https://img/crop-360x240/9.jpg')

    // The prefetch skipped everything on screen
    expect(getRecommendations.mock.calls[1][2]?.excludeIds).toEqual(ids(first))

    await queue.refresh()
    expect(ids(queue.recommendations.value)).toEqual(ids(next))
    expect(queue.loading.value).toBe(false)
  })

  it('keeps locked recipes and fills only the free slots', async () => {
    const first = batch()
    const next = batch()
    getRecommendations
      .mockReturnValueOnce(respondWith(first))
      .mockReturnValueOnce(respondWith(next))
      .mockReturnValue(respondWith([]))
    const queue = useRecommendationQueue({ preloadImage: vi.fn() })

    await queue.setFilters(filters)
    await flush()
    queue.toggleLock(first[2].id)
    await queue.refresh()

    expect(queue.recommendations.value).toHaveLength(RECOMMENDATION_SIZE)
    expect(queue.recommendations.value[0].id).toBe(first[2].id)
    expect(ids(queue.recommendations.value.slice(1))).toEqual(ids(next.slice(0, 7)))
  })

  it('drops the prepared batch when the filters change', async () => {
    const stale = deferred()
    getRecommendations.mockReturnValueOnce(respondWith(batch())).mockReturnValueOnce(stale.promise)
    const queue = useRecommendationQueue({ preloadImage: vi.fn() })
    await queue.setFilters(filters)

    const fresh = batch()
    getRecommendations.mockReturnValueOnce(respondWith(fresh)).mockReturnValue(respondWith([]))
    await queue.setFilters({ ...filters, minScore: 4 })

    // The prefetch for the old filters arrives late and must be ignored
    stale.resolve({ recommendations: batch() })
    await flush()
    expect(ids(queue.recommendations.value)).toEqual(ids(fresh))

    // Its abort signal fired when the filters changed
    expect(getRecommendations.mock.calls[1][2]?.signal?.aborted).toBe(true)
    expect(getRecommendations.mock.calls[2][1]).toMatchObject({ minScore: 4 })
  })

  it('ignores a slow page response for filters that were replaced', async () => {
    const slow = deferred()
    const fresh = batch()
    getRecommendations
      .mockReturnValueOnce(slow.promise)
      .mockReturnValueOnce(respondWith(fresh))
      .mockReturnValue(respondWith([]))
    const queue = useRecommendationQueue({ preloadImage: vi.fn() })

    const firstLoad = queue.setFilters(filters)
    await queue.setFilters({ ...filters, hasImage: false })
    slow.resolve({ recommendations: batch() })
    await firstLoad

    expect(ids(queue.recommendations.value)).toEqual(ids(fresh))
    expect(queue.loading.value).toBe(false)
  })

  it('waits for a prefetch still in flight instead of requesting again', async () => {
    const pending = deferred()
    getRecommendations
      .mockReturnValueOnce(respondWith(batch()))
      .mockReturnValueOnce(pending.promise)
    const queue = useRecommendationQueue({ preloadImage: vi.fn() })
    await queue.setFilters(filters)

    const next = batch()
    getRecommendations.mockReturnValue(respondWith([]))
    const refreshing = queue.refresh()
    expect(queue.loading.value).toBe(true)
    pending.resolve({ recommendations: next })
    await refreshing

    expect(ids(queue.recommendations.value)).toEqual(ids(next))
    // Only the initial page and the one prefetch, plus the follow-up prefetch
    expect(getRecommendations).toHaveBeenCalledTimes(3)
  })

  it('falls back to a fresh page when too few unseen recipes are left', async () => {
    const first = batch(3)
    const again = batch(3)
    getRecommendations
      .mockReturnValueOnce(respondWith(first))
      .mockReturnValueOnce(respondWith([]))
      .mockReturnValueOnce(respondWith(again))
      .mockReturnValue(respondWith([]))
    const queue = useRecommendationQueue({ preloadImage: vi.fn() })

    await queue.setFilters(filters)
    await flush()
    await queue.refresh()

    expect(ids(queue.recommendations.value)).toEqual(ids(again))
    // The fallback page excludes nothing, so earlier recipes may come back
    expect(getRecommendations.mock.calls[2][2]?.excludeIds).toEqual([])
  })

  it('tells a failed request apart from an empty result', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    getRecommendations.mockRejectedValueOnce(new Error('offline')).mockReturnValue(respondWith([]))
    const queue = useRecommendationQueue({ preloadImage: vi.fn() })

    await queue.setFilters(filters)
    expect(queue.failed.value).toBe(true)
    expect(queue.recommendations.value).toEqual([])

    await queue.setFilters(filters)
    expect(queue.failed.value).toBe(false)
  })
})
