import { Component, lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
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
import type {
  ArchiveSummary,
  AuthUser,
  DashboardData,
  NavSectionId,
  StudyAreaItem,
} from './types/shoreshift';

const InteractiveCoastalMapPage = lazy(() => import('./pages/InteractiveCoastalMapPage').then((page) => ({ default: page.InteractiveCoastalMapPage })));
const StudyAreaMgmtPage = lazy(() => import('./pages/StudyAreaMgmtPage').then((page) => ({ default: page.StudyAreaMgmtPage })));
const SatelliteCataloguePage = lazy(() => import('./pages/SatelliteCataloguePage').then((page) => ({ default: page.SatelliteCataloguePage })));
const ProcessingCentrePage = lazy(() => import('./pages/ProcessingCentrePage').then((page) => ({ default: page.ProcessingCentrePage })));
const ShorelineAnalysisPage = lazy(() => import('./pages/ShorelineAnalysisPage').then((page) => ({ default: page.ShorelineAnalysisPage })));
const ComparisonPage = lazy(() => import('./pages/ComparisonPage').then((page) => ({ default: page.ComparisonPage })));
const ReliabilityPage = lazy(() => import('./pages/ReliabilityPage').then((page) => ({ default: page.ReliabilityPage })));
const ChangePage = lazy(() => import('./pages/ChangePage').then((page) => ({ default: page.ChangePage })));
const ExportsPage = lazy(() => import('./pages/ExportsPage').then((page) => ({ default: page.ExportsPage })));
const AdminPage = lazy(() => import('./pages/AdminPage').then((page) => ({ default: page.AdminPage })));

type NavItem = { id: NavSectionId; label: string; icon: typeof LayoutDashboard };

class PageErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="ss-card space-y-3 p-4">
        <p>This page could not be loaded. Reload the application to try again.</p>
        <button className="ss-btn ss-btn-secondary" type="button" onClick={() => window.location.reload()}>Reload application</button>
      </div>
    );
  }
}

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
  const openNav = useRef<HTMLButtonElement>(null);
  const closeNav = useRef<HTMLButtonElement>(null);
  const [selectedLocationId, setSelectedLocationId] = useState<string>('all');
  const [studyAreas, setStudyAreas] = useState<StudyAreaItem[]>([]);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [archive, setArchive] = useState<ArchiveSummary | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [notifications, setNotifications] = useState<ToastNotification[]>([]);
  const dashboardRequest = useRef(0);
  const referenceRequest = useRef(0);

  const closeMobileMenu = useCallback(() => {
    setMobileMenuOpen(false);
    openNav.current?.focus();
  }, []);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    closeNav.current?.focus();
    const dismiss = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeMobileMenu();
    };
    window.addEventListener('keydown', dismiss);
    return () => window.removeEventListener('keydown', dismiss);
  }, [mobileMenuOpen, closeMobileMenu]);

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
    dashboardRequest.current++;
    referenceRequest.current++;
    setRefreshing(false);
    setUser(null);
    setDashboard(null);
    setArchive(null);
    setStudyAreas([]);
    setSelectedLocationId('all');
    setActiveTab('dashboard');
    setMobileMenuOpen(false);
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
      dashboardRequest.current++;
      referenceRequest.current++;
      setRefreshing(false);
      setUser(null);
      setDashboard(null);
      setArchive(null);
      setStudyAreas([]);
    };
    window.addEventListener('shoreshift:unauthorized', handler);
    return () => window.removeEventListener('shoreshift:unauthorized', handler);
  }, []);

  const loadReference = useCallback(async () => {
    const request = ++referenceRequest.current;
    const [areas, arch] = await Promise.allSettled([api.getStudyAreas(), api.getArchiveSummary()]);
    if (request !== referenceRequest.current) return;
    if (areas.status === 'fulfilled') setStudyAreas(areas.value.study_areas);
    if (arch.status === 'fulfilled') setArchive(arch.value);
    if (areas.status === 'rejected' || arch.status === 'rejected') {
      notify({ type: 'warning', title: 'Partial data load', message: 'Refresh to retry study-area or archive data.' });
    }
  }, [notify]);

  const loadDashboard = useCallback(async (locationId: string) => {
    const request = ++dashboardRequest.current;
    setRefreshing(true);
    try {
      const value = await api.getDashboard(locationId);
      if (request === dashboardRequest.current) setDashboard(value);
    } catch {
      if (request === dashboardRequest.current) {
        notify({ type: 'warning', title: 'Dashboard unavailable', message: 'Refresh to try the dashboard again.' });
      }
    } finally {
      if (request === dashboardRequest.current) setRefreshing(false);
    }
  }, [notify]);

  useEffect(() => {
    if (user) void loadReference();
  }, [user, loadReference]);

  useEffect(() => {
    if (user) void loadDashboard(selectedLocationId);
  }, [user, selectedLocationId, loadDashboard]);

  const triggerDiscovery = useCallback(async () => {
    try {
      const res = await api.triggerScheduler();
      const count = Array.isArray(res?.results) ? res.results.length : 0;
      notify({
        type: 'success',
        title: 'Discovery cycle complete',
        message: `Checked ${count} study area(s) against the live STAC catalogues.`,
      });
      await loadDashboard(selectedLocationId);
    } catch (err: any) {
      notify({ type: 'error', title: 'Discovery failed', message: err.message });
    }
  }, [loadDashboard, selectedLocationId, notify]);

  const refreshAll = useCallback(() => {
    void loadDashboard(selectedLocationId);
    void loadReference();
  }, [loadDashboard, loadReference, selectedLocationId]);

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

  const hasPermission = (permission: string) => Boolean(user.permissions?.includes('*') || user.permissions?.includes(permission));
  const canDiscover = hasPermission('catalogue:search');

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
          onClick={closeMobileMenu}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[264px] flex-col bg-[#0a1724] text-slate-100 transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0' : 'invisible -translate-x-full lg:visible'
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
            ref={closeNav}
            onClick={closeMobileMenu}
            className="rounded-md p-1 text-slate-400 transition hover:bg-white/10 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4.5 w-4.5" />
          </button>
        </div>

        <div className="mx-3 mb-3 rounded-lg border border-white/10 px-3 py-2 sm:hidden">
          <p className="break-words text-sm font-semibold">{user.full_name || user.username}</p>
          <p className="text-xs capitalize text-slate-300">{user.role}</p>
        </div>
        <nav id="primary-navigation" aria-label="Primary" className="flex-1 overflow-y-auto px-3 pb-4">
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
                        if (mobileMenuOpen) closeMobileMenu();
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
              {archive?.availability === 'unavailable' ? 'UNAVAILABLE' : archive?.research_status || 'IMPLEMENTED_WITH_LIMITATIONS'}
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
                ref={openNav}
                onClick={() => setMobileMenuOpen(true)}
                className="ss-icon-btn lg:hidden"
                aria-label="Open navigation"
                aria-expanded={mobileMenuOpen}
                aria-controls="primary-navigation"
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
          <PageErrorBoundary key={activeTab}>
          <Suspense fallback={<p role="status" className="ss-card p-4 text-sm">Loading page…</p>}>
          <div key={activeTab} className="ss-enter">
            {activeTab === 'dashboard' && (
              <OperationalDashboardPage
                dashboard={dashboard}
                archive={archive}
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onNavigate={setActiveTab}
                onTriggerDiscovery={canDiscover ? triggerDiscovery : undefined}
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
                canEdit={hasPermission('study_areas:write')}
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onSelectLocation={setSelectedLocationId}
                onNotify={notify}
                onRefresh={refreshAll}
              />
            )}
            {activeTab === 'catalogue' && (
              <SatelliteCataloguePage
                canSearch={canDiscover}
                canProcess={hasPermission('jobs:write')}
                studyAreas={studyAreas}
                selectedLocationId={selectedLocationId}
                onNavigate={setActiveTab}
                onNotify={notify}
              />
            )}
            {activeTab === 'jobs' && <ProcessingCentrePage selectedLocationId={selectedLocationId} onNotify={notify} canManageJobs={hasPermission('jobs:write')} />}
            {activeTab === 'shorelines' && (
              <ShorelineAnalysisPage archive={archive} selectedLocationId={selectedLocationId} />
            )}
            {activeTab === 'comparisons' && (
              <ComparisonPage canAnalyse={hasPermission('analysis:write')} studyAreas={studyAreas} selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'reliability' && (
              <ReliabilityPage selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'changes' && (
              <ChangePage canAnalyse={hasPermission('analysis:write')} studyAreas={studyAreas} selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'reports' && (
              <ExportsPage canExport={hasPermission('exports:write')} studyAreas={studyAreas} selectedLocationId={selectedLocationId} onNotify={notify} />
            )}
            {activeTab === 'admin' && (
              <AdminPage onNotify={notify} canManageAccounts={user.role === 'admin'} canDiscover={canDiscover} />
            )}
          </div>
          </Suspense>
          </PageErrorBoundary>
        </main>
      </div>

      <NotificationStack notifications={notifications} onDismiss={dismissNotification} />
    </div>
  );
}
