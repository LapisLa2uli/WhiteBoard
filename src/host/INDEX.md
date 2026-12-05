# src/host index

Native desktop windows, browser bridges, document tabs, and platform trust checks.

| Entry | Purpose |
| --- | --- |
| [__init__.py](__init__.py) | Package initialization and public imports. |
| [_macos.py](_macos.py) | macOS Cocoa and WKWebView native window implementation. |
| [_windows.py](_windows.py) | Windows native window and WebView2 implementation. |
| [DESCRIPTION.md](DESCRIPTION.md) | Purpose and documentation scope of this directory. |
| [INDEX.md](INDEX.md) | Inventory of this directory and the purpose of each maintained entry. |
| [trust.py](trust.py) | Validates browser destinations and native bridge origins. |
| [windows_smoke.py](windows_smoke.py) | Exercises real WebView2 startup and native bridge behavior. |
| [workers.py](workers.py) | Bounded daemon executor for UI bridge actions. |
