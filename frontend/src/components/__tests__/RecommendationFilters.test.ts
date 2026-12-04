import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mount, flushPromises, type VueWrapper } from '@vue/test-utils'
import RecommendationFilters from '../RecommendationFilters.vue'
import { recipeService } from '@/services/recipeService'
import { tagService } from '@/services/tagService'
import type { RecommendationFilters as Filters } from '@/types/recommendations'

vi.mock('@/services/recipeService', () => ({
  recipeService: { getSources: vi.fn() }
}))

vi.mock('@/services/tagService', () => ({
  tagService: { getTags: vi.fn() }
}))

const STORAGE_KEY = 'recommendationFilters.v2'
const APPLY_DELAY_MS = 300

const TAGS = [
  { id: 'pasta', name: 'Pasta', usage_count: 50 },
  { id: 'fleisch', name: 'Fleisch', usage_count: 80 },
  { id: 'vegan', name: 'Vegan', usage_count: 20 }
]

async function mountFilters(): Promise<VueWrapper> {
  const wrapper = mount(RecommendationFilters, { attachTo: document.body })
  await flushPromises()
  return wrapper
}

function emitted(wrapper: VueWrapper): Filters[] {
  return (wrapper.emitted('filters-changed') ?? []).map((args) => args[0] as Filters)
}

function last(wrapper: VueWrapper): Filters | undefined {
  const all = emitted(wrapper)
  return all[all.length - 1]
}

const tagButton = (wrapper: VueWrapper, name: string) =>
  wrapper.findAll('[data-test="tag"]').find((button) => button.text().includes(name))!

describe('RecommendationFilters', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    localStorage.clear()
    vi.mocked(tagService.getTags).mockResolvedValue(TAGS)
    vi.mocked(recipeService.getSources).mockResolvedValue(['chefkoch', 'lecker'])
  })

  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('announces the defaults once on mount', async () => {
    const wrapper = await mountFilters()

    expect(emitted(wrapper)).toEqual([
      { minScore: 3.5, hasImage: true, tagIds: [], excludeTagIds: [], sources: [] }
    ])
    // The defaults narrow too, so they show as chips; there is nothing to reset yet
    expect(wrapper.findAll('[data-test="chip"]').map((chip) => chip.text())).toEqual([
      'Qualität: Top 30%',
      'Nur mit Bild'
    ])
    expect(wrapper.find('[data-test="reset"]').exists()).toBe(false)
  })

  it('drops removed filters from storage and snaps the score to a preset', async () => {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ minScore: 3.7, minVotes: 50, difficulty: [1], tagIds: ['pasta'] })
    )

    const wrapper = await mountFilters()

    expect(emitted(wrapper)[0]).toEqual({
      minScore: 3.5,
      hasImage: true,
      tagIds: ['pasta'],
      excludeTagIds: [],
      sources: []
    })
  })

  it('applies quick changes once, after a pause, and saves them', async () => {
    const wrapper = await mountFilters()
    const scores = wrapper.findAll('[data-test="score"]')

    await scores[3].trigger('click') // Top 20%
    await scores[4].trigger('click') // Top 10%
    expect(emitted(wrapper)).toHaveLength(1)

    vi.advanceTimersByTime(APPLY_DELAY_MS)

    expect(emitted(wrapper)).toHaveLength(2)
    expect(emitted(wrapper)[1].minScore).toBe(4.5)
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!).minScore).toBe(4.5)
  })

  it('cycles a tag through required, excluded and back to neutral', async () => {
    const wrapper = await mountFilters()

    await tagButton(wrapper, 'Pasta').trigger('click')
    vi.advanceTimersByTime(APPLY_DELAY_MS)
    expect(last(wrapper)).toMatchObject({ tagIds: ['pasta'], excludeTagIds: [] })

    await tagButton(wrapper, 'Pasta').trigger('click')
    vi.advanceTimersByTime(APPLY_DELAY_MS)
    expect(last(wrapper)).toMatchObject({ tagIds: [], excludeTagIds: ['pasta'] })

    await tagButton(wrapper, 'Pasta').trigger('click')
    vi.advanceTimersByTime(APPLY_DELAY_MS)
    expect(last(wrapper)).toMatchObject({ tagIds: [], excludeTagIds: [] })
  })

  it('offers the most used tags before searching and narrows them by search', async () => {
    const wrapper = await mountFilters()
    const names = () => wrapper.findAll('[data-test="tag"]').map((button) => button.text())

    expect(names()[0]).toContain('Fleisch')

    await wrapper.find('[data-test="tag-search"]').setValue('veg')
    expect(names()).toHaveLength(1)
    expect(names()[0]).toContain('Vegan')
  })

  it('shows an active filter as a chip that removes it', async () => {
    const wrapper = await mountFilters()
    await tagButton(wrapper, 'Pasta').trigger('click')
    await tagButton(wrapper, 'Pasta').trigger('click')

    const chips = () => wrapper.findAll('[data-test="chip"]')
    const chip = chips().find((c) => c.text().includes('Ohne Pasta'))!

    await chip.trigger('click')
    vi.advanceTimersByTime(APPLY_DELAY_MS)

    expect(chips().some((c) => c.text().includes('Pasta'))).toBe(false)
    expect(last(wrapper)?.excludeTagIds).toEqual([])
  })

  it('resets every filter from the bar', async () => {
    const wrapper = await mountFilters()
    await wrapper.find('[data-test="has-image"]').trigger('click')
    await wrapper.findAll('[data-test="source"]')[0].trigger('click')

    await wrapper.find('[data-test="reset"]').trigger('click')
    vi.advanceTimersByTime(APPLY_DELAY_MS)

    // Back where it started: nothing new to announce
    expect(emitted(wrapper)).toHaveLength(1)
    expect(wrapper.find('[data-test="reset"]').exists()).toBe(false)
  })

  it('opens the panel and closes it with Escape or Fertig', async () => {
    const wrapper = await mountFilters()
    const toggle = wrapper.find('[data-test="toggle"]')
    const panel = wrapper.find('[data-test="panel"]')

    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')
    expect(panel.isVisible()).toBe(true)

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await wrapper.vm.$nextTick()
    expect(toggle.attributes('aria-expanded')).toBe('false')

    await toggle.trigger('click')
    await wrapper.find('[data-test="done"]').trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('false')
  })

  it('lifts a default restriction with its chip', async () => {
    const wrapper = await mountFilters()
    const exposed = wrapper.vm as unknown as {
      restrictions: { key: string; clear: () => void }[]
    }

    expect(exposed.restrictions.map((r) => r.key)).toEqual(['score', 'image'])

    exposed.restrictions[0].clear()
    await wrapper.vm.$nextTick()
    vi.advanceTimersByTime(APPLY_DELAY_MS)
    expect(last(wrapper)?.minScore).toBe(0)
  })
})
