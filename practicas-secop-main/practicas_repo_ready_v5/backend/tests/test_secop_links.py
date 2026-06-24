import os
import unittest


os.environ.setdefault("DATABASE_URL", "sqlite:///./test_secop_links.db")
os.environ.setdefault("SECRET_KEY", "x" * 32)
os.environ.setdefault("ADMIN_PASSWORD", "x" * 12)
os.environ.setdefault("ENVIRONMENT", "development")

from utils.secop_links import (  # noqa: E402
    build_secop_expediente_url,
    extraer_notice_uid_secop,
    resolver_url_secop_publica,
)


class TestSecopLinks(unittest.TestCase):
    def test_extract_notice_uid_from_public_url(self):
        url = {
            "url": "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.8589259",
        }
        self.assertEqual(extraer_notice_uid_secop(url), "CO1.NTC.8589259")

    def test_extract_notice_uid_from_contract_url(self):
        url = "https://www.secop.gov.co/CO1BusinessLine/Tendering/ContractNoticeView/Index?notice=CO1.NTC.8589259"
        self.assertEqual(extraer_notice_uid_secop(url), "CO1.NTC.8589259")

    def test_resolve_public_url_prefers_live_url(self):
        url = {
            "url": "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.1234567&isFromPublicArea=True",
        }
        self.assertEqual(
            resolver_url_secop_publica(url, fallback_notice_uid="CO1.REQ.123"),
            "https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.1234567&isFromPublicArea=True",
        )

    def test_direct_expediente_url_is_exact(self):
        url = build_secop_expediente_url("CO1.NTC.8589259")
        self.assertEqual(
            url,
            "https://www.secop.gov.co/CO1BusinessLine/Tendering/ContractNoticeView/Index?notice=CO1.NTC.8589259",
        )
        self.assertNotIn("Marketplace", url)


if __name__ == "__main__":
    unittest.main()
