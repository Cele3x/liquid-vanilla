import axios from 'axios'
import { recipeService } from '@/services/recipeService'
import type { RecommendationFilters } from '@/types/recommendations'
import { normalizeRating } from '@/utils/rating'

/**
 * Pieces shared by the desktop recommendation grid (useRecommendationQueue) and the
 * mobile feed (useRecommendationFeed).
 */

/** Recipes per page; matches the backend's default page size. */
export const RECOMMENDATION_SIZE = 8

/** Image format the recommendation cards render. */
const CARD_IMAGE_FORMAT = 'crop-360x240'

export interface RecommendationRecipe {
  id: string
  title: string
  rating: number | null
  sourceRatingVotes: number | null
  previewImageUrlTemplate: string | null
  sourceUrl: string
  tagIds: string[]
}

export interface BatchRequest {
  filters: RecommendationFilters | null
  excludeIds: string[]
  signal: AbortSignal
  count?: number
}

/**
 * Resolve the image URL a recommendation card shows.
 *
 * @param recipe - Recipe whose preview image is wanted
 * @returns The card-sized image URL, or null when the recipe has no image
 */
export function cardImageUrl(recipe: RecommendationRecipe): string | null {
  return recipe.previewImageUrlTemplate?.replace('<format>', CARD_IMAGE_FORMAT) || null
}

/**
 * Warm the browser cache for an image so its card renders without a visible load.
 *
 * @param url - Image URL to fetch
 */
export function preloadWithImageElement(url: string): void {
  const image = new Image()
  image.src = url
}

/**
 * Warm the card images of a batch of recipes.
 *
 * @param recipes - Recipes whose images are about to be shown
 * @param preload - Function fetching one image
 */
export function preloadCardImages(
  recipes: RecommendationRecipe[],
  preload: (url: string) => void
): void {
  for (const recipe of recipes) {
    const url = cardImageUrl(recipe)
    if (url) preload(url)
  }
}

/**
 * Fetch one batch of recommendations, ratings normalized for display.
 *
 * @param request - Filters, ids to skip, abort signal and optional batch size
 * @returns The recipes the backend drew
 */
export async function fetchRecommendationBatch(
  request: BatchRequest
): Promise<RecommendationRecipe[]> {
  const response = await recipeService.getRecommendations([], request.filters ?? undefined, {
    excludeIds: request.excludeIds,
    signal: request.signal,
    count: request.count
  })
  return (response.recommendations as RecommendationRecipe[]).map((recipe) => ({
    ...recipe,
    rating: normalizeRating(recipe.rating)
  }))
}

/**
 * Whether an error only reports a request that was cancelled on purpose.
 *
 * @param error - Error thrown by a request
 * @returns True for an aborted request
 */
export function isCancelled(error: unknown): boolean {
  return axios.isCancel(error)
}
