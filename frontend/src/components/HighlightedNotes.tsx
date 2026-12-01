import { useEffect, useRef } from 'react'
import type { Range } from './HighlightContext'

// The API returns offsets in Unicode code points (Python), while JS strings
// are UTF-16, so slice via an array of code points.
export default function HighlightedNotes({ notes, ranges }: { notes: string; ranges: Range[] }) {
  const firstMark = useRef<HTMLElement | null>(null)

  useEffect(() => {
    firstMark.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [ranges])

  const chars = Array.from(notes)
  const merged: Range[] = []
  for (const range of [...ranges].sort((a, b) => a.start - b.start)) {
    const last = merged[merged.length - 1]
    if (last && range.start <= last.end) last.end = Math.max(last.end, range.end)
    else merged.push({ ...range })
  }

  const parts: React.ReactNode[] = []
  let position = 0
  firstMark.current = null
  merged.forEach((range, i) => {
    if (range.start > position) parts.push(chars.slice(position, range.start).join(''))
    parts.push(
      <mark
        key={i}
        ref={(element) => {
          if (i === 0) firstMark.current = element
        }}
      >
        {chars.slice(range.start, range.end).join('')}
      </mark>,
    )
    position = range.end
  })
  if (position < chars.length) parts.push(chars.slice(position).join(''))

  return <>{parts}</>
}
