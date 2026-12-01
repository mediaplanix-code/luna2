# =========================================================
# LUNA2 — Motore dei transiti (lenti e veloci)
# =========================================================

from datetime import datetime, timedelta
import swisseph as swe

PIANETI_LENTI = {
    "Giove": swe.JUPITER,
    "Saturno": swe.SATURN,
    "Urano": swe.URANUS,
    "Nettuno": swe.NEPTUNE,
    "Plutone": swe.PLUTO,
}

PIANETI_VELOCI = {
    "Sole": swe.SUN,
    "Mercurio": swe.MERCURY,
    "Venere": swe.VENUS,
    "Marte": swe.MARS,
}

ASPETTI = {
    "congiunzione": 0,
    "sestile": 60,
    "quadratura": 90,
    "trigono": 120,
    "opposizione": 180,
}

MESI_MAPPA = {
    "Gennaio": "01", "Febbraio": "02", "Marzo": "03", "Aprile": "04", 
    "Maggio": "05", "Giugno": "06", "Luglio": "07", "Agosto": "08", 
    "Settembre": "09", "Ottobre": "10", "Novembre": "11", "Dicembre": "12"
}

def _calc_lon(jd: float, planet_id) -> float:
    res = swe.calc_ut(jd, planet_id)
    if isinstance(res, tuple):
        xx = res[0]
    else:
        xx = res
    if isinstance(xx, (tuple, list)):
        return float(xx[0]) % 360
    return float(xx) % 360

def _diff_angle(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)

def _settore_da_casa(casa: int) -> str:
    if casa in (5, 7): return "Amore e relazioni"
    if casa in (6, 10): return "Lavoro e carriera"
    if casa in (2, 8): return "Soldi e risorse"
    if casa == 4: return "Famiglia e radici"
    if casa == 1: return "Salute e benessere" # Corretto: prima era identità/corpo
    if casa == 9: return "Crescita personale" # Corretto: prima era crescita e fede
    if casa == 11: return "Amicizie e progetti"
    if casa == 12: return "Interiorità"
    if casa == 3: return "Comunicazione e studi"
    return "Vita quotidiana"

def _calcola_transiti_generico(data_inizio: str, pianeti_da_calcolare: dict, planets: dict, houses: list, ascendant: float, mc: float, planets_in_houses: dict, giorni_finestra: int = 365):
    dt_start = datetime.strptime(data_inizio, "%Y-%m-%d")
    dt_end = dt_start + timedelta(days=giorni_finestra)

    punti = {}
    for nome in ["Sole", "Luna"]:
        lon = planets.get(nome, {}).get("longitude")
        casa = planets_in_houses.get(nome)
        if lon is not None and casa:
            punti[nome] = {"lon": lon, "casa": casa}

    if ascendant is not None: punti["Ascendente"] = {"lon": ascendant, "casa": 1}
    if mc is not None: punti["MC"] = {"lon": mc, "casa": 10}

    risultati = []

    for planet_nome, planet_id in pianeti_da_calcolare.items():
        dt = dt_start
        prev_diff = {p: {} for p in punti}
        while dt <= dt_end:
            jd = swe.julday(dt.year, dt.month, dt.day, 12.0)
            try:
                lon_transito = _calc_lon(jd, planet_id)
            except Exception:
                dt += timedelta(days=1)
                continue

            for punto_nome, info in punti.items():
                lon_punto = info["lon"]
                casa = info["casa"]

                for aspetto_nome, angolo in ASPETTI.items():
                    diff = _diff_angle(lon_transito, lon_punto)
                    delta = diff - angolo
                    chiave = f"{punto_nome}_{aspetto_nome}"
                    prev_val = prev_diff[punto_nome].get(chiave)

                    if prev_val is not None:
                        if (prev_val > 0 and delta <= 0) or (prev_val < 0 and delta >= 0):
                            settore = _settore_da_casa(casa)
                            risultati.append({
                                "data_esatta": dt.strftime("%Y-%m-%d"),
                                "pianeta_transito": planet_nome,
                                "aspetto": aspetto_nome,
                                "punto_natale": punto_nome,
                                "casa_natale": casa,
                                "settore": settore,
                                "orbita_gradi": round(abs(delta), 2),
                            })
                    prev_diff[punto_nome][chiave] = delta
            dt += timedelta(days=1)

    visti = set()
    filtrati = []
    for r in risultati:
        chiave = (r["data_esatta"], r["pianeta_transito"], r["aspetto"], r["punto_natale"])
        if chiave not in visti:
            visti.add(chiave)
            filtrati.append(r)

    filtrati.sort(key=lambda x: x["data_esatta"])
    return filtrati

def calcola_transiti_lenti(data_inizio: str, planets: dict, houses: list, ascendant: float, mc: float, planets_in_houses: dict, mesi_finestra: int = 12):
    return _calcola_transiti_generico(data_inizio, PIANETI_LENTI, planets, houses, ascendant, mc, planets_in_houses, giorni_finestra=mesi_finestra * 30)

def calcola_transiti_veloci(data_inizio: str, planets: dict, houses: list, ascendant: float, mc: float, planets_in_houses: dict, giorni_finestra: int = 30):
    return _calcola_transiti_generico(data_inizio, PIANETI_VELOCI, planets, houses, ascendant, mc, planets_in_houses, giorni_finestra=giorni_finestra)


# =========================================================
# CALCOLO STELLE (VOTI REALI)
# =========================================================

def calcola_stelle_transiti(transiti: list) -> int:
    """Calcola un voto da 1 a 5 stelle basato sui transiti attivi."""
    if not transiti:
        return 3 # Neutro se non ci sono transiti
        
    punteggio = 0
    for t in transiti:
        peso = 3 if t['pianeta_transito'] in PIANETI_LENTI else 1
        aspetto = t['aspetto']
        pianeta = t['pianeta_transito']
        
        if aspetto in ["trigono", "sestile"]:
            punteggio += peso
        elif aspetto in ["quadratura", "opposizione"]:
            punteggio -= peso
        elif aspetto == "congiunzione":
            if pianeta in ["Giove", "Venere", "Sole"]:
                punteggio += peso
            elif pianeta in ["Saturno", "Marte", "Plutone"]:
                punteggio -= peso

    if punteggio >= 6: return 5
    elif punteggio >= 3: return 4
    elif punteggio >= -2: return 3
    elif punteggio >= -5: return 2
    else: return 1

def calcola_stelle_mese(mese_nome: str, transiti_lenti: list, transiti_veloci: list) -> int:
    """Calcola il voto per un mese specifico."""
    mese_num = MESI_MAPPA.get(mese_nome)
    if not mese_num: return 3
    
    transiti_mese = []
    for t in transiti_lenti + transiti_veloci:
        data = t.get("data_esatta", "")
        if f"-{mese_num}-" in data:
            transiti_mese.append(t)
            
    return calcola_stelle_transiti(transiti_mese)

def calcola_stelle_settore(settore: str, transiti_lenti: list, transiti_veloci: list) -> int:
    """Calcola il voto per un settore specifico (Amore, Lavoro, ecc)."""
    transiti_settore = []
    for t in transiti_lenti + transiti_veloci:
        if t.get("settore") == settore:
            transiti_settore.append(t)
    return calcola_stelle_transiti(transiti_settore)
