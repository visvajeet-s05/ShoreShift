import 'dotenv/config';
import express from 'express';
import multer from 'multer';
import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import { createServer as createViteServer } from 'vite';
import { db, UPLOADS_DIR } from './server/db.ts';
import { validateUploadedFileContent } from './server/fileValidator.ts';
import { checkRHealth, forwardToR } from './server/rProxy.ts';
import { DEMO_DATASET } from './server/demoData.ts';

const PORT = 3000;
const ALLOWED_UPLOAD_EXTS = new Set(['.tif', '.tiff', '.geojson', '.json', '.zip', '.csv']);
const VALID_ENV_TYPES = new Set([
  'Sandy coastline',
  'Urban or engineered coastline',
  'River-mouth coastline',
]);
const VALID_SATELLITES = new Set(['Landsat 8', 'Landsat 9', 'Sentinel-2']);

function sanitizeFilename(name: string): string {
  return path.basename(name).replace(/[^a-zA-Z0-9._-]/g, '_');
}

function confineToUploads(filePath: string): string {
  const resolved = path.resolve(filePath);
  if (!resolved.startsWith(UPLOADS_DIR + path.sep)) {
    throw new Error('Path traversal rejected: file must reside within uploads directory.');
  }
  return resolved;
}

function cleanupUploadedFiles(files: Express.Multer.File[]) {
  for (const f of files) {
    try {
      const confined = confineToUploads(f.path);
      if (fs.existsSync(confined)) fs.unlinkSync(confined);
    } catch {
      // Ignore cleanup errors
    }
  }
}

function assertGeoTiffForRasterRoute(img: any): string | null {
  const ext = path.extname(img.file_path || img.image_name || '').toLowerCase();
  if (ext !== '.tif' && ext !== '.tiff') {
    return `Selected file '${img.image_name}' (${ext || img.file_format}) is not a GeoTIFF raster (.tif/.tiff). Upload a GeoTIFF image to run raster processing in R.`;
  }
  try {
    const confined = confineToUploads(img.file_path);
    if (!fs.existsSync(confined)) {
      return `Raster file for '${img.image_name}' is missing from server storage.`;
    }
  } catch (e: any) {
    return e?.message || 'Invalid raster path.';
  }
  return null;
}

function assignSeason(dateStr: string): string {
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return 'Unknown';
  const m = d.getUTCMonth() + 1;
  if (m >= 3 && m <= 5) return 'Pre-monsoon';
  if (m >= 6 && m <= 12) return 'Monsoon';
  return 'Post-monsoon';
}

const storage = multer.diskStorage({
  destination: (_req, _file, cb) => {
    cb(null, UPLOADS_DIR);
  },
  filename: (_req, file, cb) => {
    const ext = path.extname(file.originalname).toLowerCase();
    const base = sanitizeFilename(path.basename(file.originalname, ext));
    const unique = `${Date.now()}_${crypto.randomBytes(4).toString('hex')}_${base}${ext}`;
    cb(null, unique);
  },
});

const upload = multer({
  storage,
  limits: { fileSize: 250 * 1024 * 1024 },
  fileFilter: (_req, file, cb) => {
    const ext = path.extname(file.originalname).toLowerCase();
    if (!ALLOWED_UPLOAD_EXTS.has(ext)) {
      cb(new Error(`Unsupported file extension '${ext}'. Allowed: .tif, .tiff, .geojson, .json, .zip, .csv`));
      return;
    }
    cb(null, true);
  },
});

async function startServer() {
  const app = express();
  const fastapiBase = (process.env.SHORESHIFT_API_URL || 'http://127.0.0.1:8001').replace(/\/+$/, '');

  // Proxy operational v1 API, OGC API Features, and OpenAPI docs to the Python FastAPI service
  app.use(['/api/v1', '/ogc', '/docs', '/openapi.json', '/redoc'], async (req, res) => {
    try {
      const targetUrl = `${fastapiBase}${req.originalUrl}`;
      const headers: Record<string, string> = {};
      for (const [k, v] of Object.entries(req.headers)) {
        if (k.toLowerCase() === 'host' || k.toLowerCase() === 'content-length') continue;
        if (typeof v === 'string') headers[k] = v;
      }
      const chunks: Buffer[] = [];
      if (req.method !== 'GET' && req.method !== 'HEAD') {
        await new Promise<void>((resolve, reject) => {
          req.on('data', (chunk) => chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk)));
          req.on('end', () => resolve());
          req.on('error', reject);
        });
      }
      const upstream = await fetch(targetUrl, {
        method: req.method,
        headers,
        body: chunks.length > 0 ? Buffer.concat(chunks) : undefined,
      });
      res.status(upstream.status);
      upstream.headers.forEach((val, key) => {
        if (key.toLowerCase() !== 'transfer-encoding') {
          res.setHeader(key, val);
        }
      });
      const buf = Buffer.from(await upstream.arrayBuffer());
      res.send(buf);
    } catch (err: any) {
      res.status(503).json({
        detail: `ShoreShift Python FastAPI backend unreachable at ${fastapiBase}: ${err?.message || 'connection refused'}`,
      });
    }
  });

  app.use(express.json({ limit: '25mb' }));

  // Health & R engine connection diagnostics
  app.get('/api/health', async (_req, res) => {
    const rHealth = await checkRHealth();
    res.json({
      ok: true,
      server: 'ShoreShift Node.js API',
      rEngine: rHealth,
    });
  });

  // Strictly isolated Demo dataset endpoint
  app.get('/api/demo-dataset', (_req, res) => {
    res.json(DEMO_DATASET);
  });

  // Overview summary computed strictly from real SQLite records
  app.get('/api/overview', async (_req, res) => {
    const rHealth = await checkRHealth();
    const studyAreasCount = (db.prepare('SELECT COUNT(*) as c FROM study_areas').get() as any).c;
    const confirmedAreasCount = (db.prepare('SELECT COUNT(*) as c FROM study_areas WHERE suitability_confirmed = 1').get() as any).c;
    const images = db.prepare('SELECT * FROM satellite_images ORDER BY acquisition_date ASC').all() as any[];
    const refsCount = (db.prepare('SELECT COUNT(*) as c FROM reference_shorelines').get() as any).c;
    const analyses = db.prepare('SELECT * FROM analyses ORDER BY created_at DESC LIMIT 25').all() as any[];

    const processedImagesCount = images.filter((i) => i.preprocessing_status === 'preprocessed').length;
    const extractedCount = analyses.filter((a) => a.module === 'shoreline-extraction' && a.status === 'completed').length;
    const validatedCount = analyses.filter((a) => a.module === 'reference-validation' && a.status === 'completed').length;

    // Aggregate detectability counts ONLY from completed R detectability runs
    let detectableErosion = 0;
    let detectableAccretion = 0;
    let uncertainChange = 0;
    let insufficientData = 0;
    const latestDetectability = analyses.find((a) => a.module === 'detectability' && a.status === 'completed');
    if (latestDetectability?.output_json) {
      try {
        const parsed = JSON.parse(latestDetectability.output_json);
        const list = Array.isArray(parsed?.result) ? parsed.result : [];
        for (const t of list) {
          if (t.classification === 'Detectable erosion') detectableErosion++;
          else if (t.classification === 'Detectable accretion') detectableAccretion++;
          else if (t.classification === 'Uncertain change') uncertainChange++;
          else if (t.classification === 'Insufficient data') insufficientData++;
        }
      } catch {
        // Ignore malformed JSON
      }
    }

    res.json({
      rEngine: rHealth,
      counts: {
        studyLocations: studyAreasCount,
        confirmedLocations: confirmedAreasCount,
        imagesUploaded: images.length,
        processedImages: processedImagesCount,
        extractedShorelines: extractedCount,
        validatedShorelines: validatedCount,
        referenceShorelines: refsCount,
        detectableErosion,
        detectableAccretion,
        uncertainChange,
        insufficientData,
      },
      timeline: images.map((img) => ({
        id: img.id,
        image_name: img.image_name,
        satellite_source: img.satellite_source,
        acquisition_date: img.acquisition_date,
        season: img.season,
        preprocessing_status: img.preprocessing_status,
        cloud_percentage: img.cloud_percentage,
      })),
      recentAnalyses: analyses.map((a) => ({
        id: a.id,
        r_analysis_id: a.r_analysis_id,
        module: a.module,
        title: a.title,
        status: a.status,
        created_at: a.created_at,
      })),
    });
  });

  // Study Areas CRUD
  app.get('/api/study-areas', (_req, res) => {
    const rows = db.prepare('SELECT * FROM study_areas ORDER BY created_at ASC').all();
    res.json({ studyAreas: rows });
  });

  app.post('/api/study-areas', (req, res) => {
    const { name, latitude, longitude, environment_type, boundary_geojson, beach_slope_deg, slope_uncertainty_deg, researcher_notes } = req.body || {};
    if (!name || typeof name !== 'string' || !Number.isFinite(Number(latitude)) || !Number.isFinite(Number(longitude))) {
      res.status(400).json({ error: 'Valid name, latitude, and longitude are required.' });
      return;
    }
    if (!VALID_ENV_TYPES.has(environment_type)) {
      res.status(400).json({ error: 'Invalid environment_type. Must be Sandy coastline, Urban or engineered coastline, or River-mouth coastline.' });
      return;
    }

    let boundaryStr: string | null = null;
    if (boundary_geojson) {
      try {
        const obj = typeof boundary_geojson === 'string' ? JSON.parse(boundary_geojson) : boundary_geojson;
        boundaryStr = JSON.stringify(obj);
      } catch {
        res.status(400).json({ error: 'boundary_geojson is not valid JSON.' });
        return;
      }
    } else {
      const lat = Number(latitude);
      const lon = Number(longitude);
      boundaryStr = JSON.stringify({
        type: 'Feature',
        properties: { name: `${name.trim()} AOI` },
        geometry: {
          type: 'Polygon',
          coordinates: [[[lon - 0.007, lat - 0.012], [lon + 0.007, lat - 0.012], [lon + 0.007, lat + 0.012], [lon - 0.007, lat + 0.012], [lon - 0.007, lat - 0.012]]],
        },
      });
    }

    const id = `sa-${crypto.randomBytes(5).toString('hex')}`;
    const now = new Date().toISOString();
    db.prepare(`
      INSERT INTO study_areas (
        id, name, latitude, longitude, environment_type, boundary_geojson,
        beach_slope_deg, slope_uncertainty_deg, suitability_confirmed, researcher_notes, created_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
    `).run(
      id,
      name.trim(),
      Number(latitude),
      Number(longitude),
      environment_type,
      boundaryStr,
      beach_slope_deg !== undefined && beach_slope_deg !== null && beach_slope_deg !== '' ? Number(beach_slope_deg) : null,
      slope_uncertainty_deg !== undefined && slope_uncertainty_deg !== null && slope_uncertainty_deg !== '' ? Number(slope_uncertainty_deg) : null,
      researcher_notes || null,
      now
    );

    const created = db.prepare('SELECT * FROM study_areas WHERE id = ?').get(id);
    res.status(201).json({ studyArea: created });
  });

  app.patch('/api/study-areas/:id', (req, res) => {
    const existing = db.prepare('SELECT * FROM study_areas WHERE id = ?').get(req.params.id) as any;
    if (!existing) {
      res.status(404).json({ error: 'Study area not found.' });
      return;
    }
    const {
      suitability_confirmed,
      beach_slope_deg,
      slope_uncertainty_deg,
      environment_type,
      boundary_geojson,
      researcher_notes,
    } = req.body || {};

    let nextBoundary = existing.boundary_geojson;
    if (boundary_geojson !== undefined) {
      try {
        nextBoundary = typeof boundary_geojson === 'string' ? JSON.stringify(JSON.parse(boundary_geojson)) : JSON.stringify(boundary_geojson);
      } catch {
        res.status(400).json({ error: 'Invalid GeoJSON boundary.' });
        return;
      }
    }

    const nextEnv = environment_type && VALID_ENV_TYPES.has(environment_type) ? environment_type : existing.environment_type;

    db.prepare(`
      UPDATE study_areas
      SET suitability_confirmed = ?, beach_slope_deg = ?, slope_uncertainty_deg = ?,
          environment_type = ?, boundary_geojson = ?, researcher_notes = ?
      WHERE id = ?
    `).run(
      suitability_confirmed !== undefined ? (suitability_confirmed ? 1 : 0) : existing.suitability_confirmed,
      beach_slope_deg !== undefined ? (beach_slope_deg === '' || beach_slope_deg === null ? null : Number(beach_slope_deg)) : existing.beach_slope_deg,
      slope_uncertainty_deg !== undefined ? (slope_uncertainty_deg === '' || slope_uncertainty_deg === null ? null : Number(slope_uncertainty_deg)) : existing.slope_uncertainty_deg,
      nextEnv,
      nextBoundary,
      researcher_notes !== undefined ? researcher_notes : existing.researcher_notes,
      req.params.id
    );

    const updated = db.prepare('SELECT * FROM study_areas WHERE id = ?').get(req.params.id);
    res.json({ studyArea: updated });
  });

  // Upload AOI GeoJSON/ZIP directly to a study area
  app.post('/api/study-areas/:id/upload-boundary', upload.single('file'), (req, res) => {
    const existing = db.prepare('SELECT * FROM study_areas WHERE id = ?').get(req.params.id) as any;
    if (!existing) {
      if (req.file) cleanupUploadedFiles([req.file]);
      res.status(404).json({ error: 'Study area not found.' });
      return;
    }
    if (!req.file) {
      res.status(400).json({ error: 'Boundary file (.geojson, .json, or shapefile .zip) is required.' });
      return;
    }
    const ext = path.extname(req.file.originalname).toLowerCase();
    if (ext !== '.geojson' && ext !== '.json' && ext !== '.zip') {
      cleanupUploadedFiles([req.file]);
      res.status(400).json({ error: 'AOI boundary must be a .geojson, .json, or shapefile .zip archive.' });
      return;
    }

    const confinedPath = confineToUploads(req.file.path);
    const validation = validateUploadedFileContent(confinedPath, req.file.originalname);
    if (!validation.valid) {
      cleanupUploadedFiles([req.file]);
      res.status(400).json({ error: validation.error || 'Uploaded boundary file failed content validation.' });
      return;
    }

    if (ext === '.geojson' || ext === '.json') {
      try {
        const raw = fs.readFileSync(confinedPath, 'utf-8');
        const parsed = JSON.parse(raw);
        db.prepare('UPDATE study_areas SET boundary_geojson = ? WHERE id = ?').run(JSON.stringify(parsed), req.params.id);
        const updated = db.prepare('SELECT * FROM study_areas WHERE id = ?').get(req.params.id);
        res.json({ studyArea: updated, validation });
      } catch {
        cleanupUploadedFiles([req.file]);
        res.status(400).json({ error: 'Uploaded file is not valid GeoJSON.' });
      }
    } else {
      res.json({
        message: 'Validated shapefile ZIP stored on server for R sf::st_read processing.',
        filePath: confinedPath,
        validation,
      });
    }
  });

  // Satellite Imagery Management
  app.get('/api/images', (_req, res) => {
    const rows = db.prepare(`
      SELECT si.*, sa.name as study_area_name, sa.environment_type
      FROM satellite_images si
      JOIN study_areas sa ON si.study_area_id = sa.id
      ORDER BY si.acquisition_date DESC
    `).all();
    res.json({ images: rows });
  });

  app.post('/api/images/upload', upload.array('files', 12), (req, res) => {
    const files = (req.files as Express.Multer.File[]) || [];
    if (files.length === 0) {
      res.status(400).json({ error: 'At least one satellite file (.tif, .tiff, .geojson, .zip, .csv) must be uploaded.' });
      return;
    }

    const {
      study_area_id,
      satellite_source,
      acquisition_date,
      green_band,
      nir_band,
      swir1_band,
      qa_band,
      crs,
      pixel_resolution_m,
      cloud_percentage,
      tide_level_m,
      quality_notes,
    } = req.body || {};

    if (!study_area_id || !db.prepare('SELECT id FROM study_areas WHERE id = ?').get(study_area_id)) {
      cleanupUploadedFiles(files);
      res.status(400).json({ error: 'Valid study_area_id is required.' });
      return;
    }
    if (!VALID_SATELLITES.has(satellite_source)) {
      cleanupUploadedFiles(files);
      res.status(400).json({ error: 'satellite_source must be Landsat 8, Landsat 9, or Sentinel-2.' });
      return;
    }
    if (!acquisition_date || Number.isNaN(new Date(acquisition_date).getTime())) {
      cleanupUploadedFiles(files);
      res.status(400).json({ error: 'Valid acquisition_date (YYYY-MM-DD) is required.' });
      return;
    }

    const defaults =
      satellite_source === 'Sentinel-2'
        ? { green: 3, nir: 8, swir1: 11, res: 10, swirRes: 20 }
        : { green: 3, nir: 5, swir1: 6, res: 30, swirRes: 30 };

    const gBand = Number(green_band) || defaults.green;
    const nBand = Number(nir_band) || defaults.nir;
    const sBand = Number(swir1_band) || defaults.swir1;

    if (gBand <= 0 || nBand <= 0 || sBand <= 0) {
      cleanupUploadedFiles(files);
      res.status(400).json({ error: 'Band indices must be positive integers.' });
      return;
    }

    const validationResults = files.map((f) => ({
      file: f,
      result: validateUploadedFileContent(confineToUploads(f.path), f.originalname),
    }));
    const failedFile = validationResults.find((v) => !v.result.valid);
    if (failedFile) {
      cleanupUploadedFiles(files);
      res.status(400).json({
        error: `${failedFile.file.originalname}: ${failedFile.result.error || 'File failed structural validation.'}`,
      });
      return;
    }

    const warnings = validationResults.flatMap((v) =>
      (v.result.warnings || []).map((w) => `${v.file.originalname}: ${w}`)
    );

    const insertImg = db.prepare(`
      INSERT INTO satellite_images (
        id, study_area_id, image_name, satellite_source, acquisition_date, season,
        file_path, file_format, file_size_bytes, green_band, nir_band, swir1_band, qa_band,
        crs, pixel_resolution_m, swir_resolution_m, cloud_percentage, tide_level_m, quality_notes,
        preprocessing_status, coregistration_confirmed, created_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'uploaded', 0, ?)
    `);

    const now = new Date().toISOString();
    const createdImages: any[] = [];
    const season = assignSeason(acquisition_date);

    for (const { file: f } of validationResults) {
      const id = `img-${crypto.randomBytes(5).toString('hex')}`;
      const ext = path.extname(f.originalname).toLowerCase();
      insertImg.run(
        id,
        study_area_id,
        f.originalname,
        satellite_source,
        acquisition_date,
        season,
        confineToUploads(f.path),
        ext.replace('.', '').toUpperCase(),
        f.size,
        gBand,
        nBand,
        sBand,
        qa_band ? Number(qa_band) : null,
        crs || null,
        pixel_resolution_m ? Number(pixel_resolution_m) : defaults.res,
        defaults.swirRes,
        cloud_percentage !== undefined && cloud_percentage !== '' ? Number(cloud_percentage) : null,
        tide_level_m !== undefined && tide_level_m !== '' ? Number(tide_level_m) : null,
        quality_notes || null,
        now
      );
      createdImages.push(db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(id));
    }

    res.status(201).json({ images: createdImages, warnings });
  });

  app.delete('/api/images/:id', (req, res) => {
    const img = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(req.params.id) as any;
    if (!img) {
      res.status(404).json({ error: 'Image not found.' });
      return;
    }
    try {
      const confined = confineToUploads(img.file_path);
      if (fs.existsSync(confined)) fs.unlinkSync(confined);
    } catch {
      // Ignore if already removed
    }
    db.prepare('DELETE FROM satellite_images WHERE id = ?').run(req.params.id);
    res.json({ ok: true });
  });

  app.patch('/api/images/:id/confirm-coregistration', (req, res) => {
    const img = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(req.params.id) as any;
    if (!img) {
      res.status(404).json({ error: 'Image not found.' });
      return;
    }
    const confirmed = req.body?.confirmed ? 1 : 0;
    db.prepare('UPDATE satellite_images SET coregistration_confirmed = ? WHERE id = ?').run(confirmed, req.params.id);
    res.json({ image: db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(req.params.id) });
  });

  // Reference Shorelines Upload
  app.get('/api/reference-shorelines', (_req, res) => {
    const rows = db.prepare(`
      SELECT rs.*, sa.name as study_area_name
      FROM reference_shorelines rs
      JOIN study_areas sa ON rs.study_area_id = sa.id
      ORDER BY rs.reference_date DESC
    `).all();
    res.json({ referenceShorelines: rows });
  });

  app.post('/api/reference-shorelines/upload', upload.single('file'), (req, res) => {
    if (!req.file) {
      res.status(400).json({ error: 'Reference shoreline file (.geojson, .json, or shapefile .zip) is required.' });
      return;
    }
    const { study_area_id, name, reference_date, positional_uncertainty_m, split_role } = req.body || {};
    if (!study_area_id || !db.prepare('SELECT id FROM study_areas WHERE id = ?').get(study_area_id)) {
      cleanupUploadedFiles([req.file]);
      res.status(400).json({ error: 'Valid study_area_id is required.' });
      return;
    }
    if (!reference_date) {
      cleanupUploadedFiles([req.file]);
      res.status(400).json({ error: 'reference_date is required.' });
      return;
    }

    const confinedPath = confineToUploads(req.file.path);
    const ext = path.extname(req.file.originalname).toLowerCase();
    if (ext !== '.geojson' && ext !== '.json' && ext !== '.zip') {
      cleanupUploadedFiles([req.file]);
      res.status(400).json({ error: 'Reference shoreline must be a .geojson, .json, or shapefile .zip file.' });
      return;
    }

    const validation = validateUploadedFileContent(confinedPath, req.file.originalname);
    if (!validation.valid) {
      cleanupUploadedFiles([req.file]);
      res.status(400).json({ error: validation.error || 'Reference shoreline failed structural validation.' });
      return;
    }

    let geojsonText: string | null = null;
    if (ext === '.geojson' || ext === '.json') {
      try {
        geojsonText = JSON.stringify(JSON.parse(fs.readFileSync(confinedPath, 'utf-8')));
      } catch {
        cleanupUploadedFiles([req.file]);
        res.status(400).json({ error: 'Invalid GeoJSON syntax in reference shoreline file.' });
        return;
      }
    }

    const id = `ref-${crypto.randomBytes(5).toString('hex')}`;
    const role = split_role === 'selection' ? 'selection' : 'validation';
    db.prepare(`
      INSERT INTO reference_shorelines (
        id, study_area_id, name, reference_date, positional_uncertainty_m, split_role, file_path, geojson_text, created_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(
      id,
      study_area_id,
      name || req.file.originalname,
      reference_date,
      positional_uncertainty_m !== undefined && positional_uncertainty_m !== '' ? Number(positional_uncertainty_m) : null,
      role,
      confinedPath,
      geojsonText,
      new Date().toISOString()
    );

    res.status(201).json({
      referenceShoreline: db.prepare('SELECT * FROM reference_shorelines WHERE id = ?').get(id),
      warnings: validation.warnings || [],
    });
  });

  // Helper to record R analysis executions in SQLite
  function saveAnalysisRecord(params: {
    module: string;
    title: string;
    studyAreaId?: string | null;
    imageId?: string | null;
    input: any;
    rResponse: { status: number; body: any };
  }) {
    const id = `anl-${crypto.randomBytes(6).toString('hex')}`;
    const ok = params.rResponse.status >= 200 && params.rResponse.status < 300 && params.rResponse.body?.ok;
    db.prepare(`
      INSERT INTO analyses (id, r_analysis_id, module, study_area_id, image_id, title, status, input_json, output_json, provenance_json, created_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(
      id,
      params.rResponse.body?.analysis_id || null,
      params.module,
      params.studyAreaId || null,
      params.imageId || null,
      params.title,
      ok ? 'completed' : 'failed',
      JSON.stringify(params.input),
      JSON.stringify(params.rResponse.body),
      JSON.stringify(params.rResponse.body?.provenance || null),
      new Date().toISOString()
    );
    return id;
  }

  // R Processing Proxy Endpoints
  app.post('/api/process/validate-image', async (req, res) => {
    const { image_id, reference_image_id, cloud_threshold_pct } = req.body || {};
    const img = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(image_id) as any;
    if (!img) {
      res.status(404).json({ error: 'Satellite image not found.' });
      return;
    }
    const rasterErr = assertGeoTiffForRasterRoute(img);
    if (rasterErr) {
      res.status(400).json({ error: rasterErr });
      return;
    }

    const studyArea = db.prepare('SELECT * FROM study_areas WHERE id = ?').get(img.study_area_id) as any;
    let aoiPath: string | null = null;
    if (studyArea?.boundary_geojson) {
      aoiPath = path.resolve(UPLOADS_DIR, `${studyArea.id}_aoi.geojson`);
      fs.writeFileSync(aoiPath, studyArea.boundary_geojson, 'utf-8');
    }

    let refPath: string | null = null;
    if (reference_image_id) {
      const refImg = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(reference_image_id) as any;
      if (refImg) {
        const refErr = assertGeoTiffForRasterRoute(refImg);
        if (refErr) {
          res.status(400).json({ error: refErr });
          return;
        }
        refPath = refImg.file_path;
      }
    }

    const rPayload = {
      raster_path: img.file_path,
      satellite_source: img.satellite_source,
      acquisition_date: img.acquisition_date,
      aoi_geojson: aoiPath,
      band_map: { green: img.green_band, nir: img.nir_band, swir1: img.swir1_band },
      qa_band_index: img.qa_band,
      reference_raster_path: refPath,
      cloud_threshold_pct: cloud_threshold_pct ?? 20,
    };

    const rResp = await forwardToR('/process/validate-image', 'POST', rPayload);
    const analysisId = saveAnalysisRecord({
      module: 'preprocessing',
      title: `Raster Validation: ${img.image_name}`,
      studyAreaId: img.study_area_id,
      imageId: img.id,
      input: rPayload,
      rResponse: rResp,
    });

    if (rResp.status >= 200 && rResp.status < 300 && rResp.body?.ok) {
      db.prepare('UPDATE satellite_images SET preprocessing_status = ?, preprocessing_result_json = ?, crs = COALESCE(crs, ?), cloud_percentage = COALESCE(cloud_percentage, ?) WHERE id = ?')
        .run(
          'preprocessed',
          JSON.stringify(rResp.body.result),
          rResp.body?.result?.crs?.name || null,
          rResp.body?.result?.cloud_mask?.cloud_pct ?? null,
          img.id
        );
    }

    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/extract-shoreline', async (req, res) => {
    const { image_id, method, manual_threshold, weights_path } = req.body || {};
    const img = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(image_id) as any;
    if (!img) {
      res.status(404).json({ error: 'Satellite image not found.' });
      return;
    }
    const rasterErr = assertGeoTiffForRasterRoute(img);
    if (rasterErr) {
      res.status(400).json({ error: rasterErr });
      return;
    }

    const rPayload = {
      raster_path: img.file_path,
      satellite_source: img.satellite_source,
      method: method || 'NDWI',
      green_band: img.green_band,
      nir_band: img.nir_band,
      swir1_band: img.swir1_band,
      manual_threshold: manual_threshold !== undefined && manual_threshold !== '' ? Number(manual_threshold) : null,
      weights_path: weights_path || null,
    };

    const rResp = await forwardToR('/process/extract-shoreline', 'POST', rPayload);
    const analysisId = saveAnalysisRecord({
      module: 'shoreline-extraction',
      title: `${rPayload.method} Extraction: ${img.image_name}`,
      studyAreaId: img.study_area_id,
      imageId: img.id,
      input: rPayload,
      rResponse: rResp,
    });

    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/ndwi', async (req, res) => {
    const { image_id } = req.body || {};
    const img = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(image_id) as any;
    if (!img) {
      res.status(404).json({ error: 'Satellite image not found.' });
      return;
    }
    const rasterErr = assertGeoTiffForRasterRoute(img);
    if (rasterErr) {
      res.status(400).json({ error: rasterErr });
      return;
    }
    const rPayload = {
      raster_path: img.file_path,
      satellite_source: img.satellite_source,
      green_band: img.green_band,
      nir_band: img.nir_band,
    };
    const rResp = await forwardToR('/process/ndwi', 'POST', rPayload);
    const analysisId = saveAnalysisRecord({
      module: 'ndwi',
      title: `NDWI Index: ${img.image_name}`,
      studyAreaId: img.study_area_id,
      imageId: img.id,
      input: rPayload,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/mndwi', async (req, res) => {
    const { image_id } = req.body || {};
    const img = db.prepare('SELECT * FROM satellite_images WHERE id = ?').get(image_id) as any;
    if (!img) {
      res.status(404).json({ error: 'Satellite image not found.' });
      return;
    }
    const rasterErr = assertGeoTiffForRasterRoute(img);
    if (rasterErr) {
      res.status(400).json({ error: rasterErr });
      return;
    }
    const rPayload = {
      raster_path: img.file_path,
      satellite_source: img.satellite_source,
      green_band: img.green_band,
      swir1_band: img.swir1_band,
    };
    const rResp = await forwardToR('/process/mndwi', 'POST', rPayload);
    const analysisId = saveAnalysisRecord({
      module: 'mndwi',
      title: `MNDWI Index: ${img.image_name}`,
      studyAreaId: img.study_area_id,
      imageId: img.id,
      input: rPayload,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/otsu', async (req, res) => {
    const { index_raster_path, index_analysis_id, n_bins } = req.body || {};
    let resolvedRasterPath = typeof index_raster_path === 'string' && index_raster_path.trim() ? index_raster_path.trim() : null;
    let studyAreaId: string | null = null;
    let imageId: string | null = null;

    if (index_analysis_id) {
      const idxAnl = db.prepare('SELECT * FROM analyses WHERE id = ?').get(index_analysis_id) as any;
      if (!idxAnl) {
        res.status(404).json({ error: 'Referenced NDWI/MNDWI analysis not found.' });
        return;
      }
      studyAreaId = idxAnl.study_area_id || null;
      imageId = idxAnl.image_id || null;
      const idxOut = JSON.parse(idxAnl.output_json || '{}');
      resolvedRasterPath = idxOut?.result?.ndwi_tif || idxOut?.result?.mndwi_tif || resolvedRasterPath;
    }

    if (!resolvedRasterPath) {
      res.status(400).json({
        error: 'Provide index_raster_path or index_analysis_id from a completed NDWI/MNDWI calculation in R.',
      });
      return;
    }

    const rPayload = {
      index_raster_path: resolvedRasterPath,
      n_bins: n_bins !== undefined && n_bins !== '' ? Number(n_bins) : 256,
    };
    const rResp = await forwardToR('/process/otsu', 'POST', rPayload);
    const analysisId = saveAnalysisRecord({
      module: 'otsu',
      title: `Otsu Thresholding (${path.basename(resolvedRasterPath)})`,
      studyAreaId,
      imageId,
      input: rPayload,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/validate-shoreline', async (req, res) => {
    const { extracted_analysis_id, reference_id, split_role } = req.body || {};
    const extAnalysis = db.prepare('SELECT * FROM analyses WHERE id = ?').get(extracted_analysis_id) as any;
    const ref = db.prepare('SELECT * FROM reference_shorelines WHERE id = ?').get(reference_id) as any;
    if (!extAnalysis || !ref) {
      res.status(404).json({ error: 'Extracted shoreline analysis or reference shoreline not found.' });
      return;
    }
    const extOutput = JSON.parse(extAnalysis.output_json || '{}');
    const extractedGeojsonPath = extOutput?.result?.artifacts?.shoreline_geojson;
    if (!extractedGeojsonPath) {
      res.status(400).json({ error: 'Selected extraction analysis does not contain a shoreline GeoJSON artifact.' });
      return;
    }

    const extInput = JSON.parse(extAnalysis.input_json || '{}');
    const extractedMethod = extOutput?.result?.method || extInput?.method || 'Unknown';
    const extractedAshmanD = extOutput?.result?.otsu_diagnostics?.ashman_d_separability ?? null;

    const rPayload = {
      extracted_geojson_path: extractedGeojsonPath,
      reference_geojson_path: ref.file_path,
      reference_date: ref.reference_date,
      reference_uncertainty_m: ref.positional_uncertainty_m,
      split_role: split_role || ref.split_role || 'validation',
    };

    const rResp = await forwardToR('/process/validate-shoreline', 'POST', rPayload);
    if (rResp.body?.ok && rResp.body?.result) {
      rResp.body.result.extraction_method = extractedMethod;
      rResp.body.result.ashman_d_separability = extractedAshmanD;
    }
    const analysisId = saveAnalysisRecord({
      module: 'reference-validation',
      title: `Validation (${extractedMethod}) vs ${ref.name}`,
      studyAreaId: ref.study_area_id,
      imageId: extAnalysis.image_id,
      input: { ...rPayload, extracted_method: extractedMethod },
      rResponse: rResp,
    });

    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/select-method', async (req, res) => {
    const { study_area_name, environment_type, method_evaluations } = req.body || {};
    if (!study_area_name || !environment_type || !Array.isArray(method_evaluations) || method_evaluations.length === 0) {
      res.status(400).json({ error: 'study_area_name, environment_type, and a non-empty method_evaluations array are required.' });
      return;
    }
    const rResp = await forwardToR('/process/select-method', 'POST', req.body);
    const analysisId = saveAnalysisRecord({
      module: 'site-adaptive-selection',
      title: `Site-Adaptive Selection: ${study_area_name}`,
      studyAreaId: req.body?.study_area_id || null,
      input: req.body,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/uncertainty', async (req, res) => {
    if (!req.body || typeof req.body !== 'object') {
      res.status(400).json({ error: 'Uncertainty input payload is required.' });
      return;
    }
    const rResp = await forwardToR('/process/uncertainty', 'POST', req.body);
    const analysisId = saveAnalysisRecord({
      module: 'uncertainty',
      title: `Uncertainty Budget: ${req.body?.study_area_name || 'Coastal Transect'}`,
      studyAreaId: req.body?.study_area_id || null,
      input: req.body,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/change-rates', async (req, res) => {
    if (!Array.isArray(req.body?.observations) || req.body.observations.length < 2) {
      res.status(400).json({ error: 'observations array with at least 2 dated shoreline positions is required.' });
      return;
    }
    const rResp = await forwardToR('/process/change-rates', 'POST', req.body);
    const analysisId = saveAnalysisRecord({
      module: 'change-rates',
      title: `Shoreline Change Rates (${req.body.observations.length} obs)`,
      studyAreaId: req.body?.study_area_id || null,
      input: req.body,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/detectability', async (req, res) => {
    if (!Array.isArray(req.body?.transects) || req.body.transects.length === 0) {
      res.status(400).json({ error: 'A non-empty transects array is required for statistical detectability.' });
      return;
    }
    const rResp = await forwardToR('/process/detectability', 'POST', req.body);
    const analysisId = saveAnalysisRecord({
      module: 'detectability',
      title: `Statistical Detectability (${req.body.transects.length} transects)`,
      studyAreaId: req.body?.study_area_id || null,
      input: req.body,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  app.post('/api/process/reliability-map', async (req, res) => {
    if (!Array.isArray(req.body?.transects) || req.body.transects.length === 0) {
      res.status(400).json({ error: 'A non-empty transects array is required to generate a reliability map in R.' });
      return;
    }
    const rResp = await forwardToR('/process/reliability-map', 'POST', req.body);
    const analysisId = saveAnalysisRecord({
      module: 'reliability-map',
      title: 'Coastal Reliability Map Synthesis',
      studyAreaId: req.body?.study_area_id || null,
      input: req.body,
      rResponse: rResp,
    });
    res.status(rResp.status).json({ ...rResp.body, local_analysis_id: analysisId });
  });

  // Persistent Analysis History & Results Retrieval
  app.get('/api/analyses', (req, res) => {
    const mod = req.query.module as string | undefined;
    const rows = mod
      ? db.prepare('SELECT * FROM analyses WHERE module = ? ORDER BY created_at DESC').all(mod)
      : db.prepare('SELECT * FROM analyses ORDER BY created_at DESC').all();
    res.json({
      analyses: rows.map((r: any) => ({
        ...r,
        input: JSON.parse(r.input_json || '{}'),
        output: JSON.parse(r.output_json || '{}'),
        provenance: JSON.parse(r.provenance_json || 'null'),
      })),
    });
  });

  app.get('/api/results/:analysisId', async (req, res) => {
    const local = db.prepare('SELECT * FROM analyses WHERE id = ? OR r_analysis_id = ?').get(req.params.analysisId, req.params.analysisId) as any;
    if (local) {
      res.json({
        ok: true,
        record: {
          ...local,
          input: JSON.parse(local.input_json || '{}'),
          output: JSON.parse(local.output_json || '{}'),
          provenance: JSON.parse(local.provenance_json || 'null'),
        },
      });
      return;
    }
    const rResp = await forwardToR(`/results/${encodeURIComponent(req.params.analysisId)}`, 'GET');
    res.status(rResp.status).json(rResp.body);
  });

  app.get('/api/results/:analysisId/download', async (req, res) => {
    const fmt = (req.query.format as string) || 'json';
    const local = db.prepare('SELECT * FROM analyses WHERE id = ? OR r_analysis_id = ?').get(req.params.analysisId, req.params.analysisId) as any;
    if (local) {
      const output = JSON.parse(local.output_json || '{}');
      if (fmt === 'geojson' && output?.result?.shoreline_geojson_object) {
        res.setHeader('Content-Type', 'application/geo+json');
        res.setHeader('Content-Disposition', `attachment; filename="${local.id}.geojson"`);
        res.send(JSON.stringify(output.result.shoreline_geojson_object, null, 2));
        return;
      }
      res.setHeader('Content-Type', 'application/json');
      res.setHeader('Content-Disposition', `attachment; filename="${local.id}.json"`);
      res.send(JSON.stringify({ id: local.id, module: local.module, title: local.title, output, created_at: local.created_at }, null, 2));
      return;
    }
    const rResp = await forwardToR(`/results/${encodeURIComponent(req.params.analysisId)}/download?format=${encodeURIComponent(fmt)}`, 'GET');
    res.status(rResp.status).json(rResp.body);
  });

  // Settings
  app.get('/api/settings', async (_req, res) => {
    const rows = db.prepare('SELECT key, value, updated_at FROM settings').all() as any[];
    const settings: Record<string, string> = {};
    for (const row of rows) settings[row.key] = row.value;
    const rHealth = await checkRHealth();
    res.json({ settings, rEngine: rHealth });
  });

  app.put('/api/settings', (req, res) => {
    const updates = req.body?.settings;
    if (!updates || typeof updates !== 'object') {
      res.status(400).json({ error: 'settings object is required.' });
      return;
    }
    const stmt = db.prepare(`
      INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
      ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
    `);
    const now = new Date().toISOString();
    for (const [k, v] of Object.entries(updates)) {
      if (typeof k === 'string' && v !== undefined) {
        stmt.run(k, String(v), now);
      }
    }
    res.json({ ok: true });
  });

  // Multer & API error handler
  app.use((err: any, _req: any, res: any, _next: any) => {
    if (err instanceof multer.MulterError || err?.message) {
      res.status(400).json({ ok: false, error: err.message || 'Upload error' });
      return;
    }
    res.status(500).json({ ok: false, error: 'Internal server error' });
  });

  // Vite middleware in dev, static dist in production
  if (process.env.NODE_ENV !== 'production') {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve('dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`[ShoreShift Server] Running at http://0.0.0.0:${PORT}`);
  });
}

startServer();
