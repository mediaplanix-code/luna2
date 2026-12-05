'use client';

import { useState, useMemo } from 'react';
import Link from 'next/link';

const API_URL = "https://luna2-api.onrender.com";

export default function AdminPage() {
  const [password, setPassword] = useState('');
  const [clienti, setClienti] = useState<any[]>([]);
  const [autenticato, setAutenticato] = useState(false);
  const [errore, setErrore] = useState('');
  const [inCaricamento, setInCaricamento] = useState(false);
  const [clienteSelezionato, setClienteSelezionato] = useState<any>(null);
  
  const [tabAttiva, setTabAttiva] = useState('anagrafica');

  const [filtroSesso, setFiltroSesso] = useState('');
  const [filtroSegno, setFiltroSegno] = useState('');
  const [filtroMarketing, setFiltroMarketing] = useState('');
  const [filtroStato, setFiltroStato] = useState('');
  const [ricercaTesto, setRicercaTesto] = useState('');
  
  const [minutiCustom, setMinutiCustom] = useState('');
  const [notaCustom, setNotaCustom] = useState('');

  // STATI PER L'INVIO EMAIL
  const [emailOggetto, setEmailOggetto] = useState('');
  const [emailMessaggio, setEmailMessaggio] = useState('');
  const [emailInviata, setEmailInviata] = useState(false);

  const accedi = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrore('');
    setInCaricamento(true);
    try {
      const r = await fetch(`${API_URL}/admin/clienti?password=${encodeURIComponent(password)}`);
      if (r.status === 403) { setErrore('Password errata.'); return; }
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Errore');
      setClienti(d.clienti || []);
      setAutenticato(true);
      localStorage.setItem('luna2_admin_password', password);
    } catch (err: any) { setErrore(err.message); }
    finally { setInCaricamento(false); }
  };

  const aggiornaLista = async () => {
    const rl = await fetch(`${API_URL}/admin/clienti?password=${encodeURIComponent(password)}`);
    const dl = await rl.json();
    setClienti(dl.clienti || []);
    if (clienteSelezionato) {
      const agg = dl.clienti.find((c: any) => c.id === clienteSelezionato.id);
      if (agg) setClienteSelezionato(agg);
    }
  };

  const regalaMinuti = async (profile_id: string, minuti: number) => {
    if (minuti <= 0) return;
    try {
      const r = await fetch(`${API_URL}/admin/regala-minuti/${profile_id}?minuti=${minuti}&password=${encodeURIComponent(password)}`, { method: 'POST' });
      const d = await r.json();
      if (r.ok) { alert(d.message); aggiornaLista(); } else { alert('Errore: ' + d.detail); }
    } catch { alert('Errore di connessione'); }
  };

  const salvaNota = async () => {
    if (!clienteSelezionato) return;
    try {
      const r = await fetch(`${API_URL}/admin/nota/${clienteSelezionato.id}?nota=${encodeURIComponent(notaCustom)}&password=${encodeURIComponent(password)}`, { method: 'POST' });
      if (r.ok) { alert('Nota salvata'); aggiornaLista(); } else { alert('Errore'); }
    } catch { alert('Errore di connessione'); }
  };

  const inviaEmail = async () => {
    if (!clienteSelezionato || !emailOggetto || !emailMessaggio) {
      alert("Compila sia l'oggetto che il messaggio.");
      return;
    }
    try {
      const r = await fetch(`${API_URL}/admin/invia-email/${clienteSelezionato.id}?password=${encodeURIComponent(password)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ oggetto: emailOggetto, messaggio: emailMessaggio })
      });
      const d = await r.json();
      if (r.ok) {
        alert('Email inviata con successo!');
        setEmailOggetto('');
        setEmailMessaggio('');
        setEmailInviata(true);
        setTimeout(() => setEmailInviata(false), 3000);
      } else {
        alert('Errore: ' + d.detail);
      }
    } catch { alert('Errore di connessione'); }
  };

  const generaLibroManuale = async () => {
    if (!clienteSelezionato) return;
    if (!confirm('Vuoi generare e inviare il libro manualmente per questo cliente?')) return;
    try {
      const r = await fetch(`${API_URL}/admin/genera-libro/${clienteSelezionato.id}?password=${encodeURIComponent(password)}`, { method: 'POST' });
      const d = await r.json();
      if (r.ok) { alert(d.message); aggiornaLista(); } else { alert('Errore: ' + d.detail); }
    } catch { alert('Errore di connessione'); }
  };

  const bloccaCliente = async () => {
    if (!clienteSelezionato) return;
    if (!confirm(`Sei sicuro di voler bloccare ${clienteSelezionato.nome}?`)) return;
    try {
      const r = await fetch(`${API_URL}/admin/blocca/${clienteSelezionato.id}?password=${encodeURIComponent(password)}`, { method: 'POST' });
      if (r.ok) { alert('Cliente bloccato.'); aggiornaLista(); setClienteSelezionato(null); } else { alert('Errore'); }
    } catch { alert('Errore di connessione'); }
  };

  const cancellaCliente = async () => {
    if (!clienteSelezionato) return;
    if (!confirm(`ATTENZIONE: Vuoi cancellare definitivamente ${clienteSelezionato.nome}?`)) return;
    try {
      const r = await fetch(`${API_URL}/admin/cancella/${clienteSelezionato.id}?password=${encodeURIComponent(password)}`, { method: 'POST' });
      if (r.ok) { alert('Cliente cancellato.'); aggiornaLista(); setClienteSelezionato(null); } else { alert('Errore'); }
    } catch { alert('Errore di connessione'); }
  };

  const clientiFiltrati = useMemo(() => {
    return clienti.filter(c => {
      if (filtroSesso && c.sesso !== filtroSesso) return false;
      if (filtroSegno && c.segno !== filtroSegno) return false;
      if (filtroMarketing === 'si' && !c.marketing_consent) return false;
      if (filtroMarketing === 'no' && c.marketing_consent) return false;
      if (filtroStato && c.stato !== filtroStato) return false;
      if (ricercaTesto) {
        const t = ricercaTesto.toLowerCase();
        if (!c.nome?.toLowerCase().includes(t) && !c.email?.toLowerCase().includes(t) && !c.citta?.toLowerCase().includes(t)) return false;
      }
      return true;
    });
  }, [clienti, filtroSesso, filtroSegno, filtroMarketing, filtroStato, ricercaTesto]);

  if (!autenticato) {
    return (
      <div style={{ background: '#0a0a0a', minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <form onSubmit={accedi} style={{ background: '#1a1a1a', padding: '40px', borderRadius: '10px', width: '350px', border: '1px solid #333' }}>
          <h1 style={{ color: '#fff', fontSize: '20px', marginBottom: '20px', textAlign: 'center' }}>TUFELIA CRM</h1>
          <input type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="Password" required style={{ width: '100%', padding: '10px', marginBottom: '15px', borderRadius: '5px', border: '1px solid #444', background: '#222', color: '#fff' }} />
          {errore && <p style={{ color: 'red', fontSize: '12px', marginBottom: '10px' }}>{errore}</p>}
          <button type="submit" disabled={inCaricamento} style={{ width: '100%', padding: '12px', background: '#F5A623', border: 'none', borderRadius: '5px', fontWeight: 'bold', cursor: 'pointer', color: '#000' }}>{inCaricamento ? 'Verifica...' : 'Accedi'}</button>
        </form>
      </div>
    );
  }

  const totale = clientiFiltrati.length;
  const tuttiISegni = Array.from(new Set(clienti.map(c => c.segno).filter(Boolean))).sort();

  return (
    <div style={{ display: 'flex', height: '100vh', background: '#0a0a0a', color: '#fff', fontFamily: 'sans-serif', overflow: 'hidden' }}>
      
      {/* SIDEBAR */}
      <div style={{ width: '240px', background: '#111', borderRight: '1px solid #222', padding: '20px', display: 'flex', flexDirection: 'column' }}>
        <h1 style={{ color: '#F5A623', fontSize: '18px', marginBottom: '30px', letterSpacing: '1px' }}>TUFELIA CRM</h1>
        <div style={{ marginBottom: '20px', background: '#1a1a1a', padding: '15px', borderRadius: '8px' }}>
          <div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', letterSpacing: '1px' }}>Clienti Filtrati</div>
          <div style={{ fontSize: '28px', fontWeight: 'bold', color: '#fff' }}>{totale}</div>
        </div>
        <div style={{ marginTop: 'auto' }}><Link href="/" style={{ color: '#666', fontSize: '13px', textDecoration: 'none' }}>← Torna al sito</Link></div>
      </div>

      {/* MAIN CONTENT */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        
        {/* TOPBAR FILTRI */}
        <div style={{ padding: '15px 20px', borderBottom: '1px solid #222', display: 'flex', gap: '10px', flexWrap: 'wrap', background: '#0f0f0f' }}>
          <input type="text" placeholder="Cerca nome, email o città..." value={ricercaTesto} onChange={e => setRicercaTesto(e.target.value)} style={{ padding: '10px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', flex: '1', minWidth: '200px', outline: 'none' }} />
          <select value={filtroStato} onChange={e => setFiltroStato(e.target.value)} style={{ padding: '10px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', outline: 'none' }}><option value="">Tutti gli stati</option><option value="attivo">Attivo</option><option value="bloccato">Bloccato</option><option value="cancellato">Cancellato</option></select>
          <select value={filtroSesso} onChange={e => setFiltroSesso(e.target.value)} style={{ padding: '10px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', outline: 'none' }}><option value="">Tutti i sessi</option><option value="Donna">Donna</option><option value="Uomo">Uomo</option><option value="Altro">Altro</option></select>
          <select value={filtroSegno} onChange={e => setFiltroSegno(e.target.value)} style={{ padding: '10px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', outline: 'none' }}><option value="">Tutti i segni</option>{tuttiISegni.map(s => <option key={s} value={s}>{s}</option>)}</select>
          <select value={filtroMarketing} onChange={e => setFiltroMarketing(e.target.value)} style={{ padding: '10px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', outline: 'none' }}><option value="">Marketing</option><option value="si">Consenso Sì</option><option value="no">Consenso No</option></select>
          <button onClick={() => { setFiltroSesso(''); setFiltroSegno(''); setFiltroMarketing(''); setFiltroStato(''); setRicercaTesto(''); }} style={{ padding: '10px 15px', background: 'transparent', border: '1px solid #444', color: '#888', borderRadius: '5px', cursor: 'pointer' }}>Reset</button>
        </div>

        {/* TABELLA CLIENTI */}
        <div style={{ flex: 1, overflowY: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
            <thead style={{ background: '#111', position: 'sticky', top: 0, zIndex: 10 }}>
              <tr>
                <th style={{ padding: '12px 10px', textAlign: 'left', color: '#666', fontWeight: 'normal' }}>NOME</th>
                <th style={{ padding: '12px 10px', textAlign: 'left', color: '#666', fontWeight: 'normal' }}>STATO</th>
                <th style={{ padding: '12px 10px', textAlign: 'left', color: '#666', fontWeight: 'normal' }}>CREDITO</th>
                <th style={{ padding: '12px 10px', textAlign: 'left', color: '#666', fontWeight: 'normal' }}>ULTIMO ACCESSO</th>
                <th style={{ padding: '12px 10px', textAlign: 'left', color: '#666', fontWeight: 'normal' }}>SEGNO</th>
                <th style={{ padding: '12px 10px', textAlign: 'left', color: '#666', fontWeight: 'normal' }}>MARKETING</th>
              </tr>
            </thead>
            <tbody>
              {clientiFiltrati.map(c => (
                <tr key={c.id} onClick={() => { setClienteSelezionato(c); setNotaCustom(c.note || ''); setTabAttiva('anagrafica'); }} style={{ borderBottom: '1px solid #1a1a1a', cursor: 'pointer', background: clienteSelezionato?.id === c.id ? '#1f1f1f' : 'transparent', transition: 'background 0.2s' }}>
                  <td style={{ padding: '12px 10px' }}>{c.nome}</td>
                  <td style={{ padding: '12px 10px' }}>
                    {c.stato === 'attivo' ? <span style={{ color: '#06D6A0' }}>● Attivo</span> : c.stato === 'bloccato' ? <span style={{ color: '#EF476F' }}>● Bloccato</span> : <span style={{ color: '#666' }}>● Cancellato</span>}
                  </td>
                  <td style={{ padding: '12px 10px', color: c.credito_secondi > 0 ? '#F5A623' : '#666' }}>{Math.floor(c.credito_secondi / 60)}m</td>
                  <td style={{ padding: '12px 10px', color: '#888', fontSize: '11px' }}>{c.last_login ? new Date(c.last_login).toLocaleString('it-IT') : 'Mai'}</td>
                  <td style={{ padding: '12px 10px' }}>{c.segno || '-'}</td>
                  <td style={{ padding: '12px 10px', fontSize: '11px' }}>{c.marketing_consent ? 'Sì' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* MODALE DETTAGLIO CLIENTE */}
      {clienteSelezionato && (
        <div style={{ position: 'fixed', top: 0, left: 0, right: 0, bottom: 0, background: 'rgba(0,0,0,0.85)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 100, backdropFilter: 'blur(5px)' }}>
          <div style={{ background: '#111', width: '95%', maxWidth: '1000px', height: '85vh', borderRadius: '12px', border: '1px solid #333', display: 'flex', flexDirection: 'column', overflow: 'hidden', boxShadow: '0 10px 40px rgba(0,0,0,0.5)' }}>
            
            {/* Header Modale */}
            <div style={{ padding: '20px 25px', borderBottom: '1px solid #222', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: '#161616' }}>
              <div>
                <h2 style={{ fontSize: '20px', color: '#F5A623', margin: 0 }}>{clienteSelezionato.nome}</h2>
                <p style={{ fontSize: '12px', color: '#888', margin: '5px 0 0' }}>{clienteSelezionato.email} • Iscritto il {new Date(clienteSelezionato.created_at).toLocaleDateString('it-IT')}</p>
              </div>
              <button onClick={() => setClienteSelezionato(null)} style={{ background: 'transparent', border: 'none', color: '#888', fontSize: '28px', cursor: 'pointer', padding: '0 10px' }}>×</button>
            </div>

            {/* TABS */}
            <div style={{ display: 'flex', borderBottom: '1px solid #222' }}>
              <button onClick={() => setTabAttiva('anagrafica')} style={{ flex: 1, padding: '15px', background: 'transparent', border: 'none', borderBottom: tabAttiva === 'anagrafica' ? '2px solid #F5A623' : '2px solid transparent', color: tabAttiva === 'anagrafica' ? '#F5A623' : '#888', fontWeight: 'bold', cursor: 'pointer', fontSize: '14px' }}>Anagrafica</button>
              <button onClick={() => setTabAttiva('attivita')} style={{ flex: 1, padding: '15px', background: 'transparent', border: 'none', borderBottom: tabAttiva === 'attivita' ? '2px solid #F5A623' : '2px solid transparent', color: tabAttiva === 'attivita' ? '#F5A623' : '#888', fontWeight: 'bold', cursor: 'pointer', fontSize: '14px' }}>Attività</button>
              <button onClick={() => setTabAttiva('gestione')} style={{ flex: 1, padding: '15px', background: 'transparent', border: 'none', borderBottom: tabAttiva === 'gestione' ? '2px solid #F5A623' : '2px solid transparent', color: tabAttiva === 'gestione' ? '#F5A623' : '#888', fontWeight: 'bold', cursor: 'pointer', fontSize: '14px' }}>Gestione & Azioni</button>
            </div>

            {/* Corpo Modale */}
            <div style={{ flex: 1, padding: '25px', overflowY: 'auto' }}>
              
              {tabAttiva === 'anagrafica' && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                  <div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Nome Completo</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.nome}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Email</div><div style={{ fontSize: '15px', wordBreak: 'break-all' }}>{clienteSelezionato.email}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Telefono</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.telefono || 'N/D'}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Sesso</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.sesso}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Consenso Marketing</div><div style={{ fontSize: '15px', color: clienteSelezionato.marketing_consent ? '#06D6A0' : '#EF476F' }}>{clienteSelezionato.marketing_consent ? 'Sì' : 'No'}</div></div>
                  </div>
                  <div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Data di Nascita</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.data_nascita || 'N/D'}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Segno Solare</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.segno || 'N/D'}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Città di Nascita</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.citta || 'N/D'}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Età</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.eta ? `${clienteSelezionato.eta} anni` : 'N/D'}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Telegram</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.telegram_id ? 'Collegato' : 'Non collegato'}</div></div>
                  </div>
                </div>
              )}

              {tabAttiva === 'attivita' && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                  <div>
                    <div style={{ marginBottom: '20px', background: '#1a1a1a', padding: '15px', borderRadius: '8px' }}>
                      <div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Credito Residuo</div>
                      <div style={{ fontSize: '24px', color: clienteSelezionato.credito_secondi > 0 ? '#06D6A0' : '#666', fontWeight: 'bold' }}>{Math.floor(clienteSelezionato.credito_secondi / 60)} minuti</div>
                    </div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Domande Chat Usate</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.chat_questions_used || 0} / 3</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Ultimo Sogno Gratuito</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.ultimo_sogno_gratuito ? new Date(clienteSelezionato.ultimo_sogno_gratuito).toLocaleString('it-IT') : 'Mai usato'}</div></div>
                  </div>
                  <div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Stato Account</div><div style={{ fontSize: '15px', color: clienteSelezionato.stato === 'attivo' ? '#06D6A0' : '#EF476F', textTransform: 'capitalize' }}>{clienteSelezionato.stato}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Ultimo Accesso</div><div style={{ fontSize: '15px' }}>{clienteSelezionato.last_login ? new Date(clienteSelezionato.last_login).toLocaleString('it-IT') : 'Mai'}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Stato Libro</div><div style={{ fontSize: '15px', textTransform: 'capitalize' }}>{clienteSelezionato.libro}</div></div>
                    <div style={{ marginBottom: '20px' }}><div style={{ fontSize: '11px', color: '#666', textTransform: 'uppercase', marginBottom: '5px' }}>Importo Totale Speso</div><div style={{ fontSize: '15px', color: '#F5A623' }}>{clienteSelezionato.importo_totale} €</div></div>
                  </div>
                </div>
              )}

              {tabAttiva === 'gestione' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '30px' }}>
                  
                  {/* RIGA 1: Note e Regala Minuti */}
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '30px' }}>
                    <div>
                      <div style={{ marginBottom: '10px', fontSize: '13px', color: '#F5A623', fontWeight: 'bold', textTransform: 'uppercase' }}>Note Interne</div>
                      <textarea 
                        value={notaCustom} 
                        onChange={e => setNotaCustom(e.target.value)} 
                        style={{ width: '100%', height: '120px', padding: '15px', borderRadius: '8px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', fontSize: '14px', lineHeight: '1.5', resize: 'vertical', marginBottom: '10px', outline: 'none' }} 
                        placeholder="Scrivi qui appunti, richieste del cliente, ecc..."
                      />
                      <button onClick={salvaNota} style={{ background: '#444', color: '#fff', border: 'none', padding: '10px 20px', borderRadius: '5px', cursor: 'pointer', fontSize: '13px' }}>Salva Nota</button>
                    </div>
                    <div>
                      <div style={{ marginBottom: '10px', fontSize: '13px', color: '#F5A623', fontWeight: 'bold', textTransform: 'uppercase' }}>Regala Minuti</div>
                      <div style={{ display: 'flex', gap: '10px', marginBottom: '30px' }}>
                        <input type="number" placeholder="Minuti" value={minutiCustom} onChange={e => setMinutiCustom(e.target.value)} style={{ flex: 1, padding: '10px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', fontSize: '14px', outline: 'none' }} />
                        <button onClick={() => { regalaMinuti(clienteSelezionato.id, parseInt(minutiCustom)); setMinutiCustom(''); }} style={{ background: '#F5A623', border: 'none', padding: '10px 20px', borderRadius: '5px', fontWeight: 'bold', cursor: 'pointer', color: '#000', fontSize: '14px' }}>Regala</button>
                      </div>

                      <div style={{ marginBottom: '10px', fontSize: '13px', color: '#F5A623', fontWeight: 'bold', textTransform: 'uppercase' }}>Azioni</div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                        <button onClick={generaLibroManuale} style={{ background: 'transparent', border: '1px solid #F5A623', color: '#F5A623', padding: '12px', borderRadius: '5px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold' }}>📖 Genera/Invia Libro</button>
                        <button onClick={bloccaCliente} style={{ background: 'transparent', border: '1px solid #EF476F', color: '#EF476F', padding: '12px', borderRadius: '5px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold' }}>🚫 Blocca Cliente</button>
                        <button onClick={cancellaCliente} style={{ background: '#EF476F', border: 'none', color: '#fff', padding: '12px', borderRadius: '5px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold' }}>❌ Cancella Account</button>
                      </div>
                    </div>
                  </div>

                  {/* RIGA 2: Invia Email al Cliente (Ticket) */}
                  <div style={{ borderTop: '1px solid #222', paddingTop: '20px' }}>
                    <div style={{ marginBottom: '15px', fontSize: '15px', color: '#fff', fontWeight: 'bold' }}>✉️ Invia un Messaggio al Cliente</div>
                    <input 
                      type="text" 
                      placeholder="Oggetto dell'email (es. Risposta alla tua richiesta)" 
                      value={emailOggetto} 
                      onChange={e => setEmailOggetto(e.target.value)} 
                      style={{ width: '100%', padding: '12px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', marginBottom: '10px', fontSize: '14px', outline: 'none' }} 
                    />
                    <textarea 
                      placeholder="Scrivi qui il testo dell'email..." 
                      value={emailMessaggio} 
                      onChange={e => setEmailMessaggio(e.target.value)} 
                      style={{ width: '100%', height: '120px', padding: '15px', borderRadius: '5px', border: '1px solid #333', background: '#1a1a1a', color: '#fff', fontSize: '14px', lineHeight: '1.5', resize: 'vertical', marginBottom: '10px', outline: 'none' }} 
                    />
                    <button onClick={inviaEmail} style={{ background: '#0d1321', border: '1px solid #F5A623', color: '#F5A623', padding: '12px 24px', borderRadius: '5px', cursor: 'pointer', fontSize: '14px', fontWeight: 'bold', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      {emailInviata ? '✅ Inviata!' : 'Invia Email'}
                    </button>
                  </div>

                </div>
              )}

            </div>
          </div>
        </div>
      )}
    </div>
  );
}
