"use client";

import { useEffect } from 'react';
import { usePathname } from 'next/navigation';

const REVEAL_SELECTOR = [
  '.section-header',
  '.module-card',
  '.score-item',
  '.persona-card',
  '.scoring-bar',
].join(', ');

export default function PageMotion({ children }) {
  const pathname = usePathname();

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    const elements = Array.from(document.querySelectorAll(REVEAL_SELECTOR));
    if (!elements.length) return undefined;

    if (reduced || typeof IntersectionObserver === 'undefined') {
      elements.forEach((el) => el.classList.add('is-revealed'));
      return undefined;
    }

    elements.forEach((el, idx) => {
      el.classList.add('motion-reveal');
      el.style.setProperty('--reveal-delay', `${Math.min(idx % 6, 5) * 55}ms`);
      const rect = el.getBoundingClientRect();
      if (rect.top < window.innerHeight * 0.92) {
        el.classList.add('is-revealed');
      }
    });

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-revealed');
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: '0px 0px -24px 0px' }
    );

    elements.forEach((el) => {
      if (!el.classList.contains('is-revealed')) observer.observe(el);
    });

    return () => observer.disconnect();
  }, [pathname]);

  return (
    <div key={pathname} className="page-route-enter">
      {children}
    </div>
  );
}
