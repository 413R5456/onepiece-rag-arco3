import os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from google import genai
from google.genai import types
from pydantic import BaseModel
import uvicorn

from chat_onepiece_arco3 import (
    ARCO_MAXIMO_PERMITIDO,
    CARPETA_JSONL,
    cargar_chunks_jsonl_arco_3,
    chatear_hasta_arco_3,
)

DEFAULT_MODEL = "gemini-3.5-flash-lite"

app = FastAPI(title="Chatbot One Piece - Hasta Arco 3")
CHUNKS_ARCO_3 = cargar_chunks_jsonl_arco_3(CARPETA_JSONL)


class PreguntaRequest(BaseModel):
    pregunta: str


def obtener_modelo() -> str:
    modelo = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip()
    if not modelo or modelo == "gemini-2.5-flash":
        return DEFAULT_MODEL
    return modelo


def llamar_gemini(system_prompt: str, user_prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Falta configurar GEMINI_API_KEY en el entorno.")

    modelo = obtener_modelo()
    cliente = genai.Client(api_key=api_key)
    response = cliente.models.generate_content(
        model=modelo,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.35,
        ),
    )
    texto = (response.text or "").strip()
    if not texto:
        raise RuntimeError("Gemini devolvió una respuesta vacía.")
    return texto


HTML_CHAT = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>One Piece RAG (Hasta Arco 3)</title>
  <style>
    body { font-family: Arial, sans-serif; background: #111318; color: #f1f5f9; margin: 0; display: flex; justify-content: center; }
    .contenedor { width: 100%; max-width: 780px; min-height: 100vh; display: flex; flex-direction: column; padding: 16px; box-sizing: border-box; }
    h1 { font-size: 1.25rem; margin: 0 0 4px 0; color: #facc15; }
    .sub { font-size: 0.85rem; color: #94a3b8; margin-bottom: 14px; }
    .chat-box { flex: 1; background: #1e2430; border-radius: 10px; padding: 14px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; margin-bottom: 12px; max-height: 72vh; }
    .msg { padding: 10px 14px; border-radius: 8px; white-space: pre-wrap; line-height: 1.45; font-size: 0.95rem; }
    .user { background: #2563eb; align-self: flex-end; max-width: 82%; }
    .bot { background: #2d3748; align-self: flex-start; max-width: 92%; border-left: 3px solid #facc15; }
    form { display: flex; gap: 8px; }
    input { flex: 1; padding: 12px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #fff; font-size: 1rem; }
    button { padding: 12px 18px; border-radius: 8px; border: none; background: #facc15; color: #111318; font-weight: bold; cursor: pointer; }
    button:hover { background: #eab308; }
  </style>
</head>
<body>
  <div class="contenedor">
    <h1>One Piece Chatbot · Límite Estricto Arco 3</h1>
    <div class="sub">Fragmentos cargados: __TOTAL_CHUNKS__ · Sin spoilers posteriores al Arco 3</div>
    <div id="chat" class="chat-box">
      <div class="msg bot">¡Hola! Pregúntame sobre los sucesos y personajes hasta el Arco 3 (Romance Dawn, Ciudad Orange y Villa Syrup).</div>
    </div>
    <form id="form-chat">
      <input id="pregunta" type="text" placeholder="Escribe tu pregunta sobre el Arco 1 al 3..." autocomplete="off" required />
      <button type="submit">Enviar</button>
    </form>
  </div>
  <script>
    const form = document.getElementById("form-chat");
    const input = document.getElementById("pregunta");
    const chat = document.getElementById("chat");

    function agregarMensaje(texto, clase) {
      const div = document.createElement("div");
      div.className = "msg " + clase;
      div.textContent = texto;
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const texto = input.value.trim();
      if (!texto) return;
      agregarMensaje(texto, "user");
      input.value = "";
      agregarMensaje("Pensando respuesta hasta el Arco 3...", "bot");
      const cargando = chat.lastChild;

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pregunta: texto })
        });
        const data = await res.json();
        cargando.textContent = data.respuesta;
      } catch (err) {
        cargando.textContent = "Error al conectar con el servidor.";
      }
    });
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def inicio():
    return HTML_CHAT.replace("__TOTAL_CHUNKS__", str(len(CHUNKS_ARCO_3)))


@app.post("/api/chat")
def endpoint_chat(req: PreguntaRequest):
    try:
        respuesta = chatear_hasta_arco_3(req.pregunta, CHUNKS_ARCO_3, llm_fn=llamar_gemini)
    except Exception as exc:
        print(f"[ERROR LLM] {exc}")
        respuesta = chatear_hasta_arco_3(req.pregunta, CHUNKS_ARCO_3, llm_fn=None)
    return {
        "arco_maximo": ARCO_MAXIMO_PERMITIDO,
        "respuesta": respuesta,
    }


if __name__ == "__main__":
    puerto = int(os.getenv("PORT", "8000"))
    uvicorn.run("app_onepiece_arco3:app", host="0.0.0.0", port=puerto, reload=False)
