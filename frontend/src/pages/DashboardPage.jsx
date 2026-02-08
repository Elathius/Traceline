import { useState, useEffect, useCallback, useRef } from 'react';
import { AnimatePresence } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import { getPipelineData, addDataset } from '../services/api';
import PipeVisualization, { SECTION_SIZE } from '../components/PipeVisualization';
import AnomalyList from '../components/AnomalyList';
import DetailPanel from '../components/DetailPanel';

export default function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [currentSection, setCurrentSection] = useState(0);
  const [selectedAnomaly, setSelectedAnomaly] = useState(null);
  const [highlightedAnomalyId, setHighlightedAnomalyId] = useState(null);

  const [sortBy, setSortBy] = useState('severity');
  const [filterType, setFilterType] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [uploading, setUploading] = useState(false);
  const [hiddenDatasets, setHiddenDatasets] = useState(new Set());
  const addFileRef = useRef(null);

  const handleAddDataset = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';
    setUploading(true);
    try {
      await addDataset(file);
      const d = await getPipelineData();
      setData(d);
    } catch (err) {
      console.error('Add dataset failed:', err);
    } finally {
      setUploading(false);
    }
  }, []);

  useEffect(() => {
    getPipelineData().then(d => {
      if (!d) {
        navigate('/upload');
        return;
      }
      console.log('Loaded data — anomalies:', d.anomalies.length, 'comparisons:', d.comparisons?.length ?? 0);
      setData(d);
      setLoading(false);
    });
  }, [navigate]);

  const handleSelectAnomaly = useCallback((anomaly) => {
    setSelectedAnomaly(anomaly);
    const section = Math.floor(anomaly.distance_ft / SECTION_SIZE);
    setCurrentSection(section);
  }, []);

  const handleCloseDetail = useCallback(() => {
    setSelectedAnomaly(null);
  }, []);

  if (loading) {
    return (
      <div className="h-screen flex items-center justify-center" style={{ background: '#0f0f0f' }}>
        <span className="text-white/20 text-base tracking-widest uppercase">Loading...</span>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col overflow-hidden relative" style={{ background: '#0f0f0f' }}>
      {/* Background yellow glow */}
      <div
        className="fixed bottom-0 left-0 w-[50%] h-[50%] pointer-events-none z-0"
        style={{
          background: 'radial-gradient(ellipse at 0% 100%, rgba(220, 180, 0, 0.06) 0%, transparent 60%)',
        }}
      />

      {/* Header bar */}
      <div className="relative z-10 flex items-center justify-between px-10 py-5">
        <div className="flex items-center gap-6">
          <button
            onClick={() => navigate('/')}
            className="text-white/20 hover:text-white/50 transition-colors cursor-pointer"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 19l-7-7 7-7" />
            </svg>
          </button>
          <h1 className="text-xl font-semibold text-white">Traceline</h1>
        </div>

        <div className="flex items-center gap-6">
          <input
            ref={addFileRef}
            type="file"
            accept=".csv,.xlsx,.xls"
            className="hidden"
            onChange={handleAddDataset}
          />
          <button
            onClick={() => addFileRef.current?.click()}
            disabled={uploading}
            className="flex items-center gap-2 border border-white/10 rounded-lg px-4 py-1.5 text-sm text-white/50 hover:border-white/25 hover:text-white/70 transition-colors cursor-pointer disabled:opacity-30"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 4v16m8-8H4" />
            </svg>
            {uploading ? 'Uploading...' : 'Add Dataset'}
          </button>

          {data.datasets?.length >= 1 && (
            <div className="flex items-center gap-4">
              {data.datasets.map((ds, i) => {
                const visible = !hiddenDatasets.has(ds.color);
                return (
                  <label key={i} className="flex items-center gap-2 cursor-pointer select-none">
                    <div
                      onClick={() => setHiddenDatasets(prev => {
                        const next = new Set(prev);
                        if (next.has(ds.color)) next.delete(ds.color);
                        else next.add(ds.color);
                        return next;
                      })}
                      className="w-4 h-4 rounded border-2 flex items-center justify-center transition-colors"
                      style={{
                        borderColor: ds.color,
                        backgroundColor: visible ? ds.color : 'transparent',
                      }}
                    >
                      {visible && (
                        <svg className="w-2.5 h-2.5" fill="none" stroke="#000" viewBox="0 0 24 24" strokeWidth={3}>
                          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                        </svg>
                      )}
                    </div>
                    <span className="text-xs text-white/40">{ds.filename}</span>
                  </label>
                );
              })}
            </div>
          )}
        </div>

        <div className="flex items-center gap-10 text-base text-white/30">
          {data.project?.pipeline_length_ft != null && (
            <span><span className="text-white/70 font-semibold">{data.project.pipeline_length_ft.toLocaleString()}</span> ft</span>
          )}
          <span><span className="text-white/70 font-semibold">{data.anomalies.length.toLocaleString()}</span> anomalies</span>
          {data.reference?.weld_count != null && (
            <span><span className="text-white/70 font-semibold">{data.reference.weld_count}</span> welds</span>
          )}
          <button
            onClick={() => navigate('/statistics')}
            className="flex items-center gap-2 border border-white/10 rounded-lg px-4 py-1.5 text-sm text-white/40 hover:border-white/25 hover:text-white/60 transition-colors cursor-pointer"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 13h4v8H3zM10 9h4v12h-4zM17 5h4v16h-4z" />
            </svg>
            Statistics
          </button>
        </div>
      </div>

      {/* Main content area with padding */}
      <div className="relative z-10 flex-1 flex flex-col min-h-0 px-8 pb-8 gap-6">

        {/* Pipe visualization card */}
        <div data-pipe-area className="h-[42%] rounded-2xl overflow-hidden" style={{ background: '#1a1a1a', border: '1px solid rgba(255,255,255,0.06)' }}>
          <PipeVisualization
            anomalies={data.anomalies.filter(a => !hiddenDatasets.has(a.ringColor))}
            pipelineLength={data.project?.pipeline_length_ft || Math.ceil(Math.max(...data.anomalies.map(a => a.distance_ft), 0) / 300) * 300}
            currentSection={currentSection}
            onSectionChange={setCurrentSection}
            onMarkerClick={handleSelectAnomaly}
            selectedAnomalyId={selectedAnomaly?.id}
            highlightedAnomalyId={highlightedAnomalyId}
            referenceYear={data.reference?.year}
          />
        </div>

        {/* Bottom cards row */}
        <div className="flex-1 flex gap-6 min-h-0">
          {/* Anomaly list card */}
          <div
            className={`${selectedAnomaly ? 'w-1/2' : 'w-full'} rounded-2xl overflow-hidden flex flex-col min-h-0 transition-all duration-300`}
            style={{ background: '#1a1a1a', border: '1px solid rgba(255,255,255,0.06)' }}
          >
            <AnomalyList
              anomalies={data.anomalies}
              sortBy={sortBy}
              onSortChange={setSortBy}
              filterType={filterType}
              onFilterChange={setFilterType}
              searchTerm={searchTerm}
              onSearchChange={setSearchTerm}
              onSelectAnomaly={handleSelectAnomaly}
              selectedAnomalyId={selectedAnomaly?.id}
              onHoverAnomaly={setHighlightedAnomalyId}
            />
          </div>

          {/* Detail panel card */}
          <AnimatePresence>
            {selectedAnomaly && (
              <div
                className="w-1/2 rounded-2xl overflow-hidden min-h-0"
                style={{ background: '#1a1a1a', border: '1px solid rgba(255,255,255,0.06)' }}
              >
                <DetailPanel
                  anomaly={selectedAnomaly}
                  onClose={handleCloseDetail}
                />
              </div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
