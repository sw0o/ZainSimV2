import { type RefObject, useLayoutEffect, useRef } from 'react'

/**
 * Moves an absolutely positioned indicator element onto the child of `container`
 * that matches `selector` (for example the active nav link or the checked segment).
 * The CSS class `.indicator` animates the move on a spring. The first placement is
 * instant so the pill does not fly in from the corner on load.
 */
export function useIndicator(container: RefObject<HTMLElement | null>, indicator: RefObject<HTMLElement | null>, selector: string, deps: unknown[]) {
  const placed = useRef(false)
  useLayoutEffect(() => {
    const box = container.current, ind = indicator.current
    if (!box || !ind) return
    const place = () => {
      const el = box.querySelector<HTMLElement>(selector)
      if (!el) { ind.removeAttribute('data-ready'); return }
      if (!placed.current) ind.setAttribute('data-instant', '')
      ind.style.width = `${el.offsetWidth}px`
      ind.style.height = `${el.offsetHeight}px`
      ind.style.transform = `translate(${el.offsetLeft}px, ${el.offsetTop}px)`
      ind.setAttribute('data-ready', '')
      if (!placed.current) { placed.current = true; void ind.offsetWidth; requestAnimationFrame(() => ind.removeAttribute('data-instant')) }
    }
    place()
    const ro = new ResizeObserver(() => { ind.setAttribute('data-instant', ''); place(); requestAnimationFrame(() => ind.removeAttribute('data-instant')) })
    ro.observe(box)
    return () => ro.disconnect()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
}
