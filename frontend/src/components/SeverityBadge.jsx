export default function SeverityBadge({ score, level }) {
  const dotColor = score >= 4 ? '#ff3b5c' : score >= 2 ? '#F97316' : '#6B7280';

  return (
    <span className="inline-flex items-center gap-2.5">
      <span
        className="w-2.5 h-2.5 rounded-full flex-shrink-0"
        style={{ backgroundColor: dotColor, boxShadow: score >= 4 ? `0 0 8px ${dotColor}` : 'none' }}
      />
      <span className="text-sm text-white/50 font-mono">{score}</span>
    </span>
  );
}
