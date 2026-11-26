# OpenConvert Desktop

## Install (Windows)
Run `OpenConvert_0.1.0_x64-setup.exe`.
- It installs per-user (no admin rights) to `%LOCALAPPDATA%\OpenConvert`, with a Start-menu entry.
- The build is not code-signed yet, so Windows SmartScreen will ask you to confirm.
- It requires the Microsoft Edge WebView2 Runtime, which is built into Windows 10 and 11.
- To uninstall: Settings → Apps, or `uninstall.exe` in the install folder.

## How it works
- The app window shows the same interface as the web version, served by a private OpenConvert server that runs only on this computer (`127.0.0.1`, random port).
- At each launch a new random token is created and handed to the window. Other programs and websites can't use the server, because they need the token and the exact local address.
- Files never leave the computer. The app has no network code, and works with no internet connection.
- Results are saved to your **Downloads** folder.
- OpenConvert keeps working copies in `%LOCALAPPDATA%\org.openconvert.desktop` and clears them after 24 hours. Your original files are never changed.
- Log file: `%LOCALAPPDATA%\org.openconvert.desktop\sidecar.log`.

## Engines
| Built in | Used if installed on the PC |
|---|---|
| Pillow (images), FFmpeg 7.1 (audio/video), pypdf + PDFium (PDF), ZIP/TAR | LibreOffice (documents), Ghostscript (PDF compression), qpdf (PDF repair), Calibre (e-books), Tesseract + OCRmyPDF (OCR), 7-Zip (7z/RAR) |

The **Privacy & engines** page lists each engine as available, or with the reason it isn't.

## Build from source
```powershell
# prerequisites: Python 3.12 + PyInstaller, Node 22, Rust (rustup), MSVC C++ Build Tools
python -m pip install -e "packages/core[dev-ffmpeg]" -e apps/server pyinstaller
cd apps/web; npm ci; npm run build; cd ../..
cd apps/desktop; npm ci; cd ../..
python apps/desktop/build.py all          # → dist/desktop/OpenConvert_<ver>_x64-setup.exe
python tests/desktop/desktop_check.py "$env:LOCALAPPDATA\OpenConvert\openconvert.exe"   # after installing
```
The build runs in a short folder (`%TEMP%\ocd`) because Windows' 260-character path limit breaks PyInstaller and Cargo in deep checkouts. Behind TLS-inspecting antivirus, the build fetches the bundler's tools through a local mirror that verifies TLS against the Windows certificate store. Turn that off with `OC_GITHUB_MIRROR=0`.
