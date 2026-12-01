import { useHighlight, type Range } from './HighlightContext'

interface Props {
  quotes: string[]
  /** Positions (in code points) of the quotes in the presenting notes. */
  ranges: Range[]
  title?: string
}

// Quotes from the notes. Hovering one highlights where it appears in the presenting notes.
export default function EvidenceList({ quotes, ranges, title = 'Evidence' }: Props) {
  const { notes, setHighlight } = useHighlight()
  if (quotes.length === 0) return null

  const chars = Array.from(notes)
  // A quote can appear more than once, so match each range by its text.
  const rangesFor = (quote: string) =>
    ranges.filter((range) => chars.slice(range.start, range.end).join('') === quote)

  return (
    <div className="evidence">
      <h4>{title}</h4>
      <ul>
        {quotes.map((quote) => (
          <li
            key={quote}
            className="quote"
            tabIndex={0}
            onMouseEnter={() => setHighlight(rangesFor(quote))}
            onMouseLeave={() => setHighlight([])}
            onFocus={() => setHighlight(rangesFor(quote))}
            onBlur={() => setHighlight([])}
          >
            “{quote}”
          </li>
        ))}
      </ul>
    </div>
  )
}
