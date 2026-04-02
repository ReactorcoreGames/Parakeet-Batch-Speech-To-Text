@echo off
echo Building Parakeet Batch Transcriber...
echo.

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

REM Build the executable
echo.
echo Building executable with PyInstaller...
pyinstaller --onefile ^
    --windowed ^
    --name "Parakeet_Batch_Transcriber" ^
    --icon "parakeet.ico" ^
    --add-data "parakeet.ico;." ^
    --hidden-import "ttkbootstrap" ^
    --hidden-import "onnx_asr" ^
    --hidden-import "soundfile" ^
    --hidden-import "simple_diarizer" ^
    --hidden-import "speechbrain" ^
    --hidden-import "core" ^
    --hidden-import "core.transcriber" ^
    --hidden-import "core.config_manager" ^
    --hidden-import "gui" ^
    --hidden-import "gui.main_window" ^
    --hidden-import "gui.parakeet_theme" ^
    --hidden-import "gui.settings_window" ^
    --hidden-import "gui.model_download_dialog" ^
    --hidden-import "processors" ^
    --hidden-import "processors.audio_processor" ^
    --hidden-import "processors.speaker_mapper" ^
    --hidden-import "exporters" ^
    --hidden-import "exporters.text_exporter" ^
    --hidden-import "exporters.subtitle_exporter" ^
    --hidden-import "exporters.json_exporter" ^
    --hidden-import "utils" ^
    --hidden-import "utils.chunk_processor" ^
    --hidden-import "utils.logger" ^
    --collect-all "ttkbootstrap" ^
    --collect-all "soundfile" ^
    --collect-all "onnx_asr" ^
    --collect-all "speechbrain" ^
    --collect-all "simple_diarizer" ^
    --copy-metadata "onnx-asr" ^
    --copy-metadata "onnxruntime-directml" ^
    --copy-metadata "soundfile" ^
    --copy-metadata "ttkbootstrap" ^
    --copy-metadata "simple-diarizer" ^
    --copy-metadata "speechbrain" ^
    --copy-metadata "torch" ^
    --copy-metadata "numpy" ^
    main.py

echo.
echo ============================================
echo Build complete! Creating release package...
echo ============================================
echo.

REM Create release directory structure
echo Creating release folder structure...
if exist "Parakeet Batch Transcriber" rmdir /s /q "Parakeet Batch Transcriber"
mkdir "Parakeet Batch Transcriber"

REM Copy the executable
echo Copying executable...
copy "dist\Parakeet_Batch_Transcriber.exe" "Parakeet Batch Transcriber\"

REM Note: models\ is NOT bundled — it is downloaded on first run next to the exe.
REM       Create an empty placeholder so users can see where models will be stored.
mkdir "Parakeet Batch Transcriber\models\parakeet"
mkdir "Parakeet Batch Transcriber\models\diarization"

REM Copy documentation and support files
echo Copying documentation...
copy "readme.md" "Parakeet Batch Transcriber\"
copy "parakeet.ico" "Parakeet Batch Transcriber\"
if exist "Reactorcore's Links.url" copy "Reactorcore's Links.url" "Parakeet Batch Transcriber\"

REM Copy FFmpeg installer
echo Copying FFMPEG installer...
if exist "FFMPEG installer USE THIS FIRST" (
    xcopy "FFMPEG installer USE THIS FIRST" "Parakeet Batch Transcriber\FFMPEG installer USE THIS FIRST\" /E /I /Y
)

REM Copy documentation images
echo Copying docs...
if exist "docs" (
    xcopy "docs" "Parakeet Batch Transcriber\docs\" /E /I /Y
)

REM Copy promo doc
echo Copying promo.md...
if exist "promo.md" copy "promo.md" "Parakeet Batch Transcriber\"

echo.
echo ============================================
echo Release package created successfully!
echo ============================================
echo.
echo Release folder: Parakeet Batch Transcriber\
echo.
echo Package contents:
echo - Parakeet_Batch_Transcriber.exe
echo - readme.md
echo - parakeet.ico
echo - models\          ^(empty - models downloaded on first run^)
echo - FFMPEG installer USE THIS FIRST\
echo - docs\
echo - promo.md
echo.
echo NOTE: The models\ folder is intentionally empty.
echo       The app will download the speech model (~650 MB) on first run.
echo       An internet connection is required once for this download.
echo       After that, the app works fully offline.
echo.
echo NOTE: onnxruntime-directml is used for GPU support (NVIDIA + AMD + Intel).
echo       Do NOT install plain onnxruntime alongside it - they conflict.
echo.
echo Note: config.ini will be created automatically on first run
echo.
pause
