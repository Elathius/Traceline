import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { getReferenceFile, PREDICT_URL, TRENDS_URL } from '../services/api';

const SECTION_SIZE = 300;

function distanceToSection(startFt) {
  return Math.floor(startFt / SECTION_SIZE) + 1;
}

export default function StatisticsPage() {
  const navigate = useNavigate();
  const [predicting, setPredicting] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);
  const [refFile, setRefFile] = useState(getReferenceFile());
  const [compFile, setCompFile] = useState(null);
  const refFileRef = useRef(null);
  const fileRef = useRef(null);

  // Trends state
  const [rangeStart, setRangeStart] = useState('');
  const [rangeEnd, setRangeEnd] = useState('');
  const [trendData, setTrendData] = useState(null);
  const [trendLoading, setTrendLoading] = useState(false);
  const [trendError, setTrendError] = useState(null);

  const handleFetchTrend = async () => {
    if (!rangeStart || !rangeEnd) {
      setTrendError('Enter both start and end distances.');
      return;
    }
    setTrendLoading(true);
    setTrendError(null);
    try {
      const res = await fetch(TRENDS_URL, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'ngrok-skip-browser-warning': 'true',
        },
        body: JSON.stringify({ start_ft: Number(rangeStart), end_ft: Number(rangeEnd) }),
      });
      if (!res.ok) throw new Error(`Trends failed: ${res.status}`);
      const json = await res.json();
      setTrendData(json);
    } catch (err) {
      console.error('Trend fetch failed:', err);
      setTrendError(err.message);
    } finally {
      setTrendLoading(false);
    }
  };

  const handlePredict = async () => {
    if (!refFile || !compFile) {
      setError('Select both CSV files first.');
      return;
    }
    setPredicting(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('run1_file', refFile);
      form.append('run2_file', compFile);
      const res = await fetch(PREDICT_URL, {
        method: 'POST',
        body: form,
        headers: { 'ngrok-skip-browser-warning': 'true' },
      });
      if (!res.ok) throw new Error(`Predict failed: ${res.status}`);
      const json = await res.json();
      setResults(json.high_risk_segments || []);
    } catch (err) {
      console.error('Prediction failed:', err);
      setError(err.message);
    } finally {
      setPredicting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col" style={{ background: '#0f0f0f' }}>
      {/* Header */}
      <div className="flex items-center gap-6 px-10 py-5">
        <button
          onClick={() => navigate('/dashboard')}
          className="text-white/20 hover:text-white/50 transition-colors cursor-pointer"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <h1 className="text-xl font-semibold text-white">Statistics</h1>
      </div>

      {/* Main content — side by side on desktop, stacked on small screens */}
      <div className="flex-1 flex flex-col md:flex-row gap-6 px-8 pb-8 min-h-0">

        {/* Trends graph */}
        <div
          className="flex-1 rounded-2xl overflow-hidden flex flex-col"
          style={{ background: '#1a1a1a', border: '1px solid rgba(255,255,255,0.06)' }}
        >
          <div className="px-7 py-5 border-b border-white/5 flex items-center justify-between">
            <h2 className="text-sm font-medium text-white/50">Trends</h2>
            <div className="flex items-center gap-3">
              <input
                type="number"
                placeholder="Start ft"
                value={rangeStart}
                onChange={(e) => setRangeStart(e.target.value)}
                className="w-28 bg-transparent border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white/60 placeholder:text-white/20 outline-none focus:border-white/25"
              />
              <span className="text-white/20 text-xs">to</span>
              <input
                type="number"
                placeholder="End ft"
                value={rangeEnd}
                onChange={(e) => setRangeEnd(e.target.value)}
                className="w-28 bg-transparent border border-white/10 rounded-lg px-3 py-1.5 text-sm text-white/60 placeholder:text-white/20 outline-none focus:border-white/25"
              />
              <button
                onClick={handleFetchTrend}
                disabled={trendLoading}
                className="border border-white/10 rounded-lg px-4 py-1.5 text-sm text-white/40 hover:border-white/25 hover:text-white/60 transition-colors cursor-pointer disabled:opacity-30"
              >
                {trendLoading ? 'Loading...' : 'Get Trend'}
              </button>
            </div>
          </div>
          <div className="flex-1 flex flex-col items-center justify-center p-8">
            {trendError && (
              <p className="text-red-400 text-xs mb-4">{trendError}</p>
            )}

            {!trendData && !trendLoading && (
              <p className="text-white/15 text-sm">Enter a distance range and click Get Trend</p>
            )}

            {trendData?.predictions && (() => {
              const preds = trendData.predictions;
              const growths = trendData.growth_rates || [];
              const xValues = preds.map(d => d.year);
              const yValues = preds.map(d => d.predicted_depth_pct);
              const xMin = Math.min(...xValues);
              const xMax = Math.max(...xValues);
              const yMin = Math.min(...yValues) - 2;
              const yMax = Math.max(...yValues) + 2;
              const yRange = yMax - yMin || 1;
              const xRange = xMax - xMin || 1;

              const pad = { top: 30, right: 30, bottom: 45, left: 60 };
              const w = 440;
              const h = 240;
              const plotW = w - pad.left - pad.right;
              const plotH = h - pad.top - pad.bottom;

              const toX = (v) => pad.left + ((v - xMin) / xRange) * plotW;
              const toY = (v) => pad.top + plotH - ((v - yMin) / yRange) * plotH;

              const points = preds.map(d => `${toX(d.year)},${toY(d.predicted_depth_pct)}`).join(' ');

              const yTicks = 5;

              return (
                <div className="w-full flex flex-col items-center gap-6">
                  {/* Chart */}
                  <svg viewBox={`0 0 ${w} ${h}`} className="w-full max-w-lg">
                    <defs>
                      <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#10b981" stopOpacity="0.25" />
                        <stop offset="100%" stopColor="#10b981" stopOpacity="0" />
                      </linearGradient>
                    </defs>

                    {/* Grid lines */}
                    {Array.from({ length: yTicks + 1 }, (_, i) => {
                      const val = yMin + (yRange / yTicks) * i;
                      const y = toY(val);
                      return (
                        <g key={i}>
                          <line x1={pad.left} y1={y} x2={w - pad.right} y2={y} stroke="rgba(255,255,255,0.05)" strokeWidth="1" />
                          <text x={pad.left - 8} y={y + 4} textAnchor="end" fill="rgba(255,255,255,0.25)" fontSize="10">
                            {val.toFixed(1)}%
                          </text>
                        </g>
                      );
                    })}

                    {/* X-axis labels */}
                    {xValues.map((xVal, i) => (
                      <text key={i} x={toX(xVal)} y={h - 10} textAnchor="middle" fill="rgba(255,255,255,0.3)" fontSize="11" fontWeight="500">
                        {xVal}
                      </text>
                    ))}

                    {/* Axis labels */}
                    <text x={w / 2} y={h - 0} textAnchor="middle" fill="rgba(255,255,255,0.15)" fontSize="9">Year</text>
                    <text x={14} y={h / 2} textAnchor="middle" fill="rgba(255,255,255,0.15)" fontSize="9" transform={`rotate(-90, 14, ${h / 2})`}>
                      Predicted Depth %
                    </text>

                    {/* Area fill */}
                    <polygon
                      points={`${toX(xMin)},${toY(yMin)} ${points} ${toX(xMax)},${toY(yMin)}`}
                      fill="url(#trendGrad)"
                    />

                    {/* Line */}
                    <polyline points={points} fill="none" stroke="#10b981" strokeWidth="2.5" strokeLinejoin="round" />

                    {/* Dots + value labels */}
                    {preds.map((d, i) => (
                      <g key={i}>
                        <circle cx={toX(d.year)} cy={toY(d.predicted_depth_pct)} r="5" fill="#10b981" stroke="#1a1a1a" strokeWidth="2.5" />
                        <text
                          x={toX(d.year)}
                          y={toY(d.predicted_depth_pct) - 12}
                          textAnchor="middle"
                          fill="rgba(255,255,255,0.5)"
                          fontSize="10"
                          fontWeight="600"
                        >
                          {d.predicted_depth_pct.toFixed(1)}%
                        </text>
                      </g>
                    ))}

                    {/* Growth rate labels between points */}
                    {growths.map((g, i) => {
                      const midX = (toX(g.from_year) + toX(g.to_year)) / 2;
                      const midY = (toY(preds[i].predicted_depth_pct) + toY(preds[i + 1].predicted_depth_pct)) / 2;
                      return (
                        <text
                          key={i}
                          x={midX}
                          y={midY + 18}
                          textAnchor="middle"
                          fill="#eab308"
                          fontSize="9"
                          fontWeight="500"
                        >
                          +{g.rate_pct_per_year.toFixed(2)}%/yr
                        </text>
                      );
                    })}
                  </svg>

                  {/* Stats cards below chart */}
                  <div className="flex gap-4 w-full max-w-lg">
                    <div className="flex-1 rounded-xl px-4 py-3" style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.05)' }}>
                      <div className="text-white/25 text-xs mb-1">Range</div>
                      <div className="text-white/70 text-sm font-mono">
                        {trendData.range_ft.start.toLocaleString()} – {trendData.range_ft.end.toLocaleString()} ft
                      </div>
                    </div>
                    {growths.length > 0 && (
                      <div className="flex-1 rounded-xl px-4 py-3" style={{ background: 'rgba(234,179,8,0.05)', border: '1px solid rgba(234,179,8,0.15)' }}>
                        <div className="text-white/25 text-xs mb-1">Latest Growth Rate</div>
                        <div className="text-sm font-mono" style={{ color: '#eab308' }}>
                          {growths[growths.length - 1].rate_pct_per_year.toFixed(3)}% / year
                        </div>
                      </div>
                    )}
                    <div className="flex-1 rounded-xl px-4 py-3" style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.05)' }}>
                      <div className="text-white/25 text-xs mb-1">Total Change</div>
                      <div className="text-white/70 text-sm font-mono">
                        {(preds[preds.length - 1].predicted_depth_pct - preds[0].predicted_depth_pct).toFixed(2)}%
                      </div>
                    </div>
                  </div>
                </div>
              );
            })()}
          </div>
        </div>

        {/* Prediction panel */}
        <div
          className="flex-1 rounded-2xl overflow-hidden flex flex-col"
          style={{ background: '#1a1a1a', border: '1px solid rgba(255,255,255,0.06)' }}
        >
          <div className="px-7 py-5 border-b border-white/5">
            <h2 className="text-sm font-medium text-white/50">Risk Prediction</h2>
          </div>
          <div className="flex-1 flex flex-col items-center justify-center gap-8 p-8">
            <p className="text-white/30 text-sm text-center max-w-sm leading-relaxed">
              Predict which pipeline sections are at the highest risk of corrosion. This helps engineers prioritize inspections.
            </p>

            <div className="flex flex-col items-center gap-3">
              <input
                ref={refFileRef}
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => { setRefFile(e.target.files?.[0] || null); e.target.value = ''; }}
              />
              <button
                onClick={() => refFileRef.current?.click()}
                className="flex items-center gap-2 border border-white/10 rounded-lg px-4 py-2 text-sm text-white/40 hover:border-white/25 hover:text-white/60 transition-colors cursor-pointer"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4v16m8-8H4" />
                </svg>
                {refFile ? refFile.name : 'Select Reference CSV'}
              </button>

              <input
                ref={fileRef}
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => { setCompFile(e.target.files?.[0] || null); e.target.value = ''; }}
              />
              <button
                onClick={() => fileRef.current?.click()}
                className="flex items-center gap-2 border border-white/10 rounded-lg px-4 py-2 text-sm text-white/40 hover:border-white/25 hover:text-white/60 transition-colors cursor-pointer"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4v16m8-8H4" />
                </svg>
                {compFile ? compFile.name : 'Select Comparison CSV'}
              </button>
            </div>

            <button
              onClick={handlePredict}
              disabled={predicting}
              className="px-8 py-3 rounded-xl text-sm font-medium transition-all cursor-pointer disabled:opacity-40"
              style={{
                background: 'linear-gradient(135deg, #10b981, #059669)',
                color: '#000',
                boxShadow: '0 0 20px rgba(16,185,129,0.2)',
              }}
            >
              {predicting ? 'Predicting...' : 'Predict Highest Risk'}
            </button>

            {error && (
              <p className="text-red-400 text-xs">{error}</p>
            )}

            {results && results.length > 0 && (
              <div className="w-full max-w-md space-y-3 max-h-[50vh] overflow-y-auto">
                {results.map((seg, i) => {
                  const section = distanceToSection(seg.start_distance_ft);
                  return (
                    <div
                      key={seg.segment_id}
                      className="flex items-center justify-between rounded-xl px-5 py-3"
                      style={{
                        background: i === 0 ? 'rgba(239,68,68,0.1)' : 'rgba(255,255,255,0.03)',
                        border: i === 0 ? '1px solid rgba(239,68,68,0.25)' : '1px solid rgba(255,255,255,0.05)',
                      }}
                    >
                      <div className="flex items-center gap-4">
                        <span className="text-white/20 text-xs font-mono w-5">{i + 1}.</span>
                        <div>
                          <span className="text-white font-semibold text-sm">Section {section}</span>
                          <span className="text-white/20 text-xs ml-3">
                            {seg.start_distance_ft.toLocaleString()} – {seg.end_distance_ft.toLocaleString()} ft
                          </span>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <span
                          className="text-xs font-medium px-2.5 py-1 rounded-full"
                          style={{
                            color: seg.risk_level === 'High' ? '#ef4444' : '#f59e0b',
                            background: seg.risk_level === 'High' ? 'rgba(239,68,68,0.15)' : 'rgba(245,158,11,0.15)',
                          }}
                        >
                          {seg.risk_level} Risk
                        </span>
                        <span className="text-white/40 text-xs font-mono">{seg.risk_score.toFixed(1)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
