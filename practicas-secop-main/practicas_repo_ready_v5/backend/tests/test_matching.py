import os
import unittest


os.environ.setdefault("DATABASE_URL", "sqlite:///./test_matching.db")
os.environ.setdefault("SECRET_KEY", "x" * 32)
os.environ.setdefault("ADMIN_PASSWORD", "x" * 12)
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("IA_BACKEND", "tfidf")
os.environ.setdefault("HF_TOKEN", "")

from models import MotorIA  # noqa: E402


class TestMatchingSECOP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ia = MotorIA()

    def test_exact_match_reaches_100(self):
        texto = "Implementacion y consultoria SAP S4HANA modulos financiero presupuestal contratacion"
        score = self.ia.puntuar_match(
            texto,
            texto,
            0.12,
            "SAP",
            "SAP",
            ["SAP", "S/4HANA", "ERP"],
            ["SAP", "S/4HANA", "ERP"],
            ["Finanzas", "Presupuesto", "Compras"],
        )
        self.assertEqual(score, 1.0)

    def test_dev_no_match_on_social_programming_case(self):
        servicio = "Desarrollo software web y movil"
        secop = "Tecnico para apoyo en gestion integral de programas de adulto mayor, organizacion documental y actividades sociales"
        analisis = self.ia.analizar_match(
            secop,
            servicio,
            0.45,
            "DEV",
            "DEV",
            ["software", "desarrollo", "aplicaciones"],
            ["web", "movil", "api", "microservicios"],
            ["frontend", "backend"],
        )
        self.assertLess(analisis.score, 0.40)
        self.assertIn("software", analisis.faltantes_criticas)
        self.assertIn("desarrollo", analisis.faltantes_criticas)

    def test_dev_real_web_application_match(self):
        servicio = "Desarrollo software web y movil"
        secop = "Desarrollo aplicacion web institucional con frontend, backend y APIs"
        analisis = self.ia.analizar_match(
            secop,
            servicio,
            0.88,
            "DEV",
            "DEV",
            ["software", "desarrollo", "aplicaciones"],
            ["web", "movil", "api", "microservicios"],
            ["frontend", "backend"],
        )
        self.assertGreater(analisis.score, 0.75)
        self.assertEqual(analisis.familia_servicio, "DEV")

    def test_sap_ams_match(self):
        servicio = "SAP S4HANA AMS"
        secop = "Servicio soporte SAP S4HANA mantenimiento evolutivo"
        analisis = self.ia.analizar_match(
            secop,
            servicio,
            0.90,
            "SAP",
            "SAP",
            ["SAP", "S4HANA", "ERP"],
            ["SAP", "AMS"],
            ["Soporte", "Operacion", "Evolutivo"],
        )
        self.assertGreater(analisis.score, 0.80)
        self.assertIn("sap", analisis.coincidencias_criticas)

    def test_cyber_match(self):
        servicio = "Ciberseguridad"
        secop = "Auditoria seguridad informatica ISO 27001"
        analisis = self.ia.analizar_match(
            secop,
            servicio,
            0.84,
            "CYBER",
            "CYBER",
            ["seguridad", "ciberseguridad", "vulnerabilidades", "auditoria"],
            ["ISO 27001", "NIST"],
            ["Seguridad", "Riesgos", "Cumplimiento"],
        )
        self.assertGreater(analisis.score, 0.70)
        self.assertEqual(analisis.familia_servicio, "CYBER")

    def test_bi_match(self):
        servicio = "Power BI"
        secop = "Construccion de tableros BI y analitica empresarial"
        analisis = self.ia.analizar_match(
            secop,
            servicio,
            0.82,
            "BI",
            "BI",
            ["power bi", "bi", "dashboard"],
            ["Power BI", "Tableau", "Qlik"],
            ["Datos", "Analitica", "Reportes"],
        )
        self.assertGreater(analisis.score, 0.70)
        self.assertEqual(analisis.familia_servicio, "BI")

    def test_explanation_exposes_reasoning(self):
        servicio = "Implementacion y consultoria SAP S/4HANA modulos financiero presupuestal contratacion"
        secop = (
            "Servicios profesionales de contador, asesoria presupuestal, registros contables, "
            "CDP, RP, liquidacion de impuestos y atencion a entes de control"
        )

        exp = self.ia.explicar_match(
            secop,
            servicio,
            0.95,
            "SAP",
            "SAP",
            ["SAP", "S/4HANA", "ERP"],
            ["SAP", "S/4HANA", "ERP"],
            ["Finanzas", "Presupuesto", "Compras"],
            score_reportado=0.33,
        )
        self.assertEqual(exp["score"], 0.33)
        self.assertTrue(exp["resumen"])
        self.assertIn("Faltan terminos criticos", " ".join(exp["penalizaciones"]))
        self.assertGreaterEqual(len(exp["coincidencias"]), 1)

    def test_architecture_only_process_does_not_match_dev_above_40(self):
        servicio = "APIs microservicios arquitectura hexagonal"
        secop = (
            "Prestar los servicios como profesional en Arquitectura para apoyar la "
            "Implementacion de proyectos habitacionales VIP y VIS"
        )

        analisis = self.ia.analizar_match(
            secop,
            servicio,
            0.64,
            "DEV",
            "DEV",
            ["software", "desarrollo", "aplicaciones"],
            ["Web", "APIs", "Microservicios", "React", "Angular", "Flutter"],
            ["REST", "GraphQL", "microservicios", "arquitectura hexagonal"],
        )
        self.assertLessEqual(analisis.score, 0.40)
        self.assertIn("apis", analisis.faltantes_criticas)
        self.assertIn("microservicios", analisis.faltantes_criticas)
        self.assertIn("arquitectura hexagonal", analisis.faltantes_criticas)


if __name__ == "__main__":
    unittest.main()
