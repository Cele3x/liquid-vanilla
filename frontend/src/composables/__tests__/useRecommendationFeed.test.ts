import { describe, it, expect, beforeEach, vi } from 'vitest'
import {
  useRecommendationFeed,
  FEED_BUFFER_TARGET,
  FEED_EXCLUDE_LIMIT
} from '../useRecommendationFeed'
import { RECOMMENDATION_SIZE } from '../recommendationBatch'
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

type Recipe = ReturnType<typeof makeRecipes>[number]

let counter = 0
function makeRecipes(size: number) {
  return Array.from({ length: size }, () => {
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
}

/**
 * Answer every request with as many fresh recipes as it asks for, recording the calls.
 */
const serveFreshRecipes = () =>
  getRecommendations.mockImplementation(async (_locked, _filters, options) => ({
    recommendations: makeRecipes(options?.count ?? RECOMMENDATION_SIZE)
  }))

const deferred = () => {
  let resolve!: (value: { recommendations: Recipe[] }) => void
  const promise = new Promise<{ recommendations: Recipe[] }>((r) => (resolve = r))
  return { promise, resolve }
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0))
const latestCall = () => getRecommendations.mock.calls[getRecommendations.mock.calls.length - 1]

describe('useRecommendationFeed', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    getRecommendations.mockReset()
    counter = 0
  })

  it('shows a first page and keeps two more pages prepared', async () => {
    serveFreshRecipes()
    const preloadImage = vi.fn()
    const feed = useRecommendationFeed({ preloadImage })

    await feed.setFilters(filters)
    await flush()

    expect(feed.items.value).toHaveLength(RECOMMENDATION_SIZE)
    // First request filled one page plus the buffer, the second topped the buffer up
    expect(getRecommendations.mock.calls[0][2]?.count).toBe(FEED_BUFFER_TARGET)
    expect(getRecommendations.mock.calls[1][2]?.count).toBe(RECOMMENDATION_SIZE)
    expect(preloadImage).toHaveBeenCalledTimes(FEED_BUFFER_TARGET + RECOMMENDATION_SIZE)
  })

  it('appends the next page from the buffer without waiting', async () => {
    serveFreshRecipes()
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })
    await feed.setFilters(filters)
    await flush()

    const loading = feed.loadMore()
    // Synchronous part already appended: no placeholders were needed
    expect(feed.loadingMore.value).toBe(false)
    await loading

    expect(feed.items.value).toHaveLength(2 * RECOMMENDATION_SIZE)
    expect(new Set(feed.items.value.map((recipe) => recipe.id)).size).toBe(2 * RECOMMENDATION_SIZE)
  })

  it('excludes every recipe shown or prepared from the next request', async () => {
    serveFreshRecipes()
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })
    await feed.setFilters(filters)
    await flush()
    await feed.loadMore()

    const lastCall = latestCall()
    expect(lastCall?.[2]?.excludeIds).toHaveLength(2 * RECOMMENDATION_SIZE + RECOMMENDATION_SIZE)
  })

  it('caps the exclusions to the most recent recipes', async () => {
    serveFreshRecipes()
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })
    await feed.setFilters(filters)
    for (let page = 0; page < 45; page++) {
      await flush()
      await feed.loadMore()
    }

    const excluded = latestCall()?.[2]?.excludeIds ?? []
    expect(excluded).toHaveLength(FEED_EXCLUDE_LIMIT)
    expect(excluded[excluded.length - 1]).toBe(`r${counter - RECOMMENDATION_SIZE}`)
  })

  it('shows placeholders only when scrolling outruns the buffer', async () => {
    const slow = deferred()
    getRecommendations
      .mockResolvedValueOnce({ recommendations: makeRecipes(FEED_BUFFER_TARGET) })
      .mockReturnValueOnce(slow.promise)
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })
    await feed.setFilters(filters)

    await feed.loadMore() // takes the last prepared page
    const waiting = feed.loadMore() // buffer empty, top-up still in flight
    expect(feed.loadingMore.value).toBe(true)

    getRecommendations.mockResolvedValue({ recommendations: [] })
    slow.resolve({ recommendations: makeRecipes(RECOMMENDATION_SIZE) })
    await waiting

    expect(feed.loadingMore.value).toBe(false)
    expect(feed.items.value).toHaveLength(3 * RECOMMENDATION_SIZE)
  })

  it('starts over on a filter change and ignores answers for the old filters', async () => {
    const stale = deferred()
    getRecommendations
      .mockResolvedValueOnce({ recommendations: makeRecipes(FEED_BUFFER_TARGET) })
      .mockReturnValueOnce(stale.promise)
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })
    await feed.setFilters(filters)

    serveFreshRecipes()
    await feed.setFilters({ ...filters, minScore: 4 })
    const freshIds = feed.items.value.map((recipe) => recipe.id)

    const staleBatch = makeRecipes(RECOMMENDATION_SIZE)
    stale.resolve({ recommendations: staleBatch })
    await flush()
    await feed.loadMore()

    expect(getRecommendations.mock.calls[1][2]?.signal?.aborted).toBe(true)
    expect(feed.items.value.slice(0, RECOMMENDATION_SIZE).map((recipe) => recipe.id)).toEqual(
      freshIds
    )
    // Nothing from the stale answer slipped into the feed
    const staleIds = new Set(staleBatch.map((recipe) => recipe.id))
    expect(feed.items.value.some((recipe) => staleIds.has(recipe.id))).toBe(false)
    expect(latestCall()?.[1]).toMatchObject({ minScore: 4 })
  })

  it('reports the end once every matching recipe was shown', async () => {
    getRecommendations
      .mockResolvedValueOnce({ recommendations: makeRecipes(5) })
      .mockResolvedValue({ recommendations: [] })
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })

    await feed.setFilters(filters)
    await flush()
    expect(feed.items.value).toHaveLength(5)

    await feed.loadMore()
    expect(feed.exhausted.value).toBe(true)
    expect(feed.items.value).toHaveLength(5)
  })

  it('tells a failed request apart from an empty result', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {})
    getRecommendations.mockRejectedValueOnce(new Error('offline'))
    const feed = useRecommendationFeed({ preloadImage: vi.fn() })

    await feed.setFilters(filters)
    expect(feed.failed.value).toBe(true)
    expect(feed.exhausted.value).toBe(false)

    serveFreshRecipes()
    await feed.reset()
    expect(feed.failed.value).toBe(false)
    expect(feed.items.value).toHaveLength(RECOMMENDATION_SIZE)
  })
})
