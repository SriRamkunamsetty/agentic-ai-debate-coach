"use client";

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { API_BASE } from '../lib/api';

export default function Footer() {
  const apiOrigin = API_BASE.replace(/\/api\/v1\/?$/, '');
  const docsUrl = `${apiOrigin}/docs`;
  const [statusLabel, setStatusLabel] = useState('CHECKING…');
  const [statusColor, setStatusColor] = useState('#64748b');

  useEffect(() => {
    let active = true;
    fetch(`${apiOrigin}/health`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error('unhealthy'))))
      .then((data) => {
        if (!active) return;
        const llm = data.llm_configured_providers?.length
          ? ` · LLM: ${data.llm_configured_providers.join('/')}`
          : '';
        setStatusLabel(`API ${String(data.status || 'online').toUpperCase()}${llm}`);
        setStatusColor(data.status === 'healthy' ? '#059669' : '#d97706');
      })
      .catch(() => {
        if (!active) return;
        setStatusLabel('API OFFLINE');
        setStatusColor('#dc2626');
      });
    return () => {
      active = false;
    };
  }, [apiOrigin]);

  return (
    <footer className="footer">
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', fontWeight: 'bold', color: 'var(--text-primary)' }}>
        <img
          src="/logo.png"
          alt="LOGOS.AI"
          style={{ width: '22px', height: '22px', borderRadius: '6px', objectFit: 'cover' }}
        />
        <span>LOGOS.AI</span>
      </div>
      <div>© 2026 RHETORICAL INTELLIGENCE SYSTEMS. ALL RIGHTS RESERVED.</div>
      <div style={{ display: 'flex', gap: '1.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <Link href="/about">ABOUT</Link>
        <Link href="/arena">ARENA</Link>
        <Link href="/drills">DRILLS</Link>
        <a href={docsUrl} target="_blank" rel="noreferrer">API_DOCS</a>
        <span style={{ color: statusColor, fontWeight: 700 }}>● {statusLabel}</span>
      </div>
    </footer>
  );
}
