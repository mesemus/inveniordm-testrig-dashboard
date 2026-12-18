import PriorityHigh from '@mui/icons-material/PriorityHigh'
import VerifiedUserOutlined from '@mui/icons-material/VerifiedUserOutlined'
import { Chip, Tooltip } from '@mui/material'

import type { StatusValue } from '../api/hooks'
import { Status, type StatusStyle, statusIcon } from './Status'

/** testrig's synthetic package holding the dependency audit (pip-audit, pnpm audit). */
export const AUDIT_PACKAGE = 'audit'

// The audit is not a test: its findings get an exclamation mark coloured by severity, never the
// tests' pass / fail semaphore. Red for critical / high, orange for moderate, plain otherwise.
const COLORS: Record<string, StatusStyle['color']> = {
  critical: 'error',
  high: 'error',
  moderate: 'warning',
  medium: 'warning',
}

function findingsStyle(severity: string | null | undefined, findings?: number | null): StatusStyle {
  const label = findings ? `${findings} ${findings === 1 ? 'finding' : 'findings'}` : 'Vulnerable'
  return { label, color: (severity && COLORS[severity]) || 'default', icon: <PriorityHigh /> }
}

function tooltipFor(style: StatusStyle, severity?: string | null): string {
  return `Dependency audit: ${style.label}${severity ? `, worst severity: ${severity}` : ''}`
}

const CLEAN: StatusStyle = { label: 'No findings', color: 'default', icon: <VerifiedUserOutlined /> }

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

/** An audit package or finding: the exclamation mark, or Status for error / skipped / not run. */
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

interface RunAuditProps {
  findings: number | null | undefined
  severity: string | null | undefined
  size?: 'small' | 'medium'
  iconOnly?: boolean
}

/** A run's audit findings next to its test status; nothing without findings. */
export function RunAudit({ findings, severity, size = 'small', iconOnly = false }: RunAuditProps) {
  if (!findings) {
    return null
  }
  const style = findingsStyle(severity, findings)
  return render(style, tooltipFor(style, severity), size, iconOnly, false)
}
