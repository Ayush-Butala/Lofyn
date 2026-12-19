import ctypes
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

from launcher import windows_branding as branding


class BrandingTests(unittest.TestCase):
    def test_application_id_is_stable(self):
        self.assertEqual(branding.APP_ID, "AyushButala.Lofyn.Desktop")

    def test_guid_and_property_key_layout(self):
        guid = branding.GUID.parse("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")
        self.assertEqual(bytes(guid).hex(), "55284c9f799f394ba8d0e1d42de1d5f3")
        self.assertEqual(ctypes.sizeof(branding.GUID), 16)
        self.assertEqual(ctypes.sizeof(branding.PROPERTYKEY), 20)

    def test_propvariant_native_layout(self):
        self.assertEqual(branding.PROPVARIANT.value.offset, 8)
        self.assertEqual(ctypes.sizeof(branding.PROPVARIANT), 24 if ctypes.sizeof(ctypes.c_void_p) == 8 else 16)
        value = branding.PROPVARIANT()
        value.vt = 31
        buffer = ctypes.create_unicode_buffer(branding.APP_ID)
        value.value.pwsz = ctypes.cast(buffer, ctypes.c_wchar_p)
        self.assertEqual(value.value.pwsz, branding.APP_ID)

    def test_failed_hresult(self):
        branding.checked(0, "test")
        branding.checked(1, "test")
        with self.assertRaisesRegex(OSError, "80070005"):
            branding.checked(0x80070005, "Access")

    def test_native_icon_assignment(self):
        drawing = types.ModuleType("System.Drawing")
        drawing.Icon = MagicMock()
        window = MagicMock()
        with patch.object(branding.os, "name", "nt"), patch.dict(sys.modules, {"System.Drawing": drawing}):
            branding.apply_window_icon(window, "lofyn.ico")
        drawing.Icon.assert_called_once_with("lofyn.ico")
        self.assertEqual(window.native.Icon, drawing.Icon.return_value)
        self.assertTrue(window.native.ShowIcon)


if __name__ == "__main__":
    unittest.main()
