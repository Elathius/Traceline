import { useMemo, useRef, useState, useEffect, useCallback } from 'react';

const SECTION_SIZE = 300; // ft per segment

export default function PipeVisualization({
  anomalies = [],
  pipelineLength = 57267,
  currentSection,
  onSectionChange,
  onMarkerClick,
  selectedAnomalyId,
  highlightedAnomalyId,
  referenceYear,
}) {
  const totalSections = Math.ceil(pipelineLength / SECTION_SIZE);
  const containerRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const dragState = useRef({ startX: 0, startSection: 0 });

  // Drag handling
  const handlePointerDown = useCallback((e) => {
    // Don't start drag on marker clicks
    if (e.target.closest('[data-marker]')) return;
    setIsDragging(true);
    dragState.current = { startX: e.clientX, startSection: currentSection };
    e.currentTarget.setPointerCapture(e.pointerId);
  }, [currentSection]);

  const handlePointerMove = useCallback((e) => {
    if (!isDragging) return;
    const dx = dragState.current.startX - e.clientX;
    const containerWidth = containerRef.current?.offsetWidth || 800;
    const sectionDelta = Math.round(dx / (containerWidth / 3));
    const newSection = Math.max(0, Math.min(totalSections - 1, dragState.current.startSection + sectionDelta));
    if (newSection !== currentSection) {
      onSectionChange(newSection);
    }
  }, [isDragging, currentSection, totalSections, onSectionChange]);

  const handlePointerUp = useCallback(() => {
    setIsDragging(false);
  }, []);

  // Keyboard nav
  useEffect(() => {
    const handler = (e) => {
      if (e.key === 'ArrowLeft') onSectionChange(Math.max(0, currentSection - 1));
      if (e.key === 'ArrowRight') onSectionChange(Math.min(totalSections - 1, currentSection + 1));
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [currentSection, totalSections, onSectionChange]);

  // Build visible segment indices: current + neighbors
  const visibleSegments = useMemo(() => {
    return [-1, 0, 1]
      .map(offset => currentSection + offset)
      .filter(i => i >= 0 && i < totalSections);
  }, [currentSection, totalSections]);

  // Section dropdown options
  const sectionOptions = useMemo(() => {
    const opts = [];
    for (let i = 0; i < totalSections; i++) {
      const start = i * SECTION_SIZE;
      const end = Math.min((i + 1) * SECTION_SIZE, pipelineLength);
      const count = anomalies.filter(a => a.distance_ft >= start && a.distance_ft < end).length;
      const hazard = count >= 5 ? '⚠ ' : '';
      opts.push({ value: i, label: `${hazard}${start.toLocaleString()} – ${end.toLocaleString()} ft` });
    }
    return opts;
  }, [totalSections, pipelineLength, anomalies]);

  return (
    <div className="flex flex-col h-full select-none">
      {/* Top bar: section dropdown + info */}
      <div data-pipe-bar className="flex items-center justify-between px-7 py-3.5 border-b border-white/5">
        <div className="flex items-center gap-4">
          <select
            value={currentSection}
            onChange={(e) => onSectionChange(Number(e.target.value))}
            className="bg-transparent border border-white/10 rounded-lg px-3.5 py-1.5 text-sm text-white/60 outline-none hover:border-white/20 focus:border-white/30 cursor-pointer"
          >
            {sectionOptions.map(opt => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
          <span className="text-xs text-white/25">
            Section {currentSection + 1} / {totalSections}
          </span>
        </div>

        {/* Legend */}
        <div className="flex items-center gap-5">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full" style={{ backgroundColor: '#fff', boxShadow: '0 0 4px 1px #ff3b5c, 0 0 8px 2px rgba(255,59,92,0.4)' }} />
            <span className="text-xs text-white/30">Critical</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full" style={{ backgroundColor: '#fff', boxShadow: '0 0 4px 1px #3b82ff, 0 0 8px 2px rgba(59,130,255,0.4)' }} />
            <span className="text-xs text-white/30">Low</span>
          </div>
        </div>

        <span className="text-xs text-white/25 font-mono">
          Drag to navigate
        </span>
      </div>

      {/* Pipe carousel — full width, draggable */}
      <div
        ref={containerRef}
        className="flex-1 relative overflow-hidden"
        style={{ cursor: isDragging ? 'grabbing' : 'grab' }}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        {/* Segments */}
        <div className="absolute inset-0 flex items-center justify-center">
          {visibleSegments.map(segIdx => {
            const offset = segIdx - currentSection; // -1, 0, or 1
            const isCurrent = offset === 0;
            const segStart = segIdx * SECTION_SIZE;
            const segEnd = segStart + SECTION_SIZE;

            const segAnomalies = anomalies.filter(
              a => a.distance_ft >= segStart && a.distance_ft < segEnd
            );

            // Layout: center pipe = 80% width, neighbors peek 10% each from edges
            let style;
            if (isCurrent) {
              style = {
                position: 'absolute',
                left: '10%',
                width: '80%',
                height: '60%',
                opacity: 1,
                transition: 'all 0.4s cubic-bezier(0.16, 1, 0.3, 1)',
                zIndex: 2,
              };
            } else {
              style = {
                position: 'absolute',
                width: '80%',
                height: '50%',
                opacity: 0.3,
                transition: 'all 0.4s cubic-bezier(0.16, 1, 0.3, 1)',
                zIndex: 1,
              };
              if (offset === -1) {
                style.right = '90%';
              } else {
                style.left = '90%';
              }
            }

            return (
              <div
                key={segIdx}
                className="flex items-center"
                style={style}
                onClick={() => { if (!isCurrent) onSectionChange(segIdx); }}
              >
                <div className="relative w-full h-full">
                  {/* Pipe PNG */}
                  <img
                    src="/metalpipe.png"
                    alt=""
                    className="w-full h-full object-fill pointer-events-none"
                    style={{ filter: 'brightness(0.6)' }}
                    draggable={false}
                  />

                  {/* Marker overlay — HTML divs so circles stay circular */}
                  {segAnomalies.map(anomaly => {
                    const leftPct = ((anomaly.distance_ft - segStart) / SECTION_SIZE) * 100;

                    // Map clock position to Y (12=top, 6=bottom, 3/9=middle)
                    const clockHours = anomaly.metrics?.clock_decimal || 12;
                    const clockAngle = (clockHours * 30 - 90) * (Math.PI / 180);
                    const topPct = 50 + Math.sin(clockAngle) * 35;

                    const isSelected = anomaly.id === selectedAnomalyId;
                    const isHighlighted = anomaly.id === highlightedAnomalyId;

                    const glowColor = anomaly.severity_score >= 4 ? '#ff3b5c' : '#3b82ff';
                    const ringColor = anomaly.ringColor || '#10b981';
                    const dotSize = isSelected ? 8 : 5;
                    const ringSize = dotSize * 2.4;

                    return (
                      <div
                        key={anomaly.id}
                        data-marker="true"
                        onClick={(e) => { e.stopPropagation(); onMarkerClick(anomaly); }}
                        className="absolute cursor-pointer"
                        style={{
                          left: `${leftPct}%`,
                          top: `${topPct}%`,
                          transform: 'translate(-50%, -50%)',
                          zIndex: isSelected ? 10 : 5,
                        }}
                      >
                        {/* Outer glow halo — bleeds outside ring */}
                        <div
                          className="absolute rounded-full"
                          style={{
                            width: dotSize * 6,
                            height: dotSize * 6,
                            left: '50%',
                            top: '50%',
                            transform: 'translate(-50%, -50%)',
                            background: `radial-gradient(circle, ${glowColor}22 0%, transparent 70%)`,
                          }}
                        />
                        {/* Mid glow — bleeds outside ring */}
                        <div
                          className="absolute rounded-full"
                          style={{
                            width: dotSize * 3,
                            height: dotSize * 3,
                            left: '50%',
                            top: '50%',
                            transform: 'translate(-50%, -50%)',
                            background: `radial-gradient(circle, ${glowColor}55 0%, transparent 70%)`,
                          }}
                        />
                        {/* Dataset ring */}
                        <div
                          className="absolute rounded-full"
                          style={{
                            width: ringSize,
                            height: ringSize,
                            left: '50%',
                            top: '50%',
                            transform: 'translate(-50%, -50%)',
                            border: `1.5px solid ${ringColor}`,
                            boxShadow: `0 0 4px 0px ${ringColor}66`,
                          }}
                        />
                        {/* Bright core dot */}
                        <div
                          className="rounded-full relative"
                          style={{
                            width: dotSize,
                            height: dotSize,
                            backgroundColor: '#fff',
                            boxShadow: `0 0 4px 1px ${glowColor}, 0 0 10px 3px ${glowColor}88, 0 0 20px 6px ${glowColor}33`,
                          }}
                        />
                        {/* Ping for selected/highlighted */}
                        {(isSelected || isHighlighted) && (
                          <div
                            className="absolute rounded-full animate-ping"
                            style={{
                              width: dotSize * 3,
                              height: dotSize * 3,
                              left: '50%',
                              top: '50%',
                              transform: 'translate(-50%, -50%)',
                              backgroundColor: `${glowColor}30`,
                            }}
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom info bar — hazard icon + distance labels, outside the pipe area */}
      {(() => {
        const segStart = currentSection * SECTION_SIZE;
        const segEnd = Math.min(segStart + SECTION_SIZE, pipelineLength);
        const count = anomalies.filter(a => a.distance_ft >= segStart && a.distance_ft < segEnd).length;
        const isHazard = count >= 5;
        const hazardColor = isHazard ? '#f59e0b' : '#333';

        return (
          <div data-pipe-bar className="flex items-center justify-between px-7 py-2 border-t border-white/5" style={{ paddingLeft: '10%', paddingRight: '10%' }}>
            <div className="flex items-center gap-3" style={{ opacity: isHazard ? 1 : 0.3 }}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <path
                  d="M12 2L1 21h22L12 2z"
                  fill={isHazard ? `${hazardColor}20` : 'none'}
                  stroke={hazardColor}
                  strokeWidth="2"
                  strokeLinejoin="round"
                />
                <line x1="12" y1="9" x2="12" y2="14" stroke={hazardColor} strokeWidth="2" strokeLinecap="round" />
                <circle cx="12" cy="17.5" r="1" fill={hazardColor} />
              </svg>
              {isHazard && (
                <span className="text-xs font-mono" style={{ color: hazardColor }}>{count} defects</span>
              )}
            </div>
            {referenceYear != null && (
              <span className="text-white/20 border border-white/8 px-3 py-1 rounded-lg text-xs">
                {referenceYear} Reference
              </span>
            )}
            <div className="flex items-center gap-8">
              <span className="text-xs text-white/30 font-mono">{segStart.toLocaleString()} ft</span>
              <span className="text-xs text-white/20">—</span>
              <span className="text-xs text-white/30 font-mono">{segEnd.toLocaleString()} ft</span>
            </div>
          </div>
        );
      })()}
    </div>
  );
}

export { SECTION_SIZE };
