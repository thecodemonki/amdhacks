import React, { useState, useEffect, useRef } from 'react';
import { 
  Play, 
  Upload, 
  Video, 
  Activity, 
  ShieldAlert, 
  TrendingUp, 
  Layers, 
  Cpu, 
  HardDrive, 
  Clock, 
  DollarSign, 
  RotateCcw,
  BarChart2,
  MapPin,
  CheckCircle2,
  Sparkles,
  ChevronRight,
  TrendingDown
} from 'lucide-react';
import './App.css';

const API_BASE = 'http://localhost:8000';

function App() {
  const [activeTab, setActiveTab] = useState('rally-coach');
  const [demoClips, setDemoClips] = useState([]);
  const [selectedDemoId, setSelectedDemoId] = useState('demo_rally_1');
  const [selectedFile, setSelectedFile] = useState(null);
  
  // 4 Calibration Points (in normalized 640x360 space by default)
  // Ordered: Top-Left, Top-Right, Bottom-Left, Bottom-Right
  const [calibrationPoints, setCalibrationPoints] = useState([
    [235, 130], // Top-Left
    [405, 130], // Top-Right
    [75, 340],  // Bottom-Left
    [565, 340]  // Bottom-Right
  ]);
  const [isDragging, setIsDragging] = useState(null);
  const calibrationWrapperRef = useRef(null);

  // Analysis State
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [pipelineProgress, setPipelineProgress] = useState(0);
  const [pipelineStep, setPipelineStep] = useState('idle'); // idle, tracking, calibration, hits, stats, routing, completed
  const [analysisResult, setAnalysisResult] = useState(null);
  const [dashboardHistory, setDashboardHistory] = useState([]);

  // Video Playing Overlay State
  const videoRef = useRef(null);
  const overlayCanvasRef = useRef(null);
  const heatmapCanvasRef = useRef(null);
  const animationFrameRef = useRef(null);

  // Fetch demo clips and history on mount
  useEffect(() => {
    fetchDemoClips();
    fetchHistory();
  }, []);

  const fetchDemoClips = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/demo-clips`);
      if (res.ok) {
        const data = await res.json();
        setDemoClips(data);
        if (data.length > 0) {
          // Initialize calibration from selected demo
          const demo = data.find(d => d.id === selectedDemoId) || data[0];
          setCalibrationPoints(demo.calibration);
        }
      }
    } catch (err) {
      console.error('Error fetching demo clips:', err);
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/dashboard-history`);
      if (res.ok) {
        const data = await res.json();
        setDashboardHistory(data);
      }
    } catch (err) {
      console.error('Error fetching history:', err);
    }
  };

  // Sync calibration corners when selecting a different demo clip
  const handleDemoSelect = (demoId) => {
    setSelectedDemoId(demoId);
    setSelectedFile(null);
    const demo = demoClips.find(d => d.id === demoId);
    if (demo) {
      setCalibrationPoints(demo.calibration);
    }
  };

  // Drag Calibration handles
  const handleMouseDown = (index) => {
    setIsDragging(index);
  };

  const handleMouseMove = (e) => {
    if (isDragging === null || !calibrationWrapperRef.current) return;

    const rect = calibrationWrapperRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    // Convert to normalized 640x360 coordinates
    const normX = Math.max(0, Math.min(640, Math.round((x / rect.width) * 640)));
    const normY = Math.max(0, Math.min(360, Math.round((y / rect.height) * 360)));

    const newPoints = [...calibrationPoints];
    newPoints[isDragging] = [normX, normY];
    setCalibrationPoints(newPoints);
  };

  const handleMouseUp = () => {
    setIsDragging(null);
  };

  useEffect(() => {
    if (isDragging !== null) {
      window.addEventListener('mousemove', handleMouseMove);
      window.addEventListener('mouseup', handleMouseUp);
    }
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, calibrationPoints]);

  // Handle file select
  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
      setSelectedDemoId('');
      // Set some initial baseline calibration points for custom files
      setCalibrationPoints([
        [200, 100],
        [440, 100],
        [80, 320],
        [560, 320]
      ]);
    }
  };

  // Trigger analysis pipeline
  const handleAnalyze = async () => {
    setIsAnalyzing(true);
    setPipelineProgress(0);
    setAnalysisResult(null);

    // Simulated progress steps to guide the user visually
    const steps = [
      { name: 'tracking', duration: 3000, label: 'Running Player Tracking (YOLOv8 + ByteTrack)...' },
      { name: 'calibration', duration: 1500, label: 'Building Court Homography System...' },
      { name: 'hits', duration: 2500, label: 'Running Hit Transient Detection (Audio-Visual)...' },
      { name: 'stats', duration: 1000, label: 'Computing Racket Speeds & Spatial Coverage...' },
      { name: 'routing', duration: 1000, label: 'Evaluating Complexity Routing Decision...' }
    ];

    let currentStepIdx = 0;
    const progressInterval = setInterval(() => {
      if (currentStepIdx < steps.length) {
        setPipelineStep(steps[currentStepIdx].name);
        setPipelineProgress(prev => Math.min(95, prev + (100 / steps.length)));
        currentStepIdx++;
      }
    }, 1500);

    const formData = new FormData();
    if (selectedFile) {
      formData.append('file', selectedFile);
    } else {
      formData.append('demo_id', selectedDemoId);
    }
    formData.append('calibration_points', JSON.stringify(calibrationPoints));

    try {
      const res = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST',
        body: formData,
      });

      clearInterval(progressInterval);

      if (res.ok) {
        setPipelineStep('coaching');
        setPipelineProgress(100);
        const data = await res.json();
        
        // Wait briefly for a smooth transition to results
        setTimeout(() => {
          setAnalysisResult(data);
          setIsAnalyzing(false);
          fetchHistory(); // Update dashboard
        }, 800);
      } else {
        const errData = await res.json();
        alert(`Analysis failed: ${errData.detail || 'Unknown error'}`);
        setIsAnalyzing(false);
      }
    } catch (err) {
      clearInterval(progressInterval);
      console.error(err);
      alert('Error connecting to the analysis API.');
      setIsAnalyzing(false);
    }
  };

  // Render player tracking overlay in real time
  const drawOverlay = () => {
    const video = videoRef.current;
    const canvas = overlayCanvasRef.current;
    if (!video || !canvas || !analysisResult) return;

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const currentTime = video.currentTime;
    const { trajectories, hits } = analysisResult;

    // Set scales (canvas coordinate space is matching video pixel space)
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 360;

    // Draw active player bounding boxes & labels
    const drawPlayer = (playerKey, color, label) => {
      const frames = trajectories[playerKey];
      if (!frames) return;

      // Find closest frame to current playback timestamp
      const currentFrame = frames.reduce((prev, curr) => 
        Math.abs(curr.timestamp - currentTime) < Math.abs(prev.timestamp - currentTime) ? curr : prev
      , frames[0]);

      if (currentFrame && Math.abs(currentFrame.timestamp - currentTime) < 0.3) {
        const [x1, y1, x2, y2] = currentFrame.bbox;
        
        // Bounding box
        ctx.strokeStyle = color;
        ctx.lineWidth = 3;
        ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
        ctx.fillStyle = color;
        
        // Label Background
        ctx.fillRect(x1 - 1, y1 - 22, x2 - x1 + 2, 22);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 12px sans-serif';
        ctx.fillText(label, x1 + 6, y1 - 6);

        // Position Dot
        const [cx, cy] = currentFrame.center;
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(cx, cy, 4, 0, 2 * Math.PI);
        ctx.fill();
      }

      // Draw historical movement trail (last 20 frames)
      const pastFrames = frames.filter(f => f.timestamp <= currentTime && f.timestamp >= currentTime - 1.0);
      if (pastFrames.length > 1) {
        ctx.beginPath();
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.5;
        ctx.setLineDash([4, 4]);
        ctx.moveTo(pastFrames[0].pixel_x, pastFrames[0].pixel_y);
        for (let i = 1; i < pastFrames.length; i++) {
          ctx.lineTo(pastFrames[i].pixel_x, pastFrames[i].pixel_y);
        }
        ctx.stroke();
        ctx.setLineDash([]); // Reset
      }
    };

    drawPlayer('player_bottom', '#ff5e3a', 'Player Bottom');
    drawPlayer('player_top', '#3b82f6', 'Player Top');

    // Draw hit markers on screen if they happened near the current playhead (+/- 0.5s)
    hits.forEach(hit => {
      if (Math.abs(hit.timestamp - currentTime) < 0.5) {
        const opacity = 1.0 - Math.abs(hit.timestamp - currentTime) / 0.5;
        ctx.beginPath();
        ctx.fillStyle = `rgba(16, 185, 129, ${opacity * 0.8})`;
        ctx.strokeStyle = `rgba(255, 255, 255, ${opacity})`;
        ctx.lineWidth = 2;
        ctx.arc(hit.pixel_x, hit.pixel_y, 16 + (1 - opacity) * 15, 0, 2 * Math.PI);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = `rgba(255, 255, 255, ${opacity})`;
        ctx.font = '900 10px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('HIT!', hit.pixel_x, hit.pixel_y + 3.5);
      }
    });

    animationFrameRef.current = requestAnimationFrame(drawOverlay);
  };

  // Start animation loop when video is playing
  const handlePlay = () => {
    animationFrameRef.current = requestAnimationFrame(drawOverlay);
  };

  const handlePause = () => {
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
    }
  };

  // Draw 2D Court Heatmap
  const drawHeatmap = () => {
    const canvas = heatmapCanvasRef.current;
    if (!canvas || !analysisResult) return;

    const ctx = canvas.getContext('2d');
    
    // Size canvas (court aspect ratio: 6.1m wide, 13.4m long)
    const cw = 200;
    const ch = 440;
    canvas.width = cw;
    canvas.height = ch;

    // Draw court background grid
    ctx.fillStyle = '#0b251d';
    ctx.fillRect(0, 0, cw, ch);

    // Draw lines
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.4)';
    ctx.lineWidth = 1.5;
    
    // Boundary boxes
    ctx.strokeRect(5, 5, cw - 10, ch - 10);
    
    // Midline
    ctx.beginPath();
    ctx.moveTo(cw / 2, 5);
    ctx.lineTo(cw / 2, ch - 5);
    ctx.stroke();

    // Net line (exactly at middle)
    ctx.beginPath();
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 3;
    ctx.moveTo(5, ch / 2);
    ctx.lineTo(cw - 5, ch / 2);
    ctx.stroke();
    
    // Short service lines
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.4)';
    ctx.lineWidth = 1.5;
    const shortServiceDist = 1.98; // meters
    const shortServiceYBottom = (shortServiceDist / 13.4) * (ch - 10) + 5;
    const shortServiceYTop = ((13.4 - shortServiceDist) / 13.4) * (ch - 10) + 5;

    ctx.beginPath();
    ctx.moveTo(5, shortServiceYBottom);
    ctx.lineTo(cw - 5, shortServiceYBottom);
    ctx.moveTo(5, shortServiceYTop);
    ctx.lineTo(cw - 5, shortServiceYTop);
    ctx.stroke();

    // Compile heat count maps
    const bottomHeat = analysisResult.stats.players.player_bottom.heatmap;
    const topHeat = analysisResult.stats.players.player_top.heatmap;

    // Merge heats
    const mergedHeat = Array(26).fill(0).map(() => Array(12).fill(0));
    let maxVal = 1;

    for (let r = 0; r < 26; r++) {
      for (let c = 0; c < 12; c++) {
        const val = (bottomHeat[r]?.[c] || 0) + (topHeat[r]?.[c] || 0);
        mergedHeat[r][c] = val;
        if (val > maxVal) maxVal = val;
      }
    }

    // Render cells
    const cellW = (cw - 10) / 12;
    const cellH = (ch - 10) / 26;

    for (let r = 0; r < 26; r++) {
      for (let c = 0; c < 12; c++) {
        const val = mergedHeat[r][c];
        if (val > 0) {
          const intensity = val / maxVal;
          // Gradient from green (low density) -> yellow (medium) -> red (high)
          let color = '';
          if (intensity < 0.4) {
            color = `rgba(16, 185, 129, ${intensity * 1.5})`;
          } else if (intensity < 0.7) {
            color = `rgba(234, 179, 8, ${intensity * 1.2})`;
          } else {
            color = `rgba(239, 68, 68, ${intensity})`;
          }
          ctx.fillStyle = color;
          // Draw rect with padding
          ctx.fillRect(
            5 + c * cellW, 
            5 + (25 - r) * cellH, // Reverse row coordinate because y=0 is baseline
            cellW, 
            cellH
          );
        }
      }
    }
  };

  useEffect(() => {
    if (analysisResult) {
      drawHeatmap();
    }
  }, [analysisResult]);

  // Clean up animation on unmount
  useEffect(() => {
    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, []);

  // Simple Markdown report parser (handles headers and bold tags)
  const parseMarkdown = (md) => {
    if (!md) return '';
    const lines = md.split('\n');
    return lines.map((line, idx) => {
      let trimmed = line.trim();
      if (trimmed.startsWith('###')) {
        return <h3 key={idx}>{trimmed.replace('###', '').trim()}</h3>;
      }
      if (trimmed.startsWith('##')) {
        return <h3 key={idx}>{trimmed.replace('##', '').trim()}</h3>;
      }
      if (trimmed.startsWith('1.') || trimmed.startsWith('2.') || trimmed.startsWith('3.') || trimmed.startsWith('4.') || trimmed.startsWith('5.')) {
        return <h3 key={idx}>{trimmed.trim()}</h3>;
      }
      
      // Parse bold **text**
      const boldRegex = /\*\*(.*?)\*\*/g;
      let match;
      let parsedLine = line;
      
      if (trimmed.startsWith('-') || trimmed.startsWith('*')) {
        const content = trimmed.substring(1).trim();
        return <li key={idx} dangerouslySetInnerHTML={{ __html: content.replace(boldRegex, '<strong>$1</strong>') }} />;
      }

      return <p key={idx} dangerouslySetInnerHTML={{ __html: line.replace(boldRegex, '<strong>$1</strong>') }} />;
    });
  };

  // Helper stats for dashboard
  const computeDashboardStats = () => {
    if (dashboardHistory.length === 0) return { count: 0, local: 0, gemma: 0, tokens: 0, costSaved: '0.00' };
    const count = dashboardHistory.length;
    const local = dashboardHistory.filter(h => h.routed_to === 'local').length;
    const gemma = dashboardHistory.filter(h => h.routed_to === 'gemma').length;
    const tokens = dashboardHistory.reduce((sum, h) => sum + (h.tokens_used || 0), 0);
    
    // Cost efficiency calculation:
    // Standard cost of invoking a 9B/27B class model on Fireworks is ~$0.20 per million input tokens.
    // However, the cost of routing locally is 0 tokens, creating 100% cost efficiency for routed cases.
    // If we assume a baseline where 100% of queries went to Gemma, routing X% locally saved those API costs.
    // We calculate USD saved by assuming local runs saved what would have been ~1500 tokens of prompt/completion.
    const averageTokensPerRally = 1500;
    const costPerMillion = 0.20; // USD
    const estimatedSavedUSD = (local * averageTokensPerRally * costPerMillion) / 1000;

    return {
      count,
      local,
      gemma,
      tokens,
      costSaved: estimatedSavedUSD.toFixed(3)
    };
  };

  const dbStats = computeDashboardStats();

  return (
    <div className="app-container">
      {/* HEADER BAR */}
      <header className="app-header">
        <div className="brand-section">
          <Activity className="logo-icon" />
          <h1 className="app-title">Antigravity Racket Coach</h1>
        </div>

        <nav className="nav-tabs">
          <button 
            className={`nav-tab ${activeTab === 'rally-coach' ? 'active' : ''}`}
            onClick={() => setActiveTab('rally-coach')}
          >
            <Sparkles size={16} />
            Rally Analyzer
          </button>
          <button 
            className={`nav-tab ${activeTab === 'cost-dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('cost-dashboard')}
          >
            <BarChart2 size={16} />
            Cost Router Logs
          </button>
        </nav>

        <div className="header-meta">
          <span className="badge-sdk">AMD ROCm + Gemma</span>
        </div>
      </header>

      {/* MAIN LAYOUT CONTENT */}
      <main className="main-content">
        
        {/* TAB 1: RALLY ANALYZER COACH */}
        {activeTab === 'rally-coach' && (
          <div className="tab-layout">
            
            {/* VIEW 1: SELECTION AND CALIBRATION (Idle State) */}
            {!isAnalyzing && !analysisResult && (
              <div className="selection-grid">
                
                {/* Custom upload card */}
                <div className="card-selection">
                  <h2 className="section-title">
                    <Upload size={18} color="#ff5e3a" />
                    Upload Custom Rally
                  </h2>
                  <label className="upload-area">
                    <Video className="upload-icon" />
                    <span className="upload-text">Drag or click to choose video</span>
                    <span className="upload-sub">Singles play, broadcast height, fixed camera (.mp4)</span>
                    <input 
                      type="file" 
                      accept="video/mp4" 
                      onChange={handleFileChange} 
                      style={{ display: 'none' }} 
                    />
                  </label>
                  {selectedFile && (
                    <div className="demo-clip-item selected">
                      <div className="clip-info">
                        <span className="clip-name">{selectedFile.name}</span>
                        <span className="clip-details">{(selectedFile.size / (1024 * 1024)).toFixed(1)} MB • Custom Upload</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Preloaded clips card */}
                <div className="card-selection">
                  <h2 className="section-title">
                    <Layers size={18} color="#ff5e3a" />
                    Select Preloaded Demo Rally
                  </h2>
                  <div className="demo-clips-list">
                    {demoClips.map((clip) => (
                      <div 
                        key={clip.id} 
                        className={`demo-clip-item ${selectedDemoId === clip.id ? 'selected' : ''}`}
                        onClick={() => handleDemoSelect(clip.id)}
                      >
                        <div className="clip-info">
                          <span className="clip-name">{clip.label}</span>
                          <span className="clip-details">{clip.filename}</span>
                        </div>
                        <div className="radio-check" />
                      </div>
                    ))}
                    {demoClips.length === 0 && (
                      <div className="empty-state">
                        <Clock size={24} />
                        <span>Loading demo clips from API...</span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Court Calibration Section */}
                <div className="calibration-container">
                  <h2 className="section-title">
                    <MapPin size={18} color="#ff5e3a" />
                    Manual Court Calibration
                  </h2>
                  <div className="calibration-layout">
                    <div 
                      className="calibration-canvas-wrapper" 
                      ref={calibrationWrapperRef}
                    >
                      {/* Live static poster / preview */}
                      <video 
                        className="calibration-video-preview"
                        src={selectedFile ? URL.createObjectURL(selectedFile) : `${API_BASE}/clips/${selectedDemoId === 'demo_rally_1' ? 'demo_rally_1.mp4' : 'sample_raw.mp4'}`}
                        muted
                      />

                      {/* Quad drawing overlay */}
                      <svg className="calibration-svg-overlay">
                        {/* Outer court quad */}
                        <polygon 
                          points={`
                            ${(calibrationPoints[0][0] / 640) * 100}%, ${(calibrationPoints[0][1] / 360) * 100}% 
                            ${(calibrationPoints[1][0] / 640) * 100}%, ${(calibrationPoints[1][1] / 360) * 100}% 
                            ${(calibrationPoints[3][0] / 640) * 100}%, ${(calibrationPoints[3][1] / 360) * 100}% 
                            ${(calibrationPoints[2][0] / 640) * 100}%, ${(calibrationPoints[2][1] / 360) * 100}%
                          `}
                          fill="rgba(16, 185, 129, 0.15)"
                          stroke="#10b981"
                          strokeWidth="2"
                        />
                        
                        {/* Net estimate line */}
                        <line 
                          x1={`${((calibrationPoints[0][0] + calibrationPoints[2][0]) / 2) / 640 * 100}%`}
                          y1={`${((calibrationPoints[0][1] + calibrationPoints[2][1]) / 2) / 360 * 100}%`}
                          x2={`${((calibrationPoints[1][0] + calibrationPoints[3][0]) / 2) / 640 * 100}%`}
                          y2={`${((calibrationPoints[1][1] + calibrationPoints[3][1]) / 2) / 360 * 100}%`}
                          stroke="#ff5e3a"
                          strokeWidth="1.5"
                          strokeDasharray="4"
                        />
                      </svg>

                      {/* Drag Handles */}
                      {calibrationPoints.map((pt, idx) => {
                        const labels = ['Top-Left', 'Top-Right', 'Bottom-Left', 'Bottom-Right'];
                        return (
                          <div 
                            key={idx}
                            className="calibration-handle"
                            style={{ 
                              left: `${(pt[0] / 640) * 100}%`, 
                              top: `${(pt[1] / 360) * 100}%` 
                            }}
                            onMouseDown={() => handleMouseDown(idx)}
                          >
                            <span className="handle-label">{labels[idx]}</span>
                          </div>
                        );
                      })}
                    </div>

                    <div className="calibration-instructions">
                      <div className="instruction-step">
                        <span className="step-num">1</span>
                        <p>Align the 4 handles directly over the **4 outermost corners** of the badminton singles court (baseline-sideline crossings).</p>
                      </div>
                      <div className="instruction-step">
                        <span className="step-num">2</span>
                        <p>The **dashed red line** represents the estimated net location. Verify it is centered correctly.</p>
                      </div>
                      <div className="instruction-step">
                        <span className="step-num">3</span>
                        <p>This homography calibration allows us to compute real-world metrics (meters covered, speeds) from camera pixels.</p>
                      </div>

                      <button 
                        className="btn-primary" 
                        onClick={handleAnalyze}
                        disabled={!selectedDemoId && !selectedFile}
                      >
                        <Play size={18} fill="#fff" />
                        Analyze Rally Clip
                      </button>
                    </div>
                  </div>
                </div>

              </div>
            )}

            {/* VIEW 2: LOADING PROGRESS STATE */}
            {isAnalyzing && (
              <div className="loading-card">
                <div className="spinner-container">
                  <div className="spinner-outer" />
                  <div className="spinner-inner" />
                </div>

                <div style={{ textAlign: 'center' }}>
                  <h2 style={{ fontSize: '1.2rem', marginBottom: '0.5rem' }}>Processing Badminton Rally</h2>
                  <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem' }}>AMD ROCm and PyTorch Pipeline executing...</p>
                </div>

                <div className="pipeline-status-list">
                  <div className={`pipeline-step-item ${pipelineStep === 'tracking' ? 'active' : (['calibration', 'hits', 'stats', 'routing', 'coaching'].includes(pipelineStep) ? 'completed' : 'pending')}`}>
                    <div className="step-left">
                      <span className="step-indicator">
                        {['calibration', 'hits', 'stats', 'routing', 'coaching'].includes(pipelineStep) ? (
                          <CheckCircle2 size={16} className="indicator-check" />
                        ) : <span className="indicator-dot" />}
                      </span>
                      <span className="step-label">Player Object Tracking (YOLOv8 + ByteTrack)</span>
                    </div>
                    <span className="step-status-text">
                      {['calibration', 'hits', 'stats', 'routing', 'coaching'].includes(pipelineStep) ? 'Done' : (pipelineStep === 'tracking' ? 'Processing' : 'Pending')}
                    </span>
                  </div>

                  <div className={`pipeline-step-item ${pipelineStep === 'calibration' ? 'active' : (['hits', 'stats', 'routing', 'coaching'].includes(pipelineStep) ? 'completed' : 'pending')}`}>
                    <div className="step-left">
                      <span className="step-indicator">
                        {['hits', 'stats', 'routing', 'coaching'].includes(pipelineStep) ? (
                          <CheckCircle2 size={16} className="indicator-check" />
                        ) : <span className="indicator-dot" />}
                      </span>
                      <span className="step-label">Court Homography Matrix Calibration</span>
                    </div>
                    <span className="step-status-text">
                      {['hits', 'stats', 'routing', 'coaching'].includes(pipelineStep) ? 'Done' : (pipelineStep === 'calibration' ? 'Processing' : 'Pending')}
                    </span>
                  </div>

                  <div className={`pipeline-step-item ${pipelineStep === 'hits' ? 'active' : (['stats', 'routing', 'coaching'].includes(pipelineStep) ? 'completed' : 'pending')}`}>
                    <div className="step-left">
                      <span className="step-indicator">
                        {['stats', 'routing', 'coaching'].includes(pipelineStep) ? (
                          <CheckCircle2 size={16} className="indicator-check" />
                        ) : <span className="indicator-dot" />}
                      </span>
                      <span className="step-label">Audio-Visual Hit Transient Alignment</span>
                    </div>
                    <span className="step-status-text">
                      {['stats', 'routing', 'coaching'].includes(pipelineStep) ? 'Done' : (pipelineStep === 'hits' ? 'Processing' : 'Pending')}
                    </span>
                  </div>

                  <div className={`pipeline-step-item ${pipelineStep === 'stats' ? 'active' : (['routing', 'coaching'].includes(pipelineStep) ? 'completed' : 'pending')}`}>
                    <div className="step-left">
                      <span className="step-indicator">
                        {['routing', 'coaching'].includes(pipelineStep) ? (
                          <CheckCircle2 size={16} className="indicator-check" />
                        ) : <span className="indicator-dot" />}
                      </span>
                      <span className="step-label">Compute Distance & Heatmap Density</span>
                    </div>
                    <span className="step-status-text">
                      {['routing', 'coaching'].includes(pipelineStep) ? 'Done' : (pipelineStep === 'stats' ? 'Processing' : 'Pending')}
                    </span>
                  </div>

                  <div className={`pipeline-step-item ${pipelineStep === 'routing' || pipelineStep === 'coaching' ? 'active' : 'pending'}`}>
                    <div className="step-left">
                      <span className="step-indicator">
                        <span className="indicator-dot" />
                      </span>
                      <span className="step-label">Hybrid Routing & AI Tactical Coaching Report</span>
                    </div>
                    <span className="step-status-text">
                      {pipelineStep === 'coaching' ? 'Invoking Gemma' : (pipelineStep === 'routing' ? 'Evaluating' : 'Pending')}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* VIEW 3: PIPELINE ANALYSIS RESULTS */}
            {analysisResult && (
              <div className="results-grid">
                
                {/* LEFT COLUMN: VIDEO AND STAT CARDS */}
                <div className="results-video-wrapper">
                  
                  {/* Absolute canvas over HTML5 video player */}
                  <div className="video-player-container">
                    <video 
                      ref={videoRef}
                      className="analysis-video"
                      src={`${API_BASE}${analysisResult.video_url}`}
                      controls
                      onPlay={handlePlay}
                      onPause={handlePause}
                    />
                    <canvas 
                      ref={overlayCanvasRef}
                      className="analysis-canvas-overlay"
                    />
                  </div>

                  {/* Routing Decision Badge Header */}
                  <div className="route-badge-card">
                    <div className="badge-group">
                      <span className="badge-title">Complexity Routing</span>
                      <span className="badge-complexity">Score: {analysisResult.routing.complexity_score}/10</span>
                    </div>
                    <div className={`routing-decision-indicator ${analysisResult.routing.routed_to}`}>
                      {analysisResult.routing.routed_to === 'gemma' ? (
                        <>
                          <Sparkles size={16} />
                          Escalated to Gemma (Fireworks)
                        </>
                      ) : (
                        <>
                          <HardDrive size={16} />
                          Local Template Summary Only
                        </>
                      )}
                    </div>
                  </div>

                  {/* High level stats grid */}
                  <div className="stats-cards-grid">
                    <div className="stat-card">
                      <div className="stat-icon-wrapper">
                        <Clock size={20} />
                      </div>
                      <div className="stat-body">
                        <span className="stat-label">Rally Duration</span>
                        <span className="stat-val">{analysisResult.metadata.duration}s</span>
                      </div>
                    </div>

                    <div className="stat-card">
                      <div className="stat-icon-wrapper">
                        <Layers size={20} />
                      </div>
                      <div className="stat-body">
                        <span className="stat-label">Racquet Hits</span>
                        <span className="stat-val">{analysisResult.stats.total_hits}</span>
                      </div>
                    </div>

                    <div className="stat-card">
                      <div className="stat-icon-wrapper">
                        <Activity size={20} />
                      </div>
                      <div className="stat-body">
                        <span className="stat-label">Average Pace</span>
                        <span className="stat-val">{analysisResult.stats.hit_frequency_per_sec} hits/s</span>
                      </div>
                    </div>

                    <div className="stat-card">
                      <div className="stat-icon-wrapper">
                        <TrendingUp size={20} />
                      </div>
                      <div className="stat-body">
                        <span className="stat-label">Total Distance</span>
                        <span className="stat-val">
                          {(analysisResult.stats.players.player_bottom.distance_covered_meters + 
                            analysisResult.stats.players.player_top.distance_covered_meters).toFixed(1)}m
                        </span>
                      </div>
                    </div>
                  </div>

                  <button 
                    className="btn-primary" 
                    style={{ background: '#24304d', color: '#f8fafc', border: '1px solid var(--border-color)', boxShadow: 'none' }}
                    onClick={() => {
                      setAnalysisResult(null);
                      // Clear tracking animation frame
                      if (animationFrameRef.current) {
                        cancelAnimationFrame(animationFrameRef.current);
                      }
                    }}
                  >
                    <RotateCcw size={18} />
                    Analyze Another Clip
                  </button>

                </div>

                {/* RIGHT COLUMN: HEATMAP, COMPARISON, AND COACH FEEDBACK */}
                <div className="results-analysis-wrapper">
                  
                  {/* Heatmap Card */}
                  <div className="heatmap-card">
                    <h2 className="section-title">
                      <MapPin size={18} color="#ff5e3a" />
                      Court Positional Heatmap
                    </h2>
                    <div className="court-visualization-container">
                      <canvas 
                        ref={heatmapCanvasRef}
                        className="badminton-court-heatmap-canvas"
                      />
                    </div>
                    <div className="heatmap-legend">
                      <span>Bottom Baseline</span>
                      <div className="legend-scale">
                        <span>Low Density</span>
                        <span className="legend-bar" />
                        <span>High Density</span>
                      </div>
                      <span>Top Baseline</span>
                    </div>
                  </div>

                  {/* Player Comparison Card */}
                  <div className="player-comparison-card">
                    <h2 className="section-title">
                      <TrendingUp size={18} color="#ff5e3a" />
                      Player Coverage Breakdown
                    </h2>
                    <div className="player-comparison-grid">
                      
                      {/* Player Bottom (Foreground) */}
                      <div className="comparison-column">
                        <div className="column-header bottom">
                          <span className="indicator-dot" style={{ backgroundColor: 'var(--primary)', width: '8px', height: '8px' }} />
                          Player Bottom
                        </div>
                        <div className="player-metric-row">
                          <span className="metric-name">Distance</span>
                          <span className="metric-val">{analysisResult.stats.players.player_bottom.distance_covered_meters}m</span>
                        </div>
                        <div className="player-metric-row">
                          <span className="metric-name">Avg Speed</span>
                          <span className="metric-val">{analysisResult.stats.players.player_bottom.average_speed_m_s} m/s</span>
                        </div>
                        <div className="player-metric-row">
                          <span className="metric-name">Side Bias (L/R)</span>
                          <span className="metric-val">
                            {analysisResult.stats.players.player_bottom.left_side_bias_pct}% / {analysisResult.stats.players.player_bottom.right_side_bias_pct}%
                          </span>
                        </div>
                        <div className="occupancy-bar-group">
                          <div className="occupancy-label-group">
                            <span>Forecourt: {analysisResult.stats.players.player_bottom.forecourt_occupancy_pct}%</span>
                            <span>Rearcourt: {analysisResult.stats.players.player_bottom.rearcourt_occupancy_pct}%</span>
                          </div>
                          <div className="bar-container">
                            <div 
                              className="bar-fill bottom-fore" 
                              style={{ width: `${analysisResult.stats.players.player_bottom.forecourt_occupancy_pct}%` }} 
                            />
                            <div 
                              className="bar-fill bottom-rear" 
                              style={{ width: `${analysisResult.stats.players.player_bottom.rearcourt_occupancy_pct}%` }} 
                            />
                          </div>
                        </div>
                      </div>

                      {/* Player Top (Background) */}
                      <div className="comparison-column">
                        <div className="column-header top">
                          <span className="indicator-dot" style={{ backgroundColor: 'var(--accent)', width: '8px', height: '8px' }} />
                          Player Top
                        </div>
                        <div className="player-metric-row">
                          <span className="metric-name">Distance</span>
                          <span className="metric-val">{analysisResult.stats.players.player_top.distance_covered_meters}m</span>
                        </div>
                        <div className="player-metric-row">
                          <span className="metric-name">Avg Speed</span>
                          <span className="metric-val">{analysisResult.stats.players.player_top.average_speed_m_s} m/s</span>
                        </div>
                        <div className="player-metric-row">
                          <span className="metric-name">Side Bias (L/R)</span>
                          <span className="metric-val">
                            {analysisResult.stats.players.player_top.left_side_bias_pct}% / {analysisResult.stats.players.player_top.right_side_bias_pct}%
                          </span>
                        </div>
                        <div className="occupancy-bar-group">
                          <div className="occupancy-label-group">
                            <span>Forecourt: {analysisResult.stats.players.player_top.forecourt_occupancy_pct}%</span>
                            <span>Rearcourt: {analysisResult.stats.players.player_top.rearcourt_occupancy_pct}%</span>
                          </div>
                          <div className="bar-container">
                            <div 
                              className="bar-fill top-fore" 
                              style={{ width: `${analysisResult.stats.players.player_top.forecourt_occupancy_pct}%` }} 
                            />
                            <div 
                              className="bar-fill top-rear" 
                              style={{ width: `${analysisResult.stats.players.player_top.rearcourt_occupancy_pct}%` }} 
                            />
                          </div>
                        </div>
                      </div>

                    </div>
                  </div>

                  {/* Gemma Feedback Panel */}
                  <div className="coaching-report-card">
                    <div className="report-header">
                      <h2 className="section-title" style={{ border: 'none', padding: 0 }}>
                        <Sparkles size={18} color="#ff5e3a" />
                        Tactical Coaching Report
                      </h2>
                      {analysisResult.routing.routed_to === 'gemma' && (
                        <div className="gemma-meta">
                          <Cpu size={12} />
                          Gemma AI • {analysisResult.routing.tokens_used} tokens
                        </div>
                      )}
                    </div>
                    <div className="coaching-markdown-content">
                      {parseMarkdown(analysisResult.routing.coaching_feedback)}
                    </div>
                  </div>

                </div>

              </div>
            )}

          </div>
        )}

        {/* TAB 2: ROUTER AND COST-EFFICIENCY DASHBOARD */}
        {activeTab === 'cost-dashboard' && (
          <div className="dashboard-view">
            
            <div className="dashboard-title-bar">
              <div>
                <h2>Router Cost & Efficiency Metrics</h2>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginTop: '0.25rem' }}>
                  Live cost containment logs from local template routing vs Gemma LLM escalation.
                </p>
              </div>
              <span className="badge-sdk" style={{ backgroundColor: 'rgba(16, 185, 129, 0.1)', borderColor: 'rgba(16, 185, 129, 0.3)', color: 'var(--secondary)' }}>
                Cost containment track
              </span>
            </div>

            {/* Dashboard Cards Row */}
            <div className="dashboard-stats-row">
              <div className="stat-card">
                <div className="stat-icon-wrapper" style={{ color: 'var(--accent)' }}>
                  <Video size={20} />
                </div>
                <div className="stat-body">
                  <span className="stat-label">Total Analysed Rallies</span>
                  <span className="stat-val">{dbStats.count}</span>
                </div>
              </div>

              <div className="stat-card">
                <div className="stat-icon-wrapper" style={{ color: 'var(--secondary)' }}>
                  <TrendingDown size={20} />
                </div>
                <div className="stat-body">
                  <span className="stat-label">Routed Locally (Free)</span>
                  <span className="stat-val">{dbStats.local}</span>
                </div>
              </div>

              <div className="stat-card">
                <div className="stat-icon-wrapper" style={{ color: 'var(--primary)' }}>
                  <Cpu size={20} />
                </div>
                <div className="stat-body">
                  <span className="stat-label">Escalated to Gemma</span>
                  <span className="stat-val">{dbStats.gemma}</span>
                </div>
              </div>

              <div className="stat-card">
                <div className="stat-icon-wrapper" style={{ color: '#eab308' }}>
                  <DollarSign size={20} />
                </div>
                <div className="stat-body">
                  <span className="stat-label">Est. API Cost Saved</span>
                  <span className="stat-val" style={{ color: '#eab308' }}>${dbStats.costSaved} USD</span>
                </div>
              </div>
            </div>

            {/* History Table Card */}
            <div className="dashboard-card">
              <h3 className="section-title" style={{ border: 'none', padding: 0 }}>
                <Clock size={18} color="#ff5e3a" />
                Pipeline Execution History
              </h3>

              <div className="history-table-wrapper">
                <table className="history-table">
                  <thead>
                    <tr>
                      <th>Rally ID</th>
                      <th>Timestamp</th>
                      <th>Rally Duration</th>
                      <th>Shots</th>
                      <th>Complexity Score</th>
                      <th>Routed Target</th>
                      <th>LLM Tokens Used</th>
                      <th>API Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboardHistory.map((item, idx) => (
                      <tr key={idx}>
                        <td style={{ fontFamily: 'monospace', fontWeight: 700 }}>{item.rally_id}</td>
                        <td>{new Date(item.timestamp * 1000).toLocaleString()}</td>
                        <td>{item.duration.toFixed(1)}s</td>
                        <td>{item.total_hits}</td>
                        <td>
                          <span style={{ fontWeight: 800 }}>{item.complexity_score}</span> / 10
                        </td>
                        <td>
                          <span className={`route-badge ${item.routed_to}`}>
                            {item.routed_to === 'gemma' ? <Sparkles size={10} /> : <HardDrive size={10} />}
                            {item.routed_to.toUpperCase()}
                          </span>
                        </td>
                        <td>{item.tokens_used !== null ? item.tokens_used : '-'}</td>
                        <td>{item.latency_ms !== null ? `${(item.latency_ms / 1000).toFixed(2)}s` : '-'}</td>
                      </tr>
                    ))}
                    {dashboardHistory.length === 0 && (
                      <tr>
                        <td colSpan="8">
                          <div className="empty-state">
                            <ShieldAlert className="empty-icon" />
                            <span>No processed rallies found. Run an analysis to populate the logs!</span>
                          </div>
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

          </div>
        )}

      </main>

      {/* FOOTER BAR */}
      <footer className="app-footer">
        <p>© 2026 AMD Developer Hackathon: ACT II Project. Containerized Sports Analytics Coach.</p>
        <div className="footer-links">
          <a href="#" className="footer-link">Documentation</a>
          <a href="#" className="footer-link">Track 1 Route Specs</a>
          <a href="#" className="footer-link">Source GitHub</a>
        </div>
      </footer>
    </div>
  );
}

export default App;
