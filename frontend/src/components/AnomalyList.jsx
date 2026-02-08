import { useMemo } from 'react';
import SeverityBadge from './SeverityBadge';
import FilterBar from './FilterBar';

function typeLabel(type) {
  const map = {
    metal_loss: 'Metal Loss',
    cluster: 'Cluster',
    manufacturing: 'Mfg. Anomaly',
    dent: 'Dent',
  };
  return map[type] || type;
}

export default function AnomalyList({
  anomalies = [],
  sortBy,
  onSortChange,
  filterType,
  onFilterChange,
  searchTerm,
  onSearchChange,
  onSelectAnomaly,
  selectedAnomalyId,
  onHoverAnomaly,
}) {
  const filtered = useMemo(() => {
    let list = [...anomalies];

    if (filterType !== 'all') {
      list = list.filter(a => a.type === filterType);
    }

    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      list = list.filter(a =>
        String(a.location.joint_number).includes(term) ||
        String(a.distance_ft).includes(term) ||
        a.id.toLowerCase().includes(term)
      );
    }

    list.sort((a, b) => {
      switch (sortBy) {
        case 'severity': return b.severity_score - a.severity_score;
        case 'distance': return a.distance_ft - b.distance_ft;
        case 'depth': return b.metrics.depth_percent - a.metrics.depth_percent;
        case 'type': return a.type.localeCompare(b.type);
        default: return 0;
      }
    });

    return list;
  }, [anomalies, sortBy, filterType, searchTerm]);

  return (
    <div className="flex flex-col h-full">
      <FilterBar
        sortBy={sortBy}
        onSortChange={onSortChange}
        filterType={filterType}
        onFilterChange={onFilterChange}
        searchTerm={searchTerm}
        onSearchChange={onSearchChange}
      />

      {/* Header */}
      <div className="grid grid-cols-[55px_1fr_110px_80px_80px] gap-5 px-7 py-3.5 text-xs text-white/25 uppercase tracking-widest border-b border-white/5">
        <span>Sev</span>
        <span>Type</span>
        <span>Distance</span>
        <span>Depth</span>
        <span>Clock</span>
      </div>

      {/* Rows */}
      <div className="flex-1 overflow-y-auto">
        {filtered.length === 0 ? (
          <div className="text-center text-white/20 py-14 text-base">No anomalies found</div>
        ) : (
          filtered.map(anomaly => {
            const isSelected = anomaly.id === selectedAnomalyId;
            const neonClass = anomaly.severity_score >= 4
              ? 'hover:bg-[#ff3b5c]/5 hover:border-l-[#ff3b5c]'
              : 'hover:bg-[#3b82ff]/5 hover:border-l-[#3b82ff]';

            return (
              <div
                key={anomaly.id}
                onClick={() => onSelectAnomaly(anomaly)}
                onMouseEnter={() => onHoverAnomaly?.(anomaly.id)}
                onMouseLeave={() => onHoverAnomaly?.(null)}
                className={`grid grid-cols-[55px_1fr_110px_80px_80px] gap-5 px-7 py-4 items-center cursor-pointer transition-all duration-150 border-l-2
                  ${isSelected
                    ? 'bg-white/5 border-l-white/40'
                    : `border-l-transparent ${neonClass}`
                  }`}
              >
                <SeverityBadge score={anomaly.severity_score} level={anomaly.severity_level} />
                <span className="text-[15px] text-white/60 truncate">{typeLabel(anomaly.type)}</span>
                <span className="text-[15px] text-white/40 font-mono">
                  {anomaly.distance_ft.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                </span>
                <span className="text-[15px] text-white/40">{anomaly.metrics.depth_percent}%</span>
                <span className="text-[15px] text-white/40">{anomaly.metrics.clock_position || '—'}</span>
              </div>
            );
          })
        )}
      </div>

      {/* Footer */}
      <div className="px-7 py-3.5 border-t border-white/5 text-sm text-white/20">
        {filtered.length} of {anomalies.length} anomalies
      </div>
    </div>
  );
}
