export default function CrossSectionView({ clockPosition, severity = 3 }) {
  let hours = 12, minutes = 0;
  if (clockPosition) {
    const parts = clockPosition.split(':');
    hours = parseInt(parts[0]) || 12;
    minutes = parseInt(parts[1]) || 0;
  }

  const angle = (hours * 30 + minutes * 0.5 - 90) * (Math.PI / 180);

  const cx = 95, cy = 95, r = 72;
  const markerX = cx + r * Math.cos(angle);
  const markerY = cy + r * Math.sin(angle);

  const neonColor = severity >= 4 ? '#ff3b5c' : '#3b82ff';

  return (
    <svg width="190" height="190" viewBox="0 0 190 190" className="flex-shrink-0">
      {/* Pipe circle */}
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="#333" strokeWidth="2.5" />
      <circle cx={cx} cy={cy} r={r - 5} fill="none" stroke="#222" strokeWidth="0.5" strokeDasharray="3,5" />

      {/* Clock labels */}
      <text x="95" y="16" textAnchor="middle" fontSize="13" fill="#555" fontWeight="500">12</text>
      <text x="176" y="100" textAnchor="middle" fontSize="13" fill="#555" fontWeight="500">3</text>
      <text x="95" y="184" textAnchor="middle" fontSize="13" fill="#555" fontWeight="500">6</text>
      <text x="14" y="100" textAnchor="middle" fontSize="13" fill="#555" fontWeight="500">9</text>

      {/* Crosshairs */}
      <line x1={cx} y1="26" x2={cx} y2="164" stroke="#1a1a1a" strokeWidth="0.5" />
      <line x1="26" y1={cy} x2="164" y2={cy} stroke="#1a1a1a" strokeWidth="0.5" />

      {/* Line to defect */}
      <line
        x1={cx} y1={cy} x2={markerX} y2={markerY}
        stroke={neonColor} strokeWidth="1.5" strokeDasharray="4,4" opacity="0.4"
      />

      {/* Center */}
      <circle cx={cx} cy={cy} r="2.5" fill="#555" />

      {/* Defect marker with neon glow */}
      <circle
        cx={markerX} cy={markerY} r="8"
        fill={neonColor} stroke="white" strokeWidth="2"
      />
      <circle
        cx={markerX} cy={markerY} r="16"
        fill="none" stroke={neonColor} strokeWidth="0.7" opacity="0.3"
      />
    </svg>
  );
}
