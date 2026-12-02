import json
import os
import re
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CARPETA_JSONL = Path(os.getenv("CARPETA_JSONL", str(BASE_DIR / "data_arco3")))
ARCO_MAXIMO_PERMITIDO = 3

PERSONAJES_ARCO_3 = {
    "Monkey D. Luffy": ["luffy", "sombrero de paja", "mugiwara", "lufi"],
    "Alvida": ["alvida"],
    "Roronoa Zoro": ["zoro", "roronoa", "soro", "zolo"],
    "Nami": ["nami"],
    "Buggy": ["buggy", "payaso buggy", "bugi"],
    "Usopp": ["usopp", "nariz larga", "capitan usopp", "capitán usopp", "usop"],
    "Kaya": ["kaya"],
    "Kuro": ["kuro", "klahadore"],
    "Jango": ["jango"],
    "Buchi": ["buchi"],
    "Sham": ["sham"],
    "Ninjin": ["ninjin"],
    "Piiman": ["piiman"],
    "Tamanegi": ["tamanegi"],
    "Merry": ["merry"],
}

PERSONAJES_POSTERIORES_BLOQUEADOS = {
    "Sanji": ["sanji", "ceja rizada", "pierna negra"],
    "Zeff": ["zeff", "patas rojas", "chef zeff", "pie rojo"],
    "Don Krieg": ["don krieg", "krieg"],
    "Gin": ["gin", "hombre demonio"],
    "Mihawk": ["mihawk", "ojos de halcon", "ojos de halcón"],
    "Arlong": ["arlong"],
    "Nojiko": ["nojiko"],
    "Genzo": ["genzo"],
    "Bell-mere": ["bell-mere", "bellmere", "bellemere"],
    "Smoker": ["smoker"],
    "Tashigi": ["tashigi"],
    "Vivi": ["vivi", "miss wednesday"],
    "Chopper": ["chopper", "tony tony chopper"],
}


def norm(texto: str) -> str:
    t = "".join(
        c for c in unicodedata.normalize("NFD", str(texto).lower()) if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s\.-]+", " ", t)).strip()


def construir_alias(diccionario: dict) -> list[tuple[str, str]]:
    pares = []
    for canon, aliases in diccionario.items():
        for alias in [canon] + aliases:
            a_norm = norm(alias)
            if len(a_norm) >= 2:
                pares.append((a_norm, canon))
    pares.sort(key=lambda x: len(x[0]), reverse=True)
    return pares


ALIAS_PERMITIDOS = construir_alias(PERSONAJES_ARCO_3)
ALIAS_BLOQUEADOS = construir_alias(PERSONAJES_POSTERIORES_BLOQUEADOS)


def detectar_personajes_permitidos(texto: str) -> list[str]:
    t_norm = norm(texto)
    encontrados, vistos = [], set()
    for alias_norm, canon in ALIAS_PERMITIDOS:
        if re.search(rf"(?<![a-z0-9]){re.escape(alias_norm)}(?![a-z0-9])", t_norm):
            if canon not in vistos:
                vistos.add(canon)
                encontrados.append(canon)
    return encontrados


def detectar_personajes_futuros(texto: str) -> list[str]:
    t_norm = norm(texto)
    futuros, vistos = [], set()
    for alias_norm, canon in ALIAS_BLOQUEADOS:
        if re.search(rf"(?<![a-z0-9]){re.escape(alias_norm)}(?![a-z0-9])", t_norm):
            if canon not in vistos:
                vistos.add(canon)
                futuros.append(canon)
    return futuros


def limpiar_menciones_futuras(texto: str) -> str:
    limpio = texto
    for alias_norm, _ in ALIAS_BLOQUEADOS:
        limpio = re.sub(
            rf"(?<![a-z0-9]){re.escape(alias_norm)}(?![a-z0-9])",
            "alguien aún no presentado hasta el Arco 3",
            limpio,
            flags=re.IGNORECASE,
        )
    return limpio


def extraer_arco_de_nombre(nombre: str) -> int | None:
    m = re.match(r"^\s*0?(\d{1,2})\b", nombre) or re.search(r"\barco[_\s-]*0?(\d{1,2})\b", nombre, re.I)
    return int(m.group(1)) if m else None


def _primer_campo(data: dict, claves: list[str], defecto=""):
    for k in claves:
        if k in data and data[k] is not None:
            return data[k]
    return defecto


def cargar_chunks_jsonl_arco_3(carpeta: Path = CARPETA_JSONL) -> list[dict]:
    chunks = []
    if not carpeta.exists():
        print(f"[AVISO] No existe la carpeta de datos: {carpeta}")
        return chunks

    for archivo in sorted(carpeta.glob("*.jsonl")):
        arco_archivo = extraer_arco_de_nombre(archivo.name)
        if arco_archivo is not None and arco_archivo > ARCO_MAXIMO_PERMITIDO:
            continue

        with archivo.open("r", encoding="utf-8", errors="ignore") as f:
            for idx_linea, linea in enumerate(f, start=1):
                linea = linea.strip()
                if not linea:
                    continue
                try:
                    data = json.loads(linea)
                except json.JSONDecodeError:
                    continue
                if not isinstance(data, dict):
                    continue

                arco_raw = _primer_campo(data, ["arco", "arc"], arco_archivo)
                try:
                    arco = int(arco_raw) if arco_raw is not None else arco_archivo
                except (ValueError, TypeError):
                    arco = arco_archivo

                if arco is not None and arco > ARCO_MAXIMO_PERMITIDO:
                    continue

                texto_raw = _primer_campo(data, ["texto", "text", "contenido", "body"], "")
                historia_raw = _primer_campo(
                    data, ["descripcion_historia", "historia", "resumen", "summary"], ""
                )
                esencia_raw = _primer_campo(data, ["esencia_escena", "esencia", "essence"], "")
                pagina = _primer_campo(data, ["pagina", "page", "num_pagina"], idx_linea)

                texto_seguro = limpiar_menciones_futuras(str(texto_raw))
                historia_segura = limpiar_menciones_futuras(str(historia_raw))
                esencia_segura = limpiar_menciones_futuras(str(esencia_raw))

                pj_raw = _primer_campo(data, ["personajes_en_escena", "personajes", "characters"], [])
                pj_texto = " ".join(pj_raw) if isinstance(pj_raw, list) else str(pj_raw)
                personajes_validos = detectar_personajes_permitidos(
                    f"{pj_texto} {historia_segura} {texto_seguro[:500]}"
                )

                chunks.append({
                    "archivo": data.get("archivo", archivo.name),
                    "arco": arco,
                    "pagina": pagina,
                    "personajes": personajes_validos,
                    "esencia": esencia_segura,
                    "historia": historia_segura,
                    "texto": texto_seguro,
                })

    return chunks


def buscar_evidencias_arco_3(pregunta: str, chunks: list[dict], top_k: int = 5) -> list[dict]:
    personajes_preg = detectar_personajes_permitidos(pregunta)
    terminos = {w for w in norm(pregunta).split() if len(w) > 2}

    puntuados = []
    for ch in chunks:
        cuerpo = f"{ch['esencia']} {ch['historia']} {ch['texto']} {' '.join(ch['personajes'])}"
        c_norm = norm(cuerpo)
        score = sum(1 for t in terminos if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", c_norm))

        if personajes_preg:
            coincidencias_pj = sum(1 for pj in personajes_preg if pj in ch["personajes"])
            if coincidencias_pj > 0:
                score += coincidencias_pj * 4
            elif any(
                re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", c_norm)
                for alias, canon in ALIAS_PERMITIDOS
                if canon in personajes_preg
            ):
                score += 3

        if score > 0:
            puntuados.append((score, ch))

    puntuados.sort(key=lambda x: x[0], reverse=True)
    return [ch for _, ch in puntuados[:top_k]]


def chatear_hasta_arco_3(pregunta: str, chunks: list[dict], llm_fn=None) -> str:
    futuros_en_pregunta = detectar_personajes_futuros(pregunta)
    personajes_en_pregunta = detectar_personajes_permitidos(pregunta)

    if futuros_en_pregunta and not personajes_en_pregunta:
        return (
            f"Solo puedo responder sobre lo ocurrido hasta el Arco 3. "
            f"{', '.join(futuros_en_pregunta)} aún no ha aparecido en la historia hasta ese punto."
        )

    evidencias = buscar_evidencias_arco_3(pregunta, chunks, top_k=5)
    if not evidencias:
        return (
            "No encontré información en los registros del Arco 1 al Arco 3 para responder eso, "
            "o es algo que aún no ha sucedido ni ocurrido hasta el Arco 3."
        )

    contexto = "\n\n".join(
        f"[{ev['archivo']} | Arco {ev['arco']} | Pág {ev['pagina']}]\n"
        f"Personajes: {', '.join(ev['personajes']) or 'No registrados'}\n"
        f"Esencia: {ev['esencia']}\n"
        f"Historia: {ev['historia']}\n"
        f"Extracto: {ev['texto'][:450]}"
        for ev in evidencias
    )

    if callable(llm_fn):
        system_prompt = (
            "Eres un asistente conversacional de One Piece estrictamente limitado hasta el Arco 3.\n"
            "1. Responde siempre en español, de forma natural, clara y amable (nunca copies bloques crudos ni 'Banda 1 / Viñeta 2').\n"
            "2. Usa únicamente la información del contexto proporcionado (Arcos 1 a 3) y menciona el archivo, capítulo si aparece en el texto, o la página cuando sea relevante.\n"
            "3. Si el usuario escribe un nombre con error ortográfico (por ejemplo 'soro' por 'Zoro'), entiéndelo amablemente como ese personaje.\n"
            "4. Jamás menciones eventos, lugares o personajes posteriores al Arco 3 ni inventes datos que no estén en el contexto."
        )
        respuesta = llm_fn(system_prompt, f"Pregunta del usuario: {pregunta}\n\nContexto:\n{contexto}")
        return limpiar_menciones_futuras(respuesta)

    salida = ["Información registrada hasta el Arco 3:"]
    for ev in evidencias:
        detalle = ev["historia"] or ev["esencia"] or ev["texto"][:220]
        salida.append(f"- ({ev['archivo']}, pág. {ev['pagina']}): {detalle}")
    return limpiar_menciones_futuras("\n".join(salida))