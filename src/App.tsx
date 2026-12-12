import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  BarChart3,
  FileText,
  GitCompare,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  MapPin,
  Menu,
  RefreshCw,
  Satellite,
  Server,
  ShieldCheck,
  Waves,
  X,
} from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './api/client';
import { NotificationStack, type ToastNotification } from './components/NotificationStack';
import { LoginView } from './pages/LoginView';
import { OperationalDashboardPage } from './pages/OperationalDashboardPage';
import { InteractiveCoastalMapPage } from './pages/InteractiveCoastalMapPage';
import { StudyAreaMgmtPage } from './pages/StudyAreaMgmtPage';
import { SatelliteCataloguePage } from './pages/SatelliteCataloguePage';
import { ProcessingCentrePage } from './pages/ProcessingCentrePage';
import { ShorelineAnalysisPage } from './pages/ShorelineAnalysisPage';
import { ComparisonPage } from './pages/ComparisonPage';
import { ReliabilityPage } from './pages/ReliabilityPage';
import { ChangePage } from './pages/ChangePage';
import { ExportsPage } from './pages/ExportsPage';
import { AdminPage } from './pages/AdminPage';
import type {
  ArchiveSummary,
  AuthUser,
  DashboardData,
  NavSectionId,
  StudyAreaItem,
} from './types/shoreshift';

type NavItem = { id: NavSectionId; label: string; icon: typeof LayoutDashboard };

const NAV_GROUPS: Array<{ label: string; items: NavItem[] }> = [
  {
    label: 'Monitor',
    items: [
      { id: 'dashboard', label: 'Operations', icon: LayoutDashboard },
      { id: 'map', label: 'Coastal Map', icon: MapIcon },
    ],
  },
  {
    label: 'Observations',
    items: [
      { id: 'study-areas', label: 'Study Areas', icon: MapPin },
      { id: 'catalogue', label: 'Satellite Catalogue', icon: Satellite },
      { id: 'jobs', label: 'Processing Centre', icon: Server },
    ],
  },
  {
    label: 'Science',
    items: [
      { id: 'shorelines', label: 'Shorelines', icon: Waves },
      { id: 'comparisons', label: 'Cross-Sensor', icon: GitCompare },
      { id: 'reliability', label: 'Reliability', icon: ShieldCheck },
      { id: 'changes', label: 'Shoreline Change', icon: BarChart3 },
    ],
  },
  {
    label: 'Output',
    items: [{ id: 'reports', label: 'Reports & Exports', icon: FileText }],
  },
  {
    label: 'System',
    items: [{ id: 'admin', label: 'Administration', icon: Server }],
  },
];

const NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

function BrandMark() {
  return (
    <span className="relative inline-flex h-9 w-9 items-center justify-center rounded-[10px] bg-gradient-to-br from-[#12857c] to-[#0a5c56] shadow-[inset_0_1px_0_rgba(255,255,255,0.18)]">
      <svg width="19" height="19" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M2.5 14.5c2.2-2.1 4.4-2.1 6.6 0s4.4 2.1 6.6 0 4.4-2.1 6.6 0" stroke="#fff" strokeWidth="1.9" strokeLinecap="round" />
        <path d="M2.5 9.5c2.2-2.1 4.4-2.1 6.6 0s4.4 2.1 6.6 0 4.4-2.1 6.6 0" stroke="#9fe4dc" strokeWidth="1.6" strokeLinecap="round" opacity="0.85" />
      </svg>
    </span>
  );
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return 'SS';
  return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase();
}

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [activeTab, setActiveTab] = useState<NavSectionId>('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [selectedLocationId, setSelectedLocationId] = useState<string>('all');
  const [studyAreas, setStudyAreas] = useState<StudyAreaItem[]>([]);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [archive, setArchive] = useState<ArchiveSummary | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [notifications, setNotifications] = useState<ToastNotification[]>([]);

  const notify = useCallback((n: Omit<ToastNotification, 'id'>) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setNotifications((prev) => [...prev.slice(-3), { ...n, id }]);
    setTimeout(() => {
      setNotifications((prev) => prev.filter((item) => item.id !== id));
    }, 6000);
  }, []);

  const dismissNotification = useCallback((id: string) => {
    setNotifications((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getStoredToken()) await api.logout();
    } catch {
      // A failed logout must still clear the local session.
    }
    setStoredToken(null);
    setUser(null);
    setDashboard(null);
    setArchive(null);
    setStudyAreas([]);
    setSelectedLocationId('all');
    setActiveTab('dashboard');
  }, []);

  // Validate any stored session once on boot.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const token = getStoredToken();
      if (!token) {
        setAuthChecked(true);
        return;
      }
      try {
        const me = await api.me();
        if (!cancelled) setUser(me);
      } catch {
        setStoredToken(null);
      } finally {
        if (!cancelled) setAuthChecked(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // A 401 from any request means the token expired; drop back to the login screen.
  useEffect(() => {
    const handler = () => {
      setStoredToken(null);
      setUser(null);
    };
    window.addEventListener('shoreshift:unauthorized', handler);
    return () => window.removeEventListener('shoreshift:unauthorized', handler);
  }, []);

  const loadCore = useCallback(
    async (locationId: string) => {
      if (!user) return;
      setRefreshing(true);
      const [areas, dash, arch] = await Promise.allSettled([
        api.getStudyAreas(),
        api.getDashboard(locationId),
        api.getArchiveSummary(),
      ]);
      if (areas.status === 'fulfilled') setStudyAreas(areas.value.study_areas);
      if (dash.status === 'fulfilled') setDashboard(dash.value);
      if (arch.status === 'fulfilled') setArchive(arch.value);
      const failures = [areas, dash, arch].filter((r) => r.status === 'rejected');
      if (failures.length) {
        const first = failures[0] as PromiseRejectedResult;
        notify({
          type: 'warning',
          title: 'Partial data load',
          message: first.reason?.message || 'Some operational data could not be loaded.',
        });
      }
      setRefreshing(false);
    },
    [user, notify]
  );

  useEffect(() => {
    if (user) loadCore(selectedLocationId);
  }, [user, selectedLocationId, loadCore]);

  const triggerDiscovery = useCallback(async () => {
    try {
      const res = await api.triggerScheduler();
      const count = Array.isArray(res?.results) ? res.results.length : 0;
      notify({
        type: 'success',
        title: 'Discovery cycle complete',
        message: `Checked ${count} study area(s) against the live STAC catalogues.`,
      });
      await loadCore(selectedLocationId);
    } catch (err: any) {
      notify({ type: 'error', title: 'Discovery failed', message: err.message });
    }
  }, [loadCore, selectedLocationId, notify]);

  const refreshAll = useCallback(() => {
    loadCore(selectedLocationId);
  }, [loadCore, selectedLocationId]);

  const activeNav = useMemo(() => NAV_ITEMS.find((n) => n.id === activeTab), [activeTab]);
  const noNewObs = dashboard?.observation_status === 'NO NEW SUITABLE OBSERVATION AVAILABLE';

  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0a1622] text-slate-300">
        <div className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-5 py-3.5 text-xs">
          <RefreshCw className="h-4 w-4 animate-spin text-teal-300" />
          Restoring secure session…
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <>
        <LoginView onSuccess={(u) => setUser(u)} />
        <NotificationStack notifications={notifications} onDismiss={dismissNotification} />
      </>
    );
  }

  return (
    <div className="flex min-h-screen bg-[var(--canvas)] text-[var(--text)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:shadow-lg"
      >
        Skip to content
      </a>

      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-[2px] lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[264px] flex-col bg-[#0a1724] text-slate-100 transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        style={{ boxShadow: 'inset -1px 0 0 rgba(255,255,255,0.06)' }}
      >
        <div className="flex items-center justify-between px-5 pb-4 pt-5">
          <div className="flex items-center gap-3">
            <BrandMark />
            <div className="leading-tight">
              <p className="font-display text-[15px] font-bold tracking-tight text-white">ShoreShift</p>
              <p className="text-[10.5px] tracking-wide text-slate-400">Coastal Monitoring</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-md p-1 text-slate-400 transition hover:bg-white/10 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4.5 w-4.5" />
          </button>
        </div>

        <nav aria-label="Primary" className="flex-1 overflow-y-auto px-3 pb-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <p className="ss-nav-group">{group.label}</p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const isActive = activeTab === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-current={isActive ? 'page' : undefined}
                      onClick={() => {
                        setActiveTab(item.id);
                        setMobileMenuOpen(false);
                      }}
                      className="ss-nav-item"
                    >
                      <Icon className={`h-4 w-4 shrink-0 ${isActive ? 'text-teal-300' : ''}`} />
                      <span className="truncate">{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="mx-3 mb-4 rounded-xl border border-white/10 bg-white/[0.035] p-3">
          <div className="flex items-center gap-2">
            <span
              className={`ss-dot ${noNewObs ? 'text-amber-400' : 'text-teal-400'}`}
              aria-hidden="true"
            />
            <p className="font-mono text-[10px] font-semibold tracking-[0.08em] text-slate-200">
              {noNewObs ? 'AWAITING NEW OBSERVATION' : dashboard?.observation_status || 'STATUS UNKNOWN'}
            </p>
          </div>
          <p className="mt-2 text-[10.5px] leading-relaxed text-slate-400">
            Research archive{' '}
            <span className="font-mono text-slate-300">
              {archive?.research_status || 'IMPLEMENTED_WITH_LIMITATIONS'}
            </span>
          </p>
          <p className="mt-1 text-[10px] font-mono text-slate-500">EPSG:32644 · WGS84</p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-[var(--line)] bg-white/85 backdrop-blur-md">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                className="ss-icon-btn lg:hidden"
                aria-label="Open navigation"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div className="min-w-0">
                <p className="ss-eyebrow hidden sm:block">ShoreShift / Operations</p>
                <h1 className="truncate font-display text-[15px] font-semibold text-[var(--ink)]">
                  {activeNav?.label}
                </h1>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-2">
                <span className="sr-only">Active study location</span>
                <select
                  aria-label="Active study location"
                  value={selectedLocationId}
                  onChange={(e) => setSelectedLocationId(e.target.value)}
                  className="ss-select h-8 max-w-[230px] text-[12px]"
                >
                  <option value="all">All Tamil Nadu sites</option>
                  {studyAreas.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.id} — {s.name}
                    </option>
                  ))}
                </select>
              </label>

              <button
                type="button"
                onClick={refreshAll}
                className="ss-icon-btn"
                aria-label="Refresh data"
                title="Refresh data"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              </button>

              <div className="mx-1 hidden h-7 w-px bg-[var(--line)] sm:block" />

              <div className="hidden items-center gap-2.5 sm:flex">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[var(--sea-tint)] font-display text-[11px] font-bold text-[var(--sea-dark)]">
                  {initials(user.full_name || user.username)}
                </span>
                <span className="leading-tight">
                  <span className="block max-w-[150px] truncate text-[12px] font-semibold text-[var(--ink)]">
                    {user.full_name || user.username}
                  </span>
                  <span className="block font-mono text-[9.5px] uppercase tracking-[0.1em] text-[var(--faint)]">
                    {user.role}
                  </span>
                </span>
              </div>

              <button type="button" onClick={logout} className="ss-icon-btn" aria-label="Sign out" title="Sign out">
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </header>

        <main id="main-content" className="mx-auto w-full max-w-[1500px] flex-1 px-4 py-5 sm:px-6 sm:py-6">
          <div key={activeTab} className="ss-enter">
            {activeTab === 'dashboard' && (
              <OperationalDashboardPage
                dashboard={dashboard}
                archive={archive}
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onNavigate={setActiveTab}
                onTriggerDiscovery={triggerDiscovery}
                onRefresh={refreshAll}
              />
            )}
            {activeTab === 'map' && (
              <InteractiveCoastalMapPage
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onSelectLocation={setSelectedLocationId}
              />
            )}
            {activeTab === 'study-areas' && (
              <StudyAreaMgmtPage
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onSelectLocation={setSelectedLocationId}
                onNotify={notify}
                onRefresh={refreshAll}
              />
            )}
            {activeTab === 'catalogue' && (
              <SatelliteCataloguePage
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onNavigate={setActiveTab}
                onNotify={notify}
              />
            )}
            {activeTab === 'jobs' && <ProcessingCentrePage selectedLocationId={selectedLocationId} onNotify={notify} />}
            {activeTab === 'shorelines' && (
              <ShorelineAnalysisPage archive={archive} selectedLocationId={selectedLocationId} />
            )}
            {activeTab === 'comparisons' && (
              <ComparisonPage studyAreas={studyAreas} selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'reliability' && (
              <ReliabilityPage selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'changes' && (
              <ChangePage studyAreas={studyAreas} selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'reports' && (
              <ExportsPage studyAreas={studyAreas} selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'admin' && <AdminPage onNotify={notify} />}
          </div>
        </main>
      </div>

      <NotificationStack notifications={notifications} onDismiss={dismissNotification} />
    </div>
  );
}
