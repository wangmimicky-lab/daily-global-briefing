# 全球深度简报（云端自动版 · GitHub Actions + Gemini API）

即使电脑完全关机，云端也会在每天 **北京时间 10:00（早报）** 和 **20:00（晚报）** 自动调用 Gemini API + Google Search 联网检索五大领域最新要闻，生成杂志风交互式 HTML 简报，并自动更新到你的专属 **GitHub Pages 网页书架**，手机或电脑浏览器打开即可无干扰深度阅读。

---

## 5 分钟上线步骤

### 第 1 步：创建 GitHub 仓库并推送代码
1. 登录 [GitHub](https://github.com/)，点击右上角 `+` → `New repository`。
2. 仓库名填例如 `daily-global-briefing`（免费账号建议选 **Public**，这样可以直接免费开启 GitHub Pages）。
3. 在本地本目录打开终端，推送代码：
   ```bash
   git init
   git add .
   git commit -m "feat: init cloud global briefing"
   git branch -M main
   git remote add origin https://github.com/<你的GitHub用户名>/daily-global-briefing.git
   git push -u origin main
   ```

### 第 2 步：填入你的 Gemini API Key
1. 打开你刚建好的 GitHub 仓库，点击顶部 **Settings**。
2. 左侧菜单进入 **Secrets and variables → Actions**。
3. 点击 **New repository secret**：
   - **Name**：`GEMINI_API_KEY`
   - **Secret**：粘贴你的 Gemini API Key（可在 [Google AI Studio](https://aistudio.google.com/apikey) 免费获取）
   - 点击 **Add secret** 保存。

> 可选：如果你想切换模型（默认 `gemini-2.5-flash`），可在同页面的 **Variables** 标签下新增 `GEMINI_MODEL`，值填 `gemini-2.5-pro`。

### 第 3 步：开启 GitHub Pages（生成专属网址）
1. 在仓库 **Settings** 左侧点击 **Pages**。
2. **Build and deployment → Source** 选择 `Deploy from a branch`。
3. **Branch** 选择 `main`，文件夹选择 `/docs`，点击 **Save**。
4. 等约 1 分钟，页面上方会出现你的专属访问网址：
   `https://<你的GitHub用户名>.github.io/daily-global-briefing/`
   手机浏览器打开后收藏到书签或“添加到主屏幕”，就能像电子杂志 App 一样每天看！

### 第 4 步：手动试跑一次
1. 点击仓库顶部的 **Actions** 标签。
2. 左侧选择 **Daily Global Briefing**，点击右侧 **Run workflow → Run workflow**。
3. 等待约 30–60 秒变为绿色对勾，刷新你的 GitHub Pages 网址即可看到最新一期简报。

---

## 定时说明
- 配置文件位于 `.github/workflows/briefing.yml`：
  - `0 2 * * *`（UTC 02:00）= **北京时间 10:00 早报**
  - `0 12 * * *`（UTC 12:00）= **北京时间 20:00 晚报**
- 注：GitHub Actions 免费计划在整点高峰期偶尔会有 5–15 分钟的排队延迟，属正常现象。
