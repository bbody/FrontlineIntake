import { createContext, useContext } from 'react'

export interface Range {
  start: number
  end: number
}

interface HighlightContextValue {
  notes: string
  setHighlight: (ranges: Range[]) => void
}

// Lets evidence lists anywhere on the page highlight text in the presenting notes.
export const HighlightContext = createContext<HighlightContextValue>({
  notes: '',
  setHighlight: () => {},
})

export const useHighlight = () => useContext(HighlightContext)
