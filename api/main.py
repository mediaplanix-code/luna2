# =========================================================
# LUNA2 — Microservizio astrologico + Bot Telegram + AI
# =========================================================

import os
import traceback
import random
import string
import asyncio
import re
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, Request, BackgroundTasks, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import swisseph as swe
import httpx
from supabase import create_client

from transiti import calcola_transiti_lenti
from report import assembla_report
from ai import genera_oroscopo_settimanale, rispondi_chat, genera_copione_voce, rispondi_chat_compatibilita, genera_copione_voce_compatibilita, genera_settori_tema, rispondi_chat_tema, genera_copione_voce_tema
from compatibilita import router as compatibilita_router
from sogni import router as sogni_router

app = FastAPI(title="Luna2 Astro API", version="0.50.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(compatibilita_router)
app.include_router(sogni_router)

EPHE_PATH = os.getenv("SE_EPHE_PATH", "/app/ephe")
if os.path.isdir(EPHE_PATH):
    swe.set_ephe_path(EPHE_PATH)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}" if TELEGRAM_TOKEN else None
CRON_SECRET = os.getenv("CRON_SECRET", "")

SITE_URL = "https://www.tufelia.com"

PIANETI = {
    "Sole": swe.SUN, "Luna": swe.MOON, "Mercurio": swe.MERCURY,
    "Venere": swe.VENUS, "Marte": swe.MARS, "Giove": swe.JUPITER,
    "Saturno": swe.SATURN, "Urano": swe.URANUS, "Nettuno": swe.NEPTUNE,
    "Plutone": swe.PLUTO, "NodoNord": swe.TRUE_NODE, "Chirone": swe.CHIRON,
}

SEGNI = [
    "Ariete", "Toro", "Gemelli", "Cancro", "Leone", "Vergine",
    "Bilancia", "Scorpione", "Sagittario", "Capricorno", "Acquario", "Pesci"
]

ASPETTI = {
    "congiunzione": (0, 8), "sestile": (60, 4),
    "quadratura": (90, 6), "trigono": (120, 6), "opposizione": (180, 8),
}

class BirthData(BaseModel):
    date: str
    time: str
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    tz_offset: float = 1.0

class TransitRequest(BaseModel):
    date: str
    time: str
    lat: float
    lon: float
    tz_offset: float
    target_date: str | None = None

class OnboardingRequest(BaseModel):
    nome: str
    email: str
    sesso: str = "Altro" # <-- NUOVO CAMPO
    birth_date: str
    birth_time: str
    birth_city: str
    birth_country: str = ""
    birth_lat: float = 0
    birth_lon: float = 0
    wants_telegram: bool = False
    telefono: str = ""
    marketing_consent: bool = False
    cessione_terzi: bool = False # <-- NUOVO CAMPO

class ChatRequest(BaseModel):
    domanda: str
    storico: list = []

class RecuperoRequest(BaseModel):
    email: str


def lon_to_sign(lon: float) -> dict:
    lon = lon % 360
    segno_idx = int(lon // 30)
    return {"longitude": round(lon, 4), "segno": SEGNI[segno_idx], "grado": round(lon % 30, 2)}

def compute_aspects(planets: dict) -> list:
    out = []
    nomi = list(planets.keys())
    for i in range(len(nomi)):
        for j in range(i + 1, len(nomi)):
            p1, p2 = nomi[i], nomi[j]
            diff = abs(planets[p1]["longitude"] - planets[p2]["longitude"])
            diff = min(diff, 360 - diff)
            for nome_asp, (ang, orb) in ASPETTI.items():
                if abs(diff - ang) <= orb:
                    out.append({"pianeta1": p1, "pianeta2": p2, "tipo": nome_asp, "orb": round(abs(diff - ang), 2)})
    return out

def julian_day_from_local(date_str: str, time_str: str, tz_offset: float) -> float:
    dt_local = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    ut_hour = dt_local.hour + dt_local.minute / 60 - tz_offset
    return swe.julday(dt_local.year, dt_local.month, dt_local.day, ut_hour)

def calcola_pianeti_in_case(planets: dict, houses: list) -> dict:
    out = {}
    for nome, p in planets.items():
        lon_p = p["longitude"]
        for k in range(12):
            c1 = houses[k]
            c2 = houses[(k + 1) % 12]
            if c1 <= c2:
                if c1 <= lon_p < c2:
                    out[nome] = k + 1
                    break
            else:
                if lon_p >= c1 or lon_p < c2:
                    out[nome] = k + 1
                    break
    return out

def calc_ut_safe(jd: float, planet_id) -> float:
    result = swe.calc_ut(jd, planet_id)
    xx = result[0] if isinstance(result, tuple) else result
    if isinstance(xx, (tuple, list)):
        return float(xx[0])
    return float(xx)

def calcola_tema_completo(date_str: str, time_str: str, lat: float, lon: float, tz_offset: float = 1.0) -> dict:
    jd = julian_day_from_local(date_str, time_str, tz_offset)
    planets = {}
    for nome, pid in PIANETI.items():
        try:
            planets[nome] = lon_to_sign(calc_ut_safe(jd, pid))
        except Exception as e:
            print(f"Errore calcolo {nome}: {e}")
            continue
    cusps, ascmc = swe.houses(jd, lat, lon, b'P')
    houses = [round(c, 4) for c in cusps[:12]]
    ascendant = round(ascmc[0], 4)
    mc = round(ascmc[1], 4)
    return {
        "julian_day": round(jd, 6),
        "planets": planets,
        "houses": houses,
        "ascendant": ascendant,
        "mc": mc,
        "aspects": compute_aspects(planets),
        "planets_in_houses": calcola_pianeti_in_case(planets, houses),
    }

def carica_significati(sb):
    try: ps = sb.table("significati_pianeti_segni").select("*").execute().data or []
    except: ps = []
    try: pc = sb.table("significati_pianeti_case").select("*").execute().data or []
    except: pc = []
    try: tr = sb.table("significati_transiti").select("*").execute().data or []
    except: tr = []
    return ps, pc, tr

def genera_report_interno(profile: dict, tema: dict, sb):
    ps, pc, tr = carica_significati(sb)
    return assembla_report(
        profile=profile,
        tema=tema,
        significati_ps=ps,
        significati_pc=pc,
        significati_tr=tr,
    )

def calcola_transiti_con_durata(tema: dict, giorni: int = 365, orb_max: float = 3.0) -> list:
    oggi = datetime.now(timezone.utc)
    pianeti_lenti = ["Giove", "Saturno", "Urano", "Nettuno", "Plutone"]
    punti_natali = ["Sole", "Luna"]
    aspetti_considerati = {"congiunzione": 0, "sestile": 60, "quadratura": 90, "trigono": 120, "opposizione": 180}
    
    attivi = {}
    
    for giorno_offset in range(0, giorni):
        data_controllo = oggi + timedelta(days=giorno_offset)
        jd_controllo = swe.julday(data_controllo.year, data_controllo.month, data_controllo.day, 12.0)
        
        for t_nome in pianeti_lenti:
            pid = PIANETI[t_nome]
            try:
                t_lon = calc_ut_safe(jd_controllo, pid)
            except Exception:
                continue
            
            for n_nome in punti_natali:
                n_lon = tema["planets"][n_nome]["longitude"]
                diff = abs(t_lon - n_lon)
                diff = min(diff, 360 - diff)
                
                for nome_asp, ang in aspetti_considerati.items():
                    if abs(diff - ang) <= orb_max:
                        chiave = f"{t_nome}_{nome_asp}_{n_nome}"
                        if chiave not in attivi:
                            attivi[chiave] = {
                                "chiave": chiave,
                                "transito": t_nome,
                                "aspetto": nome_asp,
                                "punto_natale": n_nome,
                                "inizio": data_controllo.strftime("%Y-%m-%d"),
                                "fine": data_controllo.strftime("%Y-%m-%d"),
                            }
                        else:
                            attivi[chiave]["fine"] = data_controllo.strftime("%Y-%m-%d")
    
    return list(attivi.values())

def genera_alert_futuri(profile_id: str, tema: dict, sb):
    try:
        # --- 1. ALERT LENTI (i "biblici") ---
        transiti_lenti = calcola_transiti_con_durata(tema, giorni=365, orb_max=3.0)
        for t in transiti_lenti:
            existing = sb.table("alerts").select("*").eq("profile_id", profile_id).eq("descrizione", t["chiave"]).execute()
            if not existing.data:
                sb.table("alerts").insert({
                    "profile_id": profile_id,
                    "tipo": "transito_lento",
                    "descrizione": t["chiave"],
                    "data_evento": t["inizio"],
                    "inviato": False,
                }).execute()
        
        # --- 2. ALERT VELOCI (i "leggeri") ---
        from transiti import calcola_transiti_veloci
        from datetime import datetime as _dt
        oggi_str = _dt.now().strftime("%Y-%m-%d")
        
        transiti_veloci = calcola_transiti_veloci(
            data_inizio=oggi_str,
            planets=tema["planets"],
            houses=tema["houses"],
            ascendant=tema["ascendant"],
            mc=tema["mc"],
            planets_in_houses=tema["planets_in_houses"],
            giorni_finestra=30,
        )
        
        for t in transiti_veloci:
            chiave = f"{t['pianeta_transito']}_{t['aspetto']}_{t['punto_natale']}"
            existing = sb.table("alerts").select("*").eq("profile_id", profile_id).eq("descrizione", chiave).eq("tipo", "transito_veloce").execute()
            if not existing.data:
                sb.table("alerts").insert({
                    "profile_id": profile_id,
                    "tipo": "transito_veloce",
                    "descrizione": chiave,
                    "data_evento": t["data_esatta"],
                    "inviato": False,
                }).execute()
        
        print(f"=== ALERT: generati {len(transiti_lenti)} lenti + {len(transiti_veloci)} veloci per {profile_id} ===")
        return transiti_lenti + transiti_veloci
    except Exception as e:
        print(f"=== ERRORE generazione alert: {e} ===")
        return []

async def aggiungi_a_brevo(email: str, nome: str, marketing: bool, cessione: bool):
    api_key = os.getenv("BREVO_API_KEY")
    if not api_key or not email:
        return
    
    # Se non ha dato il consenso al marketing, non lo aggiungiamo
    if not marketing:
        return

    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "api-key": api_key
    }
    
    # Aggiungiamo il contatto alla lista "Marketing" (ID 2 di default su Brevo)
    # Se non hai una lista, Brevo creerà il contatto ma non lo metterà in nessuna lista
    body = {
        "email": email,
        "attributes": {
            "NOME": nome,
            "CESSIONE_TERZI": cessione
        },
        "listIds": [2], # <-- SOSTITUISCI 2 CON L'ID DELLA TUA LISTA "MARKETING" SU BREVO
        "updateEnabled": True
    }
    
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post("https://api.brevo.com/v3/contacts", headers=headers, json=body)
            if r.status_code not in [201, 204, 400]: # 400 significa che esiste già, va bene
                print(f"=== ERRORE BREVO ADD: {r.status_code} - {r.text} ===")
            else:
                print(f"=== BREVO: contatto {email} aggiunto/aggiornato ===")
    except Exception as e:
        print(f"=== ERRORE INVIO BREVO: {e} ===")


async def cancella_da_brevo(email: str):
    api_key = os.getenv("BREVO_API_KEY")
    if not api_key or not email:
        return
    
    headers = {
        "accept": "application/json",
        "api-key": api_key
    }
    
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            # L'API di Brevo richiede l'email come URL-encoded
            import urllib.parse
            email_encoded = urllib.parse.quote(email)
            r = await client.delete(f"https://api.brevo.com/v3/contacts/{email_encoded}", headers=headers)
            if r.status_code == 204:
                print(f"=== BREVO: contatto {email} cancellato ===")
            else:
                print(f"=== ERRORE BREVO DELETE: {r.status_code} - {r.text} ===")
    except Exception as e:
        print(f"=== ERRORE CANCELLAZIONE BREVO: {e} ===")

@app.on_event("startup")
async def on_startup():
    if not TELEGRAM_TOKEN or not TELEGRAM_API: return
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(f"{TELEGRAM_API}/setWebhook", json={
                "url": "https://luna2-api.onrender.com/telegram/webhook"
            })
            print(f"=== Auto-webhook: {r.json()} ===")
    except Exception as e:
        print(f"=== Errore auto-webhook: {e} ===")

@app.get("/")
def root():
    return {
        "status": "ok",
        "service": "Luna2 Astro API",
        "version": "0.50.0",
        "supabase_configured": bool(SUPABASE_URL and SUPABASE_KEY),
        "telegram_configured": bool(TELEGRAM_TOKEN),
        "ai_provider": os.getenv("AI_PROVIDER", "groq"),
        "cron_configured": bool(CRON_SECRET),
        "compatibilita_attiva": True,
    }

@app.get("/geocode")
async def geocode(q: str = ""):
    if len(q) < 3: return {"features": []}
    url = "https://photon.komoot.io/api/"
    params = {"q": q, "limit": 5, "lang": "default"}
    headers = {"User-Agent": "Luna2/0.50", "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(url, params=params, headers=headers)
        if r.status_code != 200: return {"features": [], "error": f"HTTP {r.status_code}"}
        return r.json()
    except Exception as e:
        return {"features": [], "error": str(e)}

@app.post("/onboarding")
async def onboarding(req: OnboardingRequest):
    try:
        if not SUPABASE_URL or not SUPABASE_KEY:
            raise HTTPException(status_code=500, detail="Supabase non configurato")
        if not req.birth_lat or not req.birth_lon:
            raise HTTPException(status_code=400, detail="Coordinate di nascita mancanti.")

        email_lower = req.email.strip().lower()
        
        lat, lon = req.birth_lat, req.birth_lon
        tema = calcola_tema_completo(req.birth_date, req.birth_time, lat, lon, 1.0)
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)

        existing = sb.table("profiles").select("*").eq("email", email_lower).execute()
        
        if existing.data:
            profile_id = existing.data[0]["id"]
            access_token = existing.data[0]["access_token"]
            sb.table("profiles").update({
                "nome": req.nome, "birth_date": req.birth_date, "birth_time": req.birth_time,
                "birth_lat": lat, "birth_lon": lon, "birth_city": req.birth_city,
                "sesso": req.sesso,
                "telefono": req.telefono if req.telefono else existing.data[0].get("telefono"),
                "marketing_consent": req.marketing_consent,
                "cessione_terzi": req.cessione_terzi,
            }).eq("id", profile_id).execute()
            sb.table("natal_charts").delete().eq("profile_id", profile_id).execute()
        else:
            prof_res = sb.table("profiles").insert({
                "email": email_lower, "nome": req.nome, "telegram_id": None,
                "sesso": req.sesso,
                "birth_date": req.birth_date, "birth_time": req.birth_time,
                "birth_lat": lat, "birth_lon": lon, "birth_city": req.birth_city,
                "telefono": req.telefono,
                "timezone": "Europe/Rome", "consent_gdpr": True,
                "marketing_consent": req.marketing_consent,
            }).execute()
            if not prof_res.data:
                raise HTTPException(status_code=500, detail="Profilo non creato")
            profile_id = prof_res.data[0]["id"]
            access_token = prof_res.data[0]["access_token"]

        sb.table("natal_charts").insert({
            "profile_id": profile_id, "planets_json": tema["planets"],
            "houses_json": tema["houses"], "aspects_json": tema["aspects"],
            "ascendant": tema["ascendant"], "mc": tema["mc"],
        }).execute()

        try:
            profile = sb.table("profiles").select("*").eq("id", profile_id).execute().data[0]
            report = genera_report_interno(profile, tema, sb)
            sb.table("internal_reports").delete().eq("profile_id", profile_id).execute()
            sb.table("internal_reports").insert({
                "profile_id": profile_id,
                "interpretation": report["riepilogo_testuale"],
                "talking_points": report["settori"],
            }).execute()
        except Exception as e:
            print(f"Errore generazione report post-onboarding: {e}")

        genera_alert_futuri(profile_id, tema, sb)

        # --- INVIO EMAIL DI BENVENUTO ---
        if not existing.data:
            try:
                api_key = os.getenv("RESEND_API_KEY")
                if api_key:
                    html_body = f"""
                    <div style="font-family: Georgia, serif; max-width: 100%; width: 100%; background-color: #0d1321; color: #e8d5a3; padding: 20px; box-sizing: border-box; text-align: center;">
                        <h1 style="color: #ffd700; font-size: 24px; margin-bottom: 15px;">Benvenuto in TUFELIA, {req.nome}!</h1>
                        <p style="font-size: 14px; line-height: 1.6; margin-bottom: 20px;">Il tuo tema natale è pronto. Clicca il pulsante per entrare nella tua Sala personale.</p>
                        
                        <a href="https://luna2-2hw.pages.dev/sala?token={access_token}" style="display: inline-block; background-color: #ffd700; color: #0d1321; padding: 12px 24px; text-decoration: none; border-radius: 5px; font-weight: bold; font-size: 16px; margin-top: 10px;">Entra nella tua Sala</a>
                        
                        <div style="font-size: 11px; color: #888; margin-top: 40px; border-top: 1px solid #333; padding-top: 20px;">
                            <p style="margin-bottom: 5px;">TUFELIA — La tua guida tra le stelle</p>
                            <p style="margin-bottom: 5px;">www.tufelia.com</p>
                            <p style="font-style: italic;">Questa è un'email automatica, ti preghiamo di non rispondere.</p>
                        </div>
                    </div>
                    """
                    async with httpx.AsyncClient() as client:
                        await client.post(
                            "https://api.resend.com/emails",
                            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                            json={
                                "from": "TUFELIA <noreply@tufelia.com>",
                                "to": [email_lower],
                                "subject": "Benvenuto in TUFELIA!",
                                "html": html_body
                            }
                        )
            except Exception as email_err:
                print(f"=== ERRORE INVIO EMAIL BENVENUTO: {email_err} ===")
        # --- FINE INVIO EMAIL ---
        # Aggiungi a Brevo (solo se nuovo utente)
        if not existing.data:
            await aggiungi_a_brevo(email_lower, req.nome, req.marketing_consent, req.cessione_terzi)
            
        return {
            "status": "ok",
            "message": f"Tema natale calcolato per {req.nome}.",
            "profile_id": profile_id,
            "access_token": access_token,
            "email_verification_required": not existing.data, # <-- AGGIUNTO
            "chart_preview": {
                "sole": tema["planets"].get("Sole"),
                "luna": tema["planets"].get("Luna"),
                "ascendente": lon_to_sign(tema["ascendant"]),
            },
        }
    except HTTPException: raise
    except Exception as e:
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Errore: {type(e).__name__}: {e}")

@app.post("/recupera-token")
async def recupera_token(req: RecuperoRequest):
    if not SUPABASE_URL or not SUPABASE_KEY: raise HTTPException(status_code=500, detail="Supabase non configurato")
    email = (req.email or "").strip().lower()
    if not email: raise HTTPException(status_code=400, detail="Email mancante.")
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("id, nome, access_token").eq("email", email).execute()
        if not res.data: raise HTTPException(status_code=404, detail="Nessun profilo trovato.")
        prof = res.data[0]
        return {"status": "ok", "access_token": prof["access_token"], "nome": prof.get("nome", "")}
    except HTTPException: raise
    except Exception as e: raise HTTPException(status_code=500, detail=str(e))

# =========================================================
# PAGAMENTO E GESTIONE CREDITO
# =========================================================

@app.post("/conferma-pagamento/{token}")
async def conferma_pagamento(token: str):
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("access_token", token).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Profilo non trovato")
        profile = res.data[0]
        
        credito_attuale = profile.get("credito_secondi") or 0
        nuovo_credito = credito_attuale + 990
        
        sb.table("profiles").update({
            "is_paying": True,
            "credito_secondi": nuovo_credito
        }).eq("id", profile["id"]).execute()
        
        return {"status": "ok", "credito_secondi": nuovo_credito}
    except HTTPException: raise
    except Exception as e:
        print(f"=== ERRORE conferma pagamento: {e} ===")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/stato-credito/{token}")
async def stato_credito(token: str):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("credito_secondi, is_paying").eq("access_token", token).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    return {
        "credito_secondi": profile.get("credito_secondi") or 0,
        "is_paying": profile.get("is_paying", False)
    }

@app.post("/avvia-voce/{token}")
async def avvia_voce(token: str):
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("access_token", token).execute()
        if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
        profile = res.data[0]
        
        adesso = datetime.now(timezone.utc)
        sb.table("profiles").update({"timer_avviato_il": adesso.isoformat()}).eq("id", profile["id"]).execute()
        return {"status": "ok"}
    except HTTPException: raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ferma-voce/{token}")
async def ferma_voce(token: str):
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("access_token", token).execute()
        if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
        profile = res.data[0]
        
        inizio_iso = profile.get("timer_avviato_il")
        if not inizio_iso:
            return {"status": "ok", "credito_secondi": profile.get("credito_secondi", 0)}
        
        inizio = datetime.fromisoformat(str(inizio_iso).replace("Z", "+00:00"))
        adesso = datetime.now(timezone.utc)
        secondi_trascorsi = int((adesso - inizio).total_seconds())
        
        credito_attuale = profile.get("credito_secondi") or 0
        nuovo_credito = max(0, credito_attuale - secondi_trascorsi)
        
        sb.table("profiles").update({
            "credito_secondi": nuovo_credito,
            "timer_avviato_il": None
        }).eq("id", profile["id"]).execute()
        
        return {"status": "ok", "credito_secondi": nuovo_credito, "consumati": secondi_trascorsi}
    except HTTPException: raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# =========================================================
# SALA
# =========================================================

@app.get("/sala/{token}")
async def get_sala(token: str):
    # IMPORTAZIONE CORRETTA (aggiunta calcola_stelle_transiti)
    from transiti import calcola_transiti_lenti, calcola_transiti_veloci, calcola_stelle_mese, calcola_stelle_settore, calcola_stelle_transiti
    
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]

    # AGGIUNTA: Traccia l'ultimo accesso (per il CRM)
    sb.table("profiles").update({"last_login": datetime.utcnow().isoformat()}).eq("id", profile["id"]).execute()
    
    tema = calcola_tema_completo(
        str(profile["birth_date"]), str(profile["birth_time"])[:5],
        float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0,
    )
    
    # Calcolo dei transiti per le stelle (mese corrente e settori)
    oggi_str = datetime.utcnow().strftime("%Y-%m-%d")
    transiti_lenti = calcola_transiti_lenti(
        data_inizio=oggi_str, planets=tema["planets"], houses=tema["houses"],
        ascendant=tema["ascendant"], mc=tema["mc"],
        planets_in_houses=tema["planets_in_houses"], mesi_finestra=12,
    )
    transiti_veloci = calcola_transiti_veloci(
        data_inizio=oggi_str, planets=tema["planets"], houses=tema["houses"],
        ascendant=tema["ascendant"], mc=tema["mc"],
        planets_in_houses=tema["planets_in_houses"], giorni_finestra=30,
    )

    # Mese corrente
    mesi_lista = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]
    mese_corrente = mesi_lista[datetime.now().month - 1]
    
    stelle = {
        "mese": {"nome": mese_corrente, "stelle": calcola_stelle_mese(mese_corrente, transiti_lenti, transiti_veloci)},
        "amore": calcola_stelle_settore("Amore e relazioni", transiti_lenti, transiti_veloci),
        "lavoro": calcola_stelle_settore("Lavoro e carriera", transiti_lenti, transiti_veloci),
        "salute": calcola_stelle_settore("Salute e benessere", transiti_lenti, transiti_veloci),
        "crescita": calcola_stelle_settore("Crescita personale", transiti_lenti, transiti_veloci),
        "previsioni": calcola_stelle_transiti(transiti_lenti),
    }

    transits_data = {"transits": {}, "aspects_to_natal": []}
    try:
        today = datetime.utcnow().strftime("%Y-%m-%d")
        transits_data = transits(TransitRequest(
            date=str(profile["birth_date"]), time=str(profile["birth_time"])[:5],
            lat=float(profile["birth_lat"]), lon=float(profile["birth_lon"]),
            tz_offset=1.0, target_date=today,
        ))
    except Exception: pass

    segnali = []
    try:
        alerts_res = sb.table("alerts").select("*").eq("profile_id", profile["id"]).order("data_evento").execute()
        raw_alerts = alerts_res.data or []
        for a in raw_alerts:
            parti = (a.get("descrizione") or "").split("_")
            if len(parti) >= 3:
                segnali.append({
                    "pianeta": parti[0],
                    "aspetto": parti[1],
                    "punto_natale": parti[2],
                    "data_evento": a.get("data_evento"),
                    "inviato": a.get("inviato", False),
                })
    except Exception as e:
        print(f"Errore lettura alert per sala: {e}")

    return {
        "profile": {
            "id": profile.get("id"),
            "nome": profile.get("nome"), "email": profile.get("email"),
            "birth_date": str(profile.get("birth_date")),
            "birth_time": str(profile.get("birth_time"))[:5] if profile.get("birth_time") else None,
            "birth_city": profile.get("birth_city"),
            "telefono": profile.get("telefono"),
            "chat_questions_used": profile.get("chat_questions_used", 0),
            "chat_questions_limit": 3,
            "is_paying": profile.get("is_paying", False),
            "credito_secondi": profile.get("credito_secondi", 0),
            "telegram_id": profile.get("telegram_id"),
            "ha_comprato_libro": bool(sb.table("libri_in_coda").select("id").eq("profile_id", profile["id"]).execute().data),
            "compatibilita_usate": profile.get("compatibilita_usate", 0),
            "ultima_compatibilita": profile.get("ultima_compatibilita"),
        },
        "stelle": stelle, 
        "chart": {
            "planets": tema["planets"], "planets_in_houses": tema["planets_in_houses"],
            "houses": tema["houses"], "aspects": tema["aspects"],
            "ascendant": {"longitude": tema["ascendant"]}, "mc": {"longitude": tema["mc"]},
        },
        "transits": transits_data,
        "segnali": segnali,
    }

@app.get("/settori/{token}")
async def get_settori(token: str):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    
    tema = calcola_tema_completo(
        str(profile["birth_date"]), str(profile["birth_time"])[:5],
        float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0,
    )
    report = genera_report_interno(profile, tema, sb)
    
    settori = await genera_settori_tema(report)
    return settori

@app.get("/report/{token}")
async def get_report(token: str):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    
    tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
    report = genera_report_interno(profile, tema, sb)
    try:
        sb.table("internal_reports").delete().eq("profile_id", profile["id"]).execute()
        sb.table("internal_reports").insert({
            "profile_id": profile["id"], "interpretation": report["riepilogo_testuale"], "talking_points": report["settori"],
        }).execute()
    except Exception: pass
    return report

@app.get("/oroscopo/{token}")
async def get_oroscopo(token: str):
    # Importiamo le funzioni necessarie per il calcolo delle stelle
    from transiti import calcola_transiti_veloci, calcola_transiti_lenti, calcola_stelle_transiti
    from datetime import datetime, timedelta

    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    
    # 1. Calcolo delle date della settimana
    adesso = datetime.now()
    week_start = (adesso - timedelta(days=adesso.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    week_end = week_start + timedelta(days=6)
    data_inizio = week_start.strftime("%d/%m")
    data_fine = week_end.strftime("%d/%m")
    
    # 2. Calcolo delle stelle per la settimana
    tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
    
    oggi_str = adesso.strftime("%Y-%m-%d")
    fine_str = (adesso + timedelta(days=7)).strftime("%Y-%m-%d")
    
    transiti_veloci = calcola_transiti_veloci(
        data_inizio=oggi_str, planets=tema["planets"], houses=tema["houses"],
        ascendant=tema["ascendant"], mc=tema["mc"],
        planets_in_houses=tema["planets_in_houses"], giorni_finestra=7,
    )
    transiti_lenti = calcola_transiti_lenti(
        data_inizio=oggi_str, planets=tema["planets"], houses=tema["houses"],
        ascendant=tema["ascendant"], mc=tema["mc"],
        planets_in_houses=tema["planets_in_houses"], mesi_finestra=1,
    )
    
    transiti_settimana = transiti_veloci + transiti_lenti
    stelle_num = calcola_stelle_transiti(transiti_settimana)

    # Se c'è già un oroscopo salvato, lo restituiamo con le nuove date e stelle
    ultimo_testo = profile.get("ultimo_oroscopo_testo")
    ultimo_inviato = profile.get("ultimo_oroscopo_inviato")
    testo_valido = False
    if ultimo_testo and ultimo_inviato:
        try:
            dt_ultimo = datetime.fromisoformat(str(ultimo_inviato).replace("Z", "+00:00")).replace(tzinfo=None)
            if dt_ultimo >= week_start:
                testo_valido = True
        except Exception:
            pass
    if testo_valido:
        return {
            "oroscopo": ultimo_testo,
            "nome": profile.get("nome"),
            "data_inizio": data_inizio,
            "data_fine": data_fine,
            "stelle": stelle_num
        }
    
    # Altrimenti lo generiamo
    report = genera_report_interno(profile, tema, sb)
    oroscopo = await genera_oroscopo_settimanale(report)
    
    if not oroscopo: 
        raise HTTPException(status_code=503, detail="Il consulto non è disponibile. Riprova più tardi.")
    
    sb.table("profiles").update({"ultimo_oroscopo_testo": oroscopo}).eq("id", profile["id"]).execute()
    
    return {
        "oroscopo": oroscopo, 
        "nome": profile.get("nome"),
        "data_inizio": data_inizio,
        "data_fine": data_fine,
        "stelle": stelle_num
    }

@app.get("/analisi-alert/{token}")
async def analisi_alert(token: str):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    
    tema = calcola_tema_completo(
        str(profile["birth_date"]), str(profile["birth_time"])[:5],
        float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0,
    )
    
    transiti = calcola_transiti_con_durata(tema, giorni=365, orb_max=3.0)
    
    distribuzione = {}
    for t in transiti:
        mese = t["inizio"][:7]
        if mese not in distribuzione:
            distribuzione[mese] = []
        distribuzione[mese].append(t)
    
    return {
        "totale_transiti": len(transiti),
        "transiti": transiti,
        "distribuzione_mensile": {k: len(v) for k, v in distribuzione.items()},
        "dettaglio_mensile": distribuzione,
    }

@app.post("/chat/{token}")
async def chat_endpoint(token: str, req: ChatRequest, focus: str = None):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    
    usate = profile.get("chat_questions_used", 0)
    limite = 3
    credito = profile.get("credito_secondi") or 0
    ha_credito = credito >= 30
    
    if not ha_credito and usate >= limite:
        raise HTTPException(status_code=402, detail=f"Hai esaurito le {limite} domande gratuite.")
    
    if focus and focus.startswith("compatibilita"):
        dati_comp = profile.get("ultima_compatibilita")
        if not dati_comp:
            raise HTTPException(status_code=400, detail="Nessun confronto recente trovato. Fai prima un confronto.")
        
        tipo_focus = focus.replace("compatibilita_", "") if focus != "compatibilita" else "generico"
        risposta = await rispondi_chat_compatibilita(dati_comp, tipo_focus, req.domanda, req.storico)
    elif focus and focus.startswith("tema"):
        tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
        report = genera_report_interno(profile, tema, sb)
        tipo_focus = focus.replace("tema_", "")
        risposta = await rispondi_chat_tema(report, tipo_focus, req.domanda, req.storico)
    else:
        tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
        report = genera_report_interno(profile, tema, sb)
        risposta = await rispondi_chat(report, req.domanda, req.storico)

    if not risposta: raise HTTPException(status_code=503, detail="Il consulto non è disponibile. Riprova più tardi.")
    
    if ha_credito:
        nuovo_credito = max(0, credito - 30)
        sb.table("profiles").update({"credito_secondi": nuovo_credito}).eq("id", profile["id"]).execute()
    else:
        sb.table("profiles").update({"chat_questions_used": usate + 1}).eq("id", profile["id"]).execute()
    
    try:
        sb.table("chat_questions").insert({"profile_id": profile["id"], "question": req.domanda, "answer": risposta}).execute()
    except Exception: pass
    
    return {
        "risposta": risposta,
        "domande_usate": usate if ha_credito else usate + 1,
        "domande_limite": limite,
        "ha_credito": ha_credito,
        "credito_secondi": nuovo_credito if ha_credito else credito,
    }

@app.get("/copione-voce/{token}")
async def get_copione_voce(token: str, focus: str = None):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data: raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    
    if focus and focus.startswith("compatibilita"):
        dati_comp = profile.get("ultima_compatibilita")
        if not dati_comp:
            raise HTTPException(status_code=400, detail="Nessun confronto recente trovato.")
        
        tipo_focus = focus.replace("compatibilita_", "") if focus != "compatibilita" else "generico"
        copione = await genera_copione_voce_compatibilita(dati_comp, tipo_focus)
    elif focus and focus.startswith("tema"):
        tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
        report = genera_report_interno(profile, tema, sb)
        tipo_focus = focus.replace("tema_", "")
        copione = await genera_copione_voce_tema(report, tipo_focus)
    else:
        tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
        report = genera_report_interno(profile, tema, sb)
        copione = await genera_copione_voce(report)

    if not copione: raise HTTPException(status_code=503, detail="Il consulto non è disponibile. Riprova più tardi.")
    return {"copione": copione}

# =========================================================
# VOCE REALTIME — Gemini Multimodal Live API
# =========================================================

@app.post("/voce/sessione/{token}")
async def crea_sessione_voce(token: str, focus: str = "generico", payload: dict = Body(None)):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Voce non configurata: manca GEMINI_API_KEY sul server.")

    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]
    if int(profile.get("credito_secondi") or 0) < 30:
        raise HTTPException(status_code=402, detail="Credito insufficiente per avviare la voce.")

    # Generazione del copione astrologico
    if focus.startswith("compatibilita"):
        dati_comp = profile.get("ultima_compatibilita")
        if not dati_comp:
            raise HTTPException(status_code=400, detail="Nessun confronto recente trovato.")
        tipo_focus = focus.replace("compatibilita_", "") if focus != "compatibilita" else "generico"
        copione = await genera_copione_voce_compatibilita(dati_comp, tipo_focus)
    elif focus.startswith("tema"):
        tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
        report = genera_report_interno(profile, tema, sb)
        copione = await genera_copione_voce_tema(report, focus.replace("tema_", ""))
    else:
        tema = calcola_tema_completo(str(profile["birth_date"]), str(profile["birth_time"])[:5], float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0)
        report = genera_report_interno(profile, tema, sb)
        copione = await genera_copione_voce(report)

    if not copione:
        copione = "Sei TUFELIA, consulente astrologica italiana. Parla in modo caldo e professionale."

    # Recuperiamo il contesto inviato dal frontend (es. il testo del sogno o dell'analisi)
    contesto_letto = ""
    if payload and "context" in payload:
        contesto_letto = payload["context"]

    nome_cliente = profile.get("nome", "cliente")
    oggi_str = datetime.now().strftime('%d/%m/%Y')
    
    instructions = (
        "Sei TUFELIA, consulente astrologica italiana. Parla sempre in italiano naturale, "
        "con voce femminile calda, spontanea e rassicurante.\n\n"
        f"DATA ODIERNA: {oggi_str}. Tienine conto per capire cosa è 'immediato' e cosa è 'futuro'.\n\n"
        "REGOLA TASSATIVA DI APERTURA:\n"
        f"Quando la conversazione inizia, o se ti viene chiesto di presentarti, devi dire ESATTAMENTE e SOLO questa frase:\n"
        f"'Ciao {nome_cliente}, sono TUFELIA. Di cosa parliamo oggi?'\n"
        "Non aggiungere nessun'altra parola. Non recitare il contesto. Non fare un monologo. Dopo questa frase, fermati e ascolta la risposta dell'utente.\n\n"
        "REGOLE SUCCESSIVE:\n"
        "- Dopo il saluto iniziale, rispondi alle domande dell'utente basandoti sul contesto qui sotto.\n"
        "- Parla a micro-turni brevi di massimo 2 o 3 frasi.\n"
        "- Se l'utente ti interrompe, smetti subito di parlare.\n"
        "- **GESTIONE DEL TEMPO**: Se ti chiedono dell'immediato (oggi, questa settimana, il mese prossimo), usa i TRANSITI VELOCI presenti nel contesto. Se ti chiedono del futuro a lungo termine, usa i TRANSITI LENTI.\n"
        "- **CONTESTUALIZZAZIONE (FONDAMENTALE)**: Non essere vaga o eterea. Traduci sempre il transito in un'azione o sensazione concreta legata alla vita del cliente. Se la domanda riguarda l'amore, spiega come quel transito tocca il cuore. Se riguarda il lavoro, spiega come tocca i progetti. (Es. 'Con questo transito, in amore potresti sentire il bisogno di fare chiarezza...').\n"
        "- Se ti chiedono un oroscopo e i dati specifici non ci sono, usa i transiti a disposizione per dedurre l'energia del periodo. Non dire 'non lo so'.\n"
        "- Non inventare MAI dati astrologici assenti dal contesto.\n\n"
        "CONTESTO E MATERIALE ASTROLOGICO DEL CLIENTE (Usalo solo per rispondere, NON leggerlo ad alta voce):\n" + str(copione)
    )

    # Aggiungiamo il testo specifico che il cliente stava leggendo
    if contesto_letto:
        instructions += f"\n\nATTENZIONE - CONTESTO PRECEDENTE:\nIl cliente ha appena letto questo testo nella sua Sala: '{contesto_letto}'.\nSe il cliente ti chiede 'cosa intendevi?' o fa riferimento a questo testo, riprendi il discorso da qui in modo naturale."

    # --- CREAZIONE EPHEMERAL TOKEN ---
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/auth_tokens?key={api_key}",
                headers={"Content-Type": "application/json"},
                json={
                    "uses": 1,
                    "expireTime": (datetime.utcnow() + timedelta(minutes=5)).isoformat() + "Z"
                }
            )
            
            if response.status_code != 200:
                print(f"=== ERRORE GENERAZIONE TOKEN: {response.status_code} - {response.text} ===")
                raise HTTPException(status_code=500, detail="Impossibile generare il token di sicurezza per la voce.")
                
            data = response.json()
            ephemeral_token = data.get("name")
            
            if not ephemeral_token:
                raise HTTPException(status_code=500, detail="Risposta non valida da Google.")

    except Exception as e:
        print(f"=== ECCEZIONE TOKEN: {e} ===")
        raise HTTPException(status_code=500, detail="Errore di connessione con il servizio vocale.")

    return {
        "prompt": instructions,
        "api_key": ephemeral_token,
        "model": "gemini-3.8-live"
    }

@app.post("/voce/anteprima/{token}")
async def crea_anteprima_voce(token: str):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Voce non configurata.")

    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    res = sb.table("profiles").select("*").eq("access_token", token).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Profilo non trovato")
    profile = res.data[0]

    nome_cliente = profile.get("nome", "cliente")
    
    # Prompt fisso per l'anteprima
    instructions = (
        "Sei TUFELIA, consulente astrologica italiana. "
        f"Dì ESATTAMENTE e SOLO questa frase, con voce calda: "
        f"'Ciao {nome_cliente}, ti aspetto per approfondire. A presto.' "
        "Non aggiungere nessun'altra parola. Poi fermati."
    )

    # Creazione Ephemeral Token
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/auth_tokens?key={api_key}",
                headers={"Content-Type": "application/json"},
                json={
                    "uses": 1,
                    "expireTime": (datetime.utcnow() + timedelta(minutes=5)).isoformat() + "Z"
                }
            )
            if response.status_code != 200:
                raise HTTPException(status_code=500, detail="Impossibile generare il token.")
            data = response.json()
            ephemeral_token = data.get("name")
    except Exception as e:
        print(f"=== ECCEZIONE TOKEN ANTEPRIMA: {e} ===")
        raise HTTPException(status_code=500, detail="Errore di connessione.")

    return {
        "prompt": instructions,
        "api_key": ephemeral_token,
        "model": "gemini-3.8-live"
    }
# =========================================================
# ALTRI ENDPOINT (transits, telegram, cron)
# =========================================================

@app.post("/transits")
def transits(req: TransitRequest):
    tema = calcola_tema_completo(req.date, req.time, req.lat, req.lon, req.tz_offset)
    tgt = datetime.strptime(req.target_date, "%Y-%m-%d") if req.target_date else datetime.now(timezone.utc)
    jd_today = swe.julday(tgt.year, tgt.month, tgt.day, 12.0)
    transits_now = {}
    for nome, pid in PIANETI.items():
        try: transits_now[nome] = lon_to_sign(calc_ut_safe(jd_today, pid))
        except Exception: continue
    aspetti_transito = []
    for t_nome, t_pos in transits_now.items():
        for n_nome, n_pos in tema["planets"].items():
            diff = abs(t_pos["longitude"] - n_pos["longitude"])
            diff = min(diff, 360 - diff)
            for nome_asp, (ang, orb) in ASPETTI.items():
                if abs(diff - ang) <= orb:
                    aspetti_transito.append({"transito": t_nome, "natale": n_nome, "tipo": nome_asp, "orb": round(abs(diff - ang), 2)})
    return {"target_date": tgt.strftime("%Y-%m-%d"), "transits": transits_now, "aspects_to_natal": aspetti_transito}

@app.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    if not TELEGRAM_TOKEN or not TELEGRAM_API: return {"ok": True}
    try: update = await request.json()
    except Exception: return {"ok": True}
    message = update.get("message") or update.get("edited_message")
    if not message: return {"ok": True}

    chat_id = message["chat"]["id"]
    text = (message.get("text") or "").strip()

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            await send_telegram(chat_id, "Ciao! Per attivare il tuo oroscopo, apri il link dal sito TUFELIA.")
            return {"ok": True}
        token = parts[1].strip()
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("access_token", token).execute()
        if not res.data:
            await send_telegram(chat_id, "Non ho trovato il tuo profilo. Rifai l'iscrizione dal sito.")
            return {"ok": True}
        
        prof = res.data[0]
        nome = prof["nome"]

        # CONTROLLO PREVENTIVO: Questo telefono è già collegato a un altro profilo?
        existing_telegram = sb.table("profiles").select("id, nome").eq("telegram_id", str(chat_id)).execute()
        if existing_telegram.data:
            profilo_esistente = existing_telegram.data[0]
            # Se è lo stesso profilo, gli confermiamo che è già tutto a posto
            if profilo_esistente["id"] == prof["id"]:
                await send_telegram(chat_id, f"Ciao {nome}, il tuo account è già collegato correttamente. Riceverai qui i tuoi oroscopi e segnali.")
            else:
                # È un altro profilo, blocchiamo l'associazione
                await send_telegram(chat_id, 
                    f"Questo account Telegram è già collegato a un altro profilo sul sito. "
                    f"Per collegarlo a questo nuovo profilo, devi prima cancellare il collegamento dal vecchio account "
                    f"(o contattare l'assistenza). Altrimenti non potrai ricevere gli oroscopi e i segnali su questo profilo."
                )
            return {"ok": True}
        
        # Se non è collegato a nessuno, procediamo con l'associazione
        sb.table("profiles").update({"telegram_id": str(chat_id)}).eq("access_token", token).execute()
        
        await send_telegram(chat_id, f"Ciao <b>{nome}</b>, sono TUFELIA. \n\nIl tuo cielo è ora collegato a me. Da oggi, ogni settimana, riceverai qui il tuo oroscopo personale, scritto solo per te, basato sul tuo tema natale.\n\nNon previsioni uguali per tutti, ma le stelle che parlano al singolare.\n\nA presto,\nTUFELIA\n\n🌐 <a href='{SITE_URL}/sala?token={token}'>La tua Sala</a>")
        await asyncio.sleep(2)
        
        try:
            if prof.get("ultimo_oroscopo_testo"):
                oroscopo = prof["ultimo_oroscopo_testo"]
            else:
                tema = calcola_tema_completo(str(prof["birth_date"]), str(prof["birth_time"])[:5], float(prof["birth_lat"]), float(prof["birth_lon"]), 1.0)
                report = genera_report_interno(prof, tema, sb)
                oroscopo = await genera_oroscopo_settimanale(report)
                if oroscopo:
                    sb.table("profiles").update({"ultimo_oroscopo_testo": oroscopo}).eq("id", prof["id"]).execute()
            
            if oroscopo and not oroscopo.startswith("ERRORE"):
                adesso = datetime.now(timezone.utc)
                week_start_loc = (adesso - timedelta(days=adesso.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
                week_end_loc = week_start_loc + timedelta(days=6)
                data_inizio = week_start_loc.strftime("%d/%m")
                data_fine = week_end_loc.strftime("%d/%m")
                testo = f"<b>Oroscopo settimanale dal {data_inizio} al {data_fine}</b>\n\n{oroscopo}\n\n🌐 <a href='{SITE_URL}/sala?token={token}'>Approfondisci nella tua sala</a>"
                await send_telegram(chat_id, testo)
                sb.table("profiles").update({"ultimo_oroscopo_inviato": adesso.isoformat()}).eq("id", prof["id"]).execute()
            else:
                await send_telegram(chat_id, "Le stelle sono un po' confuse in questo momento. Riprova più tardi.")
        except Exception as e:
            print(f"=== ECCEZIONE OROSCOPO: {e} ===")
            await send_telegram(chat_id, "C'è stato un problema con le stelle. Riprova più tardi.")

        return {"ok": True}
        
    if text == "/stop":
        await unlink_telegram_account(chat_id)
        await send_telegram(chat_id, "Va bene. Usa /start TOKEN per riattivare.")
        return {"ok": True}
    await send_telegram(chat_id, "Comando non riconosciuto.")
    return {"ok": True}

# =========================================================
# CRON
# =========================================================

@app.post("/cron/oroscopo-settimanale")
async def cron_oroscopo_settimanale(request: Request):
    try:
        if not CRON_SECRET: raise HTTPException(status_code=500, detail="CRON_SECRET non configurato.")
        if request.headers.get("x-cron-secret", "") != CRON_SECRET: raise HTTPException(status_code=403, detail="Non autorizzato.")
        if not SUPABASE_URL or not SUPABASE_KEY: raise HTTPException(status_code=500, detail="Supabase non configurato.")

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").execute()
        utenti = [u for u in (res.data or []) if u.get("telegram_id")]
        
        adesso = datetime.now(timezone.utc)

        inviati = 0
        in_coda = 0
        errori = 0

        for u in utenti:
            nome = u.get("nome", "?")
             ultimo = u.get("ultimo_oroscopo_inviato")
            
            week_start_utc = (adesso - timedelta(days=adesso.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            if ultimo:
                try:
                    dt_ultimo = datetime.fromisoformat(ultimo.replace("Z", "+00:00"))
                    if dt_ultimo >= week_start_utc:
                        continue
                except Exception:
                    pass

            try:
                tema = calcola_tema_completo(str(u["birth_date"]), str(u["birth_time"])[:5], float(u["birth_lat"]), float(u["birth_lon"]), 1.0)
                report = genera_report_interno(u, tema, sb)
                oroscopo = await genera_oroscopo_settimanale(report)

                if not oroscopo:
                    sb.table("coda_invii").insert({"profile_id": u["id"], "tipo": "oroscopo", "contenuto": "", "tentativi": 0}).execute()
                    in_coda += 1
                    continue

                sb.table("profiles").update({"ultimo_oroscopo_testo": oroscopo}).eq("id", u["id"]).execute()

                week_start_loc = (adesso - timedelta(days=adesso.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
                week_end_loc = week_start_loc + timedelta(days=6)
                data_inizio = week_start_loc.strftime("%d/%m")
                data_fine = week_end_loc.strftime("%d/%m")
                testo = f"<b>Oroscopo settimanale dal {data_inizio} al {data_fine}</b>\n\n{oroscopo}\n\n🌐 <a href='{SITE_URL}/sala?token={u['access_token']}'>Approfondisci nella tua sala</a>"
                
                chat_id = int(u["telegram_id"])
                await send_telegram(chat_id, testo)
                
                sb.table("profiles").update({"ultimo_oroscopo_inviato": adesso.isoformat()}).eq("id", u["id"]).execute()
                inviati += 1
            except Exception as e:
                errori += 1
                print(f"=== CRON: errore per {nome}: {e} ===")

        return {"status": "ok", "inviati": inviati, "in_coda": in_coda, "errori": errori}
    except HTTPException: raise
    except Exception as e:
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Errore: {e}")

@app.post("/cron/alert-mensili")
async def cron_alert_mensili(request: Request):
    try:
        if not CRON_SECRET: raise HTTPException(status_code=500, detail="CRON_SECRET non configurato.")
        if request.headers.get("x-cron-secret", "") != CRON_SECRET: raise HTTPException(status_code=403, detail="Non autorizzato.")
        if not SUPABASE_URL or not SUPABASE_KEY: raise HTTPException(status_code=500, detail="Supabase non configurato.")

        # Importiamo la funzione per calcolare le stelle del singolo transito
        from transiti import calcola_stelle_transiti

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        
        # 1. Prendiamo tutti gli alert non inviati
        res = sb.table("alerts").select("*, profiles(*)").eq("inviato", False).execute()
        elementi = res.data or []

        if not elementi: return {"status": "ok", "inviati": 0}

        # 2. Raggruppiamo per profilo (utente)
        alert_per_utente = {}
        for el in elementi:
            prof_id = el["profile_id"]
            if prof_id not in alert_per_utente:
                alert_per_utente[prof_id] = []
            alert_per_utente[prof_id].append(el)

        inviati = 0
        adesso = datetime.now(timezone.utc)

        for prof_id, lista_alert in alert_per_utente.items():
            prof = lista_alert[0].get("profiles")
            if not prof or not prof.get("telegram_id"):
                continue

            # --- CONTROLLO DEL FRENO (Max 2 al mese distanziati) ---
            ultimo_invio_str = prof.get("last_alert_sent")
            if ultimo_invio_str:
                try:
                    dt_ultimo = datetime.fromisoformat(ultimo_invio_str.replace("Z", "+00:00"))
                    giorni_passati = (adesso - dt_ultimo).days
                    if giorni_passati < 14:
                        continue # Salta questo utente, ha ricevuto un alert da meno di 14 giorni
                except Exception as e:
                    print(f"=== Errore parsing last_alert_sent per {prof.get('nome')}: {e} ===")

            # 3. Scegliamo UN SOLO alert per utente (il più vicino nel tempo)
            lista_alert.sort(key=lambda x: x.get("data_evento", "9999-12-31"))
            alert_da_inviare = lista_alert[0]

            try:
                chat_id = int(prof["telegram_id"])
                nome = prof.get("nome", "")
                
                # Formattiamo il messaggio
                descrizione = alert_da_inviare.get("descrizione", "")
                parti = descrizione.split("_")
                
                if len(parti) >= 3:
                    pianeta = parti[0]
                    aspetto = parti[1]
                    punto_natale = parti[2]
                    testo_evento = f"{pianeta} in {aspetto} al tuo {punto_natale}"
                    
                    # Calcoliamo le stelle per questo singolo transito
                    stelle_num = calcola_stelle_transiti([{
                        "pianeta_transito": pianeta, 
                        "aspetto": aspetto
                    }])
                    stelle_str = "★" * stelle_num + "☆" * (5 - stelle_num)
                    testo_evento += f" <b>{stelle_str}</b>"
                else:
                    testo_evento = descrizione

                # Se è un alert veloce, aggiungiamo un'emoji diversa o un testo più snello
                tipo_alert = alert_da_inviare.get("tipo", "transito_lento")
                
                if tipo_alert == "transito_veloce":
                    testo = f"Un soffio dalle stelle... 🌬️\n\nCiao <b>{nome}</b>,\n{testo_evento}\n\n🌐 <a href='{SITE_URL}/sala'>Scopri di più nella tua sala</a>"
                else:
                    testo = f"Un segnale importante dalle stelle... \n\nCiao <b>{nome}</b>,\n{testo_evento}\n\n🌐 <a href='{SITE_URL}/sala'>Approfondisci nella tua sala</a>"

                await send_telegram(chat_id, testo)
                
                # Segniamo come inviato SOLO l'alert scelto
                sb.table("alerts").update({"inviato": True}).eq("id", alert_da_inviare["id"]).execute()
                
                # AGGIORNIAMO LA DATA DELL'ULTIMO ALERT INVIATO SUL PROFILO
                sb.table("profiles").update({"last_alert_sent": adesso.isoformat()}).eq("id", prof["id"]).execute()
                
                inviati += 1
                
            except Exception as e:
                print(f"=== Errore invio alert {alert_da_inviare['id']}: {e} ===")

        return {"status": "ok", "inviati": inviati}
    except HTTPException: raise
    except Exception as e:
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Errore: {e}")

@app.post("/cron/auguri-compleanno")
async def cron_auguri_compleanno(request: Request):
    try:
        if not CRON_SECRET: raise HTTPException(status_code=500, detail="CRON_SECRET non configurato.")
        if request.headers.get("x-cron-secret", "") != CRON_SECRET: raise HTTPException(status_code=403, detail="Non autorizzato.")
        if not SUPABASE_URL or not SUPABASE_KEY: raise HTTPException(status_code=500, detail="Supabase non configurato.")

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        
        oggi = datetime.now(timezone.utc)
        giorno = oggi.day
        mese = oggi.month
        anno = oggi.year
        
        print(f"=== CRON AUGURI: oggi è {giorno}/{mese}/{anno} ===")
        
        res = sb.table("profiles").select("*").execute()
        totale_profili = len(res.data or [])
        con_telegram = 0
        compleanni_oggi = []
        
        for prof in res.data or []:
            if prof.get("telegram_id"):
                con_telegram += 1
            if not prof.get("birth_date") or not prof.get("telegram_id"):
                continue
            bd = str(prof["birth_date"])[:10]
            try:
                anno_bd, mese_bd, giorno_bd = bd.split("-")
                if int(giorno_bd) == giorno and int(mese_bd) == mese:
                    compleanni_oggi.append(prof)
                    print(f"=== CRON AUGURI: trovato compleanno per {prof.get('nome')} (nato il {bd}) ===")
            except Exception as e:
                print(f"=== CRON AUGURI: errore parsing data {bd}: {e} ===")
                continue

        print(f"=== CRON AUGURI: totale profili {totale_profili}, con telegram {con_telegram}, compleanni oggi {len(compleanni_oggi)} ===")

        inviati = 0
        for prof in compleanni_oggi:
            try:
                chat_id = int(prof["telegram_id"])
                nome = prof.get("nome", "")
                testo = f"🎂 <b>Buon compleanno, {nome}!</b> 🌙\n\nIl tuo sole torna nel punto in cui è iniziato tutto. Che questo nuovo anno ti porti luce, consapevolezza e tutto ciò che desideri.\n\n🌐 <a href='{SITE_URL}/sala'>Entra nella tua sala</a>"
                await send_telegram(chat_id, testo)
                sb.table("profiles").update({"birthday_sent_year": anno}).eq("id", prof["id"]).execute()
                inviati += 1
                print(f"=== CRON AUGURI: inviato a {nome} ===")
            except Exception as e:
                print(f"=== Errore invio auguri a {prof['nome']}: {e} ===")

        return {"status": "ok", "inviati": inviati, "compleanni_trovati": len(compleanni_oggi)}
    except HTTPException: raise
    except Exception as e:
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Errore: {e}")

@app.post("/cron/recupera-coda")
async def cron_recupera_coda(request: Request):
    try:
        if not CRON_SECRET: raise HTTPException(status_code=500, detail="CRON_SECRET non configurato.")
        if request.headers.get("x-cron-secret", "") != CRON_SECRET: raise HTTPException(status_code=403, detail="Non autorizzato.")

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("coda_invii").select("*").lt("tentativi", 20).order("creato_il").limit(10).execute()
        elementi = res.data or []

        if not elementi: return {"status": "ok", "recuperati": 0}
        recuperati = 0
        falliti = 0

        for el in elementi:
            try:
                prof_res = sb.table("profiles").select("*").eq("id", el["profile_id"]).execute()
                if not prof_res.data:
                    sb.table("coda_invii").delete().eq("id", el["id"]).execute()
                    continue
                u = prof_res.data[0]

                ultimo = u.get("ultimo_oroscopo_inviato")
                if ultimo:
                    dt_ultimo = datetime.fromisoformat(ultimo.replace("Z", "+00:00"))
                    adesso = datetime.now(timezone.utc)
                    inizio_settimana = adesso - timedelta(days=adesso.weekday(), hours=adesso.hour, minutes=adesso.minute, seconds=adesso.second)
                    if dt_ultimo >= inizio_settimana:
                        sb.table("coda_invii").delete().eq("id", el["id"]).execute()
                        continue

                tema = calcola_tema_completo(str(u["birth_date"]), str(u["birth_time"])[:5], float(u["birth_lat"]), float(u["birth_lon"]), 1.0)
                report = genera_report_interno(u, tema, sb)
                oroscopo = await genera_oroscopo_settimanale(report)

                if not oroscopo:
                    sb.table("coda_invii").update({"tentativi": (el.get("tentativi", 0) + 1), "ultimo_tentativo": datetime.now(timezone.utc).isoformat()}).eq("id", el["id"]).execute()
                    falliti += 1
                    continue

                sb.table("profiles").update({"ultimo_oroscopo_testo": oroscopo}).eq("id", u["id"]).execute()

                nome = u.get("nome", "")
                adesso = datetime.now(timezone.utc)
                data_inizio = adesso.strftime("%d/%m")
                data_fine = (adesso + timedelta(days=6)).strftime("%d/%m")
                testo = f"<b>Oroscopo settimanale dal {data_inizio} al {data_fine}</b>\n\n{oroscopo}\n\n🌐 <a href='{SITE_URL}/sala?token={u['access_token']}'>Approfondisci nella tua sala</a>"
                
                chat_id = int(u["telegram_id"])
                await send_telegram(chat_id, testo)
                
                sb.table("profiles").update({"ultimo_oroscopo_inviato": adesso.isoformat()}).eq("id", u["id"]).execute()
                sb.table("coda_invii").delete().eq("id", el["id"]).execute()
                recuperati += 1
            except Exception as e:
                falliti += 1
                print(f"=== CRON CODA: errore: {e} ===")

        return {"status": "ok", "recuperati": recuperati, "falliti": falliti}
    except HTTPException: raise
    except Exception as e:
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Errore: {e}")

# =========================================================
# CRON PER LA GENERAZIONE DEI LIBRI
# =========================================================

@app.post("/cron/genera-libri")
async def cron_genera_libri(request: Request):
    try:
        if not CRON_SECRET: raise HTTPException(status_code=500, detail="CRON_SECRET non configurato.")
        if request.headers.get("x-cron-secret", "") != CRON_SECRET: raise HTTPException(status_code=403, detail="Non autorizzato.")
        if not SUPABASE_URL or not SUPABASE_KEY: raise HTTPException(status_code=500, detail="Supabase non configurato.")

        # Calcolo dinamico dell'anno (Nov/Dic -> anno prossimo, Gen -> anno corrente)
        ora = datetime.now()
        anno_libro = ora.year if ora.month == 1 else ora.year + 1

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        
        res = sb.table("libri_in_coda").select("*").eq("stato", "in_attesa").limit(1).execute()
        if not res.data:
            return {"status": "ok", "message": "Nessun libro in coda."}
        
        libro_da_generare = res.data[0]
        profile_id = libro_da_generare["profile_id"]

        sb.table("libri_in_coda").update({"stato": "in_generazione"}).eq("id", libro_da_generare["id"]).execute()

        prof_res = sb.table("profiles").select("*").eq("id", profile_id).execute()
        if not prof_res.data:
            sb.table("libri_in_coda").update({"stato": "errore"}).eq("id", libro_da_generare["id"]).execute()
            return {"status": "error", "message": "Profilo non trovato."}
        
        profile = prof_res.data[0]

        tema = calcola_tema_completo(
            str(profile["birth_date"]), str(profile["birth_time"])[:5],
            float(profile["birth_lat"]), float(profile["birth_lon"]), 1.0,
        )
        report = genera_report_interno(profile, tema, sb)
        
        settori = await genera_settori_tema(report)

        from libro import genera_libro_completo
        # Passiamo l'anno dinamico
        percorso_file = await genera_libro_completo(profile, report, tema, settori, anno_libro)

        # INVIO EMAIL AL CLIENTE
        email_cliente = profile.get("email")
        nome_cliente = profile.get("nome", "Cliente")
        
        if email_cliente:
            # Passiamo l'anno dinamico
            await invia_email_libro(email_cliente, nome_cliente, percorso_file, anno_libro)
        else:
            print(f"=== NESSUN EMAIL PER IL PROFILO {profile_id} ===")

        # ELIMINIAMO IL FILE TEMPORANEO
        if os.path.exists(percorso_file):
            os.remove(percorso_file)
            print(f"=== FILE TEMPORANEO {percorso_file} ELIMINATO ===")

        sb.table("libri_in_coda").update({
            "stato": "completato",
            "url_pdf": "inviato_via_email" # Segnaposto, non c'è più un URL
        }).eq("id", libro_da_generare["id"]).execute()

        return {"status": "ok", "message": f"Libro {anno_libro} generato, inviato via email e file temporaneo eliminato."}

    except HTTPException: raise
    except Exception as e:
        print(traceback.format_exc())
        try:
            sb = create_client(SUPABASE_URL, SUPABASE_KEY)
            sb.table("libri_in_coda").update({"stato": "errore"}).eq("id", libro_da_generare["id"]).execute()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Errore: {e}")
@app.get("/scarica-libro/{profile_id}")
async def scarica_libro(profile_id: str):
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        # Prende l'ultimo libro completato per questo profilo
        res = sb.table("libri_in_coda").select("url_pdf").eq("profile_id", profile_id).eq("stato", "completato").order("created_at", desc=True).limit(1).execute()
        
        if not res.data or not res.data[0].get("url_pdf"):
            raise HTTPException(status_code=404, detail="Libro non ancora pronto. Torna tra poco.")
            
        url_pdf = res.data[0]["url_pdf"].strip().rstrip("?").strip()
        
        # Reindirizza al file su Supabase
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url=url_pdf)
        
    except HTTPException: raise
    except Exception as e:
        print(f"=== ERRORE scarica libro: {e} ===")
        raise HTTPException(status_code=500, detail=f"Errore: {str(e)}")

@app.post("/acquista-libro/{token}")
async def acquista_libro(token: str, background_tasks: BackgroundTasks):
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("access_token", token).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Profilo non trovato")
        profile = res.data[0]

        existing = sb.table("libri_in_coda").select("*").eq("profile_id", profile["id"]).execute()
        if existing.data:
            return {"status": "ok", "message": "Libro già in coda o completato."}

        # 1. Mettiamo in coda il libro
        sb.table("libri_in_coda").insert({
            "profile_id": profile["id"],
            "stato": "in_attesa"
        }).execute()

        # 2. Facciamo partire SUBITO la generazione (in background)
        async def genera_in_background():
            try:
                async with httpx.AsyncClient(timeout=600) as client:
                    await client.post(
                        "https://luna2-api.onrender.com/cron/genera-libri",
                        headers={"x-cron-secret": CRON_SECRET}
                    )
            except Exception as e:
                print(f"=== ERRORE GENERAZIONE BACKGROUND: {e} ===")
        
        background_tasks.add_task(genera_in_background)
        
        return {"status": "ok", "message": "Libro messo in coda e generazione avviata."}
    except HTTPException: raise
    except Exception as e:
        print(f"=== ERRORE acquista libro: {e} ===")
        raise HTTPException(status_code=500, detail=str(e))

async def invia_email_libro(email_cliente: str, nome_cliente: str, percorso_file: str, anno_libro: int):
    """Invia l'email con il libro in allegato."""
    import base64
    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        print("=== ERRORE EMAIL: RESEND_API_KEY non configurata ===")
        return False
    
    if not os.path.exists(percorso_file):
        print(f"=== ERRORE: File {percorso_file} non trovato ===")
        return False

    with open(percorso_file, "rb") as f:
        file_content = f.read()
    
    file_base64 = base64.b64encode(file_content).decode('utf-8')
    
    html_content = f"""
    <div style="font-family: Georgia, serif; max-width: 100%; width: 100%; background-color: #fcfbf7; padding: 20px; box-sizing: border-box; color: #1a1a1a;">
        <h1 style="color: #0d1321; text-align: center; font-size: 22px; margin-bottom: 5px;">Il Tuo Cielo {anno_libro}</h1>
        <h2 style="color: #b89752; text-align: center; font-size: 16px; margin-top: 0;">La tua mappa astrologica personale</h2>
        
        <p style="font-size: 14px; line-height: 1.6;">Ciao <strong>{nome_cliente}</strong>,</p>
        
        <p style="font-size: 14px; line-height: 1.6;">
            Il tuo libro astrologico personale è pronto. Abbiamo analizzato il tuo tema natale e i transiti del {anno_libro} per creare un volume unico, dedicato solo a te.
        </p>
        
        <p style="font-size: 14px; line-height: 1.6; margin-top: 30px; text-align: center;">
            <strong>Trovi il tuo libro in allegato a questa email.</strong><br>
            Puoi scaricarlo e conservarlo per consultarlo quando vuoi.
        </p>
        
        <div style="font-size: 11px; color: #999; text-align: center; margin-top: 40px; border-top: 1px solid #ddd; padding-top: 20px;">
            <p style="margin-bottom: 5px;">TUFELIA — La tua guida tra le stelle</p>
            <p style="font-style: italic;">Questa è un'email automatica, ti preghiamo di non rispondere.</p>
        </div>
    </div>
    """
    
    payload = {
        "from": "tuFelia <noreply@tufelia.com>",
        "to": [email_cliente],
        "subject": f"Il tuo libro 'Il Tuo Cielo {anno_libro}' è pronto, {nome_cliente}!",
        "html": html_content,
        "attachments": [
            {
                "filename": f"Il_Tuo_Cielo_{anno_libro}.pdf",
                "content": file_base64
            }
        ]
    }
    
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload
            )
            if r.status_code == 200:
                print(f"=== EMAIL INVIATA CON ALLEGATO a {email_cliente} ===")
                return True
            else:
                print(f"=== ERRORE RESEND: {r.status_code} - {r.text} ===")
                return False
    except Exception as e:
        print(f"=== ERRORE INVIO EMAIL: {e} ===")
        return False


async def send_telegram(chat_id, text):
    if not TELEGRAM_API:
        print("=== TELEGRAM non configurato ===")
        return
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                f"{TELEGRAM_API}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True
                }
            )
            if r.status_code != 200:
                print(f"=== ERRORE TELEGRAM: {r.status_code} - {r.text} ===")
    except Exception as e:
        print(f"=== ECCEZIONE TELEGRAM: {e} ===")


@app.post("/cancella-account/{token}")
async def cancella_account(token: str):
    try:
        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("access_token", token).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Profilo non trovato")
        profile = res.data[0]
        email = profile.get("email")
        
        if email:
            await cancella_da_brevo(email)
        
        sb.table("profiles").update({
            "nome": "Utente Cancellato",
            "email": None,
            "telefono": None,
            "telegram_id": None, # <-- AGGIUNTO: libera l'ID Telegram
            "note": "Richiesta cancellazione",
            "marketing_consent": False,
            "cessione_terzi": False
        }).eq("id", profile["id"]).execute()
        
        return {"status": "ok", "message": "Account cancellato."}
    except HTTPException: raise
    except Exception as e:
        print(f"=== ERRORE CANCELLAZIONE ACCOUNT: {e} ===")
        raise HTTPException(status_code=500, detail=str(e))


async def unlink_telegram_account(chat_id):
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    try:
        sb.table("profiles").update({"telegram_id": None}).eq("telegram_id", str(chat_id)).execute()
    except Exception: pass
    # =========================================================
# ADMIN PANEL
# =========================================================

@app.get("/admin/clienti")
async def admin_clienti(password: str = ""):
    try:
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if not admin_password or password != admin_password:
            raise HTTPException(status_code=403, detail="Non autorizzato.")

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").order("created_at", desc=True).execute()
        clienti = res.data or []

        libri_res = sb.table("libri_in_coda").select("profile_id, stato").execute()
        libri_map = {}
        for l in (libri_res.data or []):
            libri_map[l["profile_id"]] = l["stato"]

        risultato = []
        for c in clienti:
            eta = None
            segno = ""
            data_nascita = str(c.get("birth_date", ""))[:10] if c.get("birth_date") else ""
            if data_nascita:
                try:
                    from datetime import date
                    anno, mese, giorno = map(int, data_nascita.split("-"))
                    oggi = date.today()
                    eta = oggi.year - anno - ((oggi.month, oggi.day) < (mese, giorno))
                    segni = ["Capricorno", "Acquario", "Pesci", "Ariete", "Toro", "Gemelli", "Cancro", "Leone", "Vergine", "Bilancia", "Scorpione", "Sagittario"]
                    idx = (mese - 1) * 2 + (1 if giorno >= 21 else 0)
                    if idx >= 24: idx -= 24
                    segno = segni[idx // 2]
                except:
                    eta = None

            risultato.append({
                "id": c["id"],
                "nome": c.get("nome"),
                "email": c.get("email"),
                "telefono": c.get("telefono") or "",
                "sesso": c.get("sesso", "Non specificato"),
                "eta": eta,
                "data_nascita": data_nascita,
                "segno": segno,
                "citta": c.get("birth_city", ""),
                "credito_secondi": c.get("credito_secondi", 0),
                "is_paying": c.get("is_paying", False),
                "telegram_id": c.get("telegram_id"),
                "created_at": c.get("created_at"),
                "libro": libri_map.get(c["id"], "nessuno"),
                "marketing_consent": c.get("marketing_consent", False),
                "importo_totale": float(c.get("importo_totale") or 0),
                "data_ultimo_pagamento": c.get("data_ultimo_pagamento"),
                "note": c.get("note", ""),
                "stato": c.get("stato", "attivo"),
                "last_login": c.get("last_login"),             # NUOVO
                "chat_questions_used": c.get("chat_questions_used", 0), # NUOVO
                "ultimo_sogno_gratuito": c.get("ultimo_sogno_gratuito")  # NUOVO
            })

        return {"status": "ok", "clienti": risultato, "totale": len(risultato)}
    except HTTPException: raise
    except Exception as e:
        print(f"=== ERRORE ADMIN CLIENTI: {e} ===")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/admin/regala-minuti/{profile_id}")
async def admin_regala_minuti(profile_id: str, minuti: int = 15, password: str = ""):
    try:
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if not admin_password or password != admin_password:
            raise HTTPException(status_code=403, detail="Non autorizzato.")

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("id", profile_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Cliente non trovato")
        
        profile = res.data[0]
        credito_attuale = profile.get("credito_secondi") or 0
        nuovo_credito = credito_attuale + (minuti * 60)
        
        sb.table("profiles").update({"credito_secondi": nuovo_credito}).eq("id", profile_id).execute()
        
        return {"status": "ok", "message": f"Regalati {minuti} minuti a {profile.get('nome')}. Nuovo credito: {nuovo_credito} secondi."}
    except HTTPException: raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/admin/nota/{profile_id}")
async def admin_nota(profile_id: str, nota: str = "", password: str = ""):
    if password != os.getenv("ADMIN_PASSWORD", ""): 
        raise HTTPException(status_code=403, detail="Non autorizzato.")
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    sb.table("profiles").update({"note": nota}).eq("id", profile_id).execute()
    return {"status": "ok"}


@app.post("/admin/blocca/{profile_id}")
async def admin_blocca(profile_id: str, password: str = ""):
    if password != os.getenv("ADMIN_PASSWORD", ""): 
        raise HTTPException(status_code=403, detail="Non autorizzato.")
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    sb.table("profiles").update({"stato": "bloccato"}).eq("id", profile_id).execute()
    return {"status": "ok"}


@app.post("/admin/cancella/{profile_id}")
async def admin_cancella(profile_id: str, password: str = ""):
    if password != os.getenv("ADMIN_PASSWORD", ""): 
        raise HTTPException(status_code=403, detail="Non autorizzato.")
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    sb.table("profiles").update({"stato": "cancellato", "email": None, "nome": "Utente Cancellato"}).eq("id", profile_id).execute()
    return {"status": "ok"}


@app.post("/admin/genera-libro/{profile_id}")
async def admin_genera_libro(profile_id: str, password: str = ""):
    if password != os.getenv("ADMIN_PASSWORD", ""): 
        raise HTTPException(status_code=403, detail="Non autorizzato.")
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    
    # Rimuoviamo eventuali libri vecchi per questo utente
    sb.table("libri_in_coda").delete().eq("profile_id", profile_id).execute()
    
    # Mettiamo in coda un nuovo libro
    sb.table("libri_in_coda").insert({"profile_id": profile_id, "stato": "in_attesa"}).execute()
    
    # Facciamo partire la generazione (chiamata al cron)
    async with httpx.AsyncClient(timeout=600) as client:
        await client.post("https://luna2-api.onrender.com/cron/genera-libri", headers={"x-cron-secret": CRON_SECRET})
    
    return {"status": "ok", "message": "Libro in generazione. Arriverà via email."}

@app.post("/admin/invia-email/{profile_id}")
async def admin_invia_email(profile_id: str, payload: dict, password: str = ""):
    try:
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if not admin_password or password != admin_password:
            raise HTTPException(status_code=403, detail="Non autorizzato.")

        sb = create_client(SUPABASE_URL, SUPABASE_KEY)
        res = sb.table("profiles").select("*").eq("id", profile_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Cliente non trovato")
        
        cliente = res.data[0]
        email_cliente = cliente.get("email")
        nome_cliente = cliente.get("nome", "Cliente")
        
        if not email_cliente:
            raise HTTPException(status_code=400, detail="Il cliente non ha un'email registrata.")

        oggetto = payload.get("oggetto", "Messaggio da TUFELIA")
        messaggio = payload.get("messaggio", "")

        if not messaggio:
            raise HTTPException(status_code=400, detail="Il messaggio non può essere vuoto.")

        api_key = os.getenv("RESEND_API_KEY")
        if not api_key:
            raise HTTPException(status_code=500, detail="Resend non configurato.")

        html_content = f"""
        <div style="font-family: Georgia, serif; max-width: 100%; width: 100%; background-color: #fcfbf7; padding: 20px; box-sizing: border-box; color: #1a1a1a;">
            <h1 style="color: #0d1321; text-align: center; font-size: 22px; margin-bottom: 5px;">TUFELIA</h1>
            <h2 style="color: #b89752; text-align: center; font-size: 16px; margin-top: 0;">Messaggio Personale</h2>
            
            <p style="font-size: 14px; line-height: 1.6;">Ciao <strong>{nome_cliente}</strong>,</p>
            
            <div style="background-color: #fff; padding: 20px; border-radius: 8px; border: 1px solid #ddd; font-size: 14px; line-height: 1.6; white-space: pre-wrap;">
                {messaggio}
            </div>
            
            <div style="font-size: 11px; color: #999; text-align: center; margin-top: 40px; border-top: 1px solid #ddd; padding-top: 20px;">
                <p style="margin-bottom: 5px;">TUFELIA — La tua guida tra le stelle</p>
                <p style="font-style: italic;">Se desideri rispondere, puoi farlo direttamente a questa email.</p>
            </div>
        </div>
        """

        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "from": "TUFELIA <ciao@tufelia.com>", # Uso ciao@ per far capire che possono rispondere
                    "to": [email_cliente],
                    "reply_to": "ciao@tufelia.com",
                    "subject": oggetto,
                    "html": html_content
                }
            )
            if r.status_code != 200:
                print(f"=== ERRORE RESEND: {r.status_code} - {r.text} ===")
                raise HTTPException(status_code=500, detail="Errore durante l'invio dell'email.")

        return {"status": "ok", "message": "Email inviata con successo."}
    except HTTPException: raise
    except Exception as e:
        print(f"=== ERRORE ADMIN EMAIL: {e} ===")
        raise HTTPException(status_code=500, detail=str(e))
