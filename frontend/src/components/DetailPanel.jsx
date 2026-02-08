import { useEffect } from 'react';
import { motion } from 'framer-motion';
import CrossSectionView from './CrossSectionView';
import SeverityBadge from './SeverityBadge';

function typeLabel(type) {
  const map = {
    metal_loss: 'Metal Loss',
    cluster: 'Cluster',
    manufacturing: 'Manufacturing Anomaly',
    dent: 'Dent',
  };
  return map[type] || type;
}

function MetricRow({ label, value, unit }) {
  return (
    <div className="flex justify-between items-center py-3 border-b border-white/[0.03] last:border-0">
      <span className="text-white/35 text-[15px]">{label}</span>
      <span className="text-white/75 text-[15px] font-mono">
        {value}{unit && <span className="text-white/30 ml-1">{unit}</span>}
      </span>
    </div>
  );
}

export default function DetailPanel({ anomaly, onClose }) {
  useEffect(() => {
    const handler = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  if (!anomaly) return null;

  const { metrics, location } = anomaly;
  const neonColor = anomaly.severity_score >= 4 ? '#ff3b5c' : '#3b82ff';

  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 20 }}
      transition={{ duration: 0.2 }}
      className="h-full flex flex-col overflow-y-auto"
    >
      {/* Header */}
      <div className="flex items-center justify-between px-7 py-5 border-b border-white/5">
        <div className="flex items-center gap-4">
          <div
            className="w-3 h-3 rounded-full"
            style={{ backgroundColor: neonColor, boxShadow: `0 0 10px ${neonColor}` }}
          />
          <h3 className="text-lg font-medium text-white">{typeLabel(anomaly.type)}</h3>
          <SeverityBadge score={anomaly.severity_score} level={anomaly.severity_level} />
        </div>
        <button
          onClick={onClose}
          className="p-2 hover:bg-white/5 rounded-lg transition-colors text-white/30 hover:text-white/60 cursor-pointer"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 px-7 py-6 space-y-7">
        {/* Cross section — larger */}
        <div className="flex justify-center py-3">
          <CrossSectionView
            clockPosition={metrics.clock_position}
            severity={anomaly.severity_score}
          />
        </div>

        {/* ID */}
        <p className="text-sm text-white/15 font-mono text-center">{anomaly.id}</p>

        {/* Dimensions */}
        <div>
          <h4 className="text-sm uppercase tracking-widest text-white/25 mb-4">Dimensions</h4>
          <MetricRow label="Depth" value={metrics.depth_percent} unit="%" />
          <MetricRow label="Length" value={metrics.length_inches} unit="in" />
          <MetricRow label="Width" value={metrics.width_inches} unit="in" />
          <MetricRow label="Wall" value={metrics.wall_thickness_inches} unit="in" />
        </div>

        {/* Location */}
        <div>
          <h4 className="text-sm uppercase tracking-widest text-white/25 mb-4">Location</h4>
          <MetricRow label="Distance" value={anomaly.distance_ft.toLocaleString(undefined, { maximumFractionDigits: 1 })} unit="ft" />
          <MetricRow label="Joint" value={location.joint_number} />
          <MetricRow label="Elevation" value={location.elevation_ft != null ? location.elevation_ft.toLocaleString(undefined, { maximumFractionDigits: 1 }) : 'N/A'} unit={location.elevation_ft != null ? 'ft' : ''} />
          <MetricRow label="Clock" value={metrics.clock_position || 'N/A'} />
        </div>

        {/* Status */}
        <div>
          <h4 className="text-sm uppercase tracking-widest text-white/25 mb-4">Status</h4>
          <div className="flex items-center gap-4">
            <span className="px-4 py-1.5 rounded-lg text-[15px] font-medium text-white/45 bg-white/[0.03] border border-white/5">
              {anomaly.status === 'baseline' ? 'Baseline' : anomaly.status}
            </span>
            <span className="text-sm text-white/20">{anomaly.year}</span>
          </div>
        </div>

        {/* Event */}
        <div>
          <h4 className="text-sm uppercase tracking-widest text-white/25 mb-4">Raw Event</h4>
          <p className="text-[15px] text-white/45">{anomaly.event_raw}</p>
        </div>
      </div>
    </motion.div>
  );
}
