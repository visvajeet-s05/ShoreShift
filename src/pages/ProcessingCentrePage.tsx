import { useEffect, useState } from 'react';
import { CheckCircle2, CircleDashed, Loader2, RefreshCw, RotateCcw, XCircle } from 'lucide-react';
import { api } from '../api/client';
import type { ToastNotification } from '../components/NotificationStack';
import type { JobItem, JobStageItem } from '../types/shoreshift';

interface ProcessingCentrePageProps {
  canManageJobs: boolean;
  selectedLocationId: string;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

function jobChip(status: string) {
  if (status === 'COMPLETED') return 'ss-chip ss-chip-ok';
  if (status === 'COMPLETED_WITH_WARNINGS') return 'ss-chip ss-chip-warn';
  if (status === 'FAILED') return 'ss-chip ss-chip-danger';
  if (status === 'CANCELLED') return 'ss-chip';
  return 'ss-chip ss-chip-info';
}

function stageTone(status: string) {
  if (status === 'COMPLETED') return { chip: 'ss-chip ss-chip-ok', Icon: CheckCircle2, icon: 'text-[var(--sea)]' };
  if (status === 'FAILED') return { chip: 'ss-chip ss-chip-danger', Icon: XCircle, icon: 'text-[var(--danger)]' };
  if (status === 'RUNNING') return { chip: 'ss-chip ss-chip-info', Icon: Loader2, icon: 'text-[var(--info)]' };
  return { chip: 'ss-chip', Icon: CircleDashed, icon: 'text-[var(--faint)]' };
}

export function ProcessingCentrePage({ canManageJobs, selectedLocationId, onNotify }: ProcessingCentrePageProps) {
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [stages, setStages] = useState<JobStageItem[]>([]);
  const [selectedJob, setSelectedJob] = useState<JobItem | null>(null);
  const [runtime, setRuntime] = useState<Awaited<ReturnType<typeof api.getRuntimeHealth>> | null>(null);
  const [queueUnavailable, setQueueUnavailable] = useState(false);

  const loadJobs = async () => {
    try {
      const res = await api.getJobs(selectedLocationId);
      setJobs(res.jobs);
      setQueueUnavailable(false);
      setSelectedJobId((previous) =>
        res.jobs.some((job) => job.id === previous) ? previous : res.jobs[0]?.id ?? null,
      );
    } catch {
      setQueueUnavailable(true);
    }
  };

  useEffect(() => {
    api.getRuntimeHealth().then(setRuntime).catch(() => setRuntime(null));
  }, []);

  useEffect(() => {
    loadJobs();
    const timer = setInterval(loadJobs, 4000);
    return () => clearInterval(timer);
  }, [selectedLocationId]);

  useEffect(() => {
    if (!selectedJobId) {
      setSelectedJob(null);
      setStages([]);
      return;
    }
    let current = true;
    api
      .getJobDetail(selectedJobId)
      .then((res) => {
        if (!current) return;
        setSelectedJob(res.job);
        setStages(res.stages);
      })
      .catch(() => {});
    return () => { current = false; };
  }, [selectedJobId, jobs]);

  const handleRetry = async (id: string) => {
    try {
      await api.retryJob(id);
      onNotify({ type: 'info', title: 'Job re-queued', message: `Job ${id} queued for retry.` });
      loadJobs();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Retry failed', message: err.message });
    }
  };

  const handleCancel = async (id: string) => {
    try {
      await api.cancelJob(id);
      onNotify({ type: 'warning', title: 'Cancellation requested', message: `Updated job ${id}.` });
      loadJobs();
    } catch (err: any) {
      onNotify({ type: 'error', title: 'Cancel failed', message: err.message });
    }
  };

  const completedStages = stages.filter((s) => s.status === 'COMPLETED').length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="ss-eyebrow">Pipeline execution</p>
          <h2 className="ss-page-title mt-1">Processing centre</h2>
          <p className="mt-1 max-w-2xl text-[12.5px] leading-relaxed text-[var(--muted)]">
            24-stage validated pipeline with persistent queue, restart recovery, stage-level audit records and safe
            cancellation. Runs execute asynchronously in the embedded worker pool.
          </p>
        </div>
        <button type="button" onClick={loadJobs} className="ss-btn ss-btn-secondary">
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh queue
        </button>
      </div>

      <p role="status" className="ss-inset p-3 text-sm text-[var(--muted)]">
        {runtime
          ? `Scheduler ${runtime.scheduler.running ? 'running' : 'stopped'} · Worker ${runtime.workers.running ? 'running' : 'stopped'}.`
          : 'Scheduler and worker status is unavailable.'}
        {runtime && !runtime.workers.running && runtime.workers.mode === 'persistent-db-worker-pool' && ' Embedded processing is paused.'}
      </p>
      {queueUnavailable && <p role="alert" className="text-sm text-[var(--danger)]">Unable to refresh the queue. Showing the last available result.</p>}
      {!canManageJobs && <p className="text-sm text-[var(--muted)]">Your account can view jobs. Retry and cancellation require processing permission.</p>}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <section className="ss-card p-4 xl:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="ss-section-title">
              Queue <span className="ml-1 font-mono text-[11px] font-normal text-[var(--faint)]">{jobs.length}</span>
            </h3>
            <span className="ss-chip">
              <span className="ss-dot text-[var(--sea)]" />
              auto-refresh 4 s
            </span>
          </div>

          {jobs.length === 0 ? (
            <div className="ss-empty">
              <CircleDashed className="mx-auto h-6 w-6 text-[var(--faint)]" />
              <p className="mt-2 text-[12px] font-medium text-[var(--text)]">No processing jobs yet</p>
              <p className="mx-auto mt-1 max-w-sm text-[11.5px] leading-relaxed text-[var(--muted)]">
                Select an eligible observation in the Satellite Catalogue and start processing. The scheduler also
                queues new eligible scenes automatically for monitored sites.
              </p>
            </div>
          ) : (
            <div className="ss-table-wrap">
              <table className="ss-table">
                <thead>
                  <tr>
                    <th>Job</th>
                    <th>Site</th>
                    <th className="num">Progress</th>
                    <th>Status</th>
                    <th aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {jobs.map((j) => (
                    <tr
                      key={j.id}
                      onClick={() => setSelectedJobId(j.id)}
                      className={`cursor-pointer ${selectedJobId === j.id ? '!bg-[var(--sea-tint)]/70' : ''}`}
                    >
                      <td>
                        <span className="block whitespace-nowrap font-mono text-[11px] font-semibold text-[var(--sea-dark)]">
                          {j.id}
                        </span>
                        <span
                          className="block max-w-[170px] truncate font-mono text-[9.5px] text-[var(--faint)]"
                          title={j.scene_ids.join(', ')}
                        >
                          {j.current_stage} · {j.scene_ids[0] || '—'}
                        </span>
                      </td>
                      <td className="font-mono text-[11px]">{j.study_area_id}</td>
                      <td className="num">{j.progress_pct}%</td>
                      <td>
                        <span className={jobChip(j.status)}>{j.status}</span>
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center gap-1">
                          {(j.status === 'FAILED' || j.status === 'CANCELLED') && (
                            <button
                              type="button"
                              onClick={() => handleRetry(j.id)}
                              disabled={!canManageJobs}
                              title="Retry job"
                              className="ss-icon-btn !h-7 !w-7"
                            >
                              <RotateCcw className="h-3.5 w-3.5 text-[var(--sea-dark)]" />
                            </button>
                          )}
                          {!['COMPLETED', 'COMPLETED_WITH_WARNINGS', 'FAILED', 'CANCELLED'].includes(j.status) && (
                            <button
                              type="button"
                              onClick={() => handleCancel(j.id)}
                              disabled={!canManageJobs}
                              title="Cancel job"
                              className="ss-icon-btn !h-7 !w-7"
                            >
                              <XCircle className="h-3.5 w-3.5 text-[var(--danger)]" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="ss-card p-4 xl:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="ss-section-title">Execution stages</h3>
            {selectedJob && <span className="font-mono text-[10.5px] text-[var(--faint)]">{selectedJob.id}</span>}
          </div>

          {selectedJob?.error_message && (
            <div className="mb-3 rounded-[10px] border border-rose-200 bg-rose-50 px-3 py-2 font-mono text-[11px] leading-relaxed text-rose-900">
              {selectedJob.error_message}
            </div>
          )}

          {selectedJob && (
            <div className="mb-3 grid grid-cols-2 gap-2">
              {[
                { k: 'Worker', v: selectedJob.worker_id || '—' },
                {
                  k: 'Duration',
                  v: selectedJob.duration_seconds !== null ? `${selectedJob.duration_seconds}s` : '—',
                },
                { k: 'Config', v: selectedJob.config_version },
                { k: 'Validation', v: selectedJob.validation_status },
                { k: 'Stages done', v: `${completedStages}/${stages.length}` },
                { k: 'Triggered by', v: selectedJob.triggered_by || '—' },
              ].map((m) => (
                <div key={m.k} className="ss-inset px-2.5 py-1.5">
                  <p className="text-[9.5px] uppercase tracking-[0.06em] text-[var(--faint)]">{m.k}</p>
                  <p className="truncate font-mono text-[11px] text-[var(--text)]" title={String(m.v)}>
                    {m.v}
                  </p>
                </div>
              ))}
            </div>
          )}

          <div className="max-h-[460px] space-y-1 overflow-y-auto pr-1">
            {stages.length === 0 && (
              <p className="py-6 text-center text-[11.5px] text-[var(--muted)]">
                Select a job to inspect its 24 stage records.
              </p>
            )}
            {stages.map((s) => {
              const tone = stageTone(s.status);
              const Icon = tone.Icon;
              return (
                <div key={s.stage_order} className="flex items-start gap-2.5 rounded-lg px-1.5 py-1.5 hover:bg-[#f8fafb]">
                  <Icon className={`mt-[3px] h-3.5 w-3.5 shrink-0 ${tone.icon} ${s.status === 'RUNNING' ? 'animate-spin' : ''}`} />
                  <div className="min-w-0 flex-1">
                    <p className="text-[11.5px] font-medium text-[var(--text)]">
                      <span className="mr-1.5 font-mono text-[10px] text-[var(--faint)]">
                        {String(s.stage_order).padStart(2, '0')}
                      </span>
                      {s.stage_name}
                    </p>
                    {s.message && (
                      <p className="mt-0.5 break-words text-[10.5px] leading-relaxed text-[var(--faint)]">{s.message}</p>
                    )}
                  </div>
                  <div className="shrink-0 text-right">
                    <span className={`${tone.chip} !h-[19px] !px-1.5 !text-[9.5px]`}>{s.status}</span>
                    {s.duration_ms !== null && (
                      <p className="mt-0.5 font-mono text-[9.5px] text-[var(--faint)]">{s.duration_ms} ms</p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </div>
  );
}
