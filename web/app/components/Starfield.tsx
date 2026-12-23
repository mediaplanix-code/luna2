'use client';

import { useMemo } from 'react';

type Star = {
  top: number;
  left: number;
  size: number;
  opacity: number;
  delay: number;
  duration: number;
  drift: number;
  gold: boolean;
};

function seededRandom(seed: number) {
  const x = Math.sin(seed * 99991) * 10000;
  return x - Math.floor(x);
}

export default function Starfield({ count = 42 }: { count?: number }) {
  const stars = useMemo<Star[]>(() => {
    return Array.from({ length: count }).map((_, i) => {
      const r1 = seededRandom(i + 1);
      const r2 = seededRandom(i + 101);
      const r3 = seededRandom(i + 201);
      const size = r1 < 0.7 ? 1 : r1 < 0.9 ? 1.5 : 2;
      return {
        top: r2 * 100,
        left: r3 * 100,
        size,
        opacity: 0.18 + r1 * 0.35,
        delay: r2 * 8,
        duration: 5 + r3 * 7,
        drift: (r1 - 0.5) * 8,
        gold: r3 < 0.25,
      };
    });
  }, [count]);

  return (
    <div
      aria-hidden="true"
      style={{
        position: 'absolute',
        inset: 0,
        overflow: 'hidden',
        pointerEvents: 'none',
        zIndex: 0,
        background: 'radial-gradient(circle at 50% 18%, #121a2e 0%, #0d1321 65%)',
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
            boxShadow: s.size >= 1.5 ? `0 0 ${s.size * 3}px rgba(245,166,35,0.35)` : 'none',
            animation: `twinkle ${s.duration}s ease-in-out ${s.delay}s infinite, drift ${s.duration * 2}s ease-in-out ${s.delay}s infinite`,
            ['--drift' as any]: `${s.drift}px`,
          }}
        />
      ))}
      <style jsx>{`
        @keyframes twinkle {
          0%, 100% { opacity: 0.12; }
          50% { opacity: 0.6; }
        }
        @keyframes drift {
          0%, 100% { transform: translate3d(0, 0, 0); }
          50% { transform: translate3d(var(--drift, 0px), -4px, 0); }
        }
        @media (prefers-reduced-motion: reduce) {
          span { animation: none !important; }
        }
      `}</style>
    </div>
  );
}
