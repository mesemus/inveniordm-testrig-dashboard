import { Box, Chip, Tooltip } from '@mui/material'

import type { StatusValue } from '../api/hooks'
import { Status, type StatusStyle, statusIcon } from './Status'
import shieldCritical from './audit-icons/shield-critical.svg'
import shieldHigh from './audit-icons/shield-high.svg'
import shieldLow from './audit-icons/shield-low.svg'
import shieldModerate from './audit-icons/shield-moderate.svg'
import shieldOk from './audit-icons/shield-ok.svg'

/** testrig's synthetic package holding the dependency audit (pip-audit, pnpm audit). */
export const AUDIT_PACKAGE = 'audit'

// The audit is not a test: its findings get a shield by severity (the icons testrig's report
// uses), never the tests' pass / fail semaphore. Chips: red for critical / high, orange for
// moderate, plain otherwise.
const COLORS: Record<string, StatusStyle['color']> = {
  critical: 'error',
  high: 'error',
  moderate: 'warning',
  medium: 'warning',
}

const SHIELDS: Record<string, string> = {
  critical: shieldCritical,
  high: shieldHigh,
  moderate: shieldModerate,
  medium: shieldModerate,
  low: shieldLow,
}

/** A shield sized like an icon font glyph (1em), in chips and in statusIcon alike. */
function shield(src: string) {
  // decorative: the chip label or statusIcon's aria-label names it
  return <Box component="img" src={src} alt="" sx={{ width: '1em', height: '1em' }} />
}

function findingsStyle(severity: string | null | undefined, findings?: number | null): StatusStyle {
  const label = findings ? `${findings} ${findings === 1 ? 'finding' : 'findings'}` : 'Vulnerable'
  return {
    label,
    color: (severity && COLORS[severity]) || 'default',
    // an unknown severity gets the neutral (grey) shield
    icon: shield((severity && SHIELDS[severity]) || shieldLow),
  }
}

function tooltipFor(style: StatusStyle, severity?: string | null): string {
  return `Dependency audit: ${style.label}${severity ? `, worst severity: ${severity}` : ''}`
}

const CLEAN: StatusStyle = { label: 'No findings', color: 'default', icon: shield(shieldOk) }

function render(
  style: StatusStyle,
  tooltip: string,
  size: 'small' | 'medium',
  iconOnly: boolean,
  noTooltip: boolean,
) {
  if (iconOnly) {
    return statusIcon(style, size, tooltip, !noTooltip)
  }
  return (
    <Tooltip title={tooltip}>
      <Chip size={size} variant="outlined" color={style.color} icon={style.icon} label={style.label} />
    </Tooltip>
  )
}

interface AuditResultProps {
  /** The audit package's or a finding's status: failed = findings, passed = clean. */
  status: StatusValue
  /** The (worst) finding's severity. */
  severity: string | null | undefined
  /** The audit package's number of findings, when known. */
  findings?: number | null
  size?: 'small' | 'medium'
  iconOnly?: boolean
  noTooltip?: boolean
}

/** An audit package or finding: its shield, or Status for error / skipped / not run. */
export function AuditResult({
  status,
  severity,
  findings,
  size = 'small',
  iconOnly = false,
  noTooltip = false,
}: AuditResultProps) {
  if (status === 'passed') {
    return render(CLEAN, tooltipFor(CLEAN), size, iconOnly, noTooltip)
  }
  if (status === 'failed') {
    const style = findingsStyle(severity, findings)
    return render(style, tooltipFor(style, severity), size, iconOnly, noTooltip)
  }
  return <Status status={status} size={size} iconOnly={iconOnly} noTooltip={noTooltip} />
}

// The order of the per-severity breakdown; the backend counts "medium" as "moderate".
const LEVELS = ['critical', 'high', 'moderate', 'low', 'unknown']

interface RunAuditProps {
  findings: number | null | undefined
  severity: string | null | undefined
  /** The findings per severity, e.g. {high: 1, moderate: 4}; labels the pill "1 high". */
  counts?: Record<string, number> | null
  size?: 'small' | 'medium'
  iconOnly?: boolean
}

/** A run's audit findings next to its test status; nothing without findings. */
export function RunAudit({ findings, severity, counts, size = 'small', iconOnly = false }: RunAuditProps) {
  if (!findings) {
    return null
  }
  const style = findingsStyle(severity, findings)
  if (!counts) {
    return render(style, tooltipFor(style, severity), size, iconOnly, false)
  }
  const worst = LEVELS.find((level) => counts[level])
  const breakdown = LEVELS.filter((level) => counts[level])
    .map((level) => `${counts[level]} ${level}`)
    .join(', ')
  if (worst) {
    style.label = `${counts[worst]} ${worst}`
  }
  return render(style, `Dependency audit: ${breakdown} (${findings} total)`, size, iconOnly, false)
}
