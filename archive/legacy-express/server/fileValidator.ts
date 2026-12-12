import fs from 'fs';
import path from 'path';

export interface FileValidationResult {
  valid: boolean;
  format: string;
  error?: string;
  warnings?: string[];
  details?: Record<string, any>;
}

function readHeaderBytes(filePath: string, length: number): Buffer {
  const fd = fs.openSync(filePath, 'r');
  try {
    const buf = Buffer.alloc(length);
    const bytesRead = fs.readSync(fd, buf, 0, length, 0);
    return buf.subarray(0, bytesRead);
  } finally {
    fs.closeSync(fd);
  }
}

function validateGeoTiff(filePath: string): FileValidationResult {
  const header = readHeaderBytes(filePath, 4);
  if (header.length < 4) {
    return { valid: false, format: 'TIFF', error: 'File is too small to be a valid GeoTIFF.' };
  }
  const b0 = header[0], b1 = header[1], b2 = header[2], b3 = header[3];
  const isLittleTiff = b0 === 0x49 && b1 === 0x49 && b2 === 0x2a && b3 === 0x00; // II*\0
  const isBigTiffLE = b0 === 0x49 && b1 === 0x49 && b2 === 0x2b && b3 === 0x00;  // II+\0
  const isBigEndianTiff = b0 === 0x4d && b1 === 0x4d && b2 === 0x00 && b3 === 0x2a; // MM\0*
  const isBigTiffBE = b0 === 0x4d && b1 === 0x4d && b2 === 0x00 && b3 === 0x2b; // MM\0+

  if (!isLittleTiff && !isBigTiffLE && !isBigEndianTiff && !isBigTiffBE) {
    return {
      valid: false,
      format: 'TIFF',
      error: 'Invalid GeoTIFF header signature. File is not a valid TIFF/BigTIFF raster.',
    };
  }
  return {
    valid: true,
    format: isBigTiffLE || isBigTiffBE ? 'BigTIFF' : 'GeoTIFF',
    details: { byteOrder: b0 === 0x49 ? 'little-endian' : 'big-endian' },
  };
}

function validateGeoJson(filePath: string): FileValidationResult {
  let raw: string;
  try {
    raw = fs.readFileSync(filePath, 'utf-8');
  } catch {
    return { valid: false, format: 'GeoJSON', error: 'Unable to read GeoJSON file as UTF-8 text.' };
  }
  let parsed: any;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return { valid: false, format: 'GeoJSON', error: 'File contains invalid JSON syntax.' };
  }
  const validTypes = new Set([
    'FeatureCollection',
    'Feature',
    'Point',
    'MultiPoint',
    'LineString',
    'MultiLineString',
    'Polygon',
    'MultiPolygon',
    'GeometryCollection',
  ]);
  if (!parsed || typeof parsed !== 'object' || !validTypes.has(parsed.type)) {
    return {
      valid: false,
      format: 'GeoJSON',
      error: 'Missing or unsupported GeoJSON "type" property (expected FeatureCollection, Feature, or Geometry).',
    };
  }
  if (parsed.type === 'FeatureCollection' && (!Array.isArray(parsed.features) || parsed.features.length === 0)) {
    return {
      valid: false,
      format: 'GeoJSON',
      error: 'GeoJSON FeatureCollection contains zero features.',
    };
  }
  if (parsed.type === 'Feature' && !parsed.geometry) {
    return { valid: false, format: 'GeoJSON', error: 'GeoJSON Feature is missing geometry.' };
  }
  return {
    valid: true,
    format: 'GeoJSON',
    details: {
      geoJsonType: parsed.type,
      featureCount: parsed.type === 'FeatureCollection' ? parsed.features.length : 1,
    },
  };
}

function validateShapefileZip(filePath: string): FileValidationResult {
  const buf = fs.readFileSync(filePath);
  if (buf.length < 22 || buf[0] !== 0x50 || buf[1] !== 0x4b) {
    return {
      valid: false,
      format: 'ZIP',
      error: 'Invalid ZIP archive signature. File is not a valid ZIP archive.',
    };
  }

  // Parse ZIP Central Directory filenames cleanly without spawning external unzip tools
  const filenames: string[] = [];
  let offset = 0;
  while (offset + 46 <= buf.length) {
    const sig = buf.readUInt32LE(offset);
    if (sig === 0x02014b50) {
      const nameLen = buf.readUInt16LE(offset + 28);
      const extraLen = buf.readUInt16LE(offset + 30);
      const commentLen = buf.readUInt16LE(offset + 32);
      const nameStart = offset + 46;
      const nameEnd = nameStart + nameLen;
      if (nameEnd <= buf.length) {
        filenames.push(buf.toString('utf-8', nameStart, nameEnd).toLowerCase());
      }
      offset = nameEnd + extraLen + commentLen;
    } else {
      offset += 1;
    }
  }

  const hasShp = filenames.some((n) => n.endsWith('.shp'));
  const hasShx = filenames.some((n) => n.endsWith('.shx'));
  const hasDbf = filenames.some((n) => n.endsWith('.dbf'));
  const hasPrj = filenames.some((n) => n.endsWith('.prj'));

  if (!hasShp || !hasShx || !hasDbf) {
    const missing = [
      !hasShp ? '.shp' : null,
      !hasShx ? '.shx' : null,
      !hasDbf ? '.dbf' : null,
    ].filter(Boolean);
    return {
      valid: false,
      format: 'Shapefile ZIP',
      error: `Shapefile ZIP is missing required component(s): ${missing.join(', ')}.`,
    };
  }

  const warnings: string[] = [];
  if (!hasPrj) {
    warnings.push('No .prj CRS projection file found inside shapefile ZIP; verify CRS manually.');
  }

  return {
    valid: true,
    format: 'Shapefile ZIP',
    warnings,
    details: { entries: filenames.length, hasPrj },
  };
}

function validateCsv(filePath: string): FileValidationResult {
  const sample = readHeaderBytes(filePath, 4096);
  if (sample.length === 0) {
    return { valid: false, format: 'CSV', error: 'Uploaded CSV file is empty.' };
  }
  if (sample.includes(0x00)) {
    return { valid: false, format: 'CSV', error: 'CSV file appears to be binary rather than plain text.' };
  }
  const text = fs.readFileSync(filePath, 'utf-8');
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length < 2) {
    return { valid: false, format: 'CSV', error: 'CSV must contain a header row and at least one data row.' };
  }
  if (!lines[0].includes(',')) {
    return { valid: false, format: 'CSV', error: 'CSV header row is missing comma delimiters.' };
  }
  return {
    valid: true,
    format: 'CSV',
    details: { rowCount: lines.length - 1 },
  };
}

export function validateUploadedFileContent(filePath: string, originalName: string): FileValidationResult {
  const ext = path.extname(originalName).toLowerCase();
  if (ext === '.tif' || ext === '.tiff') return validateGeoTiff(filePath);
  if (ext === '.geojson' || ext === '.json') return validateGeoJson(filePath);
  if (ext === '.zip') return validateShapefileZip(filePath);
  if (ext === '.csv') return validateCsv(filePath);
  return { valid: false, format: ext, error: `Unsupported extension '${ext}'.` };
}
