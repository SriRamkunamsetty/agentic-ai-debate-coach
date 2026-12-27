"use client";

import { useEffect, useRef, useState } from 'react';

const SCENARIOS = [
  {
    persona: 'The Contrarian',
    input: '"Either we restrict AI completely or society collapses."',
    audit: 'False Dilemma detected in premise #1',
    badgeTitle: 'False Dilemma',
    rebuttal: 96.4,
    confidence: 89.2,
    impact: 'High Impact',
  },
  {
    persona: 'The Academic',
    input: '"So you want to abolish every safety audit we have?"',
    audit: 'Straw Man distortion detected in premise #1',
    badgeTitle: 'Straw Man',
    rebuttal: 98.4,
    confidence: 92.1,
    impact: 'Decisive Clash',
  },
  {
    persona: 'The Strategist',
    input: '"Everyone knows this policy always fails everywhere."',
    audit: 'Hasty Generalization flagged in claim #1',
    badgeTitle: 'Hasty Generalization',
    rebuttal: 94.8,
    confidence: 87.6,
    impact: 'Strong Counter',
  },
];

const WAVE_HEIGHTS = [10, 18, 8, 26, 14, 28, 12, 20, 24, 11, 22, 17, 9, 25, 14, 27, 11, 19, 13, 21];

function useAnimatedNumber(target, duration = 700) {
  const [value, setValue] = useState(target);
  const fromRef = useRef(target);

  useEffect(() => {
    const startVal = fromRef.current;
    const diff = target - startVal;
    if (Math.abs(diff) < 0.05) {
      setValue(target);
      fromRef.current = target;
      return undefined;
    }
    let frameId = null;
    const startTime = performance.now();
    const tick = (now) => {
      const t = Math.min(1, (now - startTime) / duration);
      // Ease-out cubic
      const eased = 1 - Math.pow(1 - t, 3);
      const next = startVal + diff * eased;
      setValue(next);
      if (t < 1) {
        frameId = requestAnimationFrame(tick);
      } else {
        fromRef.current = target;
      }
    };
    frameId = requestAnimationFrame(tick);
    return () => {
      if (frameId) cancelAnimationFrame(frameId);
    };
  }, [target, duration]);

  return value;
}

export default function HeroTerminal() {
  const [scenarioIndex, setScenarioIndex] = useState(0);
  const [typedInput, setTypedInput] = useState('');
  const [phase, setPhase] = useState('typing'); // 'boot' | 'typing' | 'auditing' | 'scored'
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, active: false });

  const scenario = SCENARIOS[scenarioIndex];
  const displayRebuttal = useAnimatedNumber(phase === 'scored' ? scenario.rebuttal : 0, 820);
  const displayConfidence = useAnimatedNumber(phase === 'scored' ? scenario.confidence : 0, 860);

  // Cycle through live debate audit scenarios smoothly
  useEffect(() => {
    let cancelled = false;
    let charTimer = null;
    const timeouts = [];

    const schedule = (fn, ms) => {
      const id = setTimeout(() => {
        if (!cancelled) fn();
      }, ms);
      timeouts.push(id);
    };

    setTypedInput('');
    setPhase('typing');

    const fullText = scenario.input;
    let i = 0;
    charTimer = setInterval(() => {
      if (cancelled) return;
      i += 1;
      setTypedInput(fullText.slice(0, i));
      if (i >= fullText.length) {
        clearInterval(charTimer);
        setPhase('auditing');
        schedule(() => {
          setPhase('scored');
          schedule(() => {
            setScenarioIndex((prev) => (prev + 1) % SCENARIOS.length);
          }, 3400);
        }, 700);
      }
    }, 28);

    return () => {
      cancelled = true;
      if (charTimer) clearInterval(charTimer);
      timeouts.forEach(clearTimeout);
    };
  }, [scenarioIndex, scenario.input]);

  const handleMouseMove = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({ rx: -py * 4.5, ry: px * 4.5, active: true });
  };

  const handleMouseLeave = () => {
    setTilt({ rx: 0, ry: 0, active: false });
  };

  return (
    <div
      className="hero-terminal-stage"
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      <div
        className="hero-terminal-tilt"
        style={{
          transform: `perspective(1200px) rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
          transition: tilt.active
            ? 'transform 0.14s ease-out'
            : 'transform 0.65s cubic-bezier(0.22, 1, 0.36, 1)',
        }}
      >
        {/* Top-right floating Fallacy Badge (synchronized, zero title overlap) */}
        <div
          key={`fallacy-${scenarioIndex}`}
          className={`hero-float-badge hero-float-top ${phase === 'scored' || phase === 'auditing' ? 'is-alert' : ''}`}
        >
          <span className="hero-badge-icon" aria-hidden="true">⚖️</span>
          <div>
            <div className="hero-badge-eyebrow is-rose">
              {phase === 'typing' ? 'SCANNING CLAIM' : 'FALLACY DETECTED'}
            </div>
            <div className="hero-badge-value">
              {phase === 'typing' ? 'Analyzing logic…' : `${scenario.badgeTitle} Detected`}
            </div>
          </div>
        </div>

        {/* Bottom-left floating Rebuttal Strength Badge */}
        <div className="hero-float-badge hero-float-bottom">
          <span className="hero-live-ping" aria-hidden="true">
            <span className="hero-live-ping-ring" />
            <span className="hero-live-ping-dot" />
          </span>
          <div>
            <div className="hero-badge-eyebrow">REBUTTAL STRENGTH</div>
            <div className="hero-badge-value">
              {phase === 'scored' ? `${displayRebuttal.toFixed(1)}% · ${scenario.impact}` : 'Calibrating…'}
            </div>
          </div>
        </div>

        {/* Obsidian Glass Terminal Card */}
        <div className="terminal-window hero-terminal-card">
          <div className="terminal-sheen" aria-hidden="true" />

          <div className="terminal-header hero-terminal-header">
            <div className="terminal-dots">
              <span className="dot dot-red" />
              <span className="dot dot-yellow" />
              <span className="dot dot-green" />
            </div>
            <div className="hero-term-meta">
              <span className={`hero-term-status ${phase === 'scored' ? 'is-ready' : 'is-busy'}`}>
                <span className="hero-term-status-dot" />
                {phase === 'typing' ? 'LISTENING' : phase === 'auditing' ? 'AUDITING' : 'LIVE READY'}
              </span>
              <span className="terminal-title">SIMULATION_ENGINE</span>
            </div>
          </div>

          <div className="terminal-body hero-terminal-body">
            <div className="terminal-line hero-line-in" style={{ animationDelay: '0.05s' }}>
              <span className="line-num">&gt;&gt;</span>
              <span className="text-muted">Initiating Agentic Engine v4.3...</span>
            </div>
            <div className="terminal-line hero-line-in" style={{ animationDelay: '0.18s' }}>
              <span className="line-num">&gt;&gt;</span>
              <span className="text-muted">Loading rhetorical frameworks...</span>
            </div>
            <div className="terminal-line hero-line-in" style={{ animationDelay: '0.3s' }}>
              <span className="line-num">&gt;&gt;</span>
              <span className="text-purple">Opponent Model: {scenario.persona}</span>
            </div>

            <div style={{ height: '0.55rem' }} />

            <div className="terminal-line hero-io-line">
              <span className="text-cyan hero-label-nowrap">User Input:</span>
              <span className="hero-typed-text">
                {typedInput}
                <span className="hero-cursor" aria-hidden="true" />
              </span>
            </div>

            <div
              className={`terminal-line hero-audit-line ${phase === 'auditing' || phase === 'scored' ? 'is-shown' : ''}`}
            >
              <span className="text-red hero-label-nowrap">[AUDIT]</span>
              <span className="text-red">
                {phase === 'auditing' ? 'Checking 19 fallacy patterns…' : scenario.audit}
              </span>
            </div>

            {/* Animated Metrics Panel */}
            <div className="hero-metrics-box">
              <div>
                <div className="hero-metric-lbl">Rebuttal Strength:</div>
                <div className="hero-metric-val is-emerald">
                  {displayRebuttal.toFixed(1)}%
                </div>
                <div className="hero-metric-track">
                  <div
                    className="hero-metric-fill is-emerald"
                    style={{ transform: `scaleX(${Math.max(0, Math.min(1, displayRebuttal / 100))})` }}
                  />
                </div>
              </div>
              <div>
                <div className="hero-metric-lbl">Confidence Score:</div>
                <div className="hero-metric-val is-sky">
                  {displayConfidence.toFixed(1)} / 100
                </div>
                <div className="hero-metric-track">
                  <div
                    className="hero-metric-fill is-sky"
                    style={{ transform: `scaleX(${Math.max(0, Math.min(1, displayConfidence / 100))})` }}
                  />
                </div>
              </div>
            </div>

            {/* Living Organic Audio Waveform Equalizer */}
            <div
              className={`hero-waveform ${phase === 'typing' || phase === 'auditing' ? 'is-energetic' : ''}`}
              aria-hidden="true"
            >
              {WAVE_HEIGHTS.map((h, i) => (
                <span
                  key={i}
                  className="hero-wave-bar"
                  style={{
                    height: `${h}px`,
                    animationDelay: `${(i * 0.08).toFixed(2)}s`,
                    animationDuration: `${(1.1 + (i % 5) * 0.22).toFixed(2)}s`,
                  }}
                />
              ))}
            </div>

            {/* Scenario Indicator Dots */}
            <div className="hero-scenario-dots" role="tablist" aria-label="Preview scenarios">
              {SCENARIOS.map((s, idx) => (
                <button
                  key={s.badgeTitle}
                  type="button"
                  role="tab"
                  aria-selected={idx === scenarioIndex}
                  aria-label={`Preview ${s.badgeTitle} scenario`}
                  className={`hero-scenario-dot ${idx === scenarioIndex ? 'is-active' : ''}`}
                  onClick={() => setScenarioIndex(idx)}
                />
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
