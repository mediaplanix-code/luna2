'use client';

import { useMemo } from 'react';

type Star = {
  top: number;
  left: number;
  size: number;
  opacity: number;
  delay: number;
  duration: number;
  gold: boolean;
};

function seededRandom(seed: number) {
  const x = Math.sin(seed * 99991) * 10000;
  return x - Math.floor(x);
}

export default function LogoStars({ count = 14 }: { count?: number }) {
  const stars = useMemo<Star[]>(() => {
    return Array.from({ length: count }).map((_, i) => {
      const r1 = seededRandom(i + 1);
      const r2 = seededRandom(i + 101);
      const r3 = seededRandom(i + 201);
      const size = r1 < 0.75 ? 1 : r1 < 0.95 ? 1.5 : 2;
      return {
        top: 6 + r2 * 88,
        left: 6 + r3 * 88,
        size,
        opacity: 0.18 + r1 * 0.35,
        delay: r2 * 1.8,              // prima era * 5
        duration: 1.6 + r3 * 1.6,     // prima era 4 + r3 * 5
        gold: r3 < 0.35,
      };
    });
  }, [count]);

  return (
    <div
      aria-hidden="true"
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        overflow: 'visible',
      }}
    >
      {stars.map((s, i) => (
        <span
          key={i}
          style={{
            position: 'absolute',
            top: `${s.top}%`,
            left: `${s.left}%`,
            width: `${s.size}px`,
            height: `${s.size}px`,
            borderRadius: '50%',
            background: s.gold ? '#e2c792' : '#f5f0e6',
            opacity: s.opacity,
            boxShadow: s.size >= 1.5 ? `0 0 ${s.size * 3}px rgba(245,166,35,0.4)` : 'none',
            animation: `twinkleLogo ${s.duration}s ease-in-out ${s.delay}s infinite`,
          }}
        />
      ))}
      <style jsx>{`
        @keyframes twinkleLogo {
          0%, 100% { opacity: 0.12; }
          50% { opacity: 0.85; }
        }
        @media (prefers-reduced-motion: reduce) {
          span { animation: none !important; }
        }
      `}</style>
    </div>
  );
}
