import { jsPDF } from 'jspdf';
import autoTable from 'jspdf-autotable';
import { FileDown, FileSpreadsheet, FileJson } from 'lucide-react';
import type { ToastNotification } from '../components/NotificationStack';
import type { AnalysisRecord, DemoDataset, SatelliteImage, StudyArea } from '../types/shoreshift';

interface ReportsPageProps {
  studyAreas: StudyArea[];
  images: SatelliteImage[];
  analyses: AnalysisRecord[];
  demoMode: boolean;
  demoData: DemoDataset | null;
  onNotify: (n: Omit<ToastNotification, 'id'>) => void;
}

export function ReportsPage({
  studyAreas,
  images,
  analyses,
  demoMode,
  demoData,
  onNotify,
}: ReportsPageProps) {
  const triggerDownload = (filename: string, content: string, mime: string) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
    onNotify({
      type: 'success',
      title: 'Export Generated',
      message: `Downloaded ${filename}.`,
    });
  };

  const latestChange = analyses.find((a) => a.module === 'change-rates' && a.status === 'completed');
  const latestDetect = analyses.find((a) => a.module === 'detectability' && a.status === 'completed');
  const latestUncertainty = analyses.find((a) => a.module === 'uncertainty' && a.status === 'completed');
  const completedExtractions = analyses.filter((a) => a.module === 'shoreline-extraction' && a.status === 'completed');
  const completedValidations = analyses.filter((a) => a.module === 'reference-validation' && a.status === 'completed');
  const completedSelections = analyses.filter((a) => a.module === 'site-adaptive-selection' && a.status === 'completed');

  const exportPdfReport = () => {
    const doc = new jsPDF({ unit: 'pt', format: 'a4' });
    let y = 44;
    const margin = 42;
    const maxW = 510;

    const addSection = (title: string, body: string) => {
      if (y > 730) {
        doc.addPage();
        y = 44;
      }
      doc.setFont('helvetica', 'bold');
      doc.setFontSize(11);
      doc.text(title, margin, y);
      y += 15;
      doc.setFont('helvetica', 'normal');
      doc.setFontSize(9.5);
      const lines = doc.splitTextToSize(body, maxW);
      doc.text(lines, margin, y);
      y += lines.length * 12.5 + 12;
    };

    doc.setFont('helvetica', 'bold');
    doc.setFontSize(14);
    doc.text(
      `ShoreShift Research Report${demoMode ? ' (DEMO DATASET)' : ''}`,
      margin,
      y
    );
    y += 18;
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(9.5);
    doc.text(`Generated: ${new Date().toISOString()}`, margin, y);
    y += 20;

    addSection(
      '1. Project Title',
      'ShoreShift: A Site-Adaptive, Uncertainty-Aware Framework for Detecting Statistically Reliable Shoreline Change from Landsat and Sentinel-2 Imagery along the Tamil Nadu Coast.'
    );

    const areaSummary = (demoMode && demoData ? demoData.studyAreas : studyAreas)
      .map((a) => `- ${a.name} (${a.environment_type}, ${a.latitude.toFixed(4)}N, ${a.longitude.toFixed(4)}E, Confirmed: ${a.suitability_confirmed ? 'Yes' : 'No'})`)
      .join('\n');
    addSection('2. Study Area Description', areaSummary || 'No study areas registered.');

    const satSummary = demoMode && demoData
      ? `DEMO inventory: ${demoData.imagesSummary.uploaded} multi-temporal scenes (${demoData.imagesSummary.processed} preprocessed).`
      : images.length > 0
        ? images.map((i) => `- ${i.image_name}: ${i.satellite_source}, ${i.acquisition_date}, CRS=${i.crs || 'Unverified'}, Status=${i.preprocessing_status}`).join('\n')
        : 'No real satellite imagery uploaded yet.';
    addSection('3. Satellite Data Information', satSummary);

    addSection(
      '4. Preprocessing Methodology',
      'All raster validation, QA_PIXEL (Landsat Collection 2) and Scene Classification Layer (Sentinel-2) cloud/cloud-shadow masking, No-data accounting, AOI cropping, CRS verification, and cross-correlation co-registration checks are executed via the R Plumber API using terra and sf. Spatial resolution differences (Sentinel-2 10 m Green/NIR vs 20 m SWIR1; Landsat 30 m) are explicitly preserved and aligned prior to spectral index computation.'
    );

    addSection(
      '5. Extraction Methodology',
      `Shoreline extraction evaluates NDWI = (Green - NIR)/(Green + NIR), MNDWI = (Green - SWIR1)/(Green + SWIR1), and histogram-based Otsu thresholding in R. Completed extraction runs in current database: ${completedExtractions.length}. U-Net, DeepLabV3+, and CoastSat remain disabled unless real weights/pipelines are configured.`
    );

    addSection(
      '6. Validation Results',
      demoMode && demoData
        ? `DEMO validation summary across ${demoData.methodComparison.length} method-site pairs (strictly illustrative).`
        : completedValidations.length > 0
          ? completedValidations.map((v) => `- ${v.title}: RMSE=${v.output?.result?.metrics?.positional_rmse_m} m, F1=${v.output?.result?.metrics?.f1_score}`).join('\n')
          : 'No independent reference shoreline validations completed yet.'
    );

    addSection(
      '7. Site-Adaptive Selection Results',
      demoMode && demoData
        ? 'DEMO selection: MNDWI + Otsu selected for engineered Marina Beach and turbid Adyar River Mouth; NDWI + Otsu selected for sandy Mahabalipuram.'
        : completedSelections.length > 0
          ? completedSelections.map((s) => `- ${s.title}: ${s.output?.result?.explanation}`).join('\n')
          : 'No site-adaptive method selection runs completed yet.'
    );

    const uncObj = demoMode && demoData ? demoData.uncertaintyBreakdown : latestUncertainty?.output?.result;
    addSection(
      '8. Uncertainty Analysis',
      uncObj
        ? `U_tide=${uncObj.components_m?.u_tide ?? uncObj.u_tide ?? 'N/A'} m, U_slope=${uncObj.components_m?.u_slope ?? uncObj.u_slope ?? 'N/A'} m, U_reg=${uncObj.components_m?.u_registration ?? uncObj.u_registration ?? 'N/A'} m, U_ext=${uncObj.components_m?.u_extraction ?? uncObj.u_extraction ?? 'N/A'} m, Combined U_total=${uncObj.u_total_independent_m ?? uncObj.u_total_independent ?? 'Incomplete'} m.`
        : 'No uncertainty propagation analysis completed yet. Missing tide/slope inputs are never replaced with zero.'
    );

    const transectRows = demoMode && demoData
      ? demoData.transects
      : (latestChange?.output?.result || []);
    addSection(
      '9. NSM, EPR and LRR',
      transectRows.length > 0
        ? `Computed across ${transectRows.length} cross-shore transects (Positive = Seaward accretion; Negative = Landward erosion). See summary table below.`
        : 'No transect shoreline change-rate calculations completed yet.'
    );

    if (transectRows.length > 0) {
      autoTable(doc, {
        startY: y,
        margin: { left: margin, right: margin },
        head: [['Transect', 'Study Area', 'NSM (m)', 'EPR (m/yr)', 'LRR (m/yr)', 'Unc (m)', 'Classification']],
        body: transectRows.map((t: any) => [
          t.transect_id,
          t.study_area || '-',
          t.nsm_m ?? 'N/A',
          t.epr_m_yr ?? 'N/A',
          t.lrr_m_yr ?? 'N/A',
          t.combined_uncertainty_m ?? 'N/A',
          t.classification || '-',
        ]),
        styles: { fontSize: 8 },
      });
      y = (doc as any).lastAutoTable.finalY + 18;
    }

    addSection(
      '10. Statistical Detectability',
      demoMode && demoData
        ? `DEMO detectability screening at z=1.96 (95%): ${demoData.transects.filter((t) => t.classification === 'Detectable erosion').length} erosion, ${demoData.transects.filter((t) => t.classification === 'Detectable accretion').length} accretion, ${demoData.transects.filter((t) => t.classification === 'Uncertain change').length} uncertain, ${demoData.transects.filter((t) => t.classification === 'Insufficient data').length} insufficient.`
        : latestDetect
          ? `Completed detectability run (${latestDetect.id}) across ${latestDetect.output?.result?.length ?? 0} transects.`
          : 'No statistical detectability tests executed yet.'
    );

    addSection(
      '11. Reliability Maps',
      'Interactive GIS reliability layers categorize every cross-shore transect into Detectable erosion, Detectable accretion, Uncertain change, or Insufficient data, exportable as GeoJSON.'
    );

    addSection(
      '12. Limitations',
      'Instantaneous satellite waterlines represent tidal-stage land-water interfaces rather than permanent morphological dune/berm boundaries unless corrected with synchronized tide gauge and beach slope surveys. Missing auxiliary inputs are flagged explicitly rather than imputed as zero.'
    );

    addSection(
      '13. Conclusion',
      'ShoreShift enforces strict separation between confirmed shoreline change and uncertainty-dominated fluctuations, supporting reproducible M.Tech coastal geomorphology research along the Tamil Nadu coastline.'
    );

    const filename = demoMode ? 'ShoreShift_Research_Report_DEMO.pdf' : 'ShoreShift_Research_Report.pdf';
    doc.save(filename);
    onNotify({ type: 'success', title: 'PDF Report Exported', message: `Generated ${filename} with all 13 research sections.` });
  };

  const exportCsvStats = () => {
    const rows = demoMode && demoData ? demoData.transects : latestDetect?.output?.result || latestChange?.output?.result || [];
    const header = 'transect_id,study_area,nsm_m,epr_m_yr,lrr_m_yr,combined_uncertainty_m,classification\n';
    const body = rows
      .map((t: any) =>
        [t.transect_id, `"${t.study_area || ''}"`, t.nsm_m ?? '', t.epr_m_yr ?? '', t.lrr_m_yr ?? '', t.combined_uncertainty_m ?? '', `"${t.classification || ''}"`].join(',')
      )
      .join('\n');
    triggerDownload(demoMode ? 'shoreshift_stats_DEMO.csv' : 'shoreshift_stats.csv', header + body, 'text/csv');
  };

  const exportGeoJsonShorelines = () => {
    const features = completedExtractions.flatMap((a) => a.output?.result?.shoreline_geojson_object?.features || []);
    triggerDownload(
      'shoreshift_extracted_shorelines.geojson',
      JSON.stringify({ type: 'FeatureCollection', features }, null, 2),
      'application/geo+json'
    );
  };

  const exportUncertaintySummary = () => {
    const payload = demoMode && demoData ? demoData.uncertaintyBreakdown : latestUncertainty?.output?.result || { status: 'no_completed_runs' };
    triggerDownload(
      demoMode ? 'shoreshift_uncertainty_DEMO.json' : 'shoreshift_uncertainty.json',
      JSON.stringify(payload, null, 2),
      'application/json'
    );
  };

  const exportMethodReport = () => {
    const payload = demoMode && demoData ? demoData.methodComparison : completedValidations.map((v) => ({ title: v.title, result: v.output?.result }));
    triggerDownload(
      demoMode ? 'shoreshift_method_comparison_DEMO.json' : 'shoreshift_method_comparison.json',
      JSON.stringify(payload, null, 2),
      'application/json'
    );
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded p-5">
        <h1 className="text-lg font-semibold text-slate-900">
          Research Reports &amp; Scientific Exports {demoMode ? '(DEMO)' : ''}
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Generates structured 13-section PDF research reports, CSV transect statistics, GeoJSON shoreline/transect layers, uncertainty summaries, and method comparison reports strictly from completed R calculations (or clearly marked DEMO data when DEMO mode is active).
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <button
          type="button"
          onClick={exportPdfReport}
          className="text-left bg-white border border-slate-200 rounded p-5 hover:border-teal-600 transition-colors"
        >
          <FileDown className="w-5 h-5 text-teal-700" />
          <h2 className="text-sm font-semibold text-slate-900 mt-3">PDF Research Report (13 Sections)</h2>
          <p className="text-xs text-slate-500 mt-1">
            Includes study areas, preprocessing, extraction, validation, selection, uncertainty, NSM/EPR/LRR, detectability, limitations, and conclusions.
          </p>
        </button>

        <button
          type="button"
          onClick={exportCsvStats}
          className="text-left bg-white border border-slate-200 rounded p-5 hover:border-teal-600 transition-colors"
        >
          <FileSpreadsheet className="w-5 h-5 text-sky-700" />
          <h2 className="text-sm font-semibold text-slate-900 mt-3">CSV Statistical Results</h2>
          <p className="text-xs text-slate-500 mt-1">
            Exports transect NSM, EPR, LRR, combined uncertainty, and statistical detectability classes.
          </p>
        </button>

        <button
          type="button"
          onClick={exportGeoJsonShorelines}
          className="text-left bg-white border border-slate-200 rounded p-5 hover:border-teal-600 transition-colors"
        >
          <FileJson className="w-5 h-5 text-teal-700" />
          <h2 className="text-sm font-semibold text-slate-900 mt-3">GeoJSON Shoreline Boundaries</h2>
          <p className="text-xs text-slate-500 mt-1">
            Downloads extracted vector shoreline boundaries in WGS84 GeoJSON ({completedExtractions.length} runs).
          </p>
        </button>

        <button
          type="button"
          onClick={exportUncertaintySummary}
          className="text-left bg-white border border-slate-200 rounded p-5 hover:border-teal-600 transition-colors"
        >
          <FileJson className="w-5 h-5 text-sky-700" />
          <h2 className="text-sm font-semibold text-slate-900 mt-3">Uncertainty Summary JSON</h2>
          <p className="text-xs text-slate-500 mt-1">
            Exports U_tide, U_slope, U_reg, U_ext, RSS U_total, and Monte Carlo confidence intervals.
          </p>
        </button>

        <button
          type="button"
          onClick={exportMethodReport}
          className="text-left bg-white border border-slate-200 rounded p-5 hover:border-teal-600 transition-colors"
        >
          <FileJson className="w-5 h-5 text-slate-700" />
          <h2 className="text-sm font-semibold text-slate-900 mt-3">Method Comparison Report</h2>
          <p className="text-xs text-slate-500 mt-1">
            Exports RMSE, MAE, Precision, Recall, F1, and IoU comparison metrics across coastal regimes.
          </p>
        </button>
      </div>
    </div>
  );
}
