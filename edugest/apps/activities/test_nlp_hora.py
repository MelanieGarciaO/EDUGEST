"""Hora de entrega en la indicación del docente (opcional: sin hora la entrega vale todo el día)."""

from .test_nlp import MATE, MotorBase


class HoraTests(MotorBase):
    def hora(self, texto):
        return self.extraer(texto)["hora_entrega"]

    def test_formatos_reconocidos(self):
        casos = {
            "Matemática: entregar el viernes a las 10": "10:00",
            "Matemática: entregar el viernes hasta las 10:30": "10:30",
            "Matemática: entregar el viernes a las 9h45": "09:45",
            "Matemática: entregar el viernes a las 14:00 horas": "14:00",
            "Matemática: entregar el viernes antes de las 7 de la mañana": "07:00",
            "Matemática: entregar el viernes a las 4 de la tarde": "16:00",
            "Matemática: entregar el viernes a las 8 pm": "20:00",
            "Matemática: entregar el viernes a las 10:45 a. m.": "10:45",
            "Matemática: entregar el viernes a la 1 de la tarde": "13:00",
            "Matemática: entregar el viernes a las diez de la mañana": "10:00",
            "Matemática: entregar el viernes al mediodía": "12:00",
            "Matemática: entregar el viernes hasta las 23h59": "23:59",
        }
        for texto, esperada in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(self.hora(texto), esperada)

    def test_numeros_de_la_tarea_no_son_horas(self):
        for texto in (
            "Matemática: resolver 3:4 = x:12 para el viernes",
            "Matemática: plano a escala 1:100 para el viernes",
            "Matemática: practicar las tablas del 6 y del 9 para el viernes",
            "Matemática: hacer la página 10 para el viernes",
            "Matemática: medir 25 cm de cinta para el viernes",
            "Matemática: para el 15/12 resolver la ficha",
        ):
            with self.subTest(texto=texto):
                self.assertIsNone(self.hora(texto))

    def test_hora_temprana_sin_parte_del_dia_se_propone_de_tarde(self):
        r = self.extraer("Matemática: entregar el viernes a las 3")
        self.assertEqual(r["hora_entrega"], "15:00")
        self.assertEqual(r["confianza"]["hora_entrega"], "media")
        self.assertTrue(any("15:00" in a for a in r["advertencias"]))

    def test_la_hora_no_queda_en_la_descripcion_ni_en_materiales(self):
        r = self.extraer("Para el viernes a las 8:00 traer regla y compás para el examen de fracciones")
        self.assertEqual(r["hora_entrega"], "08:00")
        self.assertEqual(r["fecha_entrega"], "2026-10-02")
        self.assertEqual(r["materiales"], ["regla", "compás"])
        self.assertNotIn("8", r["descripcion"])

    def test_varias_horas_se_toma_la_primera_y_se_avisa(self):
        r = self.extraer("Matemática: la feria es el viernes desde las 10 hasta las 12")
        self.assertEqual(r["hora_entrega"], "10:00")
        self.assertTrue(any("varias horas" in a for a in r["advertencias"]))

    def test_hora_sin_fecha_avisa(self):
        r = self.extraer("Matemática: entregar los ejercicios a las 10h00", asignaturas=[MATE])
        self.assertIsNone(r["fecha_entrega"])
        self.assertEqual(r["hora_entrega"], "10:00")
        self.assertTrue(any("no la fecha" in a for a in r["advertencias"]))

    def test_sin_hora(self):
        r = self.extraer("Matemática: resolver la página 45 para el viernes")
        self.assertIsNone(r["hora_entrega"])
        self.assertIsNone(r["confianza"]["hora_entrega"])
