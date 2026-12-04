/**
 * Filter selection driving the recommendation query.
 *
 * Shared by the filter panel that produces it, the view that holds it and the
 * service that serialises it, so the three cannot drift apart.
 */
export interface RecommendationFilters {
  minScore: number
  hasImage: boolean
  tagIds: string[]
  excludeTagIds: string[]
  sources: string[]
}

/**
 * One narrowing filter, as the filter bar and the empty state present it.
 */
export interface FilterRestriction {
  /** Stable key for list rendering */
  key: string
  /** Short German label, e.g. "Top 20%" or "Ohne Fleisch" */
  label: string
  /** Lift this restriction alone */
  clear: () => void
}
