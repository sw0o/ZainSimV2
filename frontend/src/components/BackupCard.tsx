import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import { ApiError } from '../lib/api'
import { date } from '../lib/format'
import { Button, Card, Modal, Notice } from './ui'

type Info = { bytes: number; schema: string; users: string[]; attempts: number; finished: number; retests: number; lab_instances: number; safety_copy?: string }

async function upload(path: string, file: File, headers: Record<string, string> = {}): Promise<Info> {
  const r = await fetch('/api' + path, { method: 'POST', credentials: 'same-origin', headers: { 'X-ZainSim': '1', 'Content-Type': 'application/octet-stream', ...headers }, body: file })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw new ApiError(r.status, typeof data.detail === 'string' ? data.detail : 'Request failed.')
  return data
}

const mb = (n: number) => (n / 1048576).toFixed(n < 10485760 ? 1 : 0) + ' MB'

export function BackupCard() {
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [info, setInfo] = useState<Info | null>(null)
  const [done, setDone] = useState<Info | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const kept = useQuery({ queryKey: ['backups'], queryFn: () => fetch('/api/system/backups', { credentials: 'same-origin' }).then((r) => r.json()) as Promise<{ folder: string; files: { name: string; bytes: number; modified: number }[] }> })

  const pick = async (f: File | undefined) => {
    if (input.current) input.current.value = ''
    if (!f) return
    setErr(null); setBusy(true)
    try { setInfo(await upload('/system/restore/check', f)); setFile(f) } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  const restore = async () => {
    if (!file) return
    setBusy(true)
    try { setDone(await upload('/system/restore', file, { 'X-ZainSim-Confirm': 'restore' })); setInfo(null) } catch (e) { setErr((e as Error).message); setInfo(null) } finally { setBusy(false) }
  }
  const finish = () => { qc.clear(); location.assign('/') }

  return <Card title="Backup and restore">
    <p className="mb-4 text-sm text-ink2">Download a consistent copy of the database with every account, attempt, result and lab history. Sign-in sessions are left out. Keep it somewhere safe, or restore it on another Mac running the same ZainSim version.</p>
    <div className="flex flex-wrap gap-2">
      <a href="/api/system/backup" download className="inline-flex h-10 items-center gap-2 rounded-[9px] border border-line2 px-4 text-sm font-medium hover:bg-raised"><Download size={15} />Download backup</a>
      <Button variant="outline" loading={busy && !info} onClick={() => input.current?.click()}><Upload size={15} />Restore from file…</Button>
      <input ref={input} type="file" accept=".db,application/octet-stream,application/vnd.sqlite3" className="hidden" aria-label="Backup file" onChange={(e) => pick(e.target.files?.[0])} />
    </div>
    {err && <div className="mt-4"><Notice tone="err">{err}</Notice></div>}
    {kept.data && kept.data.files.length > 0 && <details className="mt-4 text-[13px] text-muted"><summary className="cursor-pointer">Safety copies on this Mac ({kept.data.files.length})</summary>
      <p className="mt-2">Made automatically before each restore and install, in <code className="code">{kept.data.folder}</code>.</p>
      <ul className="mt-1 space-y-0.5">{kept.data.files.slice(0, 8).map((f) => <li key={f.name}><code className="code">{f.name}</code> · {mb(f.bytes)} · {date(f.modified)}</li>)}</ul></details>}

    <Modal open={!!info} onClose={() => !busy && setInfo(null)} title="Restore this backup?" footer={<><Button variant="ghost" disabled={busy} onClick={() => setInfo(null)}>Cancel</Button><Button variant="danger" loading={busy} onClick={restore}>Replace and restore</Button></>}>
      {info && <div className="space-y-3 text-sm">
        <p><strong>{file?.name}</strong> ({mb(info.bytes)}) passed the integrity check.</p>
        <ul className="space-y-1 text-ink2"><li>Accounts: {info.users.join(', ') || 'none'}</li><li>Attempts: {info.attempts} ({info.finished} finished), retests: {info.retests}</li></ul>
        <Notice tone="warn">Everything currently in ZainSim on this Mac is replaced by this backup, for every account. A safety copy of the current data is saved first. Everyone is signed out afterwards.</Notice>
      </div>}
    </Modal>
    <Modal open={!!done} onClose={finish} title="Backup restored" footer={<Button onClick={finish}>Sign in</Button>}>
      {done && <p className="text-sm">The backup is in place. Sign in with an account from it ({done.users.join(', ') || 'none'}). The data from before the restore was saved as <code className="code">{done.safety_copy}</code>.</p>}
    </Modal>
  </Card>
}
