@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   打包「推特用户画像生成器」为独立 exe
echo ============================================
echo [1/3] 检查打包工具 PyInstaller ...
python -m pip install pyinstaller
if errorlevel 1 goto :err
echo [2/3] 开始打包（约 1-3 分钟）...
python -m PyInstaller --noconfirm --clean TwitterProfileGenerator.spec
if errorlevel 1 goto :err
echo [3/3] 完成！
echo.
echo   独立软件已生成：dist\推特用户画像生成器.exe
echo   双击即可以原生窗口运行（WebView2，不再打开浏览器）。
echo   隐私数据与抓取数据统一保存在用户数据目录：
echo     %%USERPROFILE%%\TwitterProfileGenerator\
echo   （可用环境变量 TPG_DATA_DIR 覆盖；界面可自定义输出目录）
pause
exit /b 0
:err
echo.
echo 打包失败，请查看上方错误信息。
echo 若提示找不到 pyinstaller，本脚本已改用 python -m PyInstaller，请确认 python 在 PATH 中。
pause
exit /b 1