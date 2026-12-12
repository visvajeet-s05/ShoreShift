import Database from 'better-sqlite3';
import fs from 'fs';
import path from 'path';

const DATA_DIR = path.resolve(process.env.DATA_DIR || './data');
const UPLOADS_DIR = path.resolve(DATA_DIR, 'uploads');
const DB_PATH = path.resolve(DATA_DIR, 'shoreshift.sqlite');

if (!fs.existsSync(DATA_DIR)) fs.mkdirSync(DATA_DIR, { recursive: true });
if (!fs.existsSync(UPLOADS_DIR)) fs.mkdirSync(UPLOADS_DIR, { recursive: true });

export { DATA_DIR, UPLOADS_DIR };

export const db = new Database(DB_PATH);
db.pragma('journal_mode = WAL');
db.pragma('foreign_keys = ON');

db.exec(`
  CREATE TABLE IF NOT EXISTS study_areas (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    environment_type TEXT NOT NULL,
    boundary_geojson TEXT,
    beach_slope_deg REAL,
    slope_uncertainty_deg REAL,
    suitability_confirmed INTEGER NOT NULL DEFAULT 0,
    researcher_notes TEXT,
    created_at TEXT NOT NULL
  );

  CREATE TABLE IF NOT EXISTS satellite_images (
    id TEXT PRIMARY KEY,
    study_area_id TEXT NOT NULL,
    image_name TEXT NOT NULL,
    satellite_source TEXT NOT NULL,
    acquisition_date TEXT NOT NULL,
    season TEXT,
    file_path TEXT NOT NULL,
    file_format TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    green_band INTEGER NOT NULL,
    nir_band INTEGER NOT NULL,
    swir1_band INTEGER NOT NULL,
    qa_band INTEGER,
    crs TEXT,
    pixel_resolution_m REAL,
    swir_resolution_m REAL,
    cloud_percentage REAL,
    tide_level_m REAL,
    quality_notes TEXT,
    preprocessing_status TEXT NOT NULL DEFAULT 'uploaded',
    coregistration_confirmed INTEGER NOT NULL DEFAULT 0,
    preprocessing_result_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (study_area_id) REFERENCES study_areas(id) ON DELETE CASCADE
  );

  CREATE TABLE IF NOT EXISTS reference_shorelines (
    id TEXT PRIMARY KEY,
    study_area_id TEXT NOT NULL,
    name TEXT NOT NULL,
    reference_date TEXT NOT NULL,
    positional_uncertainty_m REAL,
    split_role TEXT NOT NULL DEFAULT 'validation',
    file_path TEXT NOT NULL,
    geojson_text TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (study_area_id) REFERENCES study_areas(id) ON DELETE CASCADE
  );

  CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    r_analysis_id TEXT,
    module TEXT NOT NULL,
    study_area_id TEXT,
    image_id TEXT,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    input_json TEXT NOT NULL,
    output_json TEXT,
    provenance_json TEXT,
    created_at TEXT NOT NULL
  );

  CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
  );
`);

// Seed ONLY the 3 initial suggested Tamil Nadu study locations (unconfirmed suitability)
const countStmt = db.prepare('SELECT COUNT(*) as cnt FROM study_areas');
const { cnt } = countStmt.get() as { cnt: number };

if (cnt === 0) {
  const now = new Date().toISOString();
  const insertArea = db.prepare(`
    INSERT INTO study_areas (
      id, name, latitude, longitude, environment_type, boundary_geojson,
      beach_slope_deg, slope_uncertainty_deg, suitability_confirmed, researcher_notes, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
  `);

  const marinaBoundary = JSON.stringify({
    type: 'Feature',
    properties: { name: 'Marina Beach, Chennai AOI' },
    geometry: {
      type: 'Polygon',
      coordinates: [[[80.278, 13.038], [80.289, 13.038], [80.289, 13.065], [80.278, 13.065], [80.278, 13.038]]]
    }
  });

  const mahabalipuramBoundary = JSON.stringify({
    type: 'Feature',
    properties: { name: 'Mahabalipuram AOI' },
    geometry: {
      type: 'Polygon',
      coordinates: [[[80.189, 12.606], [80.203, 12.606], [80.203, 12.634], [80.189, 12.634], [80.189, 12.606]]]
    }
  });

  const adyarBoundary = JSON.stringify({
    type: 'Feature',
    properties: { name: 'Adyar River Mouth, Chennai AOI' },
    geometry: {
      type: 'Polygon',
      coordinates: [[[80.271, 13.005], [80.284, 13.005], [80.284, 13.025], [80.271, 13.025], [80.271, 13.005]]]
    }
  });

  insertArea.run(
    'sa-marina-chennai',
    'Marina Beach, Chennai',
    13.0500,
    80.2824,
    'Urban or engineered coastline',
    marinaBoundary,
    null,
    null,
    'Suggested Tamil Nadu urban sandy littoral site north of Adyar mouth; awaiting researcher boundary and field slope confirmation.',
    now
  );

  insertArea.run(
    'sa-mahabalipuram',
    'Mahabalipuram',
    12.6208,
    80.1945,
    'Sandy coastline',
    mahabalipuramBoundary,
    null,
    null,
    'Suggested Tamil Nadu open sandy coastline with Shore Temple rock headland influence; awaiting researcher confirmation.',
    now
  );

  insertArea.run(
    'sa-adyar-mouth',
    'Adyar River Mouth, Chennai',
    13.0145,
    80.2768,
    'River-mouth coastline',
    adyarBoundary,
    null,
    null,
    'Suggested Tamil Nadu estuarine river-mouth spit and tidal inlet; awaiting researcher confirmation.',
    now
  );
}

// Seed default scientific configuration if absent
const defaultSettings: Record<string, string> = {
  cloud_threshold_pct: '20',
  z_critical: '1.96',
  selection_split_ratio: '0.5',
  monsoon_definition: 'Tamil Nadu: Post-monsoon (Jan-Feb), Pre-monsoon (Mar-May), Monsoon SW+NE (Jun-Dec)'
};

const upsertSetting = db.prepare(`
  INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)
`);
const nowIso = new Date().toISOString();
for (const [k, v] of Object.entries(defaultSettings)) {
  upsertSetting.run(k, v, nowIso);
}
