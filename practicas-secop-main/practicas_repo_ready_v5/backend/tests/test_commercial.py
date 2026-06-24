import os
import unittest


os.environ.setdefault("DATABASE_URL", "sqlite:///./test_commercial.db")
os.environ.setdefault("SECRET_KEY", "x" * 32)
os.environ.setdefault("ADMIN_PASSWORD", "x" * 12)
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("IA_BACKEND", "tfidf")
os.environ.setdefault("HF_TOKEN", "")

from utils.commercial import PerfilComercial, calcular_score_comercial, evaluar_filtro_comercial  # noqa: E402


class TestCommercialMatching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.perfil = PerfilComercial.default(1, "Netthplus")
        cls.cols = {
            "nombre": "nombre",
            "descripcion": "descripcion",
            "categoria": "categoria",
            "modalidad": "modalidad",
            "valor": "valor",
        }

    def _row(self, nombre: str, descripcion: str, categoria: str = "43230000", modalidad: str = "Licitacion publica", valor: str = "100000000"):
        return {
            "nombre": nombre,
            "descripcion": descripcion,
            "categoria": categoria,
            "modalidad": modalidad,
            "valor": valor,
        }

    def test_dev_web_application_matches(self):
        row = self._row(
            "Desarrollo aplicacion web institucional con API REST",
            "Desarrollo aplicacion web institucional con frontend backend y APIs",
        )
        clasificacion, razones, detalle = evaluar_filtro_comercial(self.perfil, row, self.cols)
        self.assertFalse(any("no aplicable" in r.lower() for r in razones))
        self.assertEqual(detalle.get("linea"), "Desarrollo software")
        analisis = calcular_score_comercial(self.perfil, clasificacion, detalle, 0.88)
        self.assertFalse(analisis.descartar)
        self.assertGreater(analisis.score_final, 0.75)

    def test_sap_support_matches(self):
        row = self._row(
            "Soporte SAP S4HANA mantenimiento evolutivo",
            "Servicio soporte SAP S4HANA mantenimiento evolutivo y parametrizacion",
        )
        clasificacion, razones, detalle = evaluar_filtro_comercial(self.perfil, row, self.cols)
        self.assertIn("SAP", detalle.get("linea"))
        analisis = calcular_score_comercial(self.perfil, clasificacion, detalle, 0.91)
        self.assertFalse(analisis.descartar)
        self.assertGreater(analisis.score_final, 0.70)

    def test_cybersecurity_audit_matches(self):
        row = self._row(
            "Consultoria ciberseguridad y cumplimiento",
            "Auditoria seguridad informatica ISO 27001 y pruebas de vulnerabilidad",
        )
        clasificacion, razones, detalle = evaluar_filtro_comercial(self.perfil, row, self.cols)
        self.assertEqual(detalle.get("linea"), "Ciberseguridad")
        analisis = calcular_score_comercial(self.perfil, clasificacion, detalle, 0.84)
        self.assertFalse(analisis.descartar)
        self.assertGreater(analisis.score_final, 0.70)

    def test_vial_security_discards_before_ia(self):
        row = self._row(
            "Arrendamiento de local",
            "Arrendamiento de local para funcionamiento de punto de atencion",
            categoria="80111600",
            modalidad="Contratacion directa",
            valor="30000000",
        )
        clasificacion, razones, detalle = evaluar_filtro_comercial(self.perfil, row, self.cols)
        self.assertTrue(detalle.get("linea") is None)
        self.assertTrue(clasificacion.descartar or any("clasificacion comercial no aplicable" in r.lower() for r in razones))

    def test_programa_adulto_mayor_no_match(self):
        row = self._row(
            "Apoyo adulto mayor",
            "Tecnico para apoyo en gestion integral de programas de adulto mayor, organizacion documental y actividades sociales",
            categoria="80111600",
            modalidad="Contratacion directa",
            valor="20000000",
        )
        clasificacion, razones, detalle = evaluar_filtro_comercial(self.perfil, row, self.cols)
        self.assertTrue(detalle.get("linea") is None)
        self.assertTrue(any("valor" in r.lower() or "no" in r.lower() for r in razones) or clasificacion.descartar)


if __name__ == "__main__":
    unittest.main()
