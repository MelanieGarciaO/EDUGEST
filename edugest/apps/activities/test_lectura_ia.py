"""Lectura de imágenes con IA (Gemini) y OCR mejorado como respaldo."""

import json
from datetime import date
from io import BytesIO
from unittest import mock, skipUnless

from django.test import override_settings
from PIL import Image, ImageDraw, ImageFont

from apps.reinforcement import ia

from . import lectura_archivos, nlp
from .test_lectura_archivos import ExtraerTextoBase, imagen_con_texto, pdf_escaneado

TRANSCRIPCION = "Matemática\nResolver 5 sumas de fracciones heterogéneas: 1/2 + 3/4\nViernes a las 10h00\nTraer regla."


def respuesta(texto=TRANSCRIPCION, legible=True):
    return json.dumps({"texto": texto, "legible": legible}), "modelo-prueba"


def afiche_con_dibujos():
    """Texto de la tarea rodeado de dibujos (reloj, círculos, rayas), como una ficha decorada."""
    img = Image.new("RGB", (1500, 900), "#fff8f0")
    d = ImageDraw.Draw(img)
    grande, mediana = ImageFont.load_default(size=70), ImageFont.load_default(size=40)
    d.rounded_rectangle((300, 40, 1200, 160), 40, fill="#f8c8dc")
    d.text((420, 60), "Matematica", fill="black", font=grande)
    d.text((200, 260), "Resolver 5 sumas de fracciones", fill="black", font=mediana)
    d.text((200, 420), "Viernes a las 10h00", fill="black", font=mediana)
    d.text((200, 560), "Traer regla.", fill="black", font=mediana)
    d.ellipse((1150, 380, 1420, 650), outline="#e05a7a", width=18)  # reloj
    d.text((1215, 490), "10:00", fill="black", font=mediana)
    for x in range(60, 1450, 90):  # decoración
        d.line((x, 820, x + 40, 870), fill="#f5c400", width=10)
    salida = BytesIO()
    img.save(salida, format="PNG")
    return salida.getvalue()


@override_settings(GEMINI_API_KEY="clave-de-prueba")
class LecturaConIATests(ExtraerTextoBase):
    def subir_con(self, salida, contenido=None, nombre="ficha.png"):
        llamada = mock.patch.object(ia, "_llamar_modelo", **salida)
        with llamada as m:
            r = self.subir(contenido or imagen_con_texto(), nombre)
        return r, m

    def test_la_ia_lee_la_imagen(self):
        r, m = self.subir_con({"return_value": respuesta()})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["metodo"], lectura_archivos.IMAGEN_IA)
        self.assertIn("1/2 + 3/4", r.data["texto"])
        self.assertTrue(any("con IA" in a for a in r.data["advertencias"]))
        adjuntos = m.call_args.args[3]
        self.assertEqual(adjuntos[0][1], "image/jpeg")
        self.assertTrue(adjuntos[0][2].startswith(b"\xff\xd8"))  # se envía un JPEG limpio

    def test_lo_leido_sirve_para_el_pln(self):
        r, _ = self.subir_con({"return_value": respuesta()})
        p = nlp.extraer(r.data["texto"], [(1, "Matemática")], date(2026, 12, 3), nlp=None)
        self.assertEqual(p["asignatura"], 1)
        self.assertEqual(p["hora_entrega"], "10:00")
        self.assertEqual(p["materiales"], ["regla"])

    def test_pdf_escaneado_con_ia(self):
        r, _ = self.subir_con({"return_value": respuesta()}, pdf_escaneado(), "escaneo.pdf")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["metodo"], lectura_archivos.PDF_IA)

    def test_si_la_ia_falla_se_usa_el_ocr(self):
        with mock.patch.object(lectura_archivos, "_ocr", return_value="Lenguaje: leer el cuento") as ocr:
            r, _ = self.subir_con({"side_effect": ia.IAError()})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["metodo"], lectura_archivos.IMAGEN_OCR)
        self.assertTrue(any("No se pudo leer con IA" in a for a in r.data["advertencias"]))
        ocr.assert_called_once()

    def test_imagen_sin_texto_para_la_ia_pasa_al_ocr(self):
        with mock.patch.object(lectura_archivos, "_ocr", return_value="Lenguaje: leer el cuento"):
            r, _ = self.subir_con({"return_value": respuesta("", legible=False)})
        self.assertEqual(r.data["metodo"], lectura_archivos.IMAGEN_OCR)

    @override_settings(PLN_LECTURA_IA_POR_HORA=2)
    def test_limite_por_hora_y_luego_ocr(self):
        with mock.patch.object(lectura_archivos, "_ocr", return_value="Lenguaje: leer el cuento"):
            for _ in range(2):
                self.assertEqual(self.subir_con({"return_value": respuesta()})[0].data["metodo"], "imagen_ia")
            r, m = self.subir_con({"return_value": respuesta()})
        self.assertEqual(r.data["metodo"], lectura_archivos.IMAGEN_OCR)
        self.assertTrue(any("límite de lecturas" in a for a in r.data["advertencias"]))
        m.assert_not_called()

    def test_sin_tesseract_la_imagen_se_lee_igual_con_ia(self):
        with mock.patch.object(lectura_archivos, "ocr_disponible", return_value=False):
            r, _ = self.subir_con({"return_value": respuesta()})
        self.assertEqual(r.status_code, 200)

    @override_settings(PLN_LECTURA_IA=False)
    def test_se_puede_desactivar(self):
        with mock.patch.object(lectura_archivos, "_ocr", return_value="Lenguaje: leer el cuento"):
            r, m = self.subir_con({"return_value": respuesta()})
        self.assertEqual(r.data["metodo"], lectura_archivos.IMAGEN_OCR)
        m.assert_not_called()


class LimpiezaOcrTests(ExtraerTextoBase):
    def test_une_renglones_cortados(self):
        self.assertEqual(
            lectura_archivos.limpiar_texto("Resolver 5 sumas de\nfracciones heterogéneas.\nTraer regla."),
            "Resolver 5 sumas de fracciones heterogéneas.\nTraer regla.",
        )

    def test_el_rotulo_de_la_fecha_no_queda_en_la_descripcion(self):
        p = nlp.extraer(
            "Matemática\nResolver la ficha\nFecha de entrega:\nViernes a las 10h00", [(1, "Matemática")], date(2026, 12, 3)
        )
        self.assertEqual(p["descripcion"], "Resolver la ficha")


@skipUnless(lectura_archivos.ocr_disponible(), "Tesseract (spa) no está instalado.")
class OcrConDibujosTests(ExtraerTextoBase):
    def test_descarta_el_ruido_de_los_dibujos(self):
        r = self.subir(afiche_con_dibujos(), "afiche.png")
        self.assertEqual(r.status_code, 200, r.data)
        texto = r.data["texto"]
        for esperado in ("Resolver 5 sumas de fracciones", "Viernes a las 10h00", "Traer regla"):
            self.assertIn(esperado, texto)
        # Cada renglón tiene palabras reales: no quedan restos de dibujos como «418» o «<< AY».
        for linea in texto.splitlines():
            self.assertRegex(linea, r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{3,}")
