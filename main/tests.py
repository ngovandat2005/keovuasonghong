from unittest import mock

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, override_settings

from main import chatbot


def _req(ip='1.1.1.1', xff=None):
    extra = {'REMOTE_ADDR': ip}
    if xff is not None:
        extra['HTTP_X_FORWARDED_FOR'] = xff
    return RequestFactory().post('/api/chat/', **extra)


class ChatbotGioiHanLuotTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_mac_dinh_khong_tin_x_forwarded_for(self):
        self.assertEqual(chatbot.client_ip(_req('1.1.1.1', xff='6.6.6.6')), '1.1.1.1')

    def test_khach_doi_xff_moi_lan_van_bi_chan(self):
        req_that = _req('1.1.1.1', xff='9.9.9.9')
        ket_qua = []
        for i in range(chatbot.RATE_LIMIT + 1):
            ket_qua.append(chatbot.rate_limited(_req('1.1.1.1', xff=f'10.0.0.{i}')))
        self.assertEqual(ket_qua[:chatbot.RATE_LIMIT], [False] * chatbot.RATE_LIMIT)
        self.assertTrue(ket_qua[-1], 'tin thứ 21 phải bị chặn dù đổi X-Forwarded-For')
        self.assertTrue(chatbot.rate_limited(req_that))

    @override_settings(CHATBOT_TRUSTED_PROXY_HOPS=1)
    def test_sau_mot_proxy_tin_muc_cuoi_khong_tin_muc_dau(self):
        # khách gửi "gia", proxy tin cậy thêm IP thật vào CUỐI
        self.assertEqual(chatbot.client_ip(_req('10.0.0.1', xff='6.6.6.6, 2.2.2.2')), '2.2.2.2')

    @override_settings(CHATBOT_TRUSTED_PROXY_HOPS=1)
    def test_sau_proxy_thieu_header_thi_ve_remote_addr(self):
        self.assertEqual(chatbot.client_ip(_req('10.0.0.1')), '10.0.0.1')

    @override_settings(CHATBOT_TRUSTED_PROXY_HOPS=2)
    def test_hai_proxy_lay_muc_thu_hai_tu_cuoi(self):
        self.assertEqual(chatbot.client_ip(_req('10.0.0.1', xff='6.6.6.6, 2.2.2.2, 10.0.0.9')), '2.2.2.2')

    @override_settings(CHATBOT_TRUSTED_PROXY_HOPS=3)
    def test_chuoi_ngan_hon_so_proxy_thi_ve_remote_addr(self):
        self.assertEqual(chatbot.client_ip(_req('10.0.0.1', xff='6.6.6.6')), '10.0.0.1')

    def test_cho_dung_so_tin_roi_chan_va_ip_khac_khong_bi_anh_huong(self):
        for _ in range(chatbot.RATE_LIMIT):
            self.assertFalse(chatbot.rate_limited(_req('1.1.1.1')))
        self.assertTrue(chatbot.rate_limited(_req('1.1.1.1')))
        self.assertFalse(chatbot.rate_limited(_req('2.2.2.2')))

    def test_khong_dat_lai_han_moi_tin(self):
        with mock.patch.object(cache, 'set', wraps=cache.set) as set_:
            for _ in range(5):
                chatbot.rate_limited(_req('1.1.1.1'))
        set_.assert_not_called()

    def test_khoa_het_han_giua_add_va_incr_van_dem_tiep(self):
        req = _req('1.1.1.1')
        with mock.patch.object(cache, 'incr', side_effect=ValueError):
            self.assertFalse(chatbot.rate_limited(req))
        self.assertFalse(chatbot.rate_limited(req))
