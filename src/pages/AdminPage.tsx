import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Database,
  RefreshCw,
  Satellite,
  Server,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { api } from '../api/client';
import type { ToastNotification } from '../components/NotificationStack';

interface AdminPageProps {
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
  canManageAccounts: boolean;
  canDiscover: boolean;
}

export function AdminPage({ onNotify, canManageAccounts, canDiscover }: AdminPageProps) {
  const [health, setHealth] = useState<any>(null);
  const [configs, setConfigs] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [triggering, setTriggering] = useState(false);
  const [failed, setFailed] = useState<string[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setFailed([]);
    const sections = [
      { label: 'System health', load: async () => setHealth(await api.getSystemHealth()) },
      { label: 'Processing configurations', load: async () => setConfigs((await api.getConfigs()).configs) },
    ];
    if (canManageAccounts) {
      sections.push(
        { label: 'Accounts', load: async () => setUsers((await api.getUsers()).users) },
        { label: 'Audit trail', load: async () => setLogs((await api.getAuditLogs()).audit_logs) },
      );
    }
    const results = await Promise.allSettled(sections.map((section) => section.load()));
    setFailed(sections.filter((_, index) => results[index].status === 'rejected').map(({ label }) => label));
    setLoading(false);
  }, [canManageAccounts]);

  useEffect(() => {
    load();
  }, [load]);

  const trigger = async () => {
    setTriggering(true);
    try {
      const r = await api.triggerScheduler();
      const n = Array.isArray(r?.results) ? r.results.length : 0;
      onNotify({
        type: 'success',
        title: 'Discovery cycle completed',
        message: `Ran ${n} study-area discoveries. New scenes appear in the catalogue.`,
      });
      await load();
    } catch (err: any) {
      if (err?.status === 409) {
        onNotify({
          type: 'info',
          title: 'Discovery already running',
          message: 'A discovery run is in progress; retry when it completes.',
        });
      } else {
        onNotify({ type: 'error', title: 'Discovery trigger failed', message: err.message });
      }
    } finally {
      setTriggering(false);
    }
  };

  const healthCards = [
    {
      label: 'API & database',
      value: health ? (health.ok ? 'Healthy' : 'Degraded') : '—',
      ok: Boolean(health?.ok),
      detail: health?.database?.dialect === 'sqlite'
        ? `SQLite · journal ${health.database.journal_mode ?? 'unavailable'}`
        : health?.database?.dialect === 'postgresql'
          ? `PostgreSQL · PostGIS ${health.database.postgis_version ?? 'unavailable'}`
          : '',
      icon: Database,
    },
    {
      label: 'Worker pool',
      value: health?.workers
        ? `${(health.workers.workers || []).filter((w: any) => w.alive).length}/${health.workers.concurrency ?? 0} alive`
        : '—',
      ok: Boolean(health?.workers?.running),
      detail: health?.queue ? `queue ${health.queue.active_or_queued} · ${health.workers?.mode || ''}` : '',
      icon: Activity,
    },
    {
      label: 'Discovery scheduler',
      value: health?.scheduler?.running ? 'Running' : 'Stopped',
      ok: Boolean(health?.scheduler?.running),
      detail: health?.scheduler?.poll_interval_seconds ? `poll ${health.scheduler.poll_interval_seconds}s` : '',
      icon: RefreshCw,
    },
    {
      label: 'Research status',
      value: health?.research_status || '—',
      ok: health?.research_status === 'IMPLEMENTED_WITH_LIMITATIONS',
      detail: health?.latest_successful_processing_time
        ? `last job ${String(health.latest_successful_processing_time).slice(0, 19)}`
        : 'no job yet',
      icon: ShieldAlert,
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">System</p>
          <h2 className="ss-page-title mt-1">Administration</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            Runtime health, provider connectivity and processing configurations.
            {canManageAccounts ? ' Administrator access includes accounts and the audit trail.' : ' Accounts and audit events require administrator access.'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canDiscover && <button type="button" onClick={trigger} disabled={triggering} className="ss-btn ss-btn-primary">
            <RefreshCw className={`h-3.5 w-3.5 ${triggering ? 'animate-spin' : ''}`} />
            {triggering ? 'Running discovery…' : 'Trigger discovery now'}
          </button>}
          <button type="button" onClick={load} disabled={loading} className="ss-btn ss-btn-secondary">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>
      {failed.length > 0 && (
        <p role="alert" className="ss-card p-3 text-sm text-[var(--danger)]">
          Could not load {failed.join(', ')}. Use Refresh to try again.
        </p>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {healthCards.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="ss-card p-4">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-medium text-[var(--muted)]">{k.label}</p>
                <Icon className={`h-3.5 w-3.5 ${k.ok ? 'text-[var(--sea)]' : 'text-[var(--danger)]'}`} />
              </div>
              <p className={`mt-1.5 break-words font-display text-[15px] font-semibold ${k.ok ? 'text-[var(--ink)]' : 'text-[var(--danger)]'}`}>
                {k.value}
              </p>
              {k.detail ? <p className="mt-0.5 font-mono text-[10px] text-[var(--faint)]">{k.detail}</p> : null}
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <section className="ss-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title inline-flex items-center gap-2">
              <Satellite className="h-4 w-4 text-[var(--sea)]" />
              Satellite providers
            </h3>
            <span className="ss-chip">{(health?.providers || []).length} registered</span>
          </div>
          <ul className="divide-y divide-[#eef2f6]">
            {(health?.providers || []).map((p: any) => (
              <li key={p.id} className="flex items-start justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate font-mono text-[11px] font-medium text-[var(--text)]">{p.id}</p>
                  <p className="mt-0.5 text-[11px] text-[var(--muted)]">{p.name}</p>
                  {p.last_error ? <p className="mt-1 truncate text-[10.5px] text-[var(--danger)]">{p.last_error}</p> : null}
                </div>
                <span className={p.status === 'AVAILABLE' ? 'ss-chip ss-chip-ok shrink-0' : 'ss-chip ss-chip-danger shrink-0'}>
                  {p.status}
                </span>
              </li>
            ))}
            {!health?.providers?.length && (
              <li className="px-4 py-8 text-center text-[11.5px] text-[var(--muted)]">No providers registered.</li>
            )}
          </ul>
        </section>

        <section className="ss-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title inline-flex items-center gap-2">
              <Server className="h-4 w-4 text-[var(--sea)]" />
              Processing configurations
            </h3>
            <span className="ss-chip">{configs.length}</span>
          </div>
          <div className="ss-table-wrap max-h-[300px] !rounded-none !border-0">
            <table className="ss-table">
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Index</th>
                  <th className="num">res m</th>
                  <th className="num">max bridge</th>
                  <th className="num">cloud</th>
                  <th>Active</th>
                </tr>
              </thead>
              <tbody>
                {configs.map((c) => (
                  <tr key={c.id}>
                    <td className="font-mono text-[10.5px]">{c.version}</td>
                    <td className="font-mono text-[10.5px]">{c.index_name}</td>
                    <td className="num">{c.res_m}</td>
                    <td className="num">{c.max_bridge_m}</td>
                    <td className="num">{c.max_cloud_pct}</td>
                    <td>
                      {c.is_active ? <span className="ss-chip ss-chip-ok">ACTIVE</span> : <span className="text-[var(--faint)]">—</span>}
                    </td>
                  </tr>
                ))}
                {configs.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-[var(--muted)]">
                      No configurations.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {canManageAccounts && <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <section className="ss-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title inline-flex items-center gap-2">
              <Users className="h-4 w-4 text-[var(--sea)]" />
              Accounts
            </h3>
            <span className="ss-chip">{users.length}</span>
          </div>
          <div className="ss-table-wrap !rounded-none !border-0">
            <table className="ss-table">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Last login</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="font-mono text-[11px] font-medium">{u.username}</td>
                    <td className="text-[11px]">{u.role}</td>
                    <td>
                      <span className={u.is_active ? 'ss-chip ss-chip-ok' : 'ss-chip'}>{u.is_active ? 'active' : 'inactive'}</span>
                    </td>
                    <td className="font-mono text-[10px] text-[var(--faint)]">
                      {u.last_login_at ? String(u.last_login_at).slice(0, 19).replace('T', ' ') : '—'}
                    </td>
                  </tr>
                ))}
                {users.length === 0 && (
                  <tr>
                    <td colSpan={4} className="py-6 text-center text-[var(--muted)]">
                      No accounts visible.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="ss-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--line)] px-4 py-3">
            <h3 className="ss-section-title inline-flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-[var(--sea)]" />
              Audit trail
            </h3>
            <span className="ss-chip">{logs.length} events</span>
          </div>
          <ul className="max-h-[300px] divide-y divide-[#eef2f6] overflow-y-auto">
            {logs.slice(0, 60).map((l) => (
              <li key={l.id} className="px-4 py-2 hover:bg-[#f9fbfc]">
                <p className="font-mono text-[10.5px] text-[var(--text)]">
                  <span className={l.status === 'SUCCESS' ? 'text-[var(--sea-dark)]' : 'text-[var(--warn)]'}>{l.status}</span>
                  {' · '}
                  {l.action} · {l.resource_type}
                </p>
                <p className="mt-0.5 text-[10px] text-[var(--faint)]">
                  {l.username || 'system'} · {String(l.created_at || '').slice(0, 19).replace('T', ' ')}
                </p>
              </li>
            ))}
            {logs.length === 0 && (
              <li className="px-4 py-8 text-center text-[11.5px] text-[var(--muted)]">No audit events.</li>
            )}
          </ul>
        </section>
      </div>}
    </div>
  );
}
