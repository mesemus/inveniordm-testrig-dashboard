import type { MatrixOut, PackageStatus } from '../../api/hooks'
import { AUDIT_PACKAGE } from '../../components/Audit'

function isFailing(status: PackageStatus | null | undefined): boolean {
  return status === 'failed' || status === 'error'
}

/** How many of the shown runs (the matrix columns) the package failed in. */
export function shownFailures(pkg: MatrixOut['packages'][number]): number {
  return pkg.cells.filter(isFailing).length
}

/** Most shown failures first (problems at the top), then alphabetical; the audit (not a test) last. */
export function orderPackages(data: MatrixOut): MatrixOut['packages'] {
  return [...data.packages].sort(
    (a, b) =>
      Number(a.package === AUDIT_PACKAGE) - Number(b.package === AUDIT_PACKAGE) ||
      shownFailures(b) - shownFailures(a) ||
      a.package.localeCompare(b.package),
  )
}
