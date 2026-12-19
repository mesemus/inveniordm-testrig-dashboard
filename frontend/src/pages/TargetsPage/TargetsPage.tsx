import { Chip, Link as MuiLink, Stack, Typography } from '@mui/material'
import { DataGrid } from '@mui/x-data-grid'
import type { GridColDef } from '@mui/x-data-grid'
import type { ReactNode } from 'react'
import { Suspense, lazy } from 'react'
import { Link as RouterLink, useNavigate } from 'react-router'

import type { RunStatus, TargetOut } from '../../api/hooks'
import { targetSource, useTargets } from '../../api/hooks'
import { RunAudit } from '../../components/Audit'
import { CLICKABLE_ROWS_SX, rowActivation } from '../../components/grid'
import { PageError, PageLoading } from '../../components/PageState'
import { PageHeader } from '../../components/PageHeader'
import { RelativeTime } from '../../components/RelativeTime'
import { failedSoFar, progressSummary } from '../../components/progress'
import { Status, statusLabel } from '../../components/Status'

const HistorySparkline = lazy(() =>
  import('../../components/HistorySparkline').then((module) => ({
    default: module.HistorySparkline,
  })),
)

const DASH = '—'

// The words "last completed" are gone: Result *is* the last completed run.
const LATEST_LABELS: Partial<Record<RunStatus, string>> = { completed: 'Completed' }

/** A quiet separator segment in the "Latest run" cell. */
function Caption({ children }: { children: ReactNode }) {
  return (
    <Typography component="span" variant="caption" color="text.secondary" noWrap>
      {children}
    </Typography>
  )
}

/** What happened last, as text (not a chip): icon, label, live progress and when. */
function LatestRun({ target }: { target: TargetOut }) {
  if (!target.enabled) {
    return <Chip label="Disabled" />
  }
  const latest = target.latest_run
  if (!latest) {
    return <>{DASH}</>
  }
  const summary = progressSummary(latest)
  const failed = failedSoFar(latest)
  return (
    <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center', minWidth: 0 }}>
      {/* a completed run is the one Result already shows: no repeated icons */}
      {latest.status !== 'completed' && (
        <>
          <Status status={latest.status} failing={latest.tests_failed} iconOnly />
          <RunAudit
            findings={latest.audit_findings}
            severity={latest.audit_severity}
            counts={latest.audit_counts}
            iconOnly
          />
        </>
      )}
      <span>{LATEST_LABELS[latest.status] ?? statusLabel(latest.status)}</span>
      {summary && <Caption>· {summary}</Caption>}
      {failed > 0 && <Caption>· {failed} failed</Caption>}
      <Caption>
        · <RelativeTime date={latest.created_at} />
      </Caption>
    </Stack>
  )
}

const columns: GridColDef<TargetOut>[] = [
  {
    field: 'name',
    headerName: 'Target',
    width: 260,
    renderCell: (params) => (
      <Stack sx={{ justifyContent: 'center', height: '100%', minWidth: 0 }}>
        <MuiLink
          component={RouterLink}
          to={`/targets/${encodeURIComponent(params.row.code)}`}
          onClick={(event) => event.stopPropagation()}
          noWrap
          sx={{ color: params.row.enabled ? undefined : 'text.secondary', lineHeight: 1.3 }}
        >
          {params.row.name}
        </MuiLink>
        <Typography
          variant="caption"
          color="text.secondary"
          noWrap
          title={targetSource(params.row)}
          sx={{ lineHeight: 1.3 }}
        >
          {targetSource(params.row)}
        </Typography>
      </Stack>
    ),
  },
  {
    field: 'result',
    headerName: 'Result',
    width: 150,
    renderCell: ({ row }) =>
      row.latest_completed_run ? (
        <Status status="completed" failing={row.latest_completed_run.tests_failed} />
      ) : (
        DASH
      ),
  },
  {
    field: 'audit',
    headerName: 'Audit',
    width: 130,
    renderCell: ({ row }) => {
      const run = row.latest_completed_run
      return run ? (
        <RunAudit findings={run.audit_findings} severity={run.audit_severity} counts={run.audit_counts} />
      ) : (
        DASH
      )
    },
  },
  {
    field: 'tests',
    headerName: 'Failed tests',
    width: 120,
    align: 'right',
    headerAlign: 'right',
    renderCell: ({ row }) => {
      const run = row.latest_completed_run
      const total = run?.tests_total
      return (
        <span
          style={{ fontVariantNumeric: 'tabular-nums' }}
          title={total != null ? `${run?.tests_failed ?? 0} of ${total} tests failed` : undefined}
        >
          {run?.tests_failed ?? DASH}
        </span>
      )
    },
  },
  {
    field: 'latest_run',
    headerName: 'Latest run',
    flex: 1,
    minWidth: 240,
    renderCell: ({ row }) => <LatestRun target={row} />,
  },
  {
    field: 'history',
    headerName: 'History',
    description: 'last 20 completed runs',
    width: 180,
    // The bars are right-aligned (newest = now), so the header sits above them.
    align: 'right',
    headerAlign: 'right',
    sortable: false,
    renderCell: ({ row }) => (
      <Suspense fallback={null}>
        <HistorySparkline target={row.code} />
      </Suspense>
    ),
  },
]

function byEnabledThenName(a: TargetOut, b: TargetOut): number {
  return Number(b.enabled) - Number(a.enabled) || a.name.localeCompare(b.name)
}

export function TargetsPage() {
  const navigate = useNavigate()
  const { data, isLoading, error } = useTargets()

  if (isLoading) {
    return <PageLoading />
  }
  if (error) {
    return <PageError error={error} />
  }

  const targets = [...(data ?? [])].sort(byEnabledThenName)

  return (
    <>
      <PageHeader title="Targets" />
      {targets.length === 0 ? (
        <Typography>No targets are configured.</Typography>
      ) : (
        <DataGrid
          rows={targets}
          columns={columns}
          getRowId={(row) => row.code}
          density="compact"
          hideFooter
          disableColumnMenu
          disableColumnSorting
          disableRowSelectionOnClick
          autoHeight
          sx={CLICKABLE_ROWS_SX}
          {...rowActivation<TargetOut>((row) =>
            navigate(`/targets/${encodeURIComponent(row.code)}`),
          )}
        />
      )}
    </>
  )
}
