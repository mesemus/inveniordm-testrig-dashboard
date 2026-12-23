import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../api/client'
import type { RunDetail, TestListItem, TestResultDetail } from '../../api/hooks'
import { useRun, useRunTest, useRunTests } from '../../api/hooks'
import { queryError, queryResult } from '../../test/queryResult'
import { renderRoute } from '../../test/renderRoute'
import { RunTestsPage } from './RunTestsPage'

vi.mock('../../api/hooks', () => ({
  useRun: vi.fn(),
  useRunTests: vi.fn(),
  useRunTest: vi.fn(),
}))
vi.mock('@mui/x-data-grid', async () => {
  const { MockDataGrid } = await import('../../test/mockDataGrid')
  return { DataGrid: MockDataGrid }
})

const UID = '00000000-0000-0000-0000-000000000001'
const ROUTE = `/runs/${UID}/tests`

const RUN: RunDetail = {
  uid: UID,
  target_code: 'master',
  target_name: 'master',
  seed_repository: 'oarepo/seed',
  branch: 'master',
  status: 'completed',
  trigger: 'schedule',
  triggered_by: null,
  testrig_ref: 'v1.0.0',
  testrig_config: null,
  gh_run_id: null,
  gh_run_url: null,
  error: null,
  created_at: '2026-11-14T09:00:00Z',
  dispatched_at: null,
  started_at: null,
  finished_at: null,
  ingested_at: null,
  packages_total: 1,
  packages_failed: 0,
  tests_total: 1,
  tests_failed: 1,
  tests_skipped: 0,
  audit_findings: null,
  audit_severity: null,
  audit_counts: null,
  progress_total: null,
  progress_done: null,
  progress_failed: null,
  progress_at: null,
  previous_completed_uid: null,
  packages: [
    {
      package: 'pkg',
      version: '1.0.0',
      git_ref: 'master',
      git_commit: 'abc',
      commits_ahead: null,
      status: 'failed',
      has_junit: true,
      duration_s: 1,
      tests_total: 1,
      tests_failed: 1,
      tests_skipped: 0,
      severity: null,
      artifacts: { junit: '/api/junit', log: '/api/log' },
    },
  ],
}

const WITH_AUDIT: RunDetail = {
  ...RUN,
  packages: [...RUN.packages, { ...RUN.packages[0], package: 'audit' }],
}

function severityColumnShown() {
  return screen.getByTestId('grid-row-0').querySelector('[data-field="severity"]') !== null
}

const ITEM: TestListItem = {
  test_case_id: 7,
  package: 'pkg',
  classname: 'cls',
  name: 'test_a',
  status: 'failed',
  duration_s: 0.5,
  has_message: true,
  flaky: false,
  severity: null,
}

const DETAIL: TestResultDetail = {
  test_case_id: 7,
  package: 'pkg',
  classname: 'cls',
  name: 'test_a',
  status: 'failed',
  duration_s: 0.5,
  message: 'AssertionError: boom',
  severity: null,
}

describe('RunTestsPage', () => {
  beforeEach(() => {
    vi.mocked(useRun).mockReturnValue(queryResult(RUN))
    vi.mocked(useRunTests).mockReturnValue(
      queryResult({ items: [ITEM], total: 1, page: 0, page_size: 50 }),
    )
    vi.mocked(useRunTest).mockReturnValue(queryResult(DETAIL))
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('passes the URL filters to the hook', () => {
    renderRoute(<RunTestsPage />, {
      route: `${ROUTE}?package=pkg&status=failed`,
      path: '/runs/:uid/tests',
    })

    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(UID, {
      page: 0,
      pageSize: 50,
      package: 'pkg',
      status: ['failed'],
      q: undefined,
    })
  })

  it('shows the default order (most severe first) on the Severity column', () => {
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ sort: undefined, order: undefined }),
    )
    expect(JSON.parse(screen.getByTestId('data-grid').getAttribute('data-sort') ?? '')).toEqual([
      { field: 'severity', sort: 'asc' },
    ])
  })

  it('sorts on the server by the clicked column, back to the first page', async () => {
    const user = userEvent.setup()
    renderRoute(<RunTestsPage />, { route: `${ROUTE}?page=2`, path: '/runs/:uid/tests' })

    await user.click(screen.getByRole('button', { name: 'sort duration_s desc' }))

    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ page: 0, sort: 'duration', order: 'desc' }),
    )
    expect(JSON.parse(screen.getByTestId('data-grid').getAttribute('data-sort') ?? '')).toEqual([
      { field: 'duration_s', sort: 'desc' },
    ])

    await user.click(screen.getByRole('button', { name: 'clear sort' }))

    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ sort: undefined, order: undefined }),
    )
  })

  it('reads the sort from a shared link and ignores an unknown one', () => {
    const { unmount } = renderRoute(<RunTestsPage />, {
      route: `${ROUTE}?sort=classname&order=asc`,
      path: '/runs/:uid/tests',
    })
    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ sort: 'classname', order: 'asc' }),
    )
    unmount()

    renderRoute(<RunTestsPage />, { route: `${ROUTE}?sort=bogus`, path: '/runs/:uid/tests' })
    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ sort: undefined, order: undefined }),
    )
  })

  it('clamps out-of-range pagination from the URL', () => {
    renderRoute(<RunTestsPage />, {
      route: `${ROUTE}?page=-1&pageSize=999`,
      path: '/runs/:uid/tests',
    })

    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ page: 0, pageSize: 100 }),
    )
  })

  it('debounces search into the URL, URL-encoding the value', async () => {
    const user = userEvent.setup()
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    await user.type(screen.getByLabelText('Search name'), 'test#1')

    await waitFor(
      () => {
        expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
          UID,
          expect.objectContaining({ q: 'test#1' }),
        )
      },
      { timeout: 2000 },
    )
  })

  it('resets the page when a status filter changes', async () => {
    const user = userEvent.setup()
    renderRoute(<RunTestsPage />, { route: `${ROUTE}?page=3`, path: '/runs/:uid/tests' })

    await user.click(screen.getByRole('checkbox', { name: 'Failed' }))

    expect(vi.mocked(useRunTests)).toHaveBeenLastCalledWith(
      UID,
      expect.objectContaining({ page: 0, status: ['failed'] }),
    )
  })

  it('shows an error (not NotFound) for an invalid query', () => {
    vi.mocked(useRunTests).mockReturnValue(
      queryError(
        new ApiError(422, 'Invalid request: Input should be less than or equal to 100'),
      ) as unknown as ReturnType<typeof useRunTests>,
    )

    renderRoute(<RunTestsPage />, { route: `${ROUTE}?pageSize=999`, path: '/runs/:uid/tests' })

    expect(screen.getByText(/Invalid request/)).toBeInTheDocument()
    expect(screen.queryByText('Page not found')).not.toBeInTheDocument()
  })

  it('shows a pointer cursor and centres cell content on clickable rows', () => {
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    const sx = JSON.parse(screen.getByTestId('data-grid').getAttribute('data-sx') ?? '{}')
    expect(sx['& .MuiDataGrid-row']?.cursor).toBe('pointer')
    expect(sx['& .MuiDataGrid-cell']?.display).toBe('flex')
    expect(sx['& .MuiDataGrid-cell']?.alignItems).toBe('center')
  })

  it('renders the name inline so it is vertically centred', () => {
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    expect(screen.getByText('test_a').tagName).toBe('SPAN')
  })

  it('shows the severity of an audit finding in the list and the drawer', async () => {
    const finding = { ...ITEM, package: 'audit', classname: 'python/jinja2', name: 'GHSA-a' }
    vi.mocked(useRunTests).mockReturnValue(
      queryResult({ items: [{ ...finding, severity: 'high' }], total: 1, page: 0, page_size: 50 }),
    )
    vi.mocked(useRunTest).mockReturnValue(queryResult({ ...DETAIL, ...finding, severity: 'high' }))
    vi.mocked(useRun).mockReturnValue(queryResult(WITH_AUDIT))
    const user = userEvent.setup()
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    expect(screen.getByText('High')).toBeInTheDocument()

    await user.click(screen.getByTestId('grid-row-0'))

    expect(await screen.findAllByText('High')).toHaveLength(2)
  })

  it('shows the severity column only where audit findings can be', () => {
    // A run without an audit: never.
    const { unmount } = renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })
    expect(severityColumnShown()).toBe(false)
    unmount()

    vi.mocked(useRun).mockReturnValue(queryResult(WITH_AUDIT))
    for (const [query, shown] of [
      ['', true],
      ['?package=audit', true],
      ['?package=pkg', false],
    ] as const) {
      const view = renderRoute(<RunTestsPage />, {
        route: `${ROUTE}${query}`,
        path: '/runs/:uid/tests',
      })
      expect(severityColumnShown(), query || 'all packages').toBe(shown)
      view.unmount()
    }
  })

  it('opens the drawer with the message and links when a row is clicked', async () => {
    const user = userEvent.setup()
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    await user.click(screen.getByTestId('grid-row-0'))

    expect(await screen.findByText('AssertionError: boom')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'junit.xml' })).toHaveAttribute('href', '/api/junit')
    expect(screen.getByRole('link', { name: 'Log' })).toHaveAttribute('href', '/api/log')
    expect(screen.getByRole('link', { name: 'Test history' })).toHaveAttribute(
      'href',
      '/test-cases/7?target=master',
    )
    expect(screen.queryByRole('link', { name: 'Playwright report' })).not.toBeInTheDocument()
  })

  it('links the Playwright report of an e2e test', async () => {
    const report = '/api/runs/u/artifacts/artifacts/e2e/patched_playwright-report/index.html'
    const artifacts = { playwright_report: report }
    vi.mocked(useRun).mockReturnValue(
      queryResult({ ...RUN, packages: [{ ...RUN.packages[0], artifacts }] }),
    )
    renderRoute(<RunTestsPage />, { route: `${ROUTE}?test=7`, path: '/runs/:uid/tests' })

    expect(await screen.findByRole('link', { name: 'Playwright report' })).toHaveAttribute(
      'href',
      report,
    )
  })

  it('opens the drawer from a shared ?test= link', async () => {
    renderRoute(<RunTestsPage />, { route: `${ROUTE}?test=7`, path: '/runs/:uid/tests' })

    expect(await screen.findByText('AssertionError: boom')).toBeInTheDocument()
  })

  it('opens the drawer with Enter', async () => {
    const user = userEvent.setup()
    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    const row = screen.getByTestId('grid-row-0')
    row.focus()
    await user.keyboard('{Enter}')

    expect(await screen.findByText('AssertionError: boom')).toBeInTheDocument()
  })

  it('shows the grid loading while a new filter is fetched', () => {
    vi.mocked(useRunTests).mockReturnValue(
      queryResult(
        { items: [ITEM], total: 1, page: 0, page_size: 50 },
        { isFetching: true },
      ),
    )

    renderRoute(<RunTestsPage />, { route: ROUTE, path: '/runs/:uid/tests' })

    expect(screen.getByTestId('data-grid')).toHaveAttribute('data-loading', 'true')
  })
})
