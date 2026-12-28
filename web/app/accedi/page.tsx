'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import LogoStars from '../components/LogoStars';

const API_URL = "https://luna2-api.onrender.com";

export default function AccediPage() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [errore, setErrore] = useState('');
  const [inCaricamento, setInCaricamento] = useState(false);

  const recupera = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrore('');
    setInCaricamento(true);

    try {
      const r = await fetch(`${API_URL}/recupera-token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email }),
      });

      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Nessun profilo trovato');

      localStorage.setItem('luna2_token', d.access_token);
      localStorage.setItem('luna2_nome', d.nome || '');
      
      router.push('/sala');
    } catch (err: any) {
      setErrore(err.message || 'Errore di connessione');
    } finally {
      setInCaricamento(false);
    }
  };

  return (
    <div className="canvas">
      <div className="topbar">
        <Link href="/" className="back">← Home</Link>
        <div className="brand">✦ TUFELIA</div>
      </div>

      {/* LOGO GRANDE CON PUNTINI */}
      <div style={{ position: 'relative', width: '200px', height: '170px', margin: '18px auto 8px' }}>
        <LogoStars count={14} />
        <svg viewBox="0 0 220 190" width="200" height="170" aria-hidden="true" style={{ position: 'relative', zIndex: 1 }}>
          <polygon points="110,8 123,52 97,52" fill="#F5A623" />
          <polygon points="110,162 122,116 98,116" fill="#F5A623" />
          <polygon points="22,85 62,73 62,97" fill="#F5A623" />
          <polygon points="198,85 158,73 158,97" fill="#F5A623" />
          <path
            d="M72,85 C72,63 89,52 110,52 C131,52 148,63 148,85 C148,105 131,116 110,116 C103,116 95,114 88,110 L74,122 L79,105 C74,99 72,92 72,85 Z"
            fill="#0d1321"
            stroke="#F5A623"
            strokeWidth="2.5"
          />
          <g fill="#F5A623">
            <rect x="88" y="80" width="3.5" height="10" rx="1.5" />
            <rect x="95" y="74" width="3.5" height="22" rx="1.5" />
            <rect x="102" y="68" width="3.5" height="34" rx="1.5" />
            <rect x="109" y="64" width="3.5" height="42" rx="1.5" />
            <rect x="116" y="70" width="3.5" height="30" rx="1.5" />
            <rect x="123" y="76" width="3.5" height="18" rx="1.5" />
            <rect x="130" y="81" width="3.5" height="8" rx="1.5" />
          </g>
          <text
            x="110"
            y="182"
            textAnchor="middle"
            fill="#F5A623"
            fontFamily="Cinzel, Georgia, serif"
            fontSize="22"
            letterSpacing="6"
            fontWeight="700"
          >
            TUFELIA
          </text>
        </svg>
      </div>

      <h1 style={{ fontFamily: 'Georgia, serif', fontSize: '22px', fontWeight: 400, textAlign: 'center', marginBottom: '6px' }}>
        Bentornato
      </h1>
      <p style={{ textAlign: 'center', fontSize: '12px', color: 'var(--text-dim)', marginBottom: '22px' }}>
        Inserisci la tua email per rientrare nella tua sala.
      </p>

      <form onSubmit={recupera}>
        <div className="field">
          <label>Email</label>
          <input 
            type="email" 
            value={email} 
            onChange={e => setEmail(e.target.value)} 
            required 
            placeholder="La tua email" 
            style={{ width: '100%', padding: '12px', borderRadius: '8px', border: '1px solid rgba(245,166,35,0.25)', background: 'rgba(255,255,255,0.03)', color: 'var(--text)', fontSize: '14px' }}
          />
        </div>

        {errore && <div className="error" style={{ marginTop: '16px' }}>{errore}</div>}

        <button type="submit" disabled={inCaricamento} className="cta" style={{ marginTop: '24px', width: '100%' }}>
          {inCaricamento ? 'Ricerca in corso...' : 'Rientra nella tua sala'}
        </button>
      </form>

      <p style={{ textAlign: 'center', fontSize: '13px', color: 'var(--text-dim)', marginTop: '20px' }}>
        Non hai un account? <Link href="/form" style={{ color: '#F5A623' }}>Iscriviti qui</Link>
      </p>

      <div className="footer">
        <Link href="/privacy">Privacy</Link>·
        <Link href="/disclaimer">Disclaimer</Link>·
        <Link href="/faq">FAQ</Link>
      </div>
    </div>
  );
}
