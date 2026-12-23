'use client';

import { useEffect, useState } from 'react';

type Star = {
  top: number;
  left: number;
  size: number;
  opacity: number;
  delay: number;
  duration: number;
  gold: boolean;
};

export default function Starfield({ count = 42 }: { count?: number }) {
  const [stars, setStars] = useState<Star[]>([]);

  useEffect(() => {
    const generated: Star[] = Array.from({ length: count }).map(() => {
      const size = Math.random() < 0.7 ? 1 : Math.random() < 0.9 ? 1.5 : 2;
      return {
        top: Math.random() * 100,
        left: Math.random() * 100,
        size,
        opacity: 0.18 + Math.random() * 0.32,
        delay: Math.random() * 6,
        duration: 8 + Math.random() * 10,
        gold: Math.random() < 0.25,
      };
    });
    setStars(generated);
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
        background:
          'radial-gradient(circle at 50% 20%, rgba(24,35,60,0.9) 0%, rgba(13,19,33,1) 70%)',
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
            animation: `twinkle ${s.duration}s ease-in-out ${s.delay}s infinite`,
          }}
        />
      ))}
      <style jsx>{`
        @keyframes twinkle {
          0%, 100% { opacity: 0.15; }
          50% { opacity: 0.55; }
        }
        @media (prefers-reduced-motion: reduce) {
          span { animation: none !important; }
        }
      `}</style>
    </div>
  );
}
