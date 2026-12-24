# 辅导员工作台 · 构建与打包发布规范

每次修改本仓库代码（前端、后端、手机端）后，必须按以下规则同步更新全部产物，确保本地运行版、手机安装包与免安装绿色版始终一致：

1. **修改前端（`frontend/`）后**：
   - 运行 `cd frontend && npm run build`，将最新前端产物构建至 `backend/static/`。
2. **修改手机端（`backend/app/assets/mobile_workbench.html` 或 `mobile_android/`）后**：
   - 同步递增 `mobile_android/AndroidManifest.xml` 与 `mobile_android/build_apk.py` 中的 `versionCode` / `versionName`。
   - 运行 `backend\.venv\Scripts\python.exe mobile_android\build_apk.py`，重新编译并签名更新根目录及 `backend/app/assets/` 下的 `韩老师工作台_安卓版.apk`。
3. **每次修改代码或产物后，必须同步更新免安装绿色版压缩包**：
   - 运行 `backend\.venv\Scripts\python.exe scripts\update_portable_zip.py`，将最新的 `backend/`（含最新 `static/`、`app/`、`mobile_workbench.html`）、`韩老师工作台_安卓版.apk` 与 `学生信息导入模板.xlsx` 同步写入根目录的 `韩老师的辅导员工作台_免安装绿色版.zip`。
   - 严禁将本地隐私数据（`data/`、`归档资料/`、`备份/`）或 `backend/.venv/`、`__pycache__/` 打入绿色版压缩包。
