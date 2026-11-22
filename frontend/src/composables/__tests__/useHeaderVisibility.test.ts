import { describe, it, expect } from 'vitest'
import { nextHeaderHidden, HEADER_HEIGHT } from '../useHeaderVisibility'

describe('nextHeaderHidden', () => {
  it('always shows the header near the top of the page', () => {
    expect(nextHeaderHidden(true, 400, HEADER_HEIGHT)).toBe(false)
    expect(nextHeaderHidden(false, 0, HEADER_HEIGHT - 1)).toBe(false)
  })

  it('hides the header once the page scrolled down far enough', () => {
    expect(nextHeaderHidden(false, 200, 215)).toBe(true)
  })

  it('ignores small downward jitter', () => {
    expect(nextHeaderHidden(false, 200, 205)).toBe(false)
  })

  it('brings the header back on an upward scroll', () => {
    expect(nextHeaderHidden(true, 500, 490)).toBe(false)
  })

  it('keeps its state between the thresholds', () => {
    expect(nextHeaderHidden(true, 500, 502)).toBe(true)
    expect(nextHeaderHidden(false, 500, 498)).toBe(false)
  })
})
