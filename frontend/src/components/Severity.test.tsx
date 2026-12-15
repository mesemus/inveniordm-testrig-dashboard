import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Severity } from './Severity'

describe('Severity', () => {
  it('shows the capitalized severity', () => {
    render(<Severity severity="critical" />)

    expect(screen.getByText('Critical')).toBeInTheDocument()
  })

  it('renders an unknown severity as is', () => {
    render(<Severity severity="info" />)

    expect(screen.getByText('Info')).toBeInTheDocument()
  })

  it('renders nothing without a severity', () => {
    const { container } = render(<Severity severity={null} />)

    expect(container).toBeEmptyDOMElement()
  })
})
