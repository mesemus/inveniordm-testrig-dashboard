import { Chip, Tooltip } from '@mui/material'

type SeverityColor = 'error' | 'warning' | 'info' | 'default'

// GitHub advisory scale, the one testrig reports for both pip-audit and pnpm audit.
const COLORS: Record<string, SeverityColor> = {
  critical: 'error',
  high: 'error',
  moderate: 'warning',
  medium: 'warning',
  low: 'info',
}

/** An audit finding's severity; renders nothing for ordinary tests (no severity). */
export function Severity({ severity }: { severity: string | null | undefined }) {
  if (!severity) {
    return null
  }
  const label = severity.charAt(0).toUpperCase() + severity.slice(1)
  return (
    <Tooltip title={`Advisory severity: ${severity}`}>
      <Chip size="small" variant="outlined" color={COLORS[severity] ?? 'default'} label={label} />
    </Tooltip>
  )
}
