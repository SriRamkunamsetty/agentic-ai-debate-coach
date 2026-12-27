"use client";

import Link from 'next/link';
import HeroTerminal from '../components/HeroTerminal';

export default function Home() {
  return (
    <div className="watermark-container" style={{ position: 'relative' }}>
      {/* Soft Ambient Aurora Glow Orbs */}
      <div style={{
        position: 'absolute',
        top: '5%',
        right: '10%',
        width: '450px',
        height: '450px',
        background: 'radial-gradient(circle, rgba(168, 85, 247, 0.22) 0%, rgba(99, 102, 241, 0.12) 50%, transparent 70%)',
        borderRadius: '50%',
        filter: 'blur(60px)',
        zIndex: 0,
        pointerEvents: 'none'
      }} />
      <div style={{
        position: 'absolute',
        top: '25%',
        left: '5%',
        width: '380px',
        height: '380px',
        background: 'radial-gradient(circle, rgba(56, 189, 248, 0.2) 0%, rgba(99, 102, 241, 0.08) 50%, transparent 70%)',
        borderRadius: '50%',
        filter: 'blur(50px)',
        zIndex: 0,
        pointerEvents: 'none'
      }} />

      {/* Hero Section */}
      <section className="hero-section" style={{ position: 'relative', zIndex: 1 }}>
        <div className="hero-copy-enter">
          <div className="badge-red-pill">
            <span className="badge-dot"></span> AGENTIC REASONING ENGINE v4.3
          </div>
          
          <h1 className="hero-title">
            Win the<br />
            <span className="red">Argument.</span>
          </h1>

          <p className="hero-subtitle">
            The world's first agentic AI platform for high-stakes rhetoric. Detect fallacies in real-time. Simulate world-class opponents. Master the podium.
          </p>

          <div className="hero-cta-group">
            <Link href="/simulation" className="btn btn-red" style={{ padding: '0.85rem 2rem', fontSize: '0.92rem' }}>
              Start Simulation
            </Link>
            <Link href="/dashboard" className="btn btn-login" style={{ padding: '0.85rem 2rem', fontSize: '0.92rem' }}>
              View Analytics
            </Link>
          </div>
        </div>

        {/* Live Animated Hero Terminal */}
        <HeroTerminal />
      </section>

      {/* The Analysis Suite Grid Section */}
      <section className="section-container" id="engines">
        <div className="section-header">
          <div>
            <div className="badge-red-pill">AGENTIC CAPABILITIES</div>
            <h2 className="section-title">The Analysis Suite</h2>
          </div>
          <div className="font-mono text-muted" style={{ fontSize: '0.85rem' }}>[8 CORE MODULES]</div>
        </div>

        <div className="modules-grid">
          {[
            { num: '01/08', title: 'Argument Mining', desc: 'Automatic extraction of claims and evidence from live speech or text streams.', icon: '🔍' },
            { num: '02/08', title: 'Logic Audit', desc: 'Detects ad hominem, straw man, and 19 logical fallacies in real-time.', icon: '⚖️' },
            { num: '03/08', title: 'Rebuttal Gen', desc: 'Generates evidence-backed counterpoints using diverse agentic opponent personas.', icon: '⚡' },
            { num: '04/08', title: 'Vocal Metrics', desc: 'Analyzes cadence, filler words, clarity, and confidence with real-time mic streaming.', icon: '🎙️' },
            { num: '05/08', title: 'Simulation Engine', desc: 'Engage with LLM-driven opponents across five international debate formats.', icon: '🤖' },
            { num: '06/08', title: 'Scoring Model', desc: 'Weighted assessment of argument quality, logic, rebuttal, and communication.', icon: '📊' },
            { num: '07/08', title: 'Coaching Engine', desc: 'Personalized feedback, skill gap analysis, and tailored rhetorical drills.', icon: '🎯' },
            { num: '08/08', title: 'Analytics Suite', desc: 'Learner, coach, educator, and admin dashboards with full progress telemetry.', icon: '📈' },
          ].map((mod) => (
            <div key={mod.num} className="module-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                <span className="module-num">{mod.num}</span>
                <span style={{ fontSize: '1.25rem' }}>{mod.icon}</span>
              </div>
              <h3 className="module-title">{mod.title}</h3>
              <p className="module-desc">{mod.desc}</p>
              <div className="module-line"></div>
            </div>
          ))}
        </div>
      </section>

      {/* Weighted Performance Scoring Bar */}
      <section className="section-container" style={{ paddingTop: 0 }}>
        <div className="scoring-bar">
          <div className="score-item">
            <div className="score-val">30%</div>
            <div className="score-lbl">Argument Quality</div>
          </div>
          <div className="score-item">
            <div className="score-val">20%</div>
            <div className="score-lbl">Evidence Use</div>
          </div>
          <div className="score-item">
            <div className="score-val">20%</div>
            <div className="score-lbl">Logical Consistency</div>
          </div>
          <div className="score-item">
            <div className="score-val">15%</div>
            <div className="score-lbl">Rebuttal Depth</div>
          </div>
          <div className="score-item">
            <div className="score-val">15%</div>
            <div className="score-lbl">Delivery & Prosody</div>
          </div>
        </div>
      </section>

      {/* Platform Architecture & About Section */}
      <section className="section-container" id="about" style={{ paddingTop: '1rem' }}>
        <div className="section-header">
          <div>
            <div className="badge-red-pill">ARCHITECTURE & MISSION</div>
            <h2 className="section-title">About LOGOS.AI</h2>
          </div>
          <Link href="/about" className="font-mono text-muted" style={{ fontSize: '0.85rem', textDecoration: 'underline' }}>
            [READ FULL SPECIFICATION ➔]
          </Link>
        </div>

        <div className="glass-card" style={{ padding: '2rem', marginBottom: '1.5rem', borderLeft: '4px solid #4f46e5' }}>
          <p style={{ fontSize: '1.05rem', color: '#334155', lineHeight: 1.7 }}>
            <strong>LOGOS.AI</strong> is the world&apos;s first production-grade agentic debate coach and speech analytics platform. Powered by <strong>Stephen Toulmin&apos;s analytical argument model</strong>, a <strong>3-Judge WSDC/BP championship adjudication swarm</strong> (Matter, Manner, Method), and <strong>distributed real-time speech prosody engines</strong>, LOGOS.AI transforms rhetorical persuasion into an accessible, data-driven discipline.
          </p>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
          <div className="module-card">
            <span style={{ fontSize: '1.5rem' }}>📐</span>
            <h3 className="module-title" style={{ marginTop: '0.5rem' }}>Toulmin Argument Engine</h3>
            <p className="module-desc">Extracts Claims, Grounds, Warrants, Backing, Qualifiers, and Rebuttals with interactive directed graphs.</p>
          </div>
          <div className="module-card">
            <span style={{ fontSize: '1.5rem' }}>⚖️</span>
            <h3 className="module-title" style={{ marginTop: '0.5rem' }}>3-Judge WSDC Swarm</h3>
            <p className="module-desc">Simulates Matter, Manner, and Method judging criteria producing standardized 60-90 scale ballots.</p>
          </div>
          <div className="module-card">
            <span style={{ fontSize: '1.5rem' }}>⚡</span>
            <h3 className="module-title" style={{ marginTop: '0.5rem' }}>19-Fallacy Taxonomy</h3>
            <p className="module-desc">Continuous LLM &amp; deterministic classification across 19 cognitive traps and rhetorical fallacies.</p>
          </div>
          <div className="module-card">
            <span style={{ fontSize: '1.5rem' }}>🚀</span>
            <h3 className="module-title" style={{ marginTop: '0.5rem' }}>Distributed Cloud DevOps</h3>
            <p className="module-desc">Celery + Redis asynchronous tasks, Prometheus telemetry, Alembic migrations, and Kubernetes autoscaling.</p>
          </div>
        </div>
      </section>

      {/* Onboarding & Personas Section */}
      <section className="section-container" style={{ textAlign: 'center', padding: '4rem 3rem 6rem' }}>
        <h2 className="font-display" style={{ fontSize: 'clamp(2rem, 4vw, 3.2rem)', fontWeight: '900', marginBottom: '2.5rem' }}>
          Ready for the Podium?
        </h2>

        <div className="persona-grid" style={{ textAlign: 'left' }}>
          <div className="persona-card">
            <div style={{ fontSize: '1.5rem', marginBottom: '0.5rem' }}>🎓</div>
            <h3 className="persona-card-title">Learner</h3>
            <p className="persona-card-desc">Master critical thinking, conquer logical fallacies, and gain real-time vocal feedback.</p>
          </div>

          <div className="persona-card">
            <div style={{ fontSize: '1.5rem', marginBottom: '0.5rem' }}>🏆</div>
            <h3 className="persona-card-title">Debate Coach</h3>
            <p className="persona-card-desc">Mentor students with structured analytics, drill rubrics, and automated logic audits.</p>
          </div>

          <div className="persona-card">
            <div style={{ fontSize: '1.5rem', marginBottom: '0.5rem' }}>🏛️</div>
            <h3 className="persona-card-title">Educator</h3>
            <p className="persona-card-desc">Monitor classroom progress, assign standardized debate topics, and track mastery.</p>
          </div>

          <Link href="/simulation" className="btn btn-red" style={{ height: '100%', fontSize: '1.05rem', justifyContent: 'center', borderRadius: '20px' }}>
            Get Started Now →
          </Link>
        </div>
      </section>
    </div>
  );
}
