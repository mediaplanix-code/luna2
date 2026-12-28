import Link from 'next/link';
import Accordion from './components/Accordion';
import LogoStars from './components/LogoStars';

export default function Landing() {
  return (
    <div className="canvas">
      <div className="topbar">
        <Link href="/" className="brand" style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <svg viewBox="0 0 120 120" width="30" height="30" aria-hidden="true">
            <polygon points="60,4 67,29 53,29" fill="#F5A623" />
            <polygon points="60,116 66,91 54,91" fill="#F5A623" />
            <polygon points="4,60 29,53 29,67" fill="#F5A623" />
            <polygon points="116,60 91,53 91,67" fill="#F5A623" />
            <path
              d="M38,60 C38,46 48,39 60,39 C72,39 82,46 82,60 C82,72 72,79 60,79 C55,79 50,77 46,75 L38,82 L41,71 C39,68 38,64 38,60 Z"
              fill="#0d1321"
              stroke="#F5A623"
              strokeWidth="2.5"
            />
            <g fill="#F5A623">
              <rect x="47" y="57" width="2.5" height="7" rx="1" />
              <rect x="52" y="53" width="2.5" height="15" rx="1" />
              <rect x="57" y="49" width="2.5" height="23" rx="1" />
              <rect x="62" y="52" width="2.5" height="17" rx="1" />
              <rect x="67" y="56" width="2.5" height="9" rx="1" />
            </g>
          </svg>
          <span style={{ fontFamily: 'Cinzel, Georgia, serif', letterSpacing: '3px' }}>TUFELIA</span>
        </Link>
        <Link href="/accedi" className="login">Accedi</Link>
      </div>

      <div className="hero" style={{ position: 'relative', paddingTop: '10px' }}>
        <div style={{ position: 'relative', width: '200px', height: '170px', margin: '0 auto 8px' }}>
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

        <h1>Parla col tuo futuro.</h1>
        <p style={{ fontSize: '14px', color: 'var(--text-dim)', marginBottom: '22px' }}>
          Astrologia basata solo sul tuo tema natale reale.
        </p>
        <Link href="/form" className="cta">Calcola il tuo cielo</Link>
        <p style={{ fontSize: '12px', color: 'var(--text-dim)', marginTop: '12px' }}>
          Gratis. Nessun abbonamento. Il tuo tema natale in un minuto.
        </p>
      </div>

      <div style={{ margin: '0 16px 28px', textAlign: 'center' }}>
        <div style={{ fontSize: '11px', letterSpacing: '2px', color: '#e2c792', textTransform: 'uppercase', marginBottom: '10px' }}>
          Il tuo cielo, al singolare
        </div>
        <p style={{ fontSize: '15px', lineHeight: '1.75', color: 'var(--text)', maxWidth: '420px', margin: '0 auto' }}>
          Non oroscopi uguali per tutti. TUFELIA legge il tuo tema natale e te lo racconta ogni giorno:
          i tuoi transiti, le tue domande, il tuo spazio. Dietro ogni risposta c’è un’intelligenza artificiale
          che incrocia in tempo reale i dati del tuo cielo, per una consulenza immediata e impeccabile.
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr', gap: '12px', margin: '0 16px 28px' }}>
        <div style={{ border: '1px solid rgba(245,166,35,0.25)', borderRadius: '10px', padding: '16px', background: 'rgba(255,255,255,0.02)' }}>
          <div style={{ fontFamily: 'Cinzel, serif', color: '#F5A623', fontSize: '12px', letterSpacing: '2px', marginBottom: '6px' }}>OROSCOPO & ALERT</div>
          <p style={{ fontSize: '14px', lineHeight: '1.6', color: 'var(--text)' }}>
            Ogni settimana i transiti specifici del tuo tema natale, e un avviso quando il tuo cielo cambia.
          </p>
        </div>
        <div style={{ border: '1px solid rgba(245,166,35,0.25)', borderRadius: '10px', padding: '16px', background: 'rgba(255,255,255,0.02)' }}>
          <div style={{ fontFamily: 'Cinzel, serif', color: '#F5A623', fontSize: '12px', letterSpacing: '2px', marginBottom: '6px' }}>CHAT RISERVATA</div>
          <p style={{ fontSize: '14px', lineHeight: '1.6', color: 'var(--text)' }}>
            Un dialogo continuo e privato con TUFELIA: riprende da dove eri rimasto, quando vuoi tu.
          </p>
        </div>
        <div style={{ border: '1px solid rgba(245,166,35,0.25)', borderRadius: '10px', padding: '16px', background: 'rgba(255,255,255,0.02)' }}>
          <div style={{ fontFamily: 'Cinzel, serif', color: '#F5A623', fontSize: '12px', letterSpacing: '2px', marginBottom: '6px' }}>VOCE 24/7</div>
          <p style={{ fontSize: '14px', lineHeight: '1.6', color: 'var(--text)' }}>
            Una consulenza vocale disponibile quando vuoi, dal telefono. Nessun appuntamento, nessuna attesa.
          </p>
        </div>
      </div>

      <div className="accordion">
        <Accordion title="Cos'è TUFELIA" bare defaultOpen={true}>
          TUFELIA è un servizio di astrologia personalizzata basato esclusivamente sul tuo tema natale reale.
          Non oroscopi uguali per tutti, ma il tuo cielo letto al singolare: transiti specifici, chat riservata,
          voce disponibile e approfondimenti dedicati. TUFELIA utilizza intelligenza artificiale per elaborare e
          tradurre in parole il tuo tema natale: i calcoli astrologici sono reali, l’interpretazione è assistita da AI.
        </Accordion>

        <Accordion title="Come funziona" bare>
          Ti iscrivi, inserisci i tuoi dati di nascita e il tuo profilo è pronto. TUFELIA calcola il tuo tema natale
          e ti accompagna con l’oroscopo settimanale, gli avvisi sui transiti e una chat continua. Quando vuoi approfondire,
          parli con la voce. Tutto qui.
        </Accordion>

        <Accordion title="Gli alert" bare>
          Gli alert sono le spiegazioni in anticipo di ciò che è previsto nel tuo cielo, per affrontarlo in modo preparato
          e non subirlo. Non avvisi uguali per tutti: solo i transiti che toccano il tuo tema natale.
        </Accordion>

        <Accordion title="La voce con cui parli" bare>
          Quando vuoi approfondire, prenoti una sessione vocale dedicata. Parliamo del momento astrale del tuo
          personalissimo tema, delle tue domande, di quello che ti sta a cuore. Un consulto vero, a portata di telefono.
        </Accordion>

        <Accordion title="Quanto costa" bare>
          L’iscrizione è gratuita. Il messaggio settimanale e gli avvisi sono gratuiti. La chat è gratuita per le prime
          domande. Gli approfondimenti vocali hanno un costo per consulto.
          Nessun abbonamento, nessun costo nascosto.
        </Accordion>
      </div>

      <div style={{ margin: '24px 16px 0', textAlign: 'center', fontSize: '12px', color: 'var(--text-dim)', lineHeight: '1.6' }}>
        I tuoi dati restano tuoi. GDPR. Cancellazione in un clic.<br />
        Interpretazioni assistite da AI, su calcoli astrologici reali.<br />
        Gratis per iniziare · Nessun abbonamento · 24 ore su 24
      </div>

      <div className="footer" style={{ marginTop: '30px', textAlign: 'center', paddingBottom: '24px' }}>
        <div style={{ fontFamily: 'Cinzel, serif', color: '#e2c792', fontSize: '12px', letterSpacing: '2px', marginBottom: '10px' }}>
          TUFELIA — Il tuo cielo, al singolare
        </div>
        <div style={{ fontSize: '11px', color: 'var(--text-dim)', marginBottom: '10px' }}>
          Interpretazioni assistite da AI.
        </div>
        <Link href="/privacy">Privacy</Link>·
        <Link href="/disclaimer">Disclaimer</Link>·
        <Link href="/faq">FAQ</Link>
      </div>
    </div>
  );
}
