# 宝可梦图鉴项目

本项目已经从单个静态 HTML 页面改造成前后端分离结构：

- 后端：FastAPI，负责提供宝可梦数据接口和图片静态资源。
- 前端：Vite，负责页面展示、搜索、详情悬浮窗和普通/像素风格切换。

## 项目结构

```text
pokemon/
  backend/
    main.py              FastAPI 后端入口
    requirements.txt     Python 依赖

  frontend/
    index.html           Vite 页面入口
    package.json         前端依赖和启动脚本
    vite.config.js       Vite 配置，开发时代理后端接口
    src/
      main.js            页面交互逻辑
      styles.css         页面样式

  data/
    poken.json           宝可梦详情数据

  assert/
    0001/
      妙蛙种子.png       普通图片
      pixel/
        妙蛙种子.png     像素风格图片
```

## 启动后端

后端使用 FastAPI，默认运行在 `http://127.0.0.1:8000`。

### 1. 安装后端依赖

在项目根目录执行：

```powershell
python -m pip install -r backend/requirements.txt
```

### 2. 启动 FastAPI

在项目根目录执行：

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

启动成功后，可以访问：

```text
http://127.0.0.1:8000/api/health
```

如果返回：

```json
{"status":"ok"}
```

说明后端已经正常启动。

### 3. 常用后端接口

```text
GET http://127.0.0.1:8000/api/pokemon
```

获取全部宝可梦列表。

```text
GET http://127.0.0.1:8000/api/pokemon?q=皮卡丘
```

按关键词搜索宝可梦。

```text
GET http://127.0.0.1:8000/api/pokemon/0001
```

获取指定编号宝可梦详情。

### 4. 图片访问地址

普通图片：

```text
http://127.0.0.1:8000/assets/0001/妙蛙种子.png
```

像素风格图片：

```text
http://127.0.0.1:8000/assets/0001/pixel/妙蛙种子.png
```

## 启动前端

前端使用 Vite，默认运行在 `http://127.0.0.1:5173`。

### 1. 进入前端目录

在项目根目录执行：

```powershell
cd frontend
```

### 2. 安装前端依赖

第一次启动前需要执行：

```powershell
npm install
```

### 3. 启动 Vite

在 `frontend` 目录执行：

```powershell
npm run dev
```

启动成功后，打开：

```text
http://127.0.0.1:5173
```

## 正常开发启动顺序

建议打开两个 PowerShell 窗口。

第一个窗口启动后端：

```powershell
cd C:\Users\admin\Documents\pokemon
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

第二个窗口启动前端：

```powershell
cd C:\Users\admin\Documents\pokemon\frontend
npm run dev
```

然后在浏览器打开：

```text
http://127.0.0.1:5173
```

开发时，前端会通过 Vite 代理把 `/api` 和 `/assets` 请求转发到 FastAPI 后端。

## 停止服务

如果是在 PowerShell 窗口中启动的服务，按：

```text
Ctrl + C
```

即可停止当前窗口中的前端或后端服务。

如果服务是在后台启动的，可以先查找进程：

```powershell
Get-Process python, node, cmd -ErrorAction SilentlyContinue
```

再按进程 ID 停止：

```powershell
Stop-Process -Id <进程ID>
```

## 功能说明

当前前端保留了原静态页面的核心功能：

- 宝可梦搜索
- 宝可梦图片列表
- 鼠标移动到图片上显示详情悬浮窗
- 普通图片和像素风格图片切换

移动端也做了基础响应式布局，屏幕较窄时搜索框和按钮会自动换行。
