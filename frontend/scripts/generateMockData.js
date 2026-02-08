import { readFileSync, writeFileSync } from 'fs';

import { fileURLToPath } from 'url';
import { dirname, join } from 'path';
const __dirname = dirname(fileURLToPath(import.meta.url));
const csv = readFileSync(join(__dirname, '../../ILIDataV2master.csv'), 'utf8');
const lines = csv.trim().split('\n');
const headers = lines[0].split(',');

const rows = lines.slice(1).map(line => {
  const values = line.split(',');
  const row = {};
  headers.forEach((h, i) => { row[h.trim()] = values[i]?.trim(); });
  return row;
});

function calcSeverity(depthPct) {
  if (depthPct >= 80) return 5;
  if (depthPct >= 60) return 4;
  if (depthPct >= 40) return 3;
  if (depthPct >= 20) return 2;
  if (depthPct > 0) return 1;
  return 0;
}

function severityLevel(score) {
  if (score >= 8) return 'critical';
  if (score >= 6) return 'high';
  if (score >= 4) return 'medium';
  return 'low';
}

function markerColor(score) {
  if (score >= 8) return '#DC2626';
  if (score >= 6) return '#EF4444';
  if (score >= 4) return '#F97316';
  return '#FB923C';
}

function formatClock(decimal) {
  if (!decimal || decimal === '') return null;
  let h = parseInt(decimal);
  if (h === 13) h = 1;
  if (h < 1 || h > 12) return null;
  return `${h}:00`;
}

function normalizeType(event) {
  const e = event.toLowerCase();
  if (e.includes('metal loss') && e.includes('manufacturing')) return 'manufacturing';
  if (e.includes('metal loss')) return 'metal_loss';
  if (e === 'cluster') return 'cluster';
  if (e === 'dent') return 'dent';
  return e.replace(/\s+/g, '_');
}

const anomalies = [];
const girthWelds = [];
let anoIdx = 0;

for (const row of rows) {
  const isAnomaly = row.is_anomaly === 'TRUE';
  const event = row.event || '';
  const dist = parseFloat(row.log_distance_ft) || 0;
  const jointNum = parseInt(row.joint_number) || 0;
  const depthPct = parseFloat(row.depth_pct) || 0;
  const lengthIn = parseFloat(row.length_in) || 0;
  const widthIn = parseFloat(row.width_in) || 0;
  const wallThickness = parseFloat(row.wall_thickness_in) || 0;
  const elevation = parseFloat(row.elevation_ft) || 0;
  const clockDecimal = row.clock_position_decimal;
  const jointLength = parseFloat(row.joint_length_ft) || 0;
  const distToWeld = parseFloat(row.dist_to_upstream_weld_ft) || 0;

  if (event === 'Girth Weld') {
    girthWelds.push({
      joint_number: jointNum,
      distance_ft: dist,
      joint_length_ft: jointLength
    });
  }

  if (isAnomaly) {
    anoIdx++;
    const severity = calcSeverity(depthPct);
    const id = `2007_ANO_${String(anoIdx).padStart(3, '0')}`;

    anomalies.push({
      id,
      year: 2007,
      distance_ft: dist,
      type: normalizeType(event),
      event_raw: event,
      pipe_color: '#60A5FA',
      severity_score: severity,
      severity_level: severityLevel(severity),
      marker_color: markerColor(severity),
      status: 'baseline',
      matched_to: [],
      metrics: {
        depth_percent: depthPct,
        length_inches: lengthIn,
        width_inches: widthIn,
        wall_thickness_inches: wallThickness,
        clock_position: formatClock(clockDecimal),
        clock_decimal: clockDecimal ? parseInt(clockDecimal) : null
      },
      location: {
        joint_number: jointNum,
        joint_length_ft: jointLength,
        distance_to_upstream_weld_ft: distToWeld,
        elevation_ft: elevation
      }
    });
  }
}

const maxDist = Math.max(...rows.map(r => parseFloat(r.log_distance_ft) || 0));

const mockData = {
  project: {
    id: 'proj_traceline_001',
    pipeline_length_ft: Math.ceil(maxDist)
  },
  reference: {
    id: 'ref_001',
    filename: 'ILIDataV2master.csv',
    year: 2007,
    run_date: '2007-06-19',
    pipe_color: '#60A5FA',
    pipe_style: 'solid',
    anomaly_count: anomalies.length,
    weld_count: girthWelds.length
  },
  comparisons: [],
  anomalies,
  girth_welds: girthWelds
};

writeFileSync(join(__dirname, '../src/data/mockData.json'), JSON.stringify(mockData, null, 2));
console.log(`Generated mockData.json:`);
console.log(`  Anomalies: ${anomalies.length}`);
console.log(`  Girth Welds: ${girthWelds.length}`);
console.log(`  Pipeline Length: ${mockData.project.pipeline_length_ft} ft`);
console.log(`  Severity distribution:`);
const dist = {};
anomalies.forEach(a => { dist[a.severity_score] = (dist[a.severity_score] || 0) + 1; });
Object.entries(dist).sort((a,b) => b[0]-a[0]).forEach(([s, c]) => console.log(`    Score ${s}: ${c}`));
