@echo off
setlocal
cd /d "%~dp0"
for %%f in (boot.img vendor_boot.img init_boot.img vendor_dlkm.img) do (
  if not exist "%%f" (
    echo ERROR: missing %%f
    exit /b 1
  )
)
where fastboot >nul 2>nul
if errorlevel 1 (
  echo ERROR: fastboot not found in PATH
  exit /b 1
)
fastboot devices | findstr /r "." >nul
if errorlevel 1 (
  echo ERROR: no device in fastboot mode
  exit /b 1
)
if exist SHA256SUMS.txt (
  where sha256sum >nul 2>nul
  if not errorlevel 1 (
    sha256sum -c SHA256SUMS.txt || (echo ERROR: checksum verification failed & exit /b 1)
  )
)
set /p ANS=Flash boot/vendor_boot/init_boot/vendor_dlkm from this package? [y/N]
if /i not "%ANS%"=="y" (
  echo Aborted.
  exit /b 0
)
fastboot flash boot boot.img || exit /b 1
fastboot flash vendor_boot vendor_boot.img || exit /b 1
fastboot flash init_boot init_boot.img || exit /b 1
fastboot flash vendor_dlkm vendor_dlkm.img || exit /b 1
fastboot reboot
echo Done. First boot may take a few minutes.
