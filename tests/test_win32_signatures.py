import ctypes
import unittest
from host import _windows as native


class NativeSignaturesTests(unittest.TestCase):
    def test_handles_are_pointer_sized(self):
        for function in (native.user32.CreateWindowExW, native.user32.LoadCursorW,
                         native.kernel32.GetModuleHandleW, native.gdi32.GetStockObject):
            self.assertEqual(ctypes.sizeof(function.restype), ctypes.sizeof(ctypes.c_void_p))
            self.assertIsNotNone(function.argtypes)

    def test_all_declared_window_calls_have_arguments(self):
        for name in native._WIN32_SIGNATURES:
            self.assertIsNotNone(getattr(native.user32, name).argtypes)
