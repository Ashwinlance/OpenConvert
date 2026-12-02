# OpenConvert Desktop

## Install (Windows 10/11, x64)
1. **Check the download** before running it. Compare its SHA-256 with the published `SHA256SUMS.txt`:
   ```powershell
   Get-FileHash .\OpenConvert_0.1.0_x64-setup.exe -Algorithm SHA256
   ```
   The current release candidate (M5 closure) is `7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020`, 35,821,149 bytes. Nothing has been published yet; a release build may have a new checksum. **The installer is not code-signed** (see `docs/release/CODE_SIGNING_POLICY.md`), so the checksum is the way to know you have the genuine file.
2. Run `OpenConvert_0.1.0_x64-setup.exe`.
   - It installs per-user, with no admin rights, to `%LOCALAPPDATA%\OpenConvert`, and adds a Start-menu entry. About 107 MB on disk.
   - The build is not code-signed, so Windows SmartScreen shows "Windows protected your PC". Choose *More info* → *Run anyway* **only if the checksum above matches**.
   - It requires the Microsoft Edge WebView2 Runtime, which is built into Windows 10 and 11.
   - Silent install for administrators: `OpenConvert_0.1.0_x64-setup.exe /S`.
3. Licences: the install folder's `licenses\` contains `THIRD_PARTY_NOTICES.md`, `SOURCE-OFFER.txt`, the AGPL text and every bundled component's licence file.

## Uninstall
Use Settings → Apps → OpenConvert → Uninstall, or `uninstall.exe` in the install folder.

**Your OpenConvert data is kept unless you choose otherwise.** The uninstall window has a box **"Delete the application data"**, unticked by default. Tick it to also remove `%LOCALAPPDATA%\org.openconvert.desktop` and `%APPDATA%\org.openconvert.desktop`. That folder holds:
- the working copies of files you converted in the last 24 hours, and their results;
- the job database, the log and the WebView2 profile.

Your own files and anything saved in Downloads are never touched.

The silent uninstall (`uninstall.exe /S`) always keeps the data. To remove it afterwards:
```powershell
Remove-Item -Recurse "$env:LOCALAPPDATA\org.openconvert.desktop"
```
Working copies are cleared automatically after 24 hours while the app is running. Leftovers from an app that was killed or crashed mid-conversion are cleared the next time it starts.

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
| Pillow (images), FFmpeg 7.1.5 (audio/video; OpenConvert's own build, `infrastructure/ffmpeg`, no network protocols), pypdf + PDFium (PDF), ZIP/TAR | LibreOffice (documents), Ghostscript (PDF compression), qpdf (PDF repair), Calibre (e-books), Tesseract + OCRmyPDF (OCR), 7-Zip (7z; RAR only if that 7-Zip has the RAR codec, as upstream 7-Zip for Windows does) |

The **Privacy & engines** page lists each engine as available, or with the reason it isn't.

## Build from source
```powershell
# prerequisites: Python 3.12 + PyInstaller, Node 22, Rust (rustup), MSVC C++ Build Tools
python -m pip install -e "packages/core[dev-ffmpeg]" -e apps/server pyinstaller==6.22.2 pypdfium2==4.30.0
cd apps/web; npm ci; npm run build; cd ../..
cd apps/desktop; npm ci; cd ../..
# FFmpeg first (Docker): see infrastructure/ffmpeg/README.md → build/ffmpeg-win64 (or set OC_FFMPEG_DIR)
python apps/desktop/build.py all          # → dist/desktop/OpenConvert_<ver>_x64-setup.exe
python tests/desktop/desktop_check.py "$env:LOCALAPPDATA\OpenConvert\openconvert.exe"   # after installing
```
Full installed-app test (install, check, uninstall; no admin needed): see `tests/desktop/normal_install_check.ps1`. The optional offline test with temporary firewall rules (admin) is `tests/desktop/firewall_offline_test.ps1`. M5 results are in `docs/release/evidence/`. Known limitations are listed in `docs/release/KNOWN-LIMITATIONS.md`.
The build runs in a short folder (`%TEMP%\ocd`) because Windows' 260-character path limit breaks PyInstaller and Cargo in deep checkouts. Behind TLS-inspecting antivirus, the build fetches the bundler's tools through a local mirror that verifies TLS against the Windows certificate store. Turn that off with `OC_GITHUB_MIRROR=0`.
