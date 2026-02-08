import { useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { uploadReference, uploadComparison } from '../services/api';

function DropZone({ label, sublabel, onFile, file, accept = '.xlsx,.csv', compact = false }) {
  const [dragging, setDragging] = useState(false);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) onFile(f);
  }, [onFile]);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    setDragging(true);
  }, []);

  return (
    <div
      onDrop={handleDrop}
      onDragOver={handleDragOver}
      onDragLeave={() => setDragging(false)}
      className={`relative border border-dashed rounded-lg text-center transition-all duration-200 cursor-pointer
        ${compact ? 'px-8 py-8' : 'px-10 py-12'}
        ${dragging ? 'border-white/40 bg-white/5' : 'border-white/10 hover:border-white/25'}
        ${file ? 'border-white/20 bg-white/[0.02]' : ''}`}
      onClick={() => document.getElementById(`file-${label}`)?.click()}
    >
      <input
        id={`file-${label}`}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => e.target.files[0] && onFile(e.target.files[0])}
      />

      {file ? (
        <div className="flex items-center justify-center gap-3">
          <svg className="w-5 h-5 text-white/50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M5 13l4 4L19 7" />
          </svg>
          <span className="text-white/60 text-base">{file.name}</span>
        </div>
      ) : (
        <>
          <p className="text-white/50 text-base">{label}</p>
          {sublabel && <p className="text-white/25 text-sm mt-2">{sublabel}</p>}
        </>
      )}
    </div>
  );
}

export default function UploadPage() {
  const navigate = useNavigate();
  const [referenceFile, setReferenceFile] = useState(null);
  const [comparisonFile, setComparisonFile] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleAnalyze = async () => {
    setLoading(true);
    try {
      if (referenceFile) await uploadReference(referenceFile);
      if (comparisonFile) await uploadComparison(comparisonFile);
      navigate('/dashboard');
    } catch (err) {
      console.error('Upload error:', err);
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen flex items-center justify-center p-8">
      {/* Background glow */}
      <div
        className="fixed bottom-0 left-0 w-[50%] h-[50%] pointer-events-none"
        style={{
          background: 'radial-gradient(ellipse at 0% 100%, rgba(220, 180, 0, 0.15) 0%, transparent 60%)',
        }}
      />

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="w-full max-w-lg"
      >
        {/* Title */}
        <h1 className="text-2xl font-light text-white tracking-wide mb-16 text-center">
          Upload Inspection Data
        </h1>

        {/* Primary upload */}
        <div className="mb-14 px-2">
          <div className="flex items-baseline justify-between mb-4">
            <span className="text-sm uppercase tracking-widest text-white/40">Reference Dataset</span>
            <span className="text-xs font-medium text-red-400/80">Required</span>
          </div>
          <DropZone
            label="Drop your baseline file here"
            sublabel=".xlsx or .csv"
            onFile={setReferenceFile}
            file={referenceFile}
          />
        </div>

        {/* Divider */}
        <div className="flex items-center gap-6 mb-14 px-2">
          <div className="flex-1 h-px bg-white/5" />
          <span className="text-xs uppercase tracking-widest" style={{ color: 'rgba(220, 180, 0, 0.5)' }}>Optional</span>
          <div className="flex-1 h-px bg-white/5" />
        </div>

        {/* Secondary upload */}
        <div className="mb-16 px-2">
          <div className="flex items-baseline justify-between mb-4">
            <span className="text-sm uppercase tracking-widest text-white/40">Comparison Dataset</span>
            <span className="text-xs" style={{ color: 'rgba(220, 180, 0, 0.4)' }}>Can be added later</span>
          </div>
          <DropZone
            label="Drop comparison file here"
            sublabel="Will be aligned against the reference"
            onFile={setComparisonFile}
            file={comparisonFile}
            compact
          />
        </div>

        {/* Buttons */}
        <div className="px-2 space-y-4">
          <motion.button
            whileHover={{ scale: 1.01 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleAnalyze}
            disabled={!referenceFile || loading}
            className={`w-full py-3.5 text-sm font-medium tracking-widest uppercase rounded-lg transition-all duration-300 cursor-pointer
              ${referenceFile
                ? 'bg-white text-black hover:bg-white/90'
                : 'bg-white/5 text-white/15 cursor-not-allowed'
              }`}
          >
            {loading ? 'Processing...' : 'Continue'}
          </motion.button>

          <button
            onClick={() => navigate('/')}
            className="w-full py-3 text-white/20 hover:text-white/40 text-sm tracking-wider transition-colors cursor-pointer"
          >
            Back
          </button>
        </div>
      </motion.div>
    </div>
  );
}
