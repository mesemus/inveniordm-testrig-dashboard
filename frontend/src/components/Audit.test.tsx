import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { AuditResult, RunAudit } from './Audit'

function chip(label: string): HTMLElement {
  return screen.getByText(label).closest('.MuiChip-root') as HTMLElement
}

/** The <title> of the shield svg (Vite inlines small svgs as data: URLs, file names are gone). */
function shieldTitle(container: HTMLElement): string | undefined {
  const src = decodeURIComponent(container.querySelector('img')?.getAttribute('src') ?? '')
  return /<title>(.*?)<\/title>/.exec(src)?.[1]
}

describe('AuditResult', () => {
  it.each([
    ['critical', 'MuiChip-colorError'],
    ['high', 'MuiChip-colorError'],
    ['moderate', 'MuiChip-colorWarning'],
    ['low', 'MuiChip-colorDefault'],
    [null, 'MuiChip-colorDefault'],
  ])('colours a %s finding, never as a failed test', (severity, color) => {
    render(<AuditResult status="failed" severity={severity} />)

    expect(chip('Vulnerable')).toHaveClass(color)
    expect(screen.queryByText('Failed')).not.toBeInTheDocument()
  })

  it.each([
    ['critical', 'Critical vulnerability'],
    ['high', 'High vulnerability'],
    ['moderate', 'Moderate vulnerability'],
    ['medium', 'Moderate vulnerability'],
    ['low', 'Low vulnerability'],
    [null, 'Low vulnerability'],
  ])('shows the %s shield, not an exclamation mark', (severity, title) => {
    const { container } = render(<AuditResult status="failed" severity={severity} iconOnly />)

    expect(shieldTitle(container)).toBe(title)
  })

  it('shows the ok shield for a clean audit', () => {
    const { container } = render(<AuditResult status="passed" severity={null} />)

    expect(shieldTitle(container)).toBe('No known vulnerabilities')
  })

  it('counts the findings when known', () => {
    render(<AuditResult status="failed" severity="high" findings={2} />)

    expect(screen.getByText('2 findings')).toBeInTheDocument()
  })

  it('shows a clean audit neutrally, not as passed', () => {
    render(<AuditResult status="passed" severity={null} />)

    expect(chip('No findings')).toHaveClass('MuiChip-colorDefault')
    expect(screen.queryByText('Passed')).not.toBeInTheDocument()
  })

  it('keeps the ordinary status when the audit did not run', () => {
    render(<AuditResult status="not_run" severity={null} />)

    expect(screen.getByText('Not run')).toBeInTheDocument()
  })
})

describe('RunAudit', () => {
  it('shows the findings with their worst severity', () => {
    render(<RunAudit findings={3} severity="moderate" />)

    expect(chip('3 findings')).toHaveClass('MuiChip-colorWarning')
  })

  it('labels the pill with the worst level and lists every level in the tooltip', async () => {
    const user = userEvent.setup()
    render(
      <RunAudit
        findings={30}
        severity="high"
        counts={{ low: 5, high: 1, moderate: 20, unknown: 4 }}
      />,
    )

    expect(chip('1 high')).toHaveClass('MuiChip-colorError')
    await user.hover(screen.getByText('1 high'))
    expect(await screen.findByRole('tooltip')).toHaveTextContent(
      'Dependency audit: 1 high, 20 moderate, 5 low, 4 unknown (30 total)',
    )
  })

  it.each([0, null])('renders nothing for %s findings', (findings) => {
    const { container } = render(<RunAudit findings={findings} severity={null} />)

    expect(container).toBeEmptyDOMElement()
  })
})
