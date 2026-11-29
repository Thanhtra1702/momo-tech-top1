"""Nguồn công khai để đối chiếu các dấu hiệu phổ biến trong báo cáo."""

from collections.abc import Iterable


REFERENCES = (
    (
        {"sensitive_info", "impersonation", "brand_impersonation"},
        {
            "publisher": "Trung tâm trợ giúp MoMo",
            "title": "Nhận biết dấu hiệu lừa đảo",
            "url": "https://www.momo.vn/hoi-dap/nhan-biet-dau-hieu-lua-dao-nhu-the-nao",
            "relevance": "Đối chiếu lời tự xưng và yêu cầu cung cấp thông tin bảo mật.",
        },
    ),
    (
        {"off_platform_payment", "urgent_sale_prepay", "transfer_only_no_meet", "screenshot_instead_of_ticket"},
        {
            "publisher": "Bộ Công an",
            "title": "Cảnh báo bán vé concert giả qua mạng xã hội",
            "url": "https://www.bocongan.gov.vn/bai-viet/lot-mat-na-dai-ly-ban-ve-concert-ao-tren-threads-lua-dao-hang-ty-dong-cua-hon-200-nan-nhan-1791275364",
            "relevance": "Một vụ bán vé giả điển hình có yêu cầu chuyển cọc vào tài khoản cá nhân.",
        },
    ),
)


def matching_sources(codes: Iterable[str | None]) -> list[dict[str, str]]:
    matched = set(codes)
    return [dict(source) for rules, source in REFERENCES if matched & rules]
