import type { GridSortModel } from '@mui/x-data-grid'

import type { SortOrder } from '../api/hooks'
import { useQueryParams } from './useQueryParams'

export interface ServerSort<F extends string> {
  /** The API's sort key, undefined for the list's default order (no ?sort=). */
  sort: F | undefined
  order: SortOrder | undefined
  /** For the grid: the URL's sort, or the default shown on its column. */
  sortModel: GridSortModel
  onSortModelChange: (model: GridSortModel) => void
}

/**
 * Server-side grid sorting kept in the URL (?sort=&order=), so it survives reloads and links.
 * `fields` maps grid columns to the API's sort keys; `defaultModel` is what the API does without
 * ?sort=. A change goes back to the first page; clearing it (or an unknown key) is the default.
 */
export function useServerSort<F extends string>(
  fields: Record<string, F>,
  defaultModel: GridSortModel,
): ServerSort<F> {
  const { get, update } = useQueryParams()
  const columnFor = new Map<string, string>(
    Object.entries(fields).map(([column, sort]) => [sort, column]),
  )

  const param = get('sort')
  const sort = param !== null && columnFor.has(param) ? (param as F) : undefined
  const order: SortOrder = get('order') === 'desc' ? 'desc' : 'asc'
  const column = sort === undefined ? undefined : columnFor.get(sort)

  const onSortModelChange = (model: GridSortModel) => {
    const [first] = model
    const next = first?.sort ? fields[first.field] : undefined
    update({ sort: next ?? null, order: next ? (first.sort ?? null) : null, page: '0' })
  }

  return {
    sort,
    order: sort ? order : undefined,
    sortModel: column ? [{ field: column, sort: order }] : defaultModel,
    onSortModelChange,
  }
}
