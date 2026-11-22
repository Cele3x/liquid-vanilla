import { computed, onMounted, onUnmounted, ref, type ComputedRef } from 'vue'

/** Height of the navigation bar; the header never hides while the page is above it. */
export const HEADER_HEIGHT = 64

/** Downward scroll, in px, needed before the header slides away; ignores jitter. */
const HIDE_DISTANCE = 10

/** Upward scroll, in px, that brings the header back. */
const REVEAL_DISTANCE = 4

/**
 * Decide whether the header is hidden after the page scrolled from one offset to another.
 *
 * @param hidden - Whether the header is hidden now
 * @param fromY - Scroll offset at the previous check
 * @param toY - Current scroll offset
 * @returns Whether the header should be hidden
 */
export function nextHeaderHidden(hidden: boolean, fromY: number, toY: number): boolean {
  if (toY <= HEADER_HEIGHT) return false
  const delta = toY - fromY
  if (delta >= HIDE_DISTANCE) return true
  if (delta <= -REVEAL_DISTANCE) return false
  return hidden
}

// Shared by every component: the navbar slides and sticky bars below it follow
const scrolledAway = ref(false)
const pins = ref(0)
let subscribers = 0
let lastY = 0
let frame = 0

const update = (): void => {
  frame = 0
  const y = window.scrollY
  const next = nextHeaderHidden(scrolledAway.value, lastY, y)
  // Only move the reference point once a decision was taken, so slow scrolling still
  // adds up to the threshold instead of being measured frame by frame
  if (next !== scrolledAway.value || Math.abs(y - lastY) >= HIDE_DISTANCE || y <= HEADER_HEIGHT) {
    lastY = y
  }
  scrolledAway.value = next
}

const onScroll = (): void => {
  if (!frame) frame = window.requestAnimationFrame(update)
}

export interface HeaderVisibility {
  /** True while the header is slid out of view. */
  hidden: ComputedRef<boolean>
  /** Keep the header visible, e.g. while a panel hanging below it is open. */
  pin: () => void
  /** Release a pin taken with pin(). */
  unpin: () => void
}

/**
 * Hide-on-scroll-down, show-on-scroll-up state of the page header.
 *
 * The state is shared, so the header and the sticky bars positioned below it slide
 * together. One scroll listener serves all components using it.
 *
 * @returns Header visibility and pinning controls
 */
export function useHeaderVisibility(): HeaderVisibility {
  onMounted(() => {
    if (subscribers++ === 0) {
      lastY = window.scrollY
      window.addEventListener('scroll', onScroll, { passive: true })
    }
  })
  onUnmounted(() => {
    if (--subscribers === 0) {
      window.removeEventListener('scroll', onScroll)
      if (frame) window.cancelAnimationFrame(frame)
      frame = 0
      scrolledAway.value = false
    }
  })

  return {
    hidden: computed(() => scrolledAway.value && pins.value === 0),
    pin: () => {
      pins.value += 1
    },
    unpin: () => {
      pins.value = Math.max(0, pins.value - 1)
    }
  }
}
