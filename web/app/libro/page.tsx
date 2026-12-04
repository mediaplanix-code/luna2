'use client';

import { useState, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';

const STRIPE_PAYMENT_LINK = "https://buy.stripe.com/test_28E3cx0KkcxV2lB4Bqe3e01";

function LibroContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [nome, setNome] = useState('');
  const [token, setToken] = useState<string | null>(null);
  const [errore, setErrore] = useState('');
  const [inCaricamento, setInCaricamento] = useState(true);
  const [bloccato, setBloccato] = useState(false);

  useEffect(() => {
    // CONTROLLO STAGIONALE
    const now = new Date();
    const currentMonth = now.getMonth();
    const isBookSeason = [10, 11, 0].includes(currentMonth);
    
    if (!isBookSeason) {
      // Fuori stagione: riporta alla sala
      router.push('/sala');
      return;
    }

    const n = localStorage.getItem('luna2_nome');
    if (n) setNome(n);
    const t = localStorage.getItem('luna2_token');
    if (!t) { router.push('/form'); return; }
    setToken(t);
    setInCaricamento(false);
  }, [router]);

  const acquista = () => {
    if (!token) return;
    window.location.href = STRIPE_PAYMENT_LINK;
  };

  if (inCaricamento) {
    return <div className="canvas"><div className="topbar"><div className="brand">✦ TUFELIA</div></div><p style={{ textAlign: 'center', marginTop: '40px', color: 'var(--text-dim)' }}>Caricamento...</p></div>;
  }

  // Calcolo dinamico dell'anno
  const now = new Date();
  const currentMonth = now.getMonth();
  const currentYear = now.getFullYear();
  const bookYear = currentMonth === 0 ? currentYear : currentYear + 1;

  return (
    <div className="canvas">
      <div className="topbar">
        <Link href="/sala" className="back">← Indietro</Link>
        <div className="brand">✦ TUFELIA</div>
      </div>

      <h1 style={{ fontFamily: 'Georgia, serif', fontSize: '24px', fontWeight: 400, textAlign: 'center', marginBottom: '6px' }}>
        Il Cielo di {nome || 'te'} {bookYear}
      </h1>
      <p style={{ textAlign: 'center', fontSize: '13px', color: 'var(--text-dim)', marginBottom: '22px' }}>
        Un libro astrologico scritto solo per te.
      </p>

      <div style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(245,166,35,0.2)', borderRadius: '10px', padding: '30px 20px', marginBottom: '20px', textAlign: 'center' }}>
        <p style={{ fontSize: '15px', color: 'var(--text)', marginBottom: '10px', fontStyle: 'italic' }}>
          "Un viaggio nel tuo {bookYear}, tra pianeti, case, transiti e previsioni mese per mese."
        </p>
        <p style={{ fontSize: '14px', color: 'var(--text-dim)', marginBottom: '30px' }}>
          Il tuo libro è un'opera unica, creata analizzando la tua carta natale e i tuoi transiti personali.
        </p>
        
        <button onClick={acquista} className="cta" style={{ fontSize: '16px', padding: '16px 32px', margin: '0 auto', display: 'inline-block' }}>
          Acquista il tuo libro
        </button>
        
        <p style={{ fontSize: '12px', color: 'var(--text-dim)', marginTop: '16px' }}>
          Dopo il pagamento, riceverai il libro via email entro 3 ore.
        </p>
      </div>

      <div className="footer" style={{ marginTop: '40px' }}>
        <Link href="/privacy">Privacy</Link>·
        <Link href="/disclaimer">Disclaimer</Link>·
        <Link href="/faq">?</Link>
      </div>
    </div>
  );
}

export default function LibroPage() {
  return (
    <Suspense fallback={<div className="canvas"><p style={{ textAlign: 'center', marginTop: '40px' }}>Caricamento...</p></div>}>
      <LibroContent />
    </Suspense>
  );
}
