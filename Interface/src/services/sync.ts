import { http,demoMode } from './auth'
import { useSyncExternalStore } from 'react'
import { commerceEndpoint } from './commerce'

type State = 'pending' | 'synced' | 'failed' | 'conflict' | 'local'
type ReportState = { local_saved: boolean; cloud_saved: boolean; state: State; last_success: string | null }
type Summary = {
  pending: number; failed: number; conflicts: number; synced: number; running: boolean
  mode: 'off' | 'mock'; last_error: string | null; last_success: string | null
  reports: Record<string, ReportState>
}
export type Attempt = { id: string; analysis_id: string; feedback: boolean; current_state:State; state: State; attempted_at: string; reason: string | null }
type Snapshot = { local?: boolean; cloud?: boolean | null; summary?: Summary; busy?: boolean }

const root = new URL(commerceEndpoint, location.href).origin
const listeners = new Set<() => void>()
let snapshot: Snapshot = {}
let timer: number | undefined
let generation = 0

function publish(data: Partial<Snapshot>) {
  snapshot = { ...snapshot, ...data }
  listeners.forEach(fn => fn())
}

async function fetchApi<T>(path: string, method = 'GET'): Promise<T> {
  const res = await http(root + path, { method, signal: AbortSignal.timeout(method === 'GET' ? 10000 : 90000) })
  if (!res.ok) throw new Error('Service indisponible')
  return res.json()
}

export async function refresh() {
  const current = ++generation
  await Promise.all([
    fetchApi<Summary>('/sync/status').then(summary => {
      if (current === generation) publish({ summary, local: true })
    }).catch(() => {
      if (current === generation) publish({ local: false, summary: undefined })
    }),
    fetchApi<{ ok: boolean | null }>('/health/cloud').then(({ ok }) => {
      if (current === generation) publish({ cloud: ok })
    }).catch(() => {
      if (current === generation) publish({ cloud: undefined })
    }),
  ])
}

export const attempts = () => fetchApi<Attempt[]>('/sync/history')

export async function runSync(retry: boolean) {
  publish({ busy: true })
  try {
    return await fetchApi<{processed: number}>('/sync/run?retry=' + retry, 'POST')
  } finally {
    publish({ busy: false })
    await refresh()
  }
}

function subscribe(fn: () => void) {
  listeners.add(fn)
  if (!demoMode && listeners.size === 1) {
    void refresh()
    timer = window.setInterval(refresh, 12000)
  }
  return () => {
    listeners.delete(fn)
    if (!listeners.size) {
      window.clearInterval(timer)
      generation++
      snapshot = {}
    }
  }
}

export function useSync() {
  return useSyncExternalStore(subscribe, () => snapshot)
}
