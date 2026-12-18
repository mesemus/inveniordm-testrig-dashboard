import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { AuditResult, RunAudit } from './Audit'

function chip(label: string): HTMLElement {
  return screen.getByText(label).closest('.MuiChip-root') as HTMLElement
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

  it.each([0, null])('renders nothing for %s findings', (findings) => {
    const { container } = render(<RunAudit findings={findings} severity={null} />)

    expect(container).toBeEmptyDOMElement()
  })
})
