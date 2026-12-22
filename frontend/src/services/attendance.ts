export interface Component { name: string; weight: number; attended: number; conducted: number }

export interface Attendance {
  attended: number
  conducted: number
  /** Cut to two decimals, so a student just under the minimum never sees the minimum itself. */
  exact: number
  /** Rounded up to a whole percentage. */
  overall: number
  meets: boolean
  /** For each component: classes in a row to attend when below the minimum, or that can be missed when at or above it. */
  steps: { name: string; classes: number }[]
}

/** Multiplies each component's classes by its weight, then divides attended by conducted. Whole-number arithmetic. */
export function calculate(components: Component[], minimum: number): Attendance {
  const total = (key: 'attended' | 'conducted') => components.reduce((sum, c) => sum + c[key] * c.weight, 0)
  const attended = total('attended'), conducted = total('conducted')
  const gap = minimum * conducted - 100 * attended
  return {
    attended, conducted,
    exact: Math.floor((10000 * attended) / conducted) / 100,
    overall: Math.ceil((100 * attended) / conducted),
    meets: gap <= 0,
    steps: components.map(({ name, weight }) => ({
      name, classes: gap > 0 ? Math.ceil(gap / (weight * (100 - minimum))) : Math.floor(-gap / (weight * minimum)),
    })),
  }
}
